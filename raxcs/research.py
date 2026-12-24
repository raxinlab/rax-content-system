"""The "Investigación" page: a local, free stand-in for YouTube Studio's Research tab.

Studio's own numbers (search volume, your viewers' searches, its "content gap" flag) come from
Google's internal data and are not published anywhere, not even in the API. This page does not copy
or estimate them. It shows four parts built from what is public, each with its source and date:

1. Videos atípicos   raxcs.outliers: recent and evergreen videos far above their channel's normal.
2. Búsquedas         what people type in YouTube's search box (autocomplete suggestions, in Google's
                     order, with no volume) and, for topics in [topics], public interest from
                     Wikipedia (raxcs.signals.ts_features).
3. Vacíos            supply for a term, from the YouTube Data API (search.list, 100 quota units; the
                     free daily quota is 10,000): the 50 most viewed videos of the last `days` days,
                     and the 50 most viewed that are over a year old. "Rompen" counts videos with at
                     least `min_x` times their channel's subscribers and `min_views` views.
                     Signals, both stated as rules, never as a verdict:
                       poca oferta reciente      fewer than 50 videos in the window
                       canales pequeños rompen   rompen >= min_rompen among recent videos
                       demanda que dura          rompen >= min_rompen among videos over a year old
4. Tu audiencia      the searches Studio lists for your viewers, copied by you into a CSV, crossed
                     with your own titles and the autocomplete suggestions.

The autocomplete address is not a documented Google API: it can change or stop without notice.
"""
from __future__ import annotations

import csv
import html
import json
import statistics
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import cache, signals
from .db import file_ref, now_iso
from .errors import UserError
from .ideas import _get, norm, warn
from .outliers import TITLES, flagged, sort_rows

SUGGEST_URL = "https://suggestqueries.google.com/complete/search"
API = "https://www.googleapis.com/youtube/v3/"
SEARCH_EVERGREEN_DAYS = 365
LETTERS = "abcdefghijklmnopqrstuvwxyz"


# ---------- 2. búsquedas ----------

def parse_suggestions(raw: bytes) -> list[str]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    data = json.loads(text)
    return [s for s in data[1] if isinstance(s, str)] if isinstance(data, list) and len(data) > 1 else []


def fetch_suggestions(term: str, lang: str = "es", expand: bool = False, pause: float = 0.3) -> dict:
    queries = [term] + ([f"{term} {c}" for c in LETTERS] if expand else [])
    seen, out, dates = set(), [], []
    for q in queries:
        url = SUGGEST_URL + "?" + urllib.parse.urlencode({"client": "firefox", "ds": "yt", "hl": lang, "q": q})
        try:
            raw, when = cache.fetch(url, "autocompletar", _get)
            got = parse_suggestions(raw)
            dates.append(when)
        except Exception as exc:
            warn(f"[autocompletar] {q}: {exc}; sigo")
            continue
        for sug in got:
            if norm(sug) not in seen:
                seen.add(norm(sug))
                out.append(sug)
        if expand:
            time.sleep(pause)
    return {"suggestions": out, "lang": lang, "read": bool(dates),
            "source": f"autocompletar de YouTube en idioma {lang} (suggestqueries.google.com, sin documentar)",
            "fetched_at": min(dates) if dates else now_iso(), "queries": len(queries)}


