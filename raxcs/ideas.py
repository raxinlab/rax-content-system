"""Ideas pipeline: pull candidates from free sources and rank them with a transparent score.

Sources (no API keys, no accounts):
  - YouTube channel RSS feeds (latest ~15 videos per channel, with view counts)
  - Hacker News search (Algolia public API)
  - GitHub repository search (public API, unauthenticated: ~10 requests/minute)
  - Any CSV you export (vidIQ keyword lists, your own notes): columns title,url,engagement[,competition]

Score (each term in [0,1]):
  score = w_demand*demand + w_fit*fit + w_fresh*freshness - w_comp*competition
  demand    = percentile rank of log(1+engagement) within its own source (HN points, stars, views
              are not comparable across sources, ranks are)
  fit       = share of your niche keyword weight found in the title (accent-insensitive)
  freshness = exp(-age_days / half_life)  (14 days for trends, 365 for evergreen topics)
  kind      = evergreen | trend (see classify); build_slate() picks the week's list at 80/20
  competition = optional, from your CSV (e.g. vidIQ competition 0-100 -> 0-1)

No invented data: a value the source did not give stays None and is shown as "sin dato". A missing
term is dropped and the other weights are rescaled; the idea is marked incomplete and ranked last.
Every item carries `metric`, `source_ref` and `fetched_at`.
"""
from __future__ import annotations

import csv
import json
import sys
import math
import re
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from . import signals
from .db import now_iso
from .errors import UserError

UA = "raxcs-content-system/0.2 (personal research tool)"
ATOM = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/"}


# ---------- helpers ----------

def _get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def warn(msg: str) -> None:
    print(f"  aviso: {msg}", file=sys.stderr)


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def age_days(published: str | None, now: datetime | None = None) -> float | None:
    """Days since publication, or None when the source gave no date (never a guess)."""
    if not published:
        return None
    now = now or datetime.now(timezone.utc)
    try:
        dt = datetime.fromisoformat(published.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return max(0.0, (now - dt).total_seconds() / 86400)


# ---------- sources ----------

def resolve_channel_id(handle_or_id: str) -> str | None:
    """Accepts UC... ids or @handles. Resolving a handle reads the public channel page once."""
    if handle_or_id.startswith("UC"):
        return handle_or_id
    handle = handle_or_id if handle_or_id.startswith("@") else "@" + handle_or_id
    html = _get(f"https://www.youtube.com/{urllib.parse.quote(handle)}").decode("utf-8", "ignore")
    # The page's own id comes first: the page also lists other channels (featured, recommended),
    # and the first "channelId" in the HTML can be one of them.
    for pattern in (r'"externalId":"(UC[\w-]{22})"',
                    r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"',
                    r'<meta property="og:url" content="https://www\.youtube\.com/channel/(UC[\w-]{22})"',
                    r'"channelId":"(UC[\w-]{22})"', r'channel/(UC[\w-]{22})'):
        m = re.search(pattern, html)
        if m:
            return m.group(1)
    return None


def parse_youtube_rss(xml_bytes: bytes, channel_label: str = "") -> list[dict]:
    root = ET.fromstring(xml_bytes)
    out = []
    for e in root.findall("a:entry", ATOM):
        views = e.find("media:group/media:community/media:statistics", ATOM)
        out.append({
            "source": f"youtube:{channel_label}" if channel_label else "youtube",
            "title": e.findtext("a:title", "", ATOM),
            "url": (e.find("a:link", ATOM).get("href") if e.find("a:link", ATOM) is not None else None),
            "published": e.findtext("a:published", None, ATOM),
            "engagement": float(views.get("views")) if views is not None and views.get("views") else None,
            "metric": "vistas", "fetched_at": now_iso(),
            "source_ref": f"YouTube RSS {channel_label}".strip(),
            "description": e.findtext("media:group/media:description", None, ATOM),
        })
    return out


def fetch_youtube(channels: list[str]) -> list[dict]:
    items = []
    for ch in channels:
        try:
            cid = resolve_channel_id(ch)
            if not cid:
                warn(f"[youtube] no pude resolver el canal {ch}; revisa que exista")
                continue
            xml = _get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
            items += parse_youtube_rss(xml, ch)
        except Exception as exc:  # network errors should not stop the run
            warn(f"[youtube] {ch}: {exc}; sigo sin este canal")
    return items


def fetch_hackernews(queries: list[str], days: int = 30, per_query: int = 20) -> list[dict]:
    since = int(time.time()) - days * 86400
    items = []
    for q in queries:
        url = ("https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({
            "query": q, "tags": "story", "numericFilters": f"created_at_i>{since}",
            "hitsPerPage": per_query}))
        try:
            data = json.loads(_get(url))
        except Exception as exc:
            warn(f"[hackernews] {q}: {exc}; sigo sin esta búsqueda")
            continue
        for h in data.get("hits", []):
            items.append({
                "source": "hackernews", "title": h.get("title") or "",
                "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                "published": h.get("created_at"),
                "engagement": float(h["points"]) if h.get("points") is not None else None,
                "metric": "puntos HN", "fetched_at": now_iso(), "source_ref": "hn.algolia.com/api/v1/search"})
    return items


