"""Trend radar: what is starting to move in your niche, in hours instead of a week.

`raxcs radar` reads several free sources in one pass, keeps what it read in data/raxcs.db, and
writes output/radar.md with four parts. Run it every few hours (Windows Task Scheduler or cron:
`raxcs radar --programar` prints the line) and each run compares itself with the earlier ones.

Sources ("familias"). All free, no key, read at their published rate limits:
  youtube    the public RSS feed of each channel in sources.youtube_channels (latest ~15 videos with
             their view counts). The views are NOT cached: each run is a new reading.
  hackernews HN Search by Algolia, newest stories for each English term (points and comments).
  arxiv      the arXiv API, newest papers for each English term. arXiv asks for no more than one
             request every three seconds and one connection at a time: the radar waits 3.1 s
             between real downloads. arXiv publishes no reading counts.
  noticias   Google News RSS search, Spanish terms in Spanish and English terms in English, last day
             (`when:1d`). No engagement counts. Google offers these feeds for personal feed readers.
  github     GitHub's public repository search: repositories created in the last 7 days, by stars.
             Unauthenticated, about 10 searches a minute: the radar waits 6 s between them.
  wikipedia  daily pageviews of the articles in [topics] (Wikimedia Pageviews API).
Reddit is not a source: Reddit ended its RSS feeds in November 2026 and closes public API access to
unregistered apps (January 2027) and to the public (March 2027).

The four parts:
1. Videos que despegan (early speed). For each video younger than `ventana_horas`:
     x_total  = views now ÷ median views of the same channel's videos 7 days old or older in the same
                feed. Older videos have had more time, so this under-rates a young video, never
                over-rates it: x_total >= 1 means the video already passed what the channel's usual
                videos reach in a week or more. Works from the first run.
     x_inicio = views now ÷ median views the channel's earlier videos had AT THE SAME AGE, read from
                the radar's own snapshots (linear interpolation between two real readings at most
                12 hours apart). sin dato until `min_historial` earlier videos were measured at that
                age, which takes a few weeks of runs every few hours.
     ritmo    = views per hour between the last two readings at least one hour apart.
   Flag ("despega"): views >= min_vistas and (x_inicio >= min_x or x_total >= 1).
2. Tus temas en varias fuentes. Each term (Spanish, with its English pair from [idiomas.pares]) and
   how many items each source has about it in the window. "Fuentes" counts the families with at
   least one item. Ritmo = items of the last 24 hours ÷ median items per day in the 7 days before,
   counting only days the radar covered (a run within the 24 hours after the day ended); sin dato
   with fewer than 3 covered days.
3. Temas emergentes: words and two-word phrases that show up in titles from `min_fuentes` or more
   families at once, without being one of your search terms. Words that are in more than half of
   all titles are left out (they say nothing), and a phrase whose items mostly repeat a stronger
   phrase is merged into it.
4. Wikipedia, pico de ayer: robust z of the last published day against the 90 days before it
   (median and MAD), and that day ÷ the median. sin dato with fewer than 28 days of base.

Nothing is combined into one invented score: each list is ordered by a rule stated in the report.
A value that cannot be computed is None with its reason, shown as "sin dato (...)".
"""
from __future__ import annotations

import email.utils
import html
import json
import re
import shlex
import statistics
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import cache, signals
from .db import file_ref, now_iso
from .errors import UserError
from .ideas import ATOM, _get, age_days, norm, warn

FAMILIAS = {"youtube": "YouTube", "hackernews": "Hacker News", "arxiv": "arXiv", "noticias": "Google Noticias",
            "github": "GitHub", "wikipedia": "Wikipedia"}
ORDEN = list(FAMILIAS)
PAUSA = {"arxiv": 3.1, "github": 6.0, "noticias": 1.0, "hackernews": 0.2}
# Hours an answer stays fresh in the cache (converted to days for cache.TTL_DAYS).
TTL_HORAS = {"radar_hackernews": 1, "radar_arxiv": 6, "radar_noticias": 1, "radar_github": 1, "radar_wikipedia": 6}
for _k, _h in TTL_HORAS.items():
    cache.TTL_DAYS.setdefault(_k, _h / 24)

ARXIV_NS = {"a": "http://www.w3.org/2005/Atom"}
# Words that appear in many titles and name no topic. Clusters ignore them.
GENERIC = set("""new nuevo nueva nuevos nuevas video videos show ask hn using use used via guide tutorial como
para sobre mas the una todo todos year ano dia hoy today week semana now ahora why how what que por best mejor
mejores first primer primera free gratis vs paper papers model models modelo modelos based approach learning
data datos study estudio analysis analisis system systems sistema sistemas method methods towards toward
introducing introduce launch lanza announces anuncia release releases open source app apps tool tools
make making get getting part one two dos tres three via
ejemplo""".split())  # "ejemplo": the [EJEMPLO] marker of the practice files

SCHEMA = """
CREATE TABLE IF NOT EXISTS radar_runs (id INTEGER PRIMARY KEY, hecho_en TEXT NOT NULL, familias TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS radar_items (url TEXT PRIMARY KEY, familia TEXT NOT NULL, titulo TEXT NOT NULL,
    publicado TEXT, visto_primero TEXT NOT NULL, visto_ultimo TEXT NOT NULL, contexto TEXT);
CREATE TABLE IF NOT EXISTS radar_perfil (huella TEXT PRIMARY KEY, desde TEXT NOT NULL, ultimo TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS radar_videos (url TEXT PRIMARY KEY, canal TEXT NOT NULL, titulo TEXT, publicado TEXT);
CREATE TABLE IF NOT EXISTS radar_clusters (run_id INTEGER NOT NULL, clave TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS radar_marcas (url TEXT PRIMARY KEY, titulo TEXT NOT NULL, marca TEXT NOT NULL CHECK (marca IN ('si','no')),
    fecha TEXT NOT NULL);
"""