def load_suggestions(path: str | Path) -> dict[str, dict]:
    """JSON {término: [sugerencias]} saved earlier, or the practice file."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo de sugerencias {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UserError(f"{p.name} no es un JSON válido ({exc.msg}, línea {exc.lineno})") from exc
    if not isinstance(data, dict):
        raise UserError(f"{p.name} debe ser un JSON {{término: [sugerencias]}}")
    fetched = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
    ref = file_ref(p)
    return {t: {"suggestions": [s for s in v if isinstance(s, str)], "source": f"archivo {ref}", "fetched_at": fetched}
            for t, v in data.items() if not t.startswith("_") and isinstance(v, list)}


def interest(daily: list[float] | None, source: str | None) -> dict:
    if daily is None:
        return {"text": "sin dato (el tema no está en [topics] ni en --series)", "source": None}
    if len(daily) < 28:
        return {"text": f"sin dato (solo {len(daily)} días; hacen falta 28)", "source": source}
    f = signals.ts_features(daily)
    kind = {"evergreen": "estable (evergreen)", "trend": "pico o crecimiento (tendencia)",
            "mixed": "mixto"}[signals.classify_series(f)]
    return {"text": f"{f['level']:,.0f} vistas al día, {kind}", "source": source, "features": f}


# ---------- 3. vacíos ----------

def _api(endpoint: str, key: str, _dates: list | None = None, **params) -> dict:
    raw, when = cache.fetch(API + endpoint + "?" + urllib.parse.urlencode({**params, "key": key}), "youtube_api", _get)
    if _dates is not None:
        _dates.append(when)
    return json.loads(raw)


def fetch_supply(term: str, key: str, days: float = 90, lang: str = "es", region: str = "",
                 now: datetime | None = None) -> dict:
    """Two searches (reciente / evergreen) of up to 50 videos each, with views and channel subscribers.
    Quota: 2 x search.list (100 each) + videos.list and channels.list (1 per 50)."""
    now = now or datetime.now(timezone.utc)
    # Whole days, so the same question asked again today has the same address and the cache can reuse it.
    rfc = lambda d: d.replace(hour=0, minute=0, second=0, microsecond=0).isoformat().replace("+00:00", "Z")  # noqa: E731
    variants = {"reciente": {"publishedAfter": rfc(now - timedelta(days=days))},
                "evergreen": {"publishedBefore": rfc(now - timedelta(days=SEARCH_EVERGREEN_DAYS))}}
    dates: list[str] = []
    out = {"lang": lang, "source": f"YouTube Data API search.list (relevanceLanguage={lang}) + videos.list + channels.list"}
    for name, window in variants.items():
        params = {"part": "snippet", "q": term, "type": "video", "order": "viewCount", "maxResults": 50,
                  "relevanceLanguage": lang, **window}
        if region:
            params["regionCode"] = region
        found = _api("search", key, dates, **params).get("items", [])
        ids = [it["id"]["videoId"] for it in found if it.get("id", {}).get("videoId")]
        stats, subs = {}, {}
        if ids:
            for v in _api("videos", key, dates, part="statistics", id=",".join(ids)).get("items", []):
                if v.get("statistics", {}).get("viewCount") is not None:
                    stats[v["id"]] = float(v["statistics"]["viewCount"])
            chans = sorted({it["snippet"]["channelId"] for it in found})
            for i in range(0, len(chans), 50):
                for c in _api("channels", key, dates, part="statistics", id=",".join(chans[i:i + 50])).get("items", []):
                    st = c.get("statistics", {})
                    if not st.get("hiddenSubscriberCount") and st.get("subscriberCount") is not None:
                        subs[c["id"]] = float(st["subscriberCount"])
        out[name] = [{"title": it["snippet"]["title"], "channel": it["snippet"].get("channelTitle", ""),
                      "url": f"https://www.youtube.com/watch?v={it['id']['videoId']}",
                      "published": it["snippet"].get("publishedAt"),
                      "views": stats.get(it["id"]["videoId"]), "subs": subs.get(it["snippet"]["channelId"])}
                     for it in found if it.get("id", {}).get("videoId")]
    out["fetched_at"] = min(dates) if dates else now_iso()
    return out


def load_supply(path: str | Path) -> dict[str, dict]:
    """JSON {término: {"reciente": [videos], "evergreen": [videos]}}; each video has title, channel,
    url, published, views, subs (null when unknown)."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo de búsqueda {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UserError(f"{p.name} no es un JSON válido ({exc.msg}, línea {exc.lineno})") from exc
    fetched = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
    ref = file_ref(p)
    out = {}
    for term, v in (data.items() if isinstance(data, dict) else []):
        if term.startswith("_"):
            continue
        if not isinstance(v, dict):
            raise UserError(f"{p.name}: '{term}' debe tener las listas reciente y evergreen")
        out[term] = {"reciente": v.get("reciente") or [], "evergreen": v.get("evergreen") or [],
                     "fetched_at": v.get("fetched_at") or fetched, "source": f"archivo {ref}"}
    if not out:
        raise UserError(f"{p.name} no tiene ningún término")
    return out