def fetch_github(queries: list[str], days: int = 60, per_query: int = 15) -> list[dict]:
    since = datetime.fromtimestamp(time.time() - days * 86400, timezone.utc).date().isoformat()
    items = []
    for q in queries:
        url = ("https://api.github.com/search/repositories?" + urllib.parse.urlencode({
            "q": f"{q} created:>{since}", "sort": "stars", "order": "desc", "per_page": per_query}))
        try:
            data = json.loads(_get(url))
        except Exception as exc:
            warn(f"[github] {q}: {exc}; sigo sin esta búsqueda")
            continue
        for r in data.get("items", []):
            desc = r.get("description") or ""
            items.append({
                "source": "github", "title": f"{r['full_name']}: {desc}"[:200],
                "url": r["html_url"], "published": r.get("created_at"),
                "engagement": float(r["stargazers_count"]) if r.get("stargazers_count") is not None else None,
                "metric": "estrellas", "fetched_at": now_iso(), "source_ref": "api.github.com/search/repositories"})
        time.sleep(6)  # stay under the unauthenticated rate limit
    return items


def parse_number(v) -> float | None:
    """'5400', '5,400', '5.400', '4,5' or '35%' -> float. Empty or unreadable -> None (never 0)."""
    if v is None:
        return None
    t = str(v).strip().replace("%", "").replace("\u00a0", "").replace(" ", "")
    if t in ("", "-", "—"):
        return None
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", t):          # 5,400 or 5.400 = thousands
        t = re.sub(r"[.,]", "", t)
    elif t.count(",") == 1 and "." not in t:            # 4,5 = decimal comma
        t = t.replace(",", ".")
    try:
        x = float(t)
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def load_csv(path: str | Path, label: str = "csv") -> list[dict]:
    """Your real exports. Empty cells stay empty (None): nothing is filled in.
    Columns: title (required), url, engagement, competition (0-1 or 0-100), kind, published, metric.
    `metric` names what `engagement` measures (e.g. "búsquedas/mes vidIQ")."""
    from .db import file_ref
    path = Path(path)
    if not path.exists():
        raise UserError(f"No existe el CSV {path}")
    ref = file_ref(path)
    fetched = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
    items, bad = [], 0
    fh = open(path, newline="", encoding="utf-8-sig")
    try:
        reader = csv.DictReader(fh)
        header = [h.strip().lower() for h in (reader.fieldnames or [])]
    except UnicodeDecodeError as exc:
        fh.close()
        raise UserError(f"{path.name} no está en UTF-8; guárdalo como CSV UTF-8") from exc
    with fh:
        if "title" not in header:
            raise UserError(f"{path.name} necesita una columna 'title'. Encabezados: {reader.fieldnames}")
        for n, raw in enumerate(reader, 2):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k}
            if not row.get("title"):
                continue
            eng = parse_number(row.get("engagement"))
            comp = parse_number(row.get("competition"))
            if row.get("engagement") and eng is None or row.get("competition") and comp is None:
                bad += 1
            if comp is not None:
                comp = comp / 100 if comp > 1 else comp
                if not 0 <= comp <= 1:
                    comp, bad = None, bad + 1
            kind = (row.get("kind") or "").lower() or None
            if kind and kind not in ("evergreen", "trend"):
                kind, bad = None, bad + 1
            pub = row.get("published") or None
            if pub and age_days(pub) is None:
                pub, bad = None, bad + 1
            items.append({
                "source": label, "title": row["title"],
                "url": row.get("url") or f"csv://{label}/{norm(row['title'])[:80]}",
                "published": pub, "engagement": eng,
                "metric": row.get("metric") or "engagement", "fetched_at": fetched,
                "source_ref": ref, "competition": comp, "kind": kind,
                "dated": "published" in header,
            })
    if bad:
        warn(f"{path.name}: {bad} celdas no se pudieron leer y quedaron como \"sin dato\"")
    return items