# ---------- time helpers ----------

def jd(dt: datetime) -> float:
    """Julian day of a UTC datetime (the unit of the `snapshots` table)."""
    return dt.timestamp() / 86400 + 2440587.5


def parse_when(text: str | None) -> datetime | None:
    """ISO 8601 or RFC 822 (RSS pubDate) -> aware UTC datetime, or None."""
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = email.utils.parsedate_to_datetime(text.strip())
        except (TypeError, ValueError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat() if dt else None


# ---------- polite downloads ----------

_ultima: dict[str, float] = {}


def _bajar(url: str, kind: str, familia: str, sleep=time.sleep, clock=time.monotonic) -> bytes:
    """Through the cache. Waits PAUSA[familia] seconds between REAL downloads of the same family."""
    def getter(u):
        wait = PAUSA.get(familia, 0) - (clock() - _ultima.get(familia, -1e9))
        if wait > 0:
            sleep(wait)
        try:
            return _get(u)
        finally:
            _ultima[familia] = clock()
    body, _ = cache.fetch(url, kind, getter)
    return body


# ---------- sources: parse (pure) ----------

def _item(familia, titulo, url, publicado, idioma, metrica=None, valor=None, fuente=None, leido=None, contexto=None):
    """contexto: extra text the source gives (description, abstract, the linked site), used only by the
    relevance score when the title alone says too little."""
    return {"familia": familia, "fuente": fuente or FAMILIAS[familia], "titulo": " ".join((titulo or "").split()),
            "url": url, "publicado": publicado, "idioma": idioma, "metrica": metrica, "valor": valor,
            "leido": leido or now_iso(), "contexto": " ".join((contexto or "").split())[:600] or None}


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text or "").replace("&nbsp;", " ")


def parse_hn(raw: bytes, leido: str | None = None) -> list[dict]:
    out = []
    for h in json.loads(raw).get("hits", []):
        if not h.get("title"):
            continue
        site = urllib.parse.urlsplit(h.get("url") or "").netloc.lower().removeprefix("www.")
        text = " ".join(x for x in (f"sitio {site}" if site else "", _strip_html(h.get("story_text") or "")) if x)
        out.append(_item("hackernews", h["title"], f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                         h.get("created_at"), "en", "puntos",
                         float(h["points"]) if h.get("points") is not None else None, leido=leido, contexto=text))
    return out


def parse_arxiv(raw: bytes, leido: str | None = None) -> list[dict]:
    root = ET.fromstring(raw)
    out = []
    for e in root.findall("a:entry", ARXIV_NS):
        title = e.findtext("a:title", "", ARXIV_NS)
        link = e.findtext("a:id", "", ARXIV_NS).strip()
        if title and link:
            out.append(_item("arxiv", title, link, e.findtext("a:published", None, ARXIV_NS), "en", leido=leido,
                             contexto=e.findtext("a:summary", "", ARXIV_NS)))
    return out


def clean_news_title(title: str) -> tuple[str, str | None]:
    """Google News titles end in " - Medio". Returns (title, medio)."""
    if " - " in title:
        t, medio = title.rsplit(" - ", 1)
        return t.strip(), medio.strip()
    return title.strip(), None


def parse_news(raw: bytes, lang: str, leido: str | None = None) -> list[dict]:
    root = ET.fromstring(raw)
    out = []
    for it in root.iter("item"):
        title, medio = clean_news_title(it.findtext("title", ""))
        link = (it.findtext("link") or "").strip()
        if not title or not link:
            continue
        medio = it.findtext("source") or medio
        desc = _strip_html(html.unescape(it.findtext("description") or ""))
        desc = "" if norm(title) in norm(desc) and len(desc) < len(title) + len(medio or "") + 20 else desc
        out.append(_item("noticias", title, link, iso(parse_when(it.findtext("pubDate"))), lang,
                         fuente=f"Google Noticias ({medio})" if medio else None, leido=leido, contexto=desc))
    return out


def parse_github(raw: bytes, leido: str | None = None) -> list[dict]:
    out = []
    for r in json.loads(raw).get("items", []):
        title = (f"{r['full_name']}: {r['description']}" if r.get("description") else r["full_name"])[:200]
        out.append(_item("github", title, r["html_url"], r.get("created_at"), "en", "estrellas",
                         float(r["stargazers_count"]) if r.get("stargazers_count") is not None else None, leido=leido))
    return out


# ---------- sources: fetch ----------
# Each term is read on its own: a term that fails is skipped with a warning and counted in `fallos`,
# the rest of the source still counts.
fallos: dict[str, list[str]] = {}


def _cada(familia: str, terms: list[str], read) -> list[dict]:
    out = []
    for q in terms:
        try:
            out += read(q)
        except Exception as exc:  # network, HTTP 429, bad answer: say so, never fill in
            warn(f"[{familia}] {q}: {exc.__class__.__name__}; sigo sin este término")
            fallos.setdefault(familia, []).append(q)
    return out


def fetch_hn(terms: list[str], now: datetime, horas: float) -> list[dict]:
    since = int((now - timedelta(hours=horas)).timestamp() // 3600 * 3600)  # whole hour: cacheable address

    def read(q):
        url = "https://hn.algolia.com/api/v1/search_by_date?" + urllib.parse.urlencode(
            {"query": q, "tags": "story", "numericFilters": f"created_at_i>{since}", "hitsPerPage": 50})
        return parse_hn(_bajar(url, "radar_hackernews", "hackernews"), cache.last_fetched_at)
    return _cada("hackernews", terms, read)


def fetch_arxiv(terms: list[str], categorias: list[str]) -> list[dict]:
    cats = " OR ".join(f"cat:{c}" for c in categorias)

    def read(q):
        query = f'all:"{q}"' + (f" AND ({cats})" if cats else "")
        url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
            {"search_query": query, "sortBy": "submittedDate", "sortOrder": "descending", "max_results": 50})
        return parse_arxiv(_bajar(url, "radar_arxiv", "arxiv"), cache.last_fetched_at)
    return _cada("arxiv", terms, read)


