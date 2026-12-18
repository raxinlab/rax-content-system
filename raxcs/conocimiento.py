"""Knowledge base: what YouTube has said about its recommendations, and what studies found.

The data lives in `raxcs/saber/youtube.toml`, written and checked by hand. Every entry (`datos`)
points to one source (`fuentes`) with its date, kind of evidence and how directly it transfers to
YouTube. This module never edits that file. It does four things:

1. Loads and checks the file: every entry needs a known source, a claim, a transfer level and a use.
2. Computes the confidence of each entry with one written rule (`confianza`), so it is never typed
   by hand: evidence sets the start (official or peer-reviewed = alta; preprint or company report =
   media), "probable" transfer lowers it one level, "incierta" sets it to baja, and a source older
   than five years lowers it one level, because YouTube's system changes.
3. Watches the official sources (`--revisar-fuentes`): it downloads each official page and the
   YouTube Blog feed, compares them with the last copy it saved in `data/raxcs.db`, and records
   what changed, with the date, as "por revisar". You read the change and edit the file yourself.
4. Picks the entries that apply to one command (`lineas_para`), so brief, publish and evergreen
   can show what is known and where it comes from.

The live system is not public. The entries are principles YouTube stated or researchers measured,
not the current algorithm, and they never become weights or scores: none of the sources gives one.
"""
from __future__ import annotations

import difflib
import hashlib
import html
import re
import sqlite3
import tomllib
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from .errors import UserError

DATA = Path(__file__).resolve().parent / "saber" / "youtube.toml"

TIPOS = ("oficial", "investigación de YouTube", "estudio")
EVIDENCIA = {"oficial": 2, "revisado por pares": 2, "preprint": 1, "informe de empresa": 1}
TRANSFER = ("directa", "probable", "incierta")
NIVELES = ("baja", "media", "alta")
USOS = ("brief", "publish", "evergreen", "investigar", "outliers", "dashboard", "goal")
EDAD_MAX = 5                                   # years; older sources lose one level
REVISAR_DIAS = {"oficial": 180, "otro": 365}   # days after which a source should be read again
MAX_LINEAS = 5                                 # entries shown per command

UA = "raxcs-content-system/0.8 (personal research tool)"

SCHEMA = """
CREATE TABLE IF NOT EXISTS conocimiento_paginas (
    url TEXT PRIMARY KEY, fuente TEXT NOT NULL, hash TEXT NOT NULL, texto TEXT NOT NULL,
    primera_vez TEXT NOT NULL, ultima_vez TEXT NOT NULL, cambio_en TEXT);
CREATE TABLE IF NOT EXISTS conocimiento_feed (
    feed TEXT NOT NULL, guid TEXT NOT NULL, titulo TEXT, enlace TEXT, fecha TEXT, visto_en TEXT NOT NULL,
    PRIMARY KEY (feed, guid));
CREATE TABLE IF NOT EXISTS conocimiento_cambios (
    id INTEGER PRIMARY KEY, fuente TEXT NOT NULL, tipo TEXT NOT NULL, detectado TEXT NOT NULL,
    detalle TEXT NOT NULL, diff TEXT, estado TEXT NOT NULL DEFAULT 'por revisar', revisado_en TEXT, nota TEXT);
CREATE TABLE IF NOT EXISTS conocimiento_revisiones (
    fuente TEXT NOT NULL, fecha TEXT NOT NULL, nota TEXT);
"""


# ---------- loading and checking ----------

def load(path: str | Path | None = None) -> dict:
    p = Path(path) if path else DATA
    try:
        with open(p, "rb") as fh:
            raw = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise UserError(f"No pude leer la base de conocimiento {p}: {exc}") from exc
    kb = {"version": raw.get("version", "sin dato"), "path": str(p),
          "fuentes": {f["id"]: f for f in raw.get("fuentes", [])},
          "feeds": {f["id"]: f for f in raw.get("feeds", [])},
          "datos": raw.get("datos", [])}
    problems = validate(kb)
    if problems:
        raise UserError(f"{p}: " + "; ".join(problems))
    return kb


