"""raxcs audiencia: a profile of your audience built only from what YouTube Studio measured.

Studio gives distributions (countries, ages, devices), not a person. So the profile keeps those
distributions and their top items, each with its source and date. The summary sentence uses only
measured fields. Your own guesses stay marked as assumptions and are checked against the data.
Nothing here is about one viewer: Studio only gives totals. Design: docs/diseno/0.11.0.md, part B.

    1. Studio exports (Analytics > Advanced mode > Export > CSV)   (load_export)
    2. Audience tab cards you copy by hand                          (load_tarjetas)
    3. Your viewers' searches from Studio > Investigación          (research.load_audience)
    4. Dated readings in data/raxcs.db, compared with the last one  (guardar, leer)
    5. Your assumptions checked against the top measured item      (contrastar)
"""
from __future__ import annotations

import csv
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from .errors import UserError

# Studio's column names change with its language. Check them against your first real export and add
# any label that is missing (lowercase, without accents).
CAMPOS = {
    "paises": ["geography", "ubicacion geografica", "geografia", "pais", "country"],
    "edad": ["viewer age", "edad del espectador", "edad del usuario", "edad"],
    "genero": ["viewer gender", "genero del espectador", "genero del usuario", "genero"],
    "dispositivo": ["device type", "tipo de dispositivo"],
    "suscripcion": ["subscription status", "estado de la suscripcion", "estado de suscripcion"],
    "trafico": ["traffic source", "fuente de trafico", "fuentes de trafico"],
    "busquedas_youtube": ["search term", "termino de busqueda", "youtube search term", "busqueda de youtube"],
    "subtitulos": ["subtitles/cc", "subtitulos/cc", "subtitulos"],
}
NOMBRES = {"paises": "Países", "edad": "Edad", "genero": "Género", "dispositivo": "Dispositivo",
           "suscripcion": "Suscritos o no", "trafico": "De dónde llegan", "busquedas_youtube": "Búsquedas en YouTube que los trajeron",
           "subtitulos": "Subtítulos", "busquedas_studio": "Lo que busca tu audiencia (Studio > Investigación)",
           "canales": "Canales que ve tu audiencia", "contenido": "Contenido que ve tu audiencia",
           "formatos": "Formatos que ve tu audiencia (largo, Shorts, en vivo)", "horario": "Cuándo está en YouTube"}
# share metrics first: they are already what the profile shows
METRICAS = [("parte", ["views (%)", "visualizaciones (%)", "vistas (%)"]),
            ("vistas", ["views", "visualizaciones", "vistas"]),
            ("horas", ["watch time (hours)", "tiempo de visualizacion (horas)", "tiempo de reproduccion (horas)"])]
TARJETAS = ("canales", "contenido", "formatos", "horario")
MEDIDOS = ("paises", "edad", "genero", "dispositivo", "suscripcion", "trafico", "busquedas_youtube", "subtitulos")


def validate(cfg: dict) -> list[str]:
    sup = cfg.get("audiencia", {}).get("supuestos", {})
    if not isinstance(sup, dict):
        return ["audiencia.supuestos debe ser una tabla: campo = \"valor\""]
    return [f"audiencia.supuestos.{k}: '{k}' no es un campo medido ({', '.join(MEDIDOS)})" for k in sup if k not in MEDIDOS]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _num(v: str | None) -> float | None:
    if v is None:
        return None
    v = v.strip().replace("%", "").replace("\u00a0", "").replace(" ", "")
    if v in ("", "-", "—"):
        return None
    if "," in v and "." not in v:   # 12,5 (Spanish decimal) or 1,234 (thousands)
        v = v.replace(",", ".") if len(v.split(",")[-1]) != 3 else v.replace(",", "")
    try:
        return float(v.replace(",", ""))
    except ValueError:
        return None


def _mtime(p: Path) -> str:
    return datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).date().isoformat()


# ---------- 1. Studio exports ----------