NEWS_LOCALE = {"es": ("es-419", "{region}", "{region}:es-419"), "en": ("en-US", "US", "US:en")}


def fetch_news(terms: list[str], lang: str, region: str = "") -> list[dict]:
    hl, gl, ceid = NEWS_LOCALE[lang]
    region = region or ("US" if lang == "en" else "MX")

    def read(q):
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": f"{q} when:1d", "hl": hl, "gl": gl.format(region=region), "ceid": ceid.format(region=region)})
        return parse_news(_bajar(url, "radar_noticias", "noticias"), lang, cache.last_fetched_at)
    return _cada("noticias", terms, read)


def fetch_github(terms: list[str], now: datetime) -> list[dict]:
    since = (now - timedelta(days=7)).date().isoformat()

    def read(q):
        url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
            {"q": f"{q} created:>{since}", "sort": "stars", "order": "desc", "per_page": 20})
        return parse_github(_bajar(url, "radar_github", "github"), cache.last_fetched_at)
    return _cada("github", terms, read)


def fetch_wikipedia_dated(article: str, lang: str, now: datetime, days: int = 120) -> list[tuple[str, float]]:
    """(YYYY-MM-DD, views) oldest first, with the dates the API gives (the last day may be missing
    if Wikimedia has not published it yet: nothing is assumed)."""
    end = (now - timedelta(days=1)).date()
    start = end - timedelta(days=days - 1)
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"{lang}.wikipedia/all-access/user/{urllib.parse.quote(article.replace(' ', '_'), safe='')}/daily/"
           f"{start:%Y%m%d}/{end:%Y%m%d}")
    raw, _ = cache.fetch(url, "radar_wikipedia", signals._wiki_get)
    return parse_wikipedia(raw)