def supply_summary(videos: list[dict], variant: str, min_x: float, min_views: float, min_rompen: int,
                   days: float) -> dict:
    views = [v["views"] for v in videos if v.get("views") is not None]
    breakers = []
    for v in videos:
        if v.get("views") is not None and v.get("subs"):
            x = v["views"] / v["subs"]
            if x >= min_x and v["views"] >= min_views:
                breakers.append({**v, "x_subs": round(x, 1)})
    breakers.sort(key=lambda v: v["x_subs"], reverse=True)
    signals_ = []
    if variant == "reciente" and len(videos) < 50:
        signals_.append(f"poca oferta reciente ({len(videos)} video{'' if len(videos) == 1 else 's'} en {days:g} días)")
    if len(breakers) >= min_rompen:
        signals_.append("canales pequeños rompen" if variant == "reciente" else "demanda que dura")
    return {"n": len(videos), "median_views": statistics.median(views) if views else None,
            "no_subs": sum(1 for v in videos if not v.get("subs")), "breakers": breakers,
            "signals": signals_}


# ---------- 4. tu audiencia ----------

def load_audience(path: str | Path) -> list[dict]:
    """CSV copied from Studio > Investigación > búsquedas de tus espectadores.
    Columns: busqueda (required), volumen, vacio, fecha. Written as Studio shows them."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo de audiencia {p}")
    mtime = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
    ref = file_ref(p)
    with open(p, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = {(f or "").strip().lower() for f in reader.fieldnames or []}
        if "busqueda" not in cols:
            raise UserError(f"{p.name} necesita la columna busqueda (y opcionales volumen, vacio, fecha)")
        rows = []
        for row in reader:
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            if row.get("busqueda"):
                rows.append({"term": row["busqueda"], "volume": row.get("volumen") or "sin dato",
                             "gap": row.get("vacio") or "sin dato", "fetched_at": row.get("fecha") or mtime,
                             "source": f"Studio, copiado a mano: {ref}"})
    if not rows:
        raise UserError(f"{p.name} no tiene ninguna búsqueda")
    return rows


def match_title(term: str, titles: list[str], need: float = 0.6) -> str | None:
    """Your own title that covers the term: at least `need` of the term's words appear in it."""
    words = {w for w in signals.tokens(term) if "_" not in w}
    if not words:
        return None
    best, share = None, 0.0
    for t in titles:
        tw = {w for w in signals.tokens(t) if "_" not in w}
        s = len(words & tw) / len(words)
        if s > share:
            best, share = t, s
    return best if share >= need else None


def cross_audience(rows: list[dict], own_titles: list[str], suggestions: dict[str, dict]) -> list[dict]:
    all_sugs = [norm(s) for v in suggestions.values() for s in v["suggestions"]]
    out = []
    for r in rows:
        nt = norm(r["term"])
        out.append({**r, "covered_by": match_title(r["term"], own_titles),
                    "in_autocomplete": any(nt in s or s in nt for s in all_sugs)})
    return out


# ---------- page ----------

def _e(x) -> str:
    return html.escape(str(x))


def _n(v) -> str:
    return f"{v:,.0f}" if v is not None else "sin dato"


def _link(title: str, url: str | None) -> str:
    return f'<a href="{_e(url)}">{_e(title)}</a>' if url else _e(title)


def _outlier_table(rows, kind, min_x, min_views, top) -> str:
    if not rows:
        return "<p>Ningún video en este grupo.</p>"
    head = ["Veces la mediana", "Veces los suscriptores", "Video", "Canal", "Vistas", "Mediana del canal",
            "Suscriptores", "Publicado"] + (["Vistas por día ahora"] if kind == "evergreen" else [])
    trs = []
    for r in rows[:top]:
        hot = flagged(r, min_x, min_views)
        cells = [f"{r['x_median']:g}x" if r["x_median"] is not None else r["why_median"],
                 f"{r['x_subs']:g}x" if r["x_subs"] is not None else r["why_subs"]]
        tds = "".join(f'<td class="{"hot" if hot and c.endswith("x") else ""}">{_e(c)}</td>' for c in cells)
        tds += (f"<td>{_link(r['title'], r['url'])}</td><td>{_e(r['channel'])}</td><td>{_n(r['views'])}</td>"
                f"<td>{_n(r['median'])}</td><td>{_n(r['subs'])}</td><td>{_e((r['published'] or '')[:10] or 'sin dato')}</td>")
        if kind == "evergreen":
            tds += f"<td>{_n(r['per_day_now']) if r['per_day_now'] is not None else 'sin dato (hace falta una revisión anterior)'}</td>"
        trs.append(f"<tr>{tds}</tr>")
    more = f"<p>{len(rows) - top} videos más en outliers.md.</p>" if len(rows) > top else ""
    return "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join(trs) + "</table>" + more


