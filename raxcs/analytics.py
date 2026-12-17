"""Analytics from YouTube Studio exports (no API, no account connection).

In YouTube Studio: Analytics > Advanced mode > pick "Content" and the date range > Export > CSV.
The zip holds "Table data.csv" (or "Datos de la tabla.csv" in Spanish). Point `raxcs dashboard` at it.
Column names change with the Studio language, so they are matched by aliases below.
Check them against your first real export and add any label that is missing.
"""
from __future__ import annotations

import csv
import html
import json
import statistics
import unicodedata
from datetime import datetime
from pathlib import Path

from .errors import UserError

ALIASES = {
    "video_id": ["content", "contenido", "video"],
    "title": ["video title", "titulo del video", "titulo"],
    "published": ["video publish time", "hora de publicacion del video", "fecha de publicacion"],
    "duration_s": ["duration", "duracion"],
    "views": ["views", "vistas", "visualizaciones"],
    "watch_hours": ["watch time (hours)", "tiempo de reproduccion (horas)"],
    "subs": ["subscribers", "suscriptores"],
    "impressions": ["impressions", "impresiones"],
    "ctr": ["impressions click-through rate (%)", "porcentaje de clics de las impresiones (%)",
            "tasa de clics de las impresiones (%)"],
    "avd": ["average view duration", "duracion promedio de vista", "duracion media de visualizacion"],
    "apv": ["average percentage viewed (%)", "porcentaje promedio visto (%)", "porcentaje medio visto (%)"],
}


