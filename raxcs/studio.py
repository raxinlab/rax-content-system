"""Read what you copy from YouTube Studio > Investigación and keep it as a dated local CSV.

Studio has no export for that page, so you select it, copy it and paste it into a text file.
This module reads that text (the Spanish layout of Studio) and writes one row per video:

    [duración]            7:58          (Shorts have none)
    título                [EJEMPLO] Búsqueda binaria con cartas
    canal                 Canal Demo
    suscriptores          18,4 K suscriptores
    [veces lo habitual]   19x | >100x   (only in some sections)
    visualizaciones       1,2 M de visualizaciones
    [antigüedad]          hace 7 días   (Shorts often have none)

The subscriber line is the anchor: the canal is the line above it and the título the one above that.
Studio rounds its numbers ("18,4 K"), so the text is kept as shown and the number next to it is
marked as rounded. Studio's "19x" compares a video with what is usual for its channel; its formula is
not public, so it is stored as Studio's figure and never recalculated.
"""
from __future__ import annotations

import csv
import html
import re
from datetime import date, timedelta
from pathlib import Path

from .errors import UserError

SECTIONS = {
    "videos con mas visualizaciones de lo habitual": ("atipicos", "video"),
    "shorts con mas visualizaciones de lo habitual": ("atipicos", "short"),
    "videos subidos recientemente en tu nicho": ("recientes", "video"),
    "shorts subidos recientemente en tu nicho": ("recientes", "short"),
}
ANCHOR = "analizar videos"
NOISE = {"ver todo", "•", "·"}

NUM = r"(\d+(?:[.,]\d+)*)"
SUBS_RE = re.compile(rf"^{NUM}\s*(k|m|mil|millones?)?\s*(?:de\s+)?suscriptor(?:es)?$", re.I)
VIEWS_RE = re.compile(rf"^{NUM}\s*(k|m|mil|millones?)?\s*(?:de\s+)?visualizaci(?:o|ó)n(?:es)?$", re.I)
MULT_RE = re.compile(r"^(>)?\s*(\d+(?:[.,]\d+)?)\s*x$", re.I)
AGE_RE = re.compile(r"^hace\s+(\d+|un|una)\s+(segundo|minuto|hora|d[ií]a|semana|mes|año|ano)(?:s|es)?$", re.I)
DUR_RE = re.compile(r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})$")
AGE_DAYS = {"segundo": 0, "minuto": 0, "hora": 1 / 24, "dia": 1, "día": 1, "semana": 7, "mes": 30, "año": 365, "ano": 365}

COLUMNS = ["fecha_copia", "seccion", "formato", "posicion", "title", "channel", "duracion", "duracion_s",
           "suscriptores_texto", "suscriptores_aprox", "veces_habitual_studio", "vistas_texto", "vistas_aprox",
           "vistas_por_suscriptor", "antiguedad_texto", "publicado_aprox", "tipo_por_titulo", "kind",
           "engagement", "metric", "url", "fuente"]


def _plain(s: str) -> str:
    return (s.lower().replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o")
            .replace("ú", "u").strip())


def _noise(line: str) -> bool:
    return not line or line.lower() in NOISE or line.lower().startswith("vidiq badge")


def to_number(text: str, unit: str | None) -> float:
    """'18,4' + 'K' -> 18400.0; '1.234' with no unit -> 1234.0. Spanish: comma is the decimal mark."""
    u = (unit or "").lower()
    if u:
        value = float(text.replace(".", "").replace(",", ".")) if "," in text else float(text)
        return value * (1e6 if u.startswith("m") and u != "mil" else 1e3)
    return float(text.replace(".", "").replace(",", "."))


def _duration(text: str) -> int | None:
    m = DUR_RE.match(text)
    if not m:
        return None
    h, mi, s = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
    return h * 3600 + mi * 60 + s


def _age_days(text: str) -> float | None:
    m = AGE_RE.match(text)
    if not m:
        return None
    n = 1 if m.group(1).lower() in ("un", "una") else int(m.group(1))
    return n * AGE_DAYS[m.group(2).lower()]


def _clean(text: str) -> list[str]:
    lines = [html.unescape(x).replace("\u00a0", " ").strip() for x in text.splitlines()]
    return [x for x in lines if not _noise(x)]