def _fecha_ok(s: str) -> bool:
    return s == "sin fecha" or bool(re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", s or ""))


def validate(kb: dict) -> list[str]:
    errs = []
    for fid, f in kb["fuentes"].items():
        for k in ("titulo", "url", "fecha", "evidencia", "tipo", "plataforma", "revisado"):
            if not str(f.get(k, "")).strip():
                errs.append(f"la fuente {fid} no tiene {k}")
        if f.get("tipo") not in TIPOS:
            errs.append(f"la fuente {fid} tiene tipo {f.get('tipo')!r}; usa uno de {list(TIPOS)}")
        if f.get("evidencia") not in EVIDENCIA:
            errs.append(f"la fuente {fid} tiene evidencia {f.get('evidencia')!r}; usa una de {list(EVIDENCIA)}")
        if f.get("tipo") == "oficial" and f.get("plataforma") != "youtube":
            errs.append(f"la fuente oficial {fid} no es de YouTube: las oficiales son solo de YouTube por ahora")
        if not str(f.get("url", "")).startswith("https://"):
            errs.append(f"la fuente {fid} necesita una url https")
        if not _fecha_ok(str(f.get("fecha", ""))) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(f.get("revisado", ""))):
            errs.append(f"la fuente {fid} tiene una fecha que no es AAAA-MM-DD")
    seen = set()
    for d in kb["datos"]:
        did = d.get("id", "?")
        if did in seen:
            errs.append(f"el dato {did} está repetido")
        seen.add(did)
        if d.get("fuente") not in kb["fuentes"]:
            errs.append(f"el dato {did} apunta a una fuente que no existe: {d.get('fuente')}")
        for k in ("afirmacion", "uso", "limites"):
            if not str(d.get(k, "")).strip():
                errs.append(f"el dato {did} no tiene {k}")
        if d.get("transferencia") not in TRANSFER:
            errs.append(f"el dato {did} tiene transferencia {d.get('transferencia')!r}; usa una de {list(TRANSFER)}")
        bad = [u for u in d.get("aplica", []) if u not in USOS]
        if bad:
            errs.append(f"el dato {did} aplica a algo desconocido: {bad}")
        if len(d.get("cita", "").split()) > 15:
            errs.append(f"la cita del dato {did} pasa de 15 palabras: resume en vez de copiar")
        f = kb["fuentes"].get(d.get("fuente"), {})
        if d.get("cuando") not in (None, "trend", "evergreen"):
            errs.append(f"el dato {did} tiene cuando {d.get('cuando')!r}; usa trend o evergreen")
        if f.get("plataforma") not in (None, "youtube") and d.get("transferencia") == "directa":
            errs.append(f"el dato {did} es de {f.get('plataforma')}: no puede transferirse de forma directa a YouTube")
    ids = {d.get("id") for d in kb["datos"]}
    for d in kb["datos"]:
        for t in d.get("tension", []):
            if t.get("con") not in ids:
                errs.append(f"el dato {d.get('id')} tiene tensión con un dato que no existe: {t.get('con')}")
    for fid, f in kb["feeds"].items():
        if not str(f.get("url", "")).startswith("https://"):
            errs.append(f"el feed {fid} necesita una url https")
    return errs


# ---------- confidence and age ----------

def _date(s: str) -> datetime | None:
    if not s or s == "sin fecha":
        return None
    parts = [int(x) for x in s.split("-")] + [1]
    return datetime(parts[0], parts[1], parts[2], tzinfo=timezone.utc)


def edad_anos(fuente: dict, hoy: datetime) -> float | None:
    d = _date(fuente.get("fecha", ""))
    return None if d is None else (hoy - d).days / 365.25


def confianza(dato: dict, fuente: dict, hoy: datetime) -> tuple[str, list[str]]:
    """(nivel, razones). The rule is the one in the module docstring and in the tutorial."""
    ev = fuente["evidencia"]
    lvl = EVIDENCIA[ev]
    why = [ev]
    tr = dato["transferencia"]
    if tr == "probable":
        lvl -= 1
        why.append("transferencia probable a YouTube")
    elif tr == "incierta":
        lvl = 0
        why.append(f"de {fuente['plataforma']}, transferencia incierta a YouTube")
    age = edad_anos(fuente, hoy)
    if age is not None and age > EDAD_MAX:
        lvl -= 1
        why.append(f"de hace más de {EDAD_MAX} años ({fuente['fecha'][:4]})")
    elif age is None:
        why.append("la página no tiene fecha")
    return NIVELES[max(lvl, 0)], why