# ---------- scoring ----------

def percentile_ranks(values: list[float]) -> list[float]:
    if len(values) <= 1:
        return [0.5 for _ in values]
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):  # average rank for ties
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        r = (i + j) / 2 / (len(values) - 1)
        for k in range(i, j + 1):
            ranks[order[k]] = r
        i = j + 1
    return ranks


def fit_score(title: str, keywords: dict[str, float]) -> float:
    if not keywords:
        return 0.0
    t = norm(title)
    total = sum(keywords.values())
    # whole words; a plural (algoritmo -> algoritmos, api -> apis) also counts
    hit = sum(w for k, w in keywords.items()
              if re.search(r"(?<!\w)" + re.escape(norm(k)) + r"(?:s|es)?(?!\w)", t))
    return min(1.0, hit / max(total * 0.25, 1e-9))  # a quarter of your keyword weight = full fit


def score_ideas(items: list[dict], cfg: dict, now: datetime | None = None) -> list[dict]:
    sc = cfg.get("scoring", {})
    w_d, w_f, w_fr, w_c = (sc.get("w_demand", 0.4), sc.get("w_fit", 0.35),
                           sc.get("w_fresh", 0.25), sc.get("w_competition", 0.2))
    half = sc.get("half_life_days", 14)
    kw = cfg.get("niche", {}).get("keywords", {})
    blocked = [norm(b) for b in cfg.get("niche", {}).get("exclude", [])]

    items = [it for it in items if it["title"] and not any(b in norm(it["title"]) for b in blocked)]
    by_src: dict[str, list[int]] = {}
    for i, it in enumerate(items):
        by_src.setdefault(it["source"].split(":")[0], []).append(i)
    demand: list[float | None] = [None] * len(items)
    for idxs in by_src.values():
        known = [i for i in idxs if items[i].get("engagement") is not None]
        ranks = percentile_ranks([math.log1p(items[i]["engagement"]) for i in known])
        for i, r in zip(known, ranks):
            demand[i] = r
    add_velocity(items, now)
    signals.channel_outliers(
        [it for it in items if it.get("engagement") is not None and age_days(it.get("published"), now) is not None],
        lambda pub: age_days(pub, now))
    niche = cfg.get("niche", {})
    profile = [niche.get("description", ""), " ".join(kw)] + niche.get("own_titles", [])
    titles = [it["title"] for it in items]
    emb = signals.embedding_relevance(profile, titles) if sc.get("use_embeddings") else None
    rel = emb or [signals.TfidfRelevance(profile, titles).score(t) for t in titles]
    rmax = max(rel) if rel and max(rel) > 0 else 1.0
    half_ever = sc.get("evergreen_half_life_days", 365)
    for i, it in enumerate(items):
        it["kind"] = classify(it, cfg, now)
        # relevance = half exact keywords, half TF-IDF (or embedding) similarity to your profile
        fit = 0.5 * fit_score(it["title"], kw) + 0.5 * max(0.0, rel[i] / rmax)
        # a video far above its own channel's normal is a demand signal on its own
        if it.get("outlier_z") is not None and demand[i] is not None:
            demand[i] = min(1.0, demand[i] + 0.1 * max(0.0, it["outlier_z"]))
        # a trend loses value in days, an evergreen topic in months
        age = age_days(it.get("published"), now)
        fresh = math.exp(-age / (half if it["kind"] == "trend" else half_ever)) if age is not None else None
        comp = it.get("competition")
        # Missing data is never filled in: a missing term is left out, the remaining weights are
        # rescaled, and the idea is marked incomplete and ranked after the complete ones.
        terms = [(w_d, demand[i]), (w_f, fit), (w_fr, fresh)]
        have = [(w, x) for w, x in terms if x is not None]
        wsum = sum(w for w, _ in have) or 1.0
        score = sum(w * x for w, x in have) / wsum * (w_d + w_f + w_fr)
        if comp is not None:
            score -= w_c * comp
        # a keyword list has no publication date: freshness does not apply, it is not "missing"
        date_applies = it.get("dated", True)
        missing = [name for name, x in (("demanda", demand[i]), ("fecha", fresh if date_applies else 0),
                                        ("competencia", comp)) if x is None]
        it.update(demand=None if demand[i] is None else round(demand[i], 3), fit=round(fit, 3),
                  fresh=None if fresh is None else round(fresh, 3), score=round(score, 4),
                  missing=missing, complete=not [m for m in missing if m != "competencia"])
    return sorted(items, key=lambda x: (x["complete"], x["score"]), reverse=True)