def parse(text: str) -> tuple[list[dict], list[str]]:
    """(rows, warnings). Each row keeps Studio's text next to the number read from it."""
    lines = _clean(text)
    heads = [i - 1 for i, x in enumerate(lines) if _plain(x) == ANCHOR and i > 0]
    if not heads:
        raise UserError("No encontré ninguna sección de Investigación (la línea «Analizar vídeos» no aparece). "
                        "Copia la página de YouTube Studio > Investigación con sus títulos de sección")
    rows, warns = [], []
    for n, h in enumerate(heads):
        title = lines[h]
        sec, fmt = SECTIONS.get(_plain(title), (title, "short" if "shorts" in _plain(title) else "video"))
        if _plain(title) not in SECTIONS:
            warns.append(f"Sección que no conozco: «{title}». La leo igual; revisa sus filas")
        start, end = h + 2, (heads[n + 1] if n + 1 < len(heads) else len(lines))
        block = lines[start:end]
        prev_end, pos = -1, 0
        for i, x in enumerate(block):
            sm = SUBS_RE.match(x)
            if not sm:
                continue
            if i - 2 <= prev_end:
                warns.append(f"{title}: «{x}» sin título y canal arriba; la salto")
                continue
            channel, vtitle = block[i - 1], block[i - 2]
            dur = block[i - 3] if i - 3 > prev_end and _duration(block[i - 3]) is not None else ""
            extra = (i - 3 if dur else i - 2) - prev_end - 1
            if extra > 0:
                warns.append(f"{title}: {extra} línea(s) sin reconocer antes de «{vtitle}»")
            j, mult = i + 1, ""
            if j < len(block) and MULT_RE.match(block[j]):
                mm = MULT_RE.match(block[j])
                mult = f"{'>' if mm.group(1) else ''}{mm.group(2)}x"
                j += 1
            vm = VIEWS_RE.match(block[j]) if j < len(block) else None
            if not vm:
                warns.append(f"{title}: «{vtitle}» sin línea de visualizaciones; la salto")
                prev_end = i
                continue
            age = block[j + 1] if j + 1 < len(block) and AGE_RE.match(block[j + 1]) else ""
            prev_end = j + 1 if age else j
            pos += 1
            subs = to_number(sm.group(1), sm.group(2))
            views = to_number(vm.group(1), vm.group(2))
            rows.append({
                "seccion": sec, "formato": fmt, "seccion_texto": title, "posicion": pos,
                "title": vtitle, "channel": channel, "duracion": dur,
                "duracion_s": _duration(dur) if dur else None,
                "suscriptores_texto": x, "suscriptores_aprox": subs,
                "veces_habitual_studio": mult, "vistas_texto": block[j], "vistas_aprox": views,
                "vistas_por_suscriptor": round(views / subs, 2) if subs else None,
                "antiguedad_texto": age, "antiguedad_dias": _age_days(age) if age else None,
            })
        if prev_end < len(block) - 1:
            left = len(block) - 1 - prev_end
            warns.append(f"{title}: {left} línea(s) al final sin reconocer")
    return rows, warns


def enrich(rows: list[dict], copied: date, type_verdict=None) -> list[dict]:
    """Adds the copy date, an approximate publish date and the verdict of the title's type."""
    for r in rows:
        r["fecha_copia"] = copied.isoformat()
        d = r.get("antiguedad_dias")
        r["publicado_aprox"] = (copied - timedelta(days=round(d))).isoformat() if d is not None else ""
        v = type_verdict(r["title"]) if type_verdict else ""
        r["tipo_por_titulo"] = v
        r["kind"] = "evergreen" if v.startswith("candidato evergreen") else ("trend" if v.startswith("tendencia") else "")
    return rows