def revisiones(con: sqlite3.Connection | None) -> dict[str, str]:
    """Last date you marked each source as reviewed (raxcs conocimiento --marcar-revisado)."""
    if con is None:
        return {}
    con.executescript(SCHEMA)
    return {r[0]: r[1] for r in con.execute("SELECT fuente, MAX(fecha) FROM conocimiento_revisiones GROUP BY fuente")}


def por_revisar(kb: dict, hoy: datetime, revisadas: dict[str, str]) -> list[tuple[str, int]]:
    """Sources not read for longer than REVISAR_DIAS: (id, days since last reading)."""
    out = []
    for fid, f in list(kb["fuentes"].items()) + list(kb["feeds"].items()):
        last = max(f["revisado"], revisadas.get(fid, ""))
        days = (hoy - _date(last[:10])).days
        limit = REVISAR_DIAS["oficial" if f.get("tipo", "oficial") == "oficial" else "otro"]
        if days > limit:
            out.append((fid, days))
    return out


# ---------- filtering and lines for other commands ----------

def _plain(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def filtrar(kb: dict, tema: str | None = None, aplica: str | None = None, plataforma: str | None = None,
            tipo: str | None = None) -> list[dict]:
    out = []
    for d in kb["datos"]:
        f = kb["fuentes"][d["fuente"]]
        if tema and _plain(tema) not in _plain(" ".join([d["id"], d["afirmacion"], d["uso"], f["titulo"]])):
            continue
        if aplica and aplica not in d.get("aplica", []):
            continue
        if plataforma and f["plataforma"] != plataforma:
            continue
        if tipo and f["tipo"] != tipo:
            continue
        out.append(d)
    return out


def cita_corta(f: dict) -> str:
    year = f["fecha"][:4] if f["fecha"] != "sin fecha" else "sin fecha"
    who = f["autores"][0].split(" (")[0] if f.get("autores") else f.get("publicado_en", "")
    if f["tipo"] == "oficial":
        who = f["publicado_en"]
    elif len(f.get("autores", [])) == 2:
        who = who.split()[-1] + " y " + f["autores"][1].split()[-1]
    elif len(f.get("autores", [])) > 2:
        who = who.split()[-1] + " y otros"
    else:
        who = who.split()[-1]
    return f"{who}, {year}"


def lineas_para(kb: dict, uso: str, hoy: datetime, tipo_video: str | None = None) -> list[str]:
    """Markdown lines for one command: entries that apply to it, transfer to YouTube directly and have
    alta or media confidence; alta first, then the file's order; at most MAX_LINEAS."""
    rows = []
    for i, d in enumerate(kb["datos"]):
        if uso not in d.get("aplica", []) or d["transferencia"] != "directa":
            continue
        if d.get("cuando") and tipo_video and d["cuando"] != tipo_video:
            continue
        f = kb["fuentes"][d["fuente"]]
        lvl, _ = confianza(d, f, hoy)
        if lvl == "baja":
            continue
        rows.append((-NIVELES.index(lvl), i, d, f, lvl))
    rows.sort(key=lambda r: (r[0], r[1]))
    lines = [f"- {d['afirmacion']} _({lvl}; [{cita_corta(f)}]({f['url']}))_" for _, _, d, f, lvl in rows[:MAX_LINEAS]]
    if len(rows) > MAX_LINEAS:
        lines.append(f"- … y {len(rows) - MAX_LINEAS} más: `raxcs conocimiento --aplica {uso}`")
    return lines


def seccion(kb: dict, uso: str, hoy: datetime, titulo: str, tipo_video: str | None = None) -> list[str]:
    lines = lineas_para(kb, uso, hoy, tipo_video)
    if not lines:
        return []
    return [f"## {titulo}", "",
            "Lo que YouTube publicó o se midió en estudios, con su fuente. El sistema vivo de YouTube no es público: "
            "son principios, no el algoritmo de hoy.", ""] + lines + [""]


# ---------- watching the official sources ----------

_DROP = re.compile(r"<(script|style|noscript|svg|template)\b.*?</\1\s*>", re.S | re.I)
_BLOCK = re.compile(r"<\s*(/?)(p|li|h[1-6]|br|div|tr|section|article|header|footer|ul|ol|table|blockquote)\b[^>]*>", re.I)


def texto_de_pagina(body: bytes | str) -> list[str]:
    """Readable paragraphs of an HTML page: scripts and styles out, one line per block, spaces collapsed."""
    s = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    s = _DROP.sub(" ", s)
    s = _BLOCK.sub("\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    out = []
    for line in s.split("\n"):
        line = re.sub(r"\s+", " ", line).strip()
        if len(line) >= 3:
            out.append(line)
    return out


def leer_feed(body: bytes | str) -> list[dict]:
    """Items of an RSS 2.0 or Atom feed: guid, title, link, date (AAAA-MM-DD or empty)."""
    try:
        root = ET.fromstring(body.encode() if isinstance(body, str) else body)
    except ET.ParseError as exc:
        raise UserError(f"El feed no es XML válido: {exc}") from exc
    items = []
    for it in root.iter("item"):
        link = (it.findtext("link") or "").strip()
        date = ""
        if it.findtext("pubDate"):
            try:
                date = parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
            except (TypeError, ValueError):
                date = ""
        items.append({"guid": (it.findtext("guid") or link).strip(), "titulo": (it.findtext("title") or "").strip(),
                      "enlace": link, "fecha": date})
    atom = "{http://www.w3.org/2005/Atom}"
    for it in root.iter(f"{atom}entry"):
        ln = it.find(f"{atom}link")
        link = ln.get("href", "") if ln is not None else ""
        items.append({"guid": (it.findtext(f"{atom}id") or link).strip(), "titulo": (it.findtext(f"{atom}title") or "").strip(),
                      "enlace": link, "fecha": (it.findtext(f"{atom}updated") or it.findtext(f"{atom}published") or "")[:10]})
    return items


def descargar(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def _n(k: int, one: str, many: str) -> str:
    return f"{k} {one if k == 1 else many}"


def _hash(paras: list[str]) -> str:
    return hashlib.sha256("\n".join(paras).encode()).hexdigest()


def revisar_fuentes(con: sqlite3.Connection, kb: dict, getter, now: str) -> list[dict]:
    """Compares each watched page and feed with the copy saved last time. Returns one result per source:
    {fuente, url, estado, detalle}. estado is linea_base | sin_cambios | cambio | sin_dato."""
    con.executescript(SCHEMA)
    results = []
    for fid, f in kb["fuentes"].items():
        if not f.get("vigilar"):
            continue
        url = f["url"]
        try:
            paras = texto_de_pagina(getter(url))
        except Exception as exc:  # network, file or HTTP error: nothing is guessed, the source stays unchecked
            results.append({"fuente": fid, "url": url, "estado": "sin_dato", "detalle": f"no se pudo leer ({exc})"})
            continue
        h = _hash(paras)
        row = con.execute("SELECT hash, texto, primera_vez, cambio_en FROM conocimiento_paginas WHERE url=?", (url,)).fetchone()
        if row is None:
            con.execute("INSERT INTO conocimiento_paginas(url, fuente, hash, texto, primera_vez, ultima_vez) VALUES(?,?,?,?,?,?)",
                        (url, fid, h, "\n".join(paras), now, now))
            results.append({"fuente": fid, "url": url, "estado": "linea_base",
                            "detalle": f"copia guardada para comparar la próxima vez ({len(paras)} párrafos)"})
        elif row[0] == h:
            con.execute("UPDATE conocimiento_paginas SET ultima_vez=? WHERE url=?", (now, url))
            results.append({"fuente": fid, "url": url, "estado": "sin_cambios",
                            "detalle": f"igual que la copia del {(row[3] or row[2])[:10]}"})
        else:
            old = row[1].split("\n")
            diff = [ln for ln in difflib.unified_diff(old, paras, lineterm="", n=0)
                    if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
            added = sum(ln.startswith("+") for ln in diff)
            removed = sum(ln.startswith("-") for ln in diff)
            detalle = (f"{_n(added, 'párrafo nuevo o cambiado', 'párrafos nuevos o cambiados')} y "
                       f"{_n(removed, 'quitado', 'quitados')} desde la copia del {(row[3] or row[2])[:10]}")
            con.execute("INSERT INTO conocimiento_cambios(fuente, tipo, detectado, detalle, diff) VALUES(?,?,?,?,?)",
                        (fid, "página", now, detalle, "\n".join(diff[:60])))
            con.execute("UPDATE conocimiento_paginas SET hash=?, texto=?, ultima_vez=?, cambio_en=? WHERE url=?",
                        (h, "\n".join(paras), now, now, url))
            results.append({"fuente": fid, "url": url, "estado": "cambio", "detalle": detalle})
    for fid, f in kb["feeds"].items():
        url = f["url"]
        try:
            items = leer_feed(getter(url))
        except Exception as exc:
            results.append({"fuente": fid, "url": url, "estado": "sin_dato", "detalle": f"no se pudo leer ({exc})"})
            continue
        known = {r[0] for r in con.execute("SELECT guid FROM conocimiento_feed WHERE feed=?", (fid,))}
        new = [it for it in items if it["guid"] and it["guid"] not in known]
        con.executemany("INSERT OR IGNORE INTO conocimiento_feed(feed, guid, titulo, enlace, fecha, visto_en) VALUES(?,?,?,?,?,?)",
                        [(fid, it["guid"], it["titulo"], it["enlace"], it["fecha"], now) for it in new])
        if not known:
            results.append({"fuente": fid, "url": url, "estado": "linea_base",
                            "detalle": f"{len(new)} entradas guardadas; desde la próxima vez se avisa de las nuevas"})
            continue
        words = [w.lower() for w in f.get("palabras", [])]
        hits = [it for it in new if any(w in it["titulo"].lower() for w in words)]
        for it in hits:
            con.execute("INSERT INTO conocimiento_cambios(fuente, tipo, detectado, detalle) VALUES(?,?,?,?)",
                        (fid, "entrada nueva", now, f"{it['fecha'] or 'sin fecha'} · {it['titulo']} · {it['enlace']}"))
        estado = "cambio" if hits else "sin_cambios"
        results.append({"fuente": fid, "url": url, "estado": estado,
                        "detalle": f"{_n(len(new), 'entrada nueva', 'entradas nuevas')}, {len(hits)} sobre temas de la base"})
    con.commit()
    return results


def pendientes(con: sqlite3.Connection) -> list[sqlite3.Row]:
    con.executescript(SCHEMA)
    return con.execute("SELECT id, fuente, tipo, detectado, detalle, diff FROM conocimiento_cambios "
                       "WHERE estado='por revisar' ORDER BY id").fetchall()


def marcar_revisado(con: sqlite3.Connection, kb: dict, fuente: str, now: str, nota: str | None = None) -> int:
    """Records that you read the source again today and closes its pending changes. Returns how many."""
    if fuente not in kb["fuentes"] and fuente not in kb["feeds"]:
        ids = ", ".join(list(kb["fuentes"]) + list(kb["feeds"]))
        raise UserError(f"No hay una fuente llamada {fuente}. Fuentes: {ids}")
    con.executescript(SCHEMA)
    con.execute("INSERT INTO conocimiento_revisiones(fuente, fecha, nota) VALUES(?,?,?)", (fuente, now[:10], nota))
    n = con.execute("UPDATE conocimiento_cambios SET estado='revisado', revisado_en=?, nota=? "
                    "WHERE fuente=? AND estado='por revisar'", (now, nota, fuente)).rowcount
    con.commit()
    return n


# ---------- the full page ----------

def _e(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def to_markdown(kb: dict, hoy: datetime, revisadas: dict[str, str], cambios: list) -> str:
    L = [f"# Base de conocimiento: cómo recomienda YouTube (versión {kb['version']})", "",
         "**Léelo así.** El sistema de recomendaciones de YouTube no es público. Aquí hay principios que YouTube "
         "declaró y resultados de estudios publicados, cada uno con su fuente y su fecha. Los papers de YouTube tienen "
         "años: describen cómo era el sistema entonces. Los estudios de otras plataformas no son hechos de YouTube.", "",
         "**Confianza.** Empieza en alta si la fuente es oficial o revisada por pares, y en media si es un preprint o un "
         "informe de empresa. Baja un nivel si se transfiere a YouTube solo de forma probable, queda en baja si la "
         f"transferencia es incierta, y baja un nivel si la fuente tiene más de {EDAD_MAX} años.", ""]
    stale = por_revisar(kb, hoy, revisadas)
    L += ["## Pendiente", ""]
    L += [f"- Cambio en {c['fuente']} ({c['tipo']}, {c['detectado'][:10]}): {_e(c['detalle'])}" for c in cambios] \
        or ["- Ningún cambio de fuentes por revisar."]
    L += [f"- Leer de nuevo {fid}: hace {days} días" for fid, days in stale] \
        or [f"- Ninguna fuente pasa de {REVISAR_DIAS['oficial']} días (oficiales) o {REVISAR_DIAS['otro']} (otras) sin leerse."]
    for c in cambios:
        if c["diff"]:
            L += ["", f"### Qué cambió en {c['fuente']} ({c['detectado'][:10]})", "",
                  "Líneas con + son nuevas o cambiadas; con -, quitadas. Léelas en la página y, si algo cambia un dato, "
                  "edita raxcs/saber/youtube.toml. Después: `raxcs conocimiento --marcar-revisado "
                  f"{c['fuente']} --nota \"qué hiciste\"`.", "", "```diff", c["diff"], "```"]
    L += ["", "## Datos", "", "| Dato | Plataforma | Transferencia | Confianza | Fuente | Se usa en |", "|---|---|---|---|---|---|"]
    for d in kb["datos"]:
        f = kb["fuentes"][d["fuente"]]
        lvl, why = confianza(d, f, hoy)
        L.append(f"| **{d['id']}**: {_e(d['afirmacion'])}{' «' + _e(d['cita']) + '»' if d.get('cita') else ''} "
                 f"| {f['plataforma']} | {d['transferencia']} | {lvl} ({_e(', '.join(why))}) "
                 f"| [{_e(cita_corta(f))}]({f['url']}) | {', '.join(d.get('aplica', [])) or 'solo contexto'}: {_e(d['uso'])} "
                 f"Límites: {_e(d['limites'])} |")
    tens = [(d, t) for d in kb["datos"] for t in d.get("tension", [])]
    L += ["", "## Tensiones entre fuentes", "",
          "No se elige un lado: se muestran juntas para que las leas.", ""]
    L += [f"- **{d['id']}** y **{t['con']}**: {t['nota']}" for d, t in tens] or ["- Ninguna."]
    L += ["", "## Dónde se usa y dónde no", "",
          "| Comando | Qué hace con la base |", "|---|---|",
          "| brief | Añade a brief.md una sección con lo que aplica al guion |",
          "| publish | Añade al paquete de subida lo que aplica y avisa de títulos en mayúsculas |",
          "| evergreen | Añade a evergreen.md en qué se apoyan los criterios |",
          "| investigar, outliers, dashboard, goal | Nada: no cambia ningún número. Los datos que los nombran explican "
          "por qué esos cálculos son así. Ninguna fuente da un peso o una fórmula, y convertirlos en puntajes sería "
          "inventar números. |", "",
          "## Fuentes", ""]
    for fid, f in kb["fuentes"].items():
        doi = f" DOI [{f['doi']}](https://doi.org/{f['doi']})." if f.get("doi") else ""
        L.append(f"- **{fid}** (tipo {f['tipo']} · {f['plataforma']} · evidencia: {f['evidencia']}): {', '.join(f.get('autores', []))}. "
                 f"«{f['titulo']}». {f['publicado_en']}, {f['fecha']}. [{f['url']}]({f['url']}).{doi} "
                 f"Diseño: {f['diseno']}. Muestra: {f['muestra']}. Licencia: {f['licencia']}. "
                 f"Leída el {max(f['revisado'], revisadas.get(fid, ''))}.")
    for fid, f in kb["feeds"].items():
        L.append(f"- **{fid}** (feed vigilado): {f['titulo']}, [{f['url']}]({f['url']}). Palabras que marcan una "
                 f"entrada para revisar: {', '.join(f.get('palabras', []))}.")
    return "\n".join(L) + "\n"


def resumen(kb: dict, hoy: datetime) -> dict:
    lv = {n: 0 for n in NIVELES}
    plat: dict[str, int] = {}
    for d in kb["datos"]:
        f = kb["fuentes"][d["fuente"]]
        lv[confianza(d, f, hoy)[0]] += 1
        plat[f["plataforma"]] = plat.get(f["plataforma"], 0) + 1
    return {"niveles": lv, "plataformas": plat}