def load_export(path: str | Path, fecha: str | None = None) -> dict:
    """One CSV from Studio's Advanced mode: the field it is about, the metric used and each row's share."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe la exportación {p}")
    with open(p, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        raise UserError(f"{p.name} está vacío")
    header = [norm(h) for h in rows[0]]
    campo, col = None, None
    for name, aliases in CAMPOS.items():
        hit = next((i for i, h in enumerate(header) if h in aliases), None)
        if hit is not None:
            campo, col = name, hit
            break
    if campo is None:
        raise UserError(f"No sé de qué trata {p.name}: sus columnas son {', '.join(rows[0])}. "
                        "Exporta desde Analytics > Modo avanzado una de: país, edad, género, dispositivo, suscripción, "
                        "fuente de tráfico o término de búsqueda (o agrega el nombre de la columna a CAMPOS en audiencia.py)")
    metrica, mcol = None, None
    for name, aliases in METRICAS:
        hit = next((i for i, h in enumerate(header) if h in aliases), None)
        if hit is not None:
            metrica, mcol = name, hit
            break
    if metrica is None:
        raise UserError(f"{p.name} no trae vistas, % de vistas ni tiempo de visualización")
    filas = []
    for r in rows[1:]:
        if len(r) <= max(col, mcol) or not r[col].strip() or norm(r[col]) == "total":
            continue   # Studio adds a Total row
        val = _num(r[mcol])
        if val is not None:
            filas.append([r[col].strip(), val])
    if not filas:
        raise UserError(f"{p.name} no tiene filas con datos (Studio a veces oculta la audiencia de canales chicos)")
    total = sum(v for _, v in filas)
    for f in filas:
        f.append(f[1] / 100 if metrica == "parte" else (f[1] / total if total else None))
    filas.sort(key=lambda f: -(f[2] or 0))
    return {"campo": campo, "metrica": metrica, "filas": [tuple(f) for f in filas],
            "fuente": f"Studio, exportación {p.name}", "fecha": fecha or _mtime(p), "tipo": "medido"}


# ---------- 2-3. cards and searches ----------

def load_tarjetas(path: str | Path, fecha: str | None = None) -> list[dict]:
    """CSV you write from the Audience tab: tarjeta (canales, contenido, formatos, horario), elemento,
    and optional valor (a % for formatos) and fecha."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo de tarjetas {p}")
    with open(p, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or not {"tarjeta", "elemento"} <= {norm(f) for f in reader.fieldnames}:
            raise UserError(f"{p.name} necesita las columnas tarjeta y elemento (y opcionales valor y fecha)")
        por: dict[str, list] = {}
        for n, row in enumerate(reader, start=2):
            row = {norm(k): (v or "").strip() for k, v in row.items() if k}
            t = norm(row.get("tarjeta", ""))
            if not row.get("elemento"):
                continue
            if t not in TARJETAS:
                raise UserError(f"{p.name}, línea {n}: tarjeta '{row.get('tarjeta')}' no es una de {', '.join(TARJETAS)}")
            val = _num(row.get("valor"))
            por.setdefault(t, []).append((row["elemento"], val, val / 100 if val is not None else None, row.get("fecha")))
    out = []
    for t, filas in por.items():
        f = next((x[3] for x in filas if x[3]), None) or fecha or _mtime(p)
        out.append({"campo": t, "metrica": "parte" if any(x[1] is not None for x in filas) else "lista",
                    "filas": [x[:3] for x in filas], "fuente": f"Studio > Audiencia, copiado a mano: {p.name}",
                    "fecha": f, "tipo": "copiado"})
    return out


def from_busquedas(rows: list[dict], fecha: str | None = None) -> dict:
    """The rows of research.load_audience(): Studio > Investigación > your viewers' searches."""
    return {"campo": "busquedas_studio", "metrica": "lista", "filas": [(r["term"], None, None) for r in rows],
            "fuente": rows[0]["source"] if rows else "Studio", "fecha": fecha or (rows[0]["fetched_at"][:10] if rows else ""),
            "tipo": "copiado"}


# ---------- 4. dated readings ----------

def _schema(con) -> None:
    con.execute("CREATE TABLE IF NOT EXISTS audiencia_lecturas (leido TEXT NOT NULL, campo TEXT NOT NULL, "
                "posicion INTEGER, elemento TEXT NOT NULL, valor REAL, parte REAL, metrica TEXT, fuente TEXT, tipo TEXT, "
                "PRIMARY KEY (leido, campo, elemento))")


def guardar(con, bloques: list[dict]) -> int:
    """A reading of the same field on the same date replaces the earlier one."""
    _schema(con)
    n = 0
    for b in bloques:
        con.execute("DELETE FROM audiencia_lecturas WHERE leido = ? AND campo = ?", (b["fecha"], b["campo"]))
        for i, (el, val, parte) in enumerate(b["filas"]):
            con.execute("INSERT OR REPLACE INTO audiencia_lecturas VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (b["fecha"], b["campo"], i, el, val, parte, b["metrica"], b["fuente"], b["tipo"]))
            n += 1
    con.commit()
    return n


def leer(con) -> dict[str, dict]:
    """For each field, its newest reading and the one before it (for the change)."""
    _schema(con)
    out = {}
    for (campo,) in con.execute("SELECT DISTINCT campo FROM audiencia_lecturas"):
        fechas = [r[0] for r in con.execute(
            "SELECT DISTINCT leido FROM audiencia_lecturas WHERE campo = ? ORDER BY leido DESC LIMIT 2", (campo,))]

        def block(f):
            rows = con.execute("SELECT elemento, valor, parte, metrica, fuente, tipo FROM audiencia_lecturas "
                               "WHERE campo = ? AND leido = ? ORDER BY posicion", (campo, f)).fetchall()
            return {"campo": campo, "fecha": f, "filas": [r[:3] for r in rows], "metrica": rows[0][3],
                    "fuente": rows[0][4], "tipo": rows[0][5]}
        out[campo] = {"actual": block(fechas[0]), "antes": block(fechas[1]) if len(fechas) > 1 else None}
    return out


def canales_que_ve(perfil: dict[str, dict]) -> set[str]:
    b = perfil.get("canales")
    return {norm(f[0]) for f in b["actual"]["filas"]} if b else set()


# ---------- 5. assumptions ----------

def contrastar(supuestos: dict[str, str], perfil: dict[str, dict]) -> list[dict]:
    """Each assumption against the top measured item of its field: coincide, no coincide or sin dato."""
    out = []
    for campo, valor in supuestos.items():
        b = perfil.get(campo)
        if not b or not b["actual"]["filas"]:
            out.append({"campo": campo, "supuesto": valor, "medido": None, "veredicto": "sin dato"})
            continue
        top = b["actual"]["filas"][0]
        a, m = norm(valor), norm(top[0])
        ok = bool(a) and (a in m or m in a)
        out.append({"campo": campo, "supuesto": valor, "medido": top, "veredicto": "coincide" if ok else "no coincide"})
    return out


# ---------- report ----------

def _pct(x) -> str:
    return f"{x:.0%}" if x is not None else "sin dato"


def resumen(perfil: dict[str, dict]) -> str:
    """One sentence from measured fields only. Empty when nothing was measured."""
    parts = []
    for campo, plantilla in (("paises", "desde {e}"), ("edad", "de {e}"), ("dispositivo", "en {e}"),
                             ("suscripcion", "{e}")):
        b = perfil.get(campo)
        if b and b["actual"]["tipo"] == "medido" and b["actual"]["filas"] and b["actual"]["filas"][0][2] is not None:
            e, _, parte = b["actual"]["filas"][0]
            parts.append(plantilla.format(e=e) + f" ({_pct(parte)})")
    return ("Medido: la parte más grande de tus vistas viene " + ", ".join(parts) + ".") if parts else ""


def to_markdown(perfil: dict[str, dict], contraste: list[dict], top: int = 8) -> str:
    out = ["# Tu audiencia", "",
           "Distribuciones que midió YouTube Studio, no una persona inventada. Cada parte dice de dónde salió y cuándo.", ""]
    res = resumen(perfil)
    out += [res or "_Todavía no hay campos medidos: exporta desde Studio (capítulo 19)._", ""]
    if contraste:
        out += ["## Tus supuestos contra los datos", "", "| Campo | Tu supuesto | Lo más grande medido | Resultado |", "|---|---|---|---|"]
        for c in contraste:
            med = f"{c['medido'][0]} ({_pct(c['medido'][2])})" if c["medido"] else "sin dato"
            out.append(f"| {NOMBRES.get(c['campo'], c['campo'])} | {c['supuesto']} | {med} | {c['veredicto']} |")
        out.append("")
    orden = [*MEDIDOS, "busquedas_studio", *TARJETAS]
    for campo in sorted(perfil, key=lambda c: orden.index(c) if c in orden else 99):
        b, antes = perfil[campo]["actual"], perfil[campo]["antes"]
        out += [f"## {NOMBRES.get(campo, campo)}", "",
                f"{b['tipo'].capitalize()} · {b['fuente']} · {b['fecha']}", ""]
        if b["metrica"] == "lista":
            out += [f"- {f[0]}" for f in b["filas"][:top]]
        else:
            out += ["| | Parte |", "|---|---|"] + [f"| {f[0]} | {_pct(f[2])} |" for f in b["filas"][:top]]
        if antes and antes["filas"] and b["filas"] and b["metrica"] != "lista":
            prev = {f[0]: f[2] for f in antes["filas"]}
            e, _, parte = b["filas"][0]
            if prev.get(e) is not None and parte is not None:
                out += ["", f"Cambio desde {antes['fecha']}: {e} pasó de {_pct(prev[e])} a {_pct(parte)}."]
        out.append("")
    out += ["## Lo que no se puede ver", "",
            "- Quién es cada espectador: Studio solo da totales, y raxcs no guarda nada de una persona.",
            "- Edad y género salen solo de espectadores con sesión iniciada, y Studio los oculta cuando hay pocos.",
            "- Espectadores menores de 13 años o sin sesión.",
            "- La audiencia de otro canal.",
            "- La hora de publicar no cambia el rendimiento a largo plazo, según YouTube (`hora-de-publicar`, capítulo 15).", ""]
    return "\n".join(out)


def brief_lines(perfil: dict[str, dict]) -> list[str]:
    """A short section for brief.md: only measured fields and the cards, each with its date."""
    if not perfil:
        return []
    out = []
    res = resumen(perfil)
    if res:
        out.append(res)
    disp = perfil.get("dispositivo")
    if disp and disp["actual"]["filas"]:
        e, _, parte = disp["actual"]["filas"][0]
        if parte is not None and parte > 0.5 and any(w in norm(e) for w in ("movil", "mobile", "telefono", "phone")):
            out.append(f"Más de la mitad mira en el teléfono ({_pct(parte)}): que el texto y los detalles (la redstone, "
                       "las fórmulas) se lean en una pantalla chica.")
    for campo in ("busquedas_studio", "contenido"):
        b = perfil.get(campo)
        if b:
            out.append(f"{NOMBRES[campo]} ({b['actual']['fecha']}): " + "; ".join(f[0] for f in b["actual"]["filas"][:5]) + ".")
    return ["## Tu audiencia", ""] + [f"- {x}" for x in out] + [""] if out else []