def parse_wikipedia(raw: bytes) -> list[tuple[str, float]]:
    out = []
    for it in json.loads(raw).get("items", []):
        ts = str(it.get("timestamp", ""))
        if len(ts) >= 8 and it.get("views") is not None:
            out.append((f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}", float(it["views"])))
    return out


# ---------- saved items (offline / replay) ----------

def load_saved(path: str | Path) -> list[dict]:
    """JSON {"items": [...]} as written by a run to output/radar-items.json, or the practice file."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo de fuentes guardadas {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UserError(f"{p.name} no es un JSON válido ({exc.msg}, línea {exc.lineno})") from exc
    rows = data.get("items") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise UserError(f"{p.name} debe ser un JSON {{\"items\": [...]}}")
    ref = file_ref(p)
    out = []
    for n, r in enumerate(rows, 1):
        if not isinstance(r, dict) or r.get("familia") not in FAMILIAS or not r.get("titulo") or not r.get("url"):
            raise UserError(f"{p.name}, elemento {n}: necesita familia ({', '.join(ORDEN)}), titulo y url")
        it = _item(r["familia"], r["titulo"], r["url"], r.get("publicado"), r.get("idioma") or "es",
                   r.get("metrica"), r.get("valor"), r.get("fuente"), r.get("leido"), r.get("contexto"))
        it["ref"] = f"archivo {ref}"
        out.append(it)
    return out


def load_series(path: str | Path, now: datetime) -> dict[str, list[tuple[str, float]]]:
    """JSON {tema: [vistas diarias, la última = ayer]} -> dated series. The dates come from --hoy."""
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UserError(f"No pude leer las series {p}: {exc}") from exc
    if not isinstance(data, dict):
        raise UserError(f"{p.name} debe ser un JSON {{tema: [vistas diarias]}}")
    out = {}
    last = (now - timedelta(days=1)).date()
    for name, vals in data.items():
        if name.startswith("_"):
            continue
        if not isinstance(vals, list) or any(not isinstance(v, (int, float)) for v in vals):
            raise UserError(f"{p.name}: '{name}' debe ser una lista de números")
        n = len(vals)
        out[name] = [((last - timedelta(days=n - 1 - i)).isoformat(), float(v)) for i, v in enumerate(vals)]
    return out


# ---------- 4. daily Wikipedia spike ----------

def daily_spike(series: list[tuple[str, float]], base_days: int = 90, min_base: int = 28) -> dict:
    """The last published day against the `base_days` before it. Returns date, views, median, z, ratio,
    and `why` when something cannot be computed."""
    if not series:
        return {"fecha": None, "vistas": None, "mediana": None, "z": None, "x": None, "why": "sin dato (no hay días)"}
    fecha, last = series[-1]
    base = [v for _, v in series[-1 - base_days:-1]]
    out = {"fecha": fecha, "vistas": last, "mediana": None, "z": None, "x": None, "why": None}
    if len(base) < min_base:
        out["why"] = f"sin dato (solo {len(base)} días de base; hacen falta {min_base})"
        return out
    med = statistics.median(base)
    mad = statistics.median(abs(x - med) for x in base) * 1.4826 or (statistics.pstdev(base) or 1.0)
    out.update(mediana=med, z=round((last - med) / mad, 2), x=round(last / med, 2) if med > 0 else None)
    return out


# ---------- 1. early speed ----------

def views_at_age(snaps: list[tuple[float, float]], published: datetime, age_h: float,
                 max_gap_h: float = 12) -> float | None:
    """Views a video had at `age_h` hours old, by linear interpolation between two real readings
    that bracket that age and are at most `max_gap_h` apart. None otherwise (never extrapolated)."""
    pub = jd(published)
    pts = sorted(((t - pub) * 24, v) for t, v in snaps)
    for a, v in pts:
        if abs(a - age_h) <= 0.25:
            return v
    for (a1, v1), (a2, v2) in zip(pts, pts[1:]):
        if a1 <= age_h <= a2 and a2 - a1 <= max_gap_h and a2 > a1:
            return v1 + (v2 - v1) * (age_h - a1) / (a2 - a1)
    return None


def per_hour(snaps: list[tuple[float, float]], min_gap_h: float = 1.0) -> float | None:
    if len(snaps) < 2:
        return None
    t2, v2 = snaps[-1]
    for t1, v1 in reversed(snaps[:-1]):
        if (t2 - t1) * 24 >= min_gap_h:
            return max(0.0, (v2 - v1) / ((t2 - t1) * 24))
    return None


def early_speed(videos: list[dict], snaps: dict[str, list[tuple[float, float]]], history: dict[str, list[dict]],
                now: datetime, horas: float = 48, min_x: float = 2.0, min_vistas: float = 500,
                min_historial: int = 3, min_pares: int = 3) -> list[dict]:
    """videos: items of family youtube from this run (with canal, publicado, valor = views).
    history: canal -> earlier videos [{url, publicado}] known to the radar (for x_inicio)."""
    by_ch: dict[str, list[dict]] = {}
    for v in videos:
        by_ch.setdefault(v["canal"], []).append(v)
    rows = []
    for ch, vids in by_ch.items():
        old = [v["valor"] for v in vids if v.get("valor") is not None
               and (age_days(v.get("publicado"), now) or 0) >= 7]
        med_old = statistics.median(old) if len(old) >= min_pares else None
        for v in vids:
            pub = parse_when(v.get("publicado"))
            if pub is None:
                continue
            age_h = (now - pub).total_seconds() / 3600
            if not 0 <= age_h <= horas:
                continue
            views = v.get("valor")
            r = {"canal": ch, "titulo": v["titulo"], "url": v["url"], "publicado": iso(pub), "edad_h": round(age_h, 1),
                 "vistas": views, "por_hora": per_hour(snaps.get(v["url"], [])), "x_total": None, "x_inicio": None,
                 "why_total": None, "why_inicio": None, "base_inicio": None, "n_inicio": 0, "despega": False,
                 "leido": v.get("leido"), "ref": v.get("ref")}
            if views is None:
                r["why_total"] = r["why_inicio"] = "sin dato (el RSS no trae sus vistas)"
            else:
                if med_old is None:
                    r["why_total"] = (f"sin dato ({len(old)} video{'' if len(old) == 1 else 's'} de 7 días o más "
                                      f"en el RSS; hacen falta {min_pares})")
                elif med_old <= 0:
                    r["why_total"] = "sin dato (la mediana del canal es 0)"
                else:
                    r["x_total"] = round(views / med_old, 2)
                at_age = []
                for h in history.get(ch, []):
                    if h["url"] == v["url"]:
                        continue
                    hp = parse_when(h.get("publicado"))
                    if hp is None:
                        continue
                    x = views_at_age(snaps.get(h["url"], []), hp, age_h)
                    if x is not None:
                        at_age.append(x)
                r["n_inicio"] = len(at_age)
                if len(at_age) < min_historial:
                    n = len(at_age)
                    r["why_inicio"] = (f"sin dato ({n} video{'' if n == 1 else 's'} del canal medido{'' if n == 1 else 's'} "
                                       f"a las {age_h:.0f} h; hacen falta {min_historial})")
                else:
                    r["base_inicio"] = statistics.median(at_age)
                    if r["base_inicio"] > 0:
                        r["x_inicio"] = round(views / r["base_inicio"], 2)
                    else:
                        r["why_inicio"] = "sin dato (la mediana a esa edad es 0)"
                r["despega"] = views >= min_vistas and ((r["x_inicio"] or 0) >= min_x or (r["x_total"] or 0) >= 1)
            rows.append(r)
    rows.sort(key=lambda r: (r["despega"], r["x_inicio"] or 0, r["x_total"] or 0), reverse=True)
    return rows


# ---------- 2. your terms ----------

def _words(text: str) -> set[str]:
    return {w for w in signals.tokens(text) if "_" not in w}


def build_topics(terms_es: list[str], terms_en: list[str], pares: dict[str, str]) -> list[dict]:
    """One topic per Spanish term, with its English pairs; English terms without a pair stand alone."""
    topics, used_en = [], set()
    for t in terms_es:
        variants = [t]
        for en, es in pares.items():
            if norm(es) == norm(t):
                variants.append(en)
                used_en.add(norm(en))
        topics.append({"nombre": t, "variantes": variants})
    for en in terms_en:
        if norm(en) in used_en:
            continue
        same = next((x for x in topics if norm(x["nombre"]) == norm(en)), None)
        if same:  # a word that is the same in both languages, like "python"
            continue
        es = pares.get(en) or next((v for k, v in pares.items() if norm(k) == norm(en)), None)
        if es and norm(es) in {norm(x["nombre"]) for x in topics}:
            next(x for x in topics if norm(x["nombre"]) == norm(es))["variantes"].append(en)
        else:
            topics.append({"nombre": en, "variantes": [en]})
    return topics


def matches(item_title: str, variants: list[str]) -> bool:
    words = _words(item_title)
    for v in variants:
        need = _words(v)
        if need and need <= words:
            return True
        # one-word terms like "c#" or ".net" that tokens() keeps as they are
        if not need and norm(v) in norm(item_title):
            return True
    return False


def in_window(item: dict, now: datetime, horas: float) -> bool:
    dt = parse_when(item.get("publicado"))
    return dt is not None and now - timedelta(hours=horas) <= dt <= now + timedelta(minutes=5)


def pace(counts_by_day: list[tuple[int, bool]], last24: int, min_days: int = 3) -> dict:
    """counts_by_day: (items that day, covered?) for the 7 days before the last 24 hours."""
    covered = [n for n, ok in counts_by_day if ok]
    if len(covered) < min_days:
        n = len(covered)
        what = "día anterior revisado" if n == 1 else "días anteriores revisados"
        return {"x": None, "base": None, "why": f"sin dato ({n} {what}; hacen falta {min_days})"}
    base = statistics.median(covered)
    if base == 0:
        return {"x": None, "base": 0, "why": "nuevo (0 por día antes)" if last24 else "sin menciones"}
    return {"x": round(last24 / base, 2), "base": base, "why": None}


def topic_rows(topics, items, now, horas, stored, runs, spikes, min_z) -> list[dict]:
    """stored: [(titulo, publicado)] from radar_items; runs: datetimes of earlier runs."""
    rows = []
    for tp in topics:
        mine = [it for it in items if in_window(it, now, horas) and matches(it["titulo"], tp["variantes"])]
        per = {f: sum(1 for it in mine if it["familia"] == f) for f in ORDEN if f != "wikipedia"}
        sp = spikes.get(tp["nombre"])
        wiki_hot = bool(sp and sp.get("z") is not None and sp["z"] >= min_z)
        fams = sum(1 for n in per.values() if n) + (1 if wiki_hot else 0)
        last24 = sum(1 for t, p in stored if matches(t, tp["variantes"]) and _between(p, now - timedelta(hours=24), now))
        days = []
        for k in range(1, 8):
            end = now - timedelta(hours=24 * k)
            start = end - timedelta(hours=24)
            ok = any(end <= r < end + timedelta(hours=24) for r in runs)
            n = sum(1 for t, p in stored if matches(t, tp["variantes"]) and _between(p, start, end))
            days.append((n, ok))
        rows.append({"tema": tp["nombre"], "variantes": tp["variantes"], "por_familia": per, "wiki": sp,
                     "wiki_pico": wiki_hot, "fuentes": fams, "menciones": len(mine), "ult24": last24,
                     "ritmo": pace(days, last24), "ejemplos": sorted(mine, key=lambda i: i["publicado"] or "", reverse=True)[:3]})
    rows.sort(key=lambda r: (r["fuentes"], r["ritmo"]["x"] or 0, r["menciones"]), reverse=True)
    return rows


def _between(published: str | None, start: datetime, end: datetime) -> bool:
    dt = parse_when(published)
    return dt is not None and start <= dt < end


# ---------- 3. emergent clusters ----------

def _keys(title: str) -> set[str]:
    out = set()
    for w in signals.tokens(title):
        parts = w.split("_")
        if any(p in GENERIC or p.isdigit() for p in parts):
            continue
        if len(parts) == 1 and len(w) < 3:
            continue
        out.add(w)
    return out


def emergent(items: list[dict], now: datetime, horas: float, exclude_terms: list[str], min_fuentes: int = 2,
             max_share: float = 0.5, top: int = 10) -> list[dict]:
    recent = [it for it in items if in_window(it, now, horas)]
    if not recent:
        return []
    blocked = set()
    for t in exclude_terms:
        blocked |= set(signals.tokens(t))
    idx: dict[str, set[int]] = {}
    for i, it in enumerate(recent):
        for k in _keys(it["titulo"]) - blocked:
            if any(p in blocked for p in k.split("_")) and "_" not in k:
                continue
            idx.setdefault(k, set()).add(i)
    cands = []
    for k, ids in idx.items():
        fams = {recent[i]["familia"] for i in ids}
        if len(fams) >= min_fuentes and len(ids) >= 2 and len(ids) <= max_share * len(recent):
            cands.append((len(fams), "_" in k, len(ids), k, ids, fams))
    cands.sort(key=lambda c: (c[0], c[1], c[2], c[3]), reverse=True)
    picked: list[dict] = []
    for nf, _, n, k, ids, fams in cands:
        if any(len(ids & p["ids"]) / len(ids) >= 0.6 for p in picked):
            continue
        picked.append({"clave": k, "tema": k.replace("_", " "), "ids": ids, "fuentes": nf, "familias": sorted(fams, key=ORDEN.index),
                       "menciones": n, "ejemplos": [recent[i] for i in sorted(ids, key=lambda i: recent[i]["publicado"] or "", reverse=True)[:3]]})
        if len(picked) >= top:
            break
    return picked


# ---------- storage ----------

def ensure_schema(con) -> None:
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(radar_items)")}
    if "contexto" not in cols:  # a database made by 0.9
        con.execute("ALTER TABLE radar_items ADD COLUMN contexto TEXT")
        con.commit()


def store(con, items: list[dict], now: datetime, familias_ok: list[str]) -> int:
    seen = iso(now)
    for it in items:
        con.execute("INSERT INTO radar_items(url,familia,titulo,publicado,visto_primero,visto_ultimo,contexto) "
                    "VALUES(?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET visto_ultimo=excluded.visto_ultimo, "
                    "titulo=excluded.titulo, contexto=COALESCE(excluded.contexto, radar_items.contexto)",
                    (it["url"], it["familia"], it["titulo"], it.get("publicado"), seen, seen, it.get("contexto")))
        if it["familia"] == "youtube":
            con.execute("INSERT INTO radar_videos(url,canal,titulo,publicado) VALUES(?,?,?,?) ON CONFLICT(url) DO NOTHING",
                        (it["url"], it["canal"], it["titulo"], it.get("publicado")))
            if it.get("valor") is not None:
                con.execute("INSERT INTO snapshots(url,taken,views) VALUES(?,?,?)", (it["url"], jd(now), it["valor"]))
    cur = con.execute("INSERT INTO radar_runs(hecho_en, familias) VALUES(?,?)", (seen, json.dumps(familias_ok)))
    con.commit()
    return cur.lastrowid


def earlier_runs(con, now: datetime) -> list[datetime]:
    return [d for d in (parse_when(r[0]) for r in con.execute("SELECT hecho_en FROM radar_runs")) if d and d < now]


def stored_items(con, now: datetime, keep=None) -> list[tuple[str, str]]:
    """(titulo, publicado) of the last 9 days; `keep(titulo, familia)` drops what is not of your niche."""
    since = iso(now - timedelta(days=9))
    rows = con.execute("SELECT titulo, publicado, familia, contexto FROM radar_items WHERE publicado >= ?", (since,))
    return [(r[0], r[1]) for r in rows if keep is None or keep(r[0], r[2], r[3] or "")]


def stored_for_calibration(con, now: datetime, days: int = 7) -> list[tuple[str, str, str]]:
    since = iso(now - timedelta(days=days))
    return [(r[0], r[1], r[2] or "") for r in con.execute(
        "SELECT titulo, familia, contexto FROM radar_items WHERE visto_ultimo >= ?", (since,))]


def profile_since(con, huella: str, now: datetime) -> str:
    """When this exact niche profile was first used (it changes when you edit the niche settings)."""
    row = con.execute("SELECT desde FROM radar_perfil WHERE huella=?", (huella,)).fetchone()
    if row:
        con.execute("UPDATE radar_perfil SET ultimo=? WHERE huella=?", (iso(now), huella))
        con.commit()
        return row[0]
    con.execute("INSERT INTO radar_perfil(huella, desde, ultimo) VALUES(?,?,?)", (huella, iso(now), iso(now)))
    con.commit()
    return iso(now)


def reference_titles(con, now: datetime, trusted: list[str], days: int = 30) -> list[str]:
    """Titles that teach the niche profile: your watched channels' videos and trusted sources."""
    since = iso(now - timedelta(days=days))
    out = [r[0] for r in con.execute("SELECT titulo FROM radar_videos WHERE titulo IS NOT NULL")]
    if trusted:
        q = ",".join("?" * len(trusted))
        out += [r[0] for r in con.execute(
            f"SELECT titulo FROM radar_items WHERE familia IN ({q}) AND visto_ultimo >= ?", (*trusted, since))]
    return out


def corpus_titles(con, now: datetime, days: int = 30) -> list[str]:
    since = iso(now - timedelta(days=days))
    return [r[0] for r in con.execute("SELECT titulo FROM radar_items WHERE visto_ultimo >= ?", (since,))]


def marks(con) -> list[tuple[str, str]]:
    return [(r[0], r[1]) for r in con.execute("SELECT titulo, marca FROM radar_marcas")]


def mark(con, url: str, marca: str, now: datetime) -> str:
    if marca not in ("si", "no"):
        raise UserError(f"--marcar URL si|no: '{marca}' no es si ni no")
    row = (con.execute("SELECT titulo FROM radar_items WHERE url=?", (url,)).fetchone()
           or con.execute("SELECT titulo FROM radar_videos WHERE url=?", (url,)).fetchone())
    if not row:
        raise UserError(f"{url} no está en lo que leyó el radar: copia la dirección del reporte o de radar-relevancia.csv")
    con.execute("INSERT INTO radar_marcas(url,titulo,marca,fecha) VALUES(?,?,?,?) ON CONFLICT(url) DO UPDATE SET "
                "marca=excluded.marca, fecha=excluded.fecha", (url, row[0], marca, iso(now)))
    con.commit()
    return row[0]


def snaps_for(con, urls) -> dict[str, list[tuple[float, float]]]:
    out: dict[str, list[tuple[float, float]]] = {}
    for u in urls:
        out[u] = [(r[0], r[1]) for r in con.execute("SELECT taken, views FROM snapshots WHERE url=? ORDER BY taken", (u,))]
    return out


def channel_history(con) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in con.execute("SELECT url, canal, publicado FROM radar_videos"):
        out.setdefault(r[1], []).append({"url": r[0], "publicado": r[2]})
    return out


def previous_clusters(con, run_id: int) -> set[str] | None:
    prev = con.execute("SELECT MAX(id) FROM radar_runs WHERE id < ?", (run_id,)).fetchone()[0]
    if prev is None:
        return None
    return {r[0] for r in con.execute("SELECT clave FROM radar_clusters WHERE run_id=?", (prev,))}


def save_clusters(con, run_id: int, clusters: list[dict]) -> None:
    con.executemany("INSERT INTO radar_clusters(run_id, clave) VALUES(?,?)", [(run_id, c["clave"]) for c in clusters])
    con.commit()


# ---------- report ----------

def _n(v, nd=0):
    return "sin dato" if v is None else f"{v:,.{nd}f}"


def _link(it):
    t = it["titulo"].replace("|", "/").replace("[", "(").replace("]", ")")
    return f"[{t}]({it['url']})" if str(it.get("url", "")).startswith("http") else t


def summary_lines(videos, temas, emergentes, spikes, min_fuentes, min_z, top=5, novel=None) -> list[str]:
    hot_v = [v for v in videos if v["despega"]]
    hot_t = [t for t in temas if t["fuentes"] >= min_fuentes]
    hot_w = [(k, s) for k, s in spikes.items() if s.get("z") is not None and s["z"] >= min_z]
    lines = []
    if hot_v:
        lines.append(f"{len(hot_v)} video{'s' if len(hot_v) != 1 else ''} despega{'n' if len(hot_v) != 1 else ''}:")
        for v in hot_v[:top]:
            why = f"{v['x_inicio']:g}x su inicio normal" if v["x_inicio"] is not None else f"{v['x_total']:g}x la mediana de su canal"
            lines.append(f"- {v['titulo']} ({v['canal']}, {v['edad_h']:.0f} h, {why})")
    if hot_t:
        lines.append(f"{len(hot_t)} de tus temas en {min_fuentes} fuentes o más:")
        for t in hot_t[:top]:
            r = t["ritmo"]
            rt = f", {r['x']:g}x su ritmo" if r["x"] is not None else ""
            lines.append(f"- {t['tema']} ({t['fuentes']} fuentes, {t['menciones']} menciones{rt})")
    if emergentes:
        lines.append(f"{len(emergentes)} tema{'s' if len(emergentes) != 1 else ''} emergente{'s' if len(emergentes) != 1 else ''}:")
        for c in emergentes[:top]:
            nuevo = ", nuevo" if c.get("nuevo") else ""
            lines.append(f"- {c['tema']} ({c['fuentes']} fuentes, {c['menciones']} menciones{nuevo})")
    if hot_w:
        lines.append(f"{len(hot_w)} pico{'s' if len(hot_w) != 1 else ''} en Wikipedia:")
        for k, s in hot_w[:top]:
            lines.append(f"- {k} ({s['fecha']}: {s['vistas']:,.0f} vistas, {s['x']:g}x su mediana)")
    if novel:
        lines.append(f"{len(novel)} tema{'s' if len(novel) != 1 else ''} en varias fuentes fuera de tu perfil (revísalo, puede ser nuevo):")
        for c in novel[:top]:
            lines.append(f"- {c['tema']} ({c['fuentes']} fuentes, {c['menciones']} menciones)")
    return lines or ["Nada se mueve fuera de lo normal en esta revisión."]


def to_markdown(*, now, horas, videos, temas, emergentes, spikes, fuentes, min_fuentes, min_x, min_vistas, min_z,
                top, primera: bool, extra: list[str] | None = None) -> str:
    L = ["# Radar de tendencias", "",
         f"Revisado {iso(now)[:16].replace('T', ' ')} UTC. Ventana: las últimas {horas:g} horas. "
         "Las fuentes gratis se actualizan cada pocas horas: esto detecta en horas, no en minutos.", ""]
    if primera:
        L += ["Primera revisión: el ritmo y el inicio normal de cada canal salen \"sin dato\" hasta que haya "
              "revisiones de días anteriores.", ""]
    L += ["## Lo más fuerte ahora", ""] + summary_lines(videos, temas, emergentes, spikes, min_fuentes, min_z) + [""]
    # 1
    L += ["## 1. Videos que despegan", "",
          f"Videos de menos de {horas:g} horas de tus canales vigilados. Inicio normal = vistas ÷ mediana de las vistas "
          "que tenían los videos anteriores del canal a la misma edad (de revisiones anteriores). Mediana del canal = "
          "vistas ÷ mediana de sus videos de 7 días o más: subestima a un video joven, nunca lo infla. "
          f"Despega = {min_vistas:,.0f} vistas o más y {min_x:g}x su inicio normal, o ya pasó la mediana del canal.", ""]
    if videos:
        L += ["| Despega | Video | Canal | Edad | Vistas | Vistas por hora | Veces su inicio normal | Veces la mediana del canal |",
              "|---|---|---|---|---|---|---|---|"]
        for v in videos[:top * 3]:
            ph = _n(v["por_hora"]) if v["por_hora"] is not None else "sin dato (hace falta una revisión anterior)"
            xi = f"{v['x_inicio']:g}x" if v["x_inicio"] is not None else v["why_inicio"]
            xt = f"{v['x_total']:g}x" if v["x_total"] is not None else v["why_total"]
            L.append(f"| {'**sí**' if v['despega'] else 'no'} | {_link(v)} | {v['canal']} | {v['edad_h']:.0f} h | "
                     f"{_n(v['vistas'])} | {ph} | {xi} | {xt} |")
    else:
        L.append(f"Ningún video de menos de {horas:g} horas en los canales vigilados.")
    # 2
    fams = [f for f in ORDEN if f != "wikipedia"]
    L += ["", "## 2. Tus temas en varias fuentes", "",
          "Cuántos elementos de cada fuente hablan del tema en la ventana. Fuentes = cuántas fuentes tienen al menos uno "
          "(Wikipedia cuenta si ayer tuvo un pico). Ritmo = menciones de las últimas 24 horas ÷ mediana por día de los 7 días "
          "anteriores, solo con días que el radar revisó. Ordenado por fuentes, luego ritmo, luego menciones.", ""]
    if temas:
        L += ["| Tema | " + " | ".join(FAMILIAS[f] for f in fams) + " | Wikipedia ayer | Fuentes | Ritmo | Ejemplo |",
              "|" + "---|" * (len(fams) + 5)]
        for t in temas:
            sp = t["wiki"]
            w = "sin dato (sin serie de Wikipedia)" if sp is None else (sp["why"] or f"z {sp['z']:+.1f}{' (pico)' if t['wiki_pico'] else ''}")
            r = t["ritmo"]
            rt = f"{r['x']:g}x" if r["x"] is not None else r["why"]
            ej = _link(t["ejemplos"][0]) if t["ejemplos"] else "—"
            L.append(f"| {' / '.join(t['variantes'])} | " + " | ".join(str(t["por_familia"][f]) for f in fams)
                     + f" | {w} | {'**' + str(t['fuentes']) + '**' if t['fuentes'] >= min_fuentes else t['fuentes']} | {rt} | {ej} |")
    else:
        L.append("No hay temas: agrega [radar] temas al config o usa --tema.")
    # 3
    L += ["", "## 3. Temas emergentes: en varias fuentes a la vez", "",
          f"Palabras o frases de dos palabras que aparecen en títulos de {min_fuentes} fuentes o más, sin ser uno de tus "
          "términos de búsqueda. Nuevo = no salió en la revisión anterior. Ordenado por fuentes, luego frases antes que "
          "palabras sueltas, luego menciones.", ""]
    if emergentes:
        L += ["| Tema | Fuentes | Menciones | Nuevo | Ejemplos |", "|---|---|---|---|---|"]
        for c in emergentes:
            nuevo = "sin dato (primera revisión)" if c.get("nuevo") is None else ("sí" if c["nuevo"] else "no")
            L.append(f"| {c['tema']} | {c['fuentes']} ({', '.join(FAMILIAS[f] for f in c['familias'])}) | {c['menciones']} | "
                     f"{nuevo} | " + "<br>".join(_link(e) for e in c["ejemplos"]) + " |")
    else:
        L.append(f"Ninguna palabra aparece en {min_fuentes} fuentes o más en esta ventana.")
    # 4
    L += ["", "## 4. Wikipedia: pico de ayer", "",
          f"Último día publicado contra los 90 anteriores (mediana y MAD). Pico = z de {min_z:g} o más.", ""]
    if spikes:
        L += ["| Tema | Día | Vistas | Mediana de 90 días | Veces la mediana | z | Pico |", "|---|---|---|---|---|---|---|"]
        for k, s in spikes.items():
            if s["why"]:
                L.append(f"| {k} | {s['fecha'] or 'sin dato'} | {_n(s['vistas'])} | {s['why']} | | | |")
            else:
                L.append(f"| {k} | {s['fecha']} | {_n(s['vistas'])} | {_n(s['mediana'])} | "
                         f"{_n(s['x'], 2) if s['x'] is not None else 'sin dato'} | {s['z']:+.1f} | {'**sí**' if s['z'] >= min_z else 'no'} |")
    else:
        L.append("Sin series: agrega [topics] al config o usa --series.")
    L += (extra or []) + ["", "## Fuentes", ""] + [f"- {s}" for s in fuentes]
    return "\n".join(L) + "\n"


# ---------- scheduling ----------

def schedule_lines(every_h: int, exe: str, workdir: str, config_path: str | None) -> list[str]:
    """The lines to schedule a run every `every_h` hours. Printed, never run."""
    cfg = f' --config "{config_path}"' if config_path else ""
    tr = f'cmd /c cd /d "{workdir}" && "{exe}" -m raxcs radar{cfg} >> output\\radar.log 2>&1'
    win = f'schtasks /Create /SC HOURLY /MO {every_h} /TN "raxcs radar" /TR "{tr.replace(chr(34), chr(92) + chr(34))}"'
    cron_cfg = f" --config {shlex.quote(config_path)}" if config_path else ""
    cron = (f"0 */{every_h} * * * cd {shlex.quote(workdir)} && {shlex.quote(exe)} -m raxcs radar{cron_cfg} "
            ">> output/radar.log 2>&1")
    return ["Windows (Programador de tareas), en una terminal:", "", win, "",
            "Para quitarla: schtasks /Delete /TN \"raxcs radar\" /F", "",
            "Linux o macOS (cron), con `crontab -e`:", "", cron, "",
            "No se programó nada: copia la línea si quieres que corra sola. Tu computadora tiene que estar prendida."]


def config_section(cfg: dict) -> dict:
    rc = cfg.get("radar", {})
    rs = cfg.get("research", {})
    topics = {k: v for k, v in cfg.get("topics", {}).items() if not k.startswith("_")}
    pares = cfg.get("idiomas", {}).get("pares", {})
    temas = rc.get("temas") or rs.get("terms") or list(topics)
    temas_en = rc.get("temas_en")
    if temas_en is None:
        temas_en = [en for en, es in pares.items() if norm(es) in {norm(t) for t in temas}]
    return {"temas": list(temas), "temas_en": list(temas_en), "pares": dict(pares),
            "fuentes": rc.get("fuentes", ORDEN), "horas": rc.get("ventana_horas", 48),
            "cada_horas": rc.get("cada_horas", 4), "arxiv_categorias": rc.get("arxiv_categorias", []),
            "min_fuentes": rc.get("min_fuentes", 2), "min_x": rc.get("min_x_inicio", 2.0),
            "min_vistas": rc.get("min_vistas", 500), "min_historial": rc.get("min_historial", 3),
            "min_z": rc.get("min_z_dia", 3.0), "region": rc.get("region") or rs.get("region", "")}


def validate(cfg: dict) -> list[str]:
    rc = cfg.get("radar", {})
    if not isinstance(rc, dict):
        return ["radar debe ser una tabla [radar]"]
    errs = []
    for k in ("temas", "temas_en", "arxiv_categorias"):
        if k in rc and (not isinstance(rc[k], list) or any(not isinstance(x, str) or not x.strip() for x in rc[k])):
            errs.append(f"radar.{k} debe ser una lista de textos")
    if "fuentes" in rc and (not isinstance(rc["fuentes"], list) or not rc["fuentes"]
                            or any(x not in FAMILIAS for x in rc["fuentes"])):
        errs.append(f"radar.fuentes debe ser una lista con algunas de: {', '.join(ORDEN)}")
    for k in ("ventana_horas", "min_x_inicio", "min_vistas", "min_z_dia"):
        if k in rc and (not isinstance(rc[k], (int, float)) or isinstance(rc[k], bool) or rc[k] <= 0):
            errs.append(f"radar.{k} debe ser un número mayor que 0")
    for k, lo, hi in (("cada_horas", 1, 24), ("min_fuentes", 1, len(FAMILIAS)), ("min_historial", 1, 50)):
        if k in rc and (not isinstance(rc[k], int) or isinstance(rc[k], bool) or not lo <= rc[k] <= hi):
            errs.append(f"radar.{k} debe ser un entero entre {lo} y {hi}")
    if "region" in rc and not isinstance(rc["region"], str):
        errs.append("radar.region debe ser un texto, p. ej. \"DO\"")
    return errs


__all__ = ["FAMILIAS", "daily_spike", "early_speed", "emergent", "topic_rows", "to_markdown", "summary_lines",
           "schedule_lines", "views_at_age", "per_hour", "pace", "build_topics", "matches"]