def to_markdown(ranked: list[dict], top: int = 20) -> str:
    lines = ["# Ideas de la semana", "",
             f"Generado {datetime.now().strftime('%Y-%m-%d %H:%M')}. Puntaje = demanda + encaje con tu nicho + frescura - competencia.",
             "Cada dato medido trae su fuente y la fecha en que se leyó. \"sin dato\" = la fuente no lo dio; no se rellena.", "",
             "| # | Puntaje | Tipo | Idea | Dato medido | Fuente (leído) | Demanda | Encaje | Frescura | Falta |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    def f(x):
        return "sin dato" if x is None else f"{x:.2f}"
    for n, it in enumerate(ranked[:top], 1):
        title = it["title"].replace("|", "/")
        link = f"[{title}]({it['url']})" if it.get("url", "").startswith("http") else title
        measured = "sin dato" if it.get("engagement") is None else f"{it['engagement']:,.0f} {it.get('metric', '')}".strip()
        src = f"{it.get('source_ref') or it['source']}, leído {(it.get('fetched_at') or '')[:10] or 'sin dato'}"
        lines.append(f"| {n} | {it['score']:.2f} | {it.get('kind','')} | {link} | {measured} | {src} | "
                     f"{f(it.get('demand'))} | {f(it.get('fit'))} | {f(it.get('fresh'))} | {', '.join(it.get('missing', [])) or '—'} |")
    lines += ["", "Frescura \"sin dato\" en una lista de palabras clave sin columna `published` no cuenta como falta: "
              "una palabra clave no tiene fecha, así que ese término se deja fuera y los otros pesos se reescalan.",
              "", "Una idea de otra fuente es un punto de partida, no un guion: el video tiene que llevar tu demo, tu código o tu opinión."]
    return "\n".join(lines) + "\n"


# ---------- evergreen vs trend (target mix, default 80/20) ----------

EVERGREEN_MARKERS = ["como", "como funciona", "que es", "tutorial", "guia", "paso a paso", "explicado",
                     "explicada", "desde cero", "aprende", "how to", "what is", "explained", "beginner",
                     "basics", "fundamentos", "por que", "errores", "vs"]
TREND_MARKERS = ["nuevo", "nueva", "lanza", "lanzamiento", "lanzado", "anuncia", "acaba de", "release",
                 "released", "launch", "launches", "announces", "announced", "just", "today", "hoy",
                 "ultima hora", "esta semana", "this week"]


def _has(text: str, markers: list[str]) -> bool:
    """Whole-word match, so "vs" does not fire on "vscode" nor "just" on "adjust"."""
    return any(re.search(r"(?<!\w)" + re.escape(m) + r"(?!\w)", text) for m in markers)


def _year_marker(text: str, now: datetime | None) -> bool:
    """The current or next year in a title usually means news."""
    y = (now or datetime.now(timezone.utc)).year
    return bool(re.search(rf"(?<!\d)({y}|{y + 1})(?!\d)", text))


def classify(item: dict, cfg: dict | None = None, now: datetime | None = None) -> str:
    """'evergreen' or 'trend'. Rules, in order:
    1. a CSV row can set it with a `kind` column; config can force a source;
    2. GitHub repos created in the window and HN stories are news-driven -> trend;
    3. title markers (news words vs how-to words);
    4. YouTube videos: robust z >= 2 against its own channel (or top-decile views/day) and under
       14 days old -> trend, else evergreen.
    """
    cfg = cfg or {}
    if item.get("kind") in ("evergreen", "trend"):
        return item["kind"]
    forced = cfg.get("mix", {}).get("source_kind", {}).get(item["source"].split(":")[0])
    if forced:
        return forced
    t = norm(item["title"])
    ever = _has(t, EVERGREEN_MARKERS)
    trend = _has(t, TREND_MARKERS) or _year_marker(t, now)
    if trend and not ever:
        return "trend"
    if ever and not trend:
        return "evergreen"
    src = item["source"].split(":")[0]
    if src in ("hackernews", "github"):
        return "trend"
    if src == "youtube":
        hot = (item.get("outlier_z") or 0) >= 2 or (item.get("velocity_rank") or 0) >= 0.9
        age = age_days(item.get("published"), now)
        return "trend" if hot and age is not None and age <= 14 else "evergreen"
    return "evergreen"


def add_velocity(items: list[dict], now: datetime | None = None) -> None:
    yt = [i for i in items if i["source"].startswith("youtube") and i.get("engagement") is not None
          and age_days(i.get("published"), now) is not None]
    vel = [math.log1p(i["engagement"] / max(age_days(i.get("published"), now), 0.5)) for i in yt]
    for it, r in zip(yt, percentile_ranks(vel)):
        it["velocity_rank"] = r


def build_slate(ranked: list[dict], n: int, evergreen_share: float = 0.8) -> list[dict]:
    """Best n ideas honoring the mix: round(n*share) evergreen, the rest trend.
    If one kind runs short, the other fills the gap (and the gap is reported)."""
    want_e = round(n * evergreen_share)
    want_t = n - want_e
    ev = [i for i in ranked if i.get("kind") == "evergreen"][:want_e]
    tr = [i for i in ranked if i.get("kind") == "trend"][:want_t]
    slate = ev + tr
    if len(slate) < n:
        rest = [i for i in ranked if i not in slate]
        slate += rest[: n - len(slate)]
    return sorted(slate, key=lambda x: (x.get("complete", True), x["score"]), reverse=True)


def slate_markdown(slate: list[dict], share: float, n: int | None = None) -> str:
    e = sum(1 for i in slate if i.get("kind") == "evergreen")
    n = n if n is not None else len(slate)
    want_e = round(n * share)
    lines = [f"## Selección de la semana ({e} evergreen, {len(slate) - e} tendencia; objetivo {round(share*100)}/{round((1-share)*100)})", ""]
    if len(slate) < n:
        lines += [f"Solo hubo {len(slate)} ideas para {n} lugares.", ""]
    elif e != want_e:
        short = "evergreen" if e < want_e else "tendencia"
        lines += [f"Faltaron ideas de tipo {short} para cumplir la mezcla; el resto se llenó con el otro tipo.", ""]
    for k, it in enumerate(slate, 1):
        warn_txt = f"; falta: {', '.join(m for m in it.get('missing', []) if m != 'competencia')}" if not it.get("complete", True) else ""
        lines.append(f"{k}. [{it['kind']}] {it['title']} ({it['source']}, puntaje {it['score']:.2f}{warn_txt})")
    return "\n".join(lines) + "\n"