def _n(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def map_columns(header: list[str]) -> dict[str, str]:
    lookup = {_n(h): h for h in header}
    out = {}
    for key, names in ALIASES.items():
        for name in names:
            if name in lookup:
                out[key] = lookup[name]
                break
    return out


def _num(v: str | None) -> float | None:
    if v is None or v.strip() in ("", "-", "—"):
        return None
    v = v.strip().replace("%", "").replace("\u00a0", "")
    if ":" in v:  # h:mm:ss or m:ss
        parts = [float(p) for p in v.split(":")]
        sec = 0.0
        for p in parts:
            sec = sec * 60 + p
        return sec
    import re
    if v.count(",") == 1 and v.count(".") == 0 and not re.search(r",\d{3}$", v):  # 4,5 = decimal comma
        v = v.replace(",", ".")
    else:  # 12,345 = thousands
        v = v.replace(",", "")
    try:
        return float(v)
    except ValueError:
        return None


def load_studio_csv(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        raise UserError(f"No existe la exportación {path}")
    if path.suffix.lower() == ".zip":
        raise UserError("Descomprime el zip de YouTube Studio y pasa el archivo \"Table data.csv\" o \"Datos de la tabla.csv\"")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = map_columns(reader.fieldnames or [])
        missing = {"title", "views"} - cols.keys()
        if missing:
            names = {"title": "título del video", "views": "vistas"}
            raise UserError(f"La exportación no trae {', '.join(names[m] for m in sorted(missing))}. "
                            f"¿Es \"Table data.csv\" con la vista Contenido? Encabezados: {reader.fieldnames}")
        rows = []
        for r in reader:
            if _n(r.get(cols.get("video_id", ""), "") or "") in ("total", ""):
                if not r.get(cols["title"]):
                    continue
            if _n(r.get(cols["title"]) or "") == "total":
                continue
            row = {"title": r[cols["title"]], "video_id": r.get(cols.get("video_id", ""), "")}
            row["published"] = r.get(cols.get("published", ""), "")
            for k in ("duration_s", "views", "watch_hours", "subs", "impressions", "ctr", "avd", "apv"):
                row[k] = _num(r.get(cols[k])) if k in cols else None
            rows.append(row)
    return rows


def enrich(rows: list[dict]) -> dict:
    """Adds per-video diagnostics relative to the channel median."""
    def med(key):
        vals = [r[key] for r in rows if r.get(key) is not None]
        return statistics.median(vals) if vals else None

    m_ctr, m_apv, m_views = med("ctr"), med("apv"), med("views")
    for r in rows:
        v = r.get("views")
        r["subs_per_1k"] = round(1000 * r["subs"] / v, 2) if v and r.get("subs") is not None else None
        flags = []
        if m_ctr is not None and r.get("ctr") is not None and r["ctr"] < 0.8 * m_ctr:
            flags.append("CTR bajo: prueba otro título o miniatura")
        if m_apv is not None and r.get("apv") is not None and r["apv"] < 0.8 * m_apv:
            flags.append("Retención baja: revisa los primeros 30 segundos")
        if m_views and v is not None and v > 2 * m_views:
            flags.append("Rinde el doble de la mediana: considera una segunda parte")
        r["flags"] = flags
    def total(key, nd=0):
        """Sum only when every video has the value; otherwise say how many are missing."""
        vals = [r.get(key) for r in rows]
        known = [x for x in vals if x is not None]
        if not known:
            return None, len(vals)
        return round(sum(known), nd), len(vals) - len(known)
    totals = {"videos": len(rows), "median_ctr": m_ctr, "median_apv": m_apv}
    for key, nd in (("views", 0), ("watch_hours", 1), ("subs", 0)):
        totals[key], totals[key + "_missing"] = total(key, nd)
    return {"rows": rows, "totals": totals}


# ---------- dashboard (static HTML, inline SVG: works offline, no CDN) ----------

def _bar_svg(items: list[tuple[str, float]], unit: str = "", width: int = 640, ref: float | None = None) -> str:
    if not items:
        return "<p>sin dato en esta exportación.</p>"
    bar_h, gap, label_w = 22, 8, 260
    vmax = max(v for _, v in items) or 1
    h = len(items) * (bar_h + gap) + 10
    plot_w = width - label_w - 70
    parts = [f'<svg viewBox="0 0 {width} {h}" role="img" class="chart">']
    for i, (lab, v) in enumerate(items):
        y = i * (bar_h + gap) + 4
        w = plot_w * v / vmax
        short = (lab[:38] + "…") if len(lab) > 39 else lab
        parts.append(f'<text x="{label_w - 8}" y="{y + 15}" text-anchor="end" class="lab">{html.escape(short)}</text>')
        parts.append(f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="4" class="bar"/>')
        parts.append(f'<text x="{label_w + w + 6:.1f}" y="{y + 15}" class="val">{v:,.0f}{unit}</text>' if v == int(v) and unit != "%" else
                     f'<text x="{label_w + w + 6:.1f}" y="{y + 15}" class="val">{v:,.1f}{unit}</text>')
    if ref is not None:
        x = label_w + plot_w * ref / vmax
        parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="0" y2="{h}" class="ref"/>')
        parts.append(f'<text x="{x + 4:.1f}" y="{h - 2}" class="refl">mediana</text>')
    parts.append("</svg>")
    return "".join(parts)


def render_dashboard(data: dict, experiments: list[dict] | None = None, title: str = "Panel del canal") -> str:
    rows, t = data["rows"], data["totals"]
    by_views = sorted(rows, key=lambda r: r.get("views") or 0, reverse=True)
    ctr_items = [(r["title"], r["ctr"]) for r in by_views if r.get("ctr") is not None]
    apv_items = [(r["title"], r["apv"]) for r in by_views if r.get("apv") is not None]
    views_items = [(r["title"], r["views"]) for r in by_views if r.get("views") is not None]

    def card(label, value, note=""):
        return f'<div class="card"><div class="k">{label}</div><div class="v">{value}</div><div class="k">{note}</div></div>'

    def tot(key, fmt="{:,.0f}"):
        val, miss = t.get(key), t.get(key + "_missing", 0)
        if val is None:
            return "sin dato", ""
        return fmt.format(val), (f"falta en {miss} videos" if miss else "")

    prov = data.get("provenance", {})
    prov_html = ("<h2>De dónde salen estos números</h2><table>" + "".join(
        f"<tr><th>{html.escape(k)}</th><td>{html.escape(str(v))}</td></tr>" for k, v in prov.items()) + "</table>"
        "<p>\"sin dato\" significa que la exportación no trae ese valor. El sistema no lo estima ni lo rellena. "
        "Las medianas y avisos son cálculos sobre estos mismos datos.</p>") if prov else ""

    trs = []
    for r in by_views:
        trs.append("<tr>" + "".join(f"<td>{c}</td>" for c in [
            html.escape(r["title"]), f"{r['views']:,.0f}" if r.get("views") is not None else "sin dato",
            f"{r['ctr']:.1f}%" if r.get("ctr") is not None else "sin dato",
            f"{r['apv']:.1f}%" if r.get("apv") is not None else "sin dato",
            r.get("subs_per_1k") if r.get("subs_per_1k") is not None else "sin dato",
            "<br>".join(html.escape(f) for f in r["flags"]) or "—"]) + "</tr>")
    exp_html = ""
    if experiments:
        exp_rows = "".join(
            f"<tr><td>{html.escape(e.get('video',''))}</td><td>{html.escape(e.get('variant',''))}</td>"
            f"<td>{html.escape(e.get('watch_time_share',''))}</td><td>{html.escape(e.get('note',''))}</td></tr>"
            for e in experiments)
        exp_html = ("<h2>Pruebas A/B de miniaturas</h2><table><tr><th>Video</th><th>Variante</th>"
                    "<th>% del tiempo de reproducción</th><th>Nota</th></tr>" + exp_rows + "</table>")
    css = """
body{font:15px/1.5 system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;color:#1d1d1f;background:#fafafa}
h1{font-size:22px}h2{font-size:17px;margin-top:28px}.cards{display:flex;gap:12px;flex-wrap:wrap}
.card{background:#fff;border:1px solid #ddd;border-radius:8px;padding:10px 14px;min-width:120px}
.k{font-size:12px;color:#666}.v{font-size:20px;font-weight:600}
table{border-collapse:collapse;width:100%;background:#fff;font-size:13px}td,th{border:1px solid #e3e3e3;padding:6px;text-align:left}
.chart{width:100%;height:auto}.lab,.val,.refl{font-size:12px;fill:#333}.bar{fill:#2f6fde;opacity:.8}
.ref{stroke:#c0392b;stroke-dasharray:4 4}.refl{fill:#c0392b}
@media (prefers-color-scheme:dark){body{background:#151515;color:#eee}.card,table{background:#1f1f1f;border-color:#333}td,th{border-color:#333}.lab,.val{fill:#ddd}}
"""
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>{css}</style></head><body>
<h1>{html.escape(title)}</h1><p>Generado {datetime.now().strftime('%Y-%m-%d %H:%M')} desde tu exportación de YouTube Studio. Archivo local, no se sube a ningún lado.</p>
<div class="cards">{card('Videos', t['videos'])}{card('Vistas', *tot('views'))}{card('Horas vistas', *tot('watch_hours', '{:,.1f}'))}
{card('Suscriptores ganados', *tot('subs'))}{card('CTR mediano', f"{t['median_ctr']:.1f}%" if t['median_ctr'] is not None else 'sin dato')}
{card('% visto mediano', f"{t['median_apv']:.1f}%" if t['median_apv'] is not None else 'sin dato')}</div>
<h2>Vistas por video</h2>{_bar_svg(views_items)}
<h2>CTR de impresiones</h2><p>Mide si el título y la miniatura convencen. La línea roja es la mediana del canal.</p>{_bar_svg(ctr_items, '%', ref=t['median_ctr'])}
<h2>Porcentaje promedio visto</h2><p>Mide si el video cumple lo que promete el título.</p>{_bar_svg(apv_items, '%', ref=t['median_apv'])}
<h2>Diagnóstico por video</h2><table><tr><th>Video</th><th>Vistas</th><th>CTR</th><th>% visto</th><th>Subs por 1k vistas</th><th>Qué revisar</th></tr>{''.join(trs)}</table>
{exp_html}
{prov_html}
<script type="application/json" id="data">{html.escape(json.dumps(data, ensure_ascii=False, default=str))}</script>
</body></html>"""


EXPERIMENT_COLUMNS = ("video", "variant", "watch_time_share", "note")


def load_experiments(path: str | Path) -> list[dict]:
    """Your A/B results copied from Studio's "Test & compare": video,variant,watch_time_share[,note]."""
    path = Path(path)
    if not path.is_file():
        raise UserError(f"No existe el CSV de pruebas A/B {path}")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        header = [h.strip().lower() for h in (reader.fieldnames or [])]
        missing = [c for c in EXPERIMENT_COLUMNS[:3] if c not in header]
        if missing:
            raise UserError(f"{path.name} necesita las columnas {', '.join(EXPERIMENT_COLUMNS[:3])}; faltan {', '.join(missing)}")
        return [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items() if k} for r in reader]


def to_metrics(rows: list[dict], ref: str, fetched_at: str, period: str | None = None) -> list[dict]:
    """Studio rows -> metric records with provenance (kind=measured; None stays None)."""
    units = {"views": "vistas", "watch_hours": "horas", "subs": "suscriptores", "impressions": "impresiones",
             "ctr": "%", "apv": "%", "avd": "segundos", "duration_s": "segundos"}
    out = []
    for r in rows:
        for k, unit in units.items():
            out.append({"platform": "youtube", "entity": r.get("video_id") or r["title"], "entity_title": r["title"],
                        "metric": k, "value": r.get(k), "unit": unit, "kind": "measured",
                        "source": "YouTube Studio, exportación CSV", "source_ref": ref, "period": period,
                        "fetched_at": fetched_at})
    return out