def write_csv(rows: list[dict], path: Path, source: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([
                r["fecha_copia"], r["seccion"], r["formato"], r["posicion"], r["title"], r["channel"], r["duracion"],
                "" if r["duracion_s"] is None else r["duracion_s"], r["suscriptores_texto"],
                f"{r['suscriptores_aprox']:.0f}", r["veces_habitual_studio"], r["vistas_texto"],
                f"{r['vistas_aprox']:.0f}", "" if r["vistas_por_suscriptor"] is None else f"{r['vistas_por_suscriptor']:g}",
                r["antiguedad_texto"], r["publicado_aprox"], r["tipo_por_titulo"], r["kind"],
                f"{r['vistas_aprox']:.0f}", f"vistas redondeadas por Studio, copia del {r['fecha_copia']}", "", source])


def free_path(folder: Path, stem: str, ext: str) -> Path:
    """Never overwrite an earlier copy: the second one of a day gets -2, then -3…"""
    p, n = folder / f"{stem}{ext}", 2
    while p.exists():
        p, n = folder / f"{stem}-{n}{ext}", n + 1
    return p


def _short(text: str) -> str:
    """'1,18 M de suscriptores' -> '1,18 M': the figure as Studio showed it."""
    return re.sub(r"\s*(de\s+)?(visualizaci\w+|suscriptor\w*)$", "", text)


def to_markdown(rows: list[dict], warns: list[str], source: str, copied: date, top: int = 10) -> str:
    out = [f"# Investigación de YouTube Studio, copia del {copied.isoformat()}", "",
           "Lo que copiaste de YouTube Studio > Investigación, leído tal cual. Las vistas y los suscriptores "
           "están redondeados por Studio («18,4 K»), así que los números de aquí son aproximados. "
           "«Veces lo habitual» es la cifra de Studio: compara el video con lo normal de su canal y su fórmula "
           "no es pública. «Vistas por suscriptor» es una cuenta nuestra: vistas ÷ suscriptores.", ""]
    order = list(dict.fromkeys(r["seccion_texto"] for r in rows))
    out += ["## Lo que hay en la copia", "", "| Sección | Videos | Con «veces lo habitual» | Con antigüedad |",
            "|---|---:|---:|---:|"]
    for s in order:
        rs = [r for r in rows if r["seccion_texto"] == s]
        out.append(f"| {s} | {len(rs)} | {sum(1 for r in rs if r['veces_habitual_studio'])} | "
                   f"{sum(1 for r in rs if r['antiguedad_texto'])} |")
    merged: dict[tuple[str, str], dict] = {}
    for r in rows:     # a video in two sections is one video: one line, both sections named
        m = merged.setdefault((r["title"], r["channel"]), {**r, "secciones": []})
        if r["seccion_texto"] not in m["secciones"]:
            m["secciones"].append(r["seccion_texto"])
    uniq = merged
    out += ["", f"{len(rows)} filas, {len(uniq)} videos distintos (un video puede salir en dos secciones).", ""]

    def table(title, rs, key):
        if not rs:
            return
        nonlocal out
        out += [f"## {title}", "", "| # | Video | Canal | Sección | Vistas | Suscriptores | Veces lo habitual (Studio) "
                "| Vistas por suscriptor | Antigüedad | Tipo por el título |", "|---:|---|---|---|---:|---:|---:|---:|---|---|"]
        for k, r in enumerate(sorted(rs, key=key, reverse=True)[:top], 1):
            out.append(f"| {k} | {r['title'].replace('|', '/')} | {r['channel'].replace('|', '/')} | {' y '.join(r['secciones'])} "
                       f"| {_short(r['vistas_texto'])} | {_short(r['suscriptores_texto'])} "
                       f"| {r['veces_habitual_studio'] or 'sin dato'} "
                       f"| {'sin dato' if r['vistas_por_suscriptor'] is None else format(r['vistas_por_suscriptor'], 'g')} "
                       f"| {r['antiguedad_texto'] or 'sin dato'} | {r['tipo_por_titulo'] or 'sin dato'} |")
        out.append("")

    def mult_key(r):
        m = r["veces_habitual_studio"]
        return (float(m.strip(">x").replace(",", ".")) + (0.5 if m.startswith(">") else 0)) if m else -1

    table("Más vistas por suscriptor", [r for r in merged.values() if r["vistas_por_suscriptor"] is not None],
          lambda r: r["vistas_por_suscriptor"])
    table("Más veces lo habitual según Studio", [r for r in merged.values() if r["veces_habitual_studio"]], mult_key)
    verdicts = {}
    for m in merged.values():
        v = m["tipo_por_titulo"] or "sin dato"
        verdicts[v] = verdicts.get(v, 0) + 1
    out += ["## Tipo de video por el título", "",
            "Solo el título, con los criterios de `raxcs evergreen`. Sin los datos de cada video en el tiempo, "
            "esto no dice si un video es evergreen: dice si su formato puede serlo.", "",
            "| Veredicto | Videos |", "|---|---:|"]
    out += [f"| {v} | {n} |" for v, n in sorted(verdicts.items(), key=lambda kv: -kv[1])]
    out.append("")
    if warns:
        out += ["## Avisos al leer la copia", ""] + [f"- {w}" for w in warns] + [""]
    out += ["## Fuente", "", f"- YouTube Studio > Investigación, copiado el {copied.isoformat()}: {source}", ""]
    return "\n".join(out)