def render_page(*, outlier_rows, outlier_note, terms, interests, suggestions, supply, audience,
                min_x, min_views, min_rompen, days, evergreen_days, by, top, title, cross: str | None = None,
                cross_sources: list[str] | None = None, yt_interest: dict | None = None) -> str:
    srcs: list[str] = []
    # 1
    if outlier_rows:
        s1 = "".join(
            f"<h3>{TITLES[k]}</h3><p>{note}</p>" + _outlier_table(sort_rows([r for r in outlier_rows if r['kind'] == k], by),
                                                                k, min_x, min_views, top)
            for k, note in (("reciente", f"Menos de {evergreen_days:g} días: para el 20 % de tendencia."),
                            ("evergreen", f"{evergreen_days:g} días o más, comparados solo con videos igual de viejos: "
                                          "para el 80 % evergreen.")))
        srcs += sorted({f"Vistas: {r['source_ref']}, {r['fetched_at'][:10]}" for r in outlier_rows if r["source_ref"]})
        srcs += sorted({f"Suscriptores: {r['subs_source']}, {r['subs_at'][:10]}" for r in outlier_rows if r["subs_source"]})
    else:
        s1 = f"<p>{_e(outlier_note)}</p>"
    # 2
    blocks = []
    for t in terms:
        sug, it = suggestions.get(t), interests.get(t, {"text": "sin dato", "source": None})
        lis = ("".join(f"<li>{_e(s)}</li>" for s in sug["suggestions"]) or "<li>Sin sugerencias</li>") if sug else \
            "<li>sin dato (no se leyó el autocompletar)</li>"
        yt = (yt_interest or {}).get(t)
        yt_txt = yt["text"] if yt else "sin dato (sin búsqueda reciente: falta la clave de la API o no se buscó)"
        blocks.append(f"<h3>{_e(t)}</h3><p>Interés en Wikipedia: {_e(it['text'])}</p>"
                      f"<p>Interés en YouTube: {_e(yt_txt)}</p><p>Lo que la gente escribe, "
                      f"en el orden de Google (no es volumen):</p><ol>{lis}</ol>")
        if yt and yt.get("source"):
            srcs.append(f"Interés en YouTube de «{t}»: {yt['source']}")
        if sug:
            srcs.append(f"Sugerencias de «{t}»: {sug['source']}, {sug['fetched_at'][:10]}")
        if it.get("source"):
            srcs.append(f"Interés de «{t}»: {it['source']}")
    s2 = "".join(blocks) or "<p>No hay términos: usa --tema o research.terms en el config.</p>"
    if yt_interest:
        from .interes import NOTA
        s2 += f"<p><small>{_e(NOTA)}</small></p>"
    # 3
    if supply:
        trs = []
        for t in terms:
            sp = supply.get(t)
            if not sp:
                trs.append(f"<tr><td>{_e(t)}</td><td colspan='6'>sin dato (no se buscó)</td></tr>")
                continue
            srcs.append(f"Oferta de «{t}»: {sp['source']}, {sp['fetched_at'][:10]}")
            for variant, label in (("reciente", f"últimos {days:g} días"),
                                   ("evergreen", f"más de {SEARCH_EVERGREEN_DAYS} días")):
                s = supply_summary(sp[variant], variant, min_x, min_views, min_rompen, days)
                ej = "<br>".join(f"{_link(b['title'], b.get('url'))} ({_e(b['channel'])}, {b['x_subs']:g}x)"
                                 for b in s["breakers"][:3]) or "—"
                nosubs = f" ({s['no_subs']} sin suscriptores públicos)" if s["no_subs"] else ""
                trs.append(f"<tr><td>{_e(t)}</td><td>{label}</td><td>{s['n']}</td><td>{_n(s['median_views'])}</td>"
                           f"<td>{len(s['breakers'])}{_e(nosubs)}</td><td>{_e(', '.join(s['signals']) or 'sin señal')}</td>"
                           f"<td>{ej}</td></tr>")
        s3 = ("<table><tr><th>Término</th><th>Videos de</th><th>Videos leídos (máx. 50)</th><th>Mediana de vistas</th>"
              f"<th>Rompen ({min_x:g}x sus suscriptores, {min_views:,.0f}+ vistas)</th><th>Señal</th><th>Ejemplos</th></tr>"
              + "".join(trs) + "</table>")
    else:
        s3 = ("<p>sin dato: hace falta la clave gratis de la API de YouTube en la variable YOUTUBE_API_KEY, "
              "o un archivo --busqueda. El tutorial explica cómo crearla.</p>")
    # 4
    if audience:
        trs = "".join(
            f"<tr><td>{_e(a['term'])}</td><td>{_e(a['volume'])}</td><td>{_e(a['gap'])}</td>"
            f"<td>{_e(a['covered_by']) if a['covered_by'] else 'no'}</td><td>{'sí' if a['in_autocomplete'] else 'no'}</td></tr>"
            for a in audience)
        s4 = ("<table><tr><th>Búsqueda</th><th>Volumen (según Studio)</th><th>Vacío (según Studio)</th>"
              "<th>¿Ya tienes un video parecido?</th><th>¿Sale en el autocompletar?</th></tr>" + trs + "</table>")
        srcs += sorted({f"Tu audiencia: {a['source']}, {a['fetched_at'][:10]}" for a in audience})
    else:
        s4 = ("<p>sin dato: esta lista solo existe en YouTube Studio. Cópiala a un CSV (busqueda,volumen,vacio,fecha) "
              "y pásalo con --audiencia.</p>")
    srcs += cross_sources or []
    css = """
body{font:15px/1.5 system-ui,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#1d1d1f;background:#fafafa}
h1{font-size:22px}h2{font-size:18px;margin-top:32px;border-bottom:1px solid #ddd}h3{font-size:15px;margin-top:20px}
table{border-collapse:collapse;width:100%;background:#fff;font-size:13px}td,th{border:1px solid #e3e3e3;padding:6px;text-align:left;vertical-align:top}
td.hot{font-weight:700;color:#b3261e}nav a{margin-right:14px}.note{color:#666;font-size:13px}
@media (prefers-color-scheme:dark){body{background:#151515;color:#eee}table{background:#1f1f1f}td,th{border-color:#333}td.hot{color:#ff8a80}a{color:#8ab4f8}}
"""
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{_e(title)}</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>{css}</style></head><body>
<h1>{_e(title)}</h1>
<p class="note">Generado {now_iso()[:16].replace('T', ' ')} UTC. Archivo local, no se sube a ningún lado. Todo número sale
de una fuente pública con su fecha (abajo). El volumen de búsqueda y la lista de tu audiencia de YouTube Studio no se
publican en ningún sitio: aquí no se estiman.</p>
<nav><a href="#atipicos">Videos atípicos</a><a href="#busquedas">Búsquedas</a><a href="#vacios">Vacíos</a><a href="#audiencia">Tu audiencia</a>{'<a href="#mercados">Entre mercados</a>' if cross else ''}</nav>
<h2 id="atipicos">1. Videos atípicos</h2>
<p class="note">Veces la mediana = vistas ÷ mediana de los otros videos de su canal. Veces los suscriptores = vistas ÷
suscriptores. En rojo: {min_x:g} veces o más, con al menos {min_views:,.0f} vistas.</p>{s1}
<h2 id="busquedas">2. Búsquedas</h2>{s2}
<h2 id="vacios">3. Vacíos de contenido</h2>
<p class="note">Los 50 videos más vistos de cada término en dos ventanas. Una señal es una regla escrita, no un
veredicto: poca oferta reciente = menos de 50 videos en la ventana; canales pequeños rompen o demanda que dura =
{min_rompen} o más videos que rompen.</p>{s3}
<h2 id="audiencia">4. Tu audiencia</h2>{s4}
{f'<h2 id="mercados">5. Entre mercados: inglés y español</h2>{cross}' if cross else ''}
<h2>Fuentes</h2><ul>{''.join(f'<li>{_e(s)}</li>' for s in srcs) or '<li>Ninguna fuente respondió.</li>'}</ul>
</body></html>"""
