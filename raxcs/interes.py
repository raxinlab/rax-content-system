"""Interest measured on YouTube, for terms that Wikipedia does not cover (like "reloj de redstone").

Wikipedia publishes daily page views per article; Minecraft topics have no public daily counter
that raxcs can read. So for each term this module uses the recent search that `raxcs investigar`
already does when YOUTUBE_API_KEY is set (no extra quota):

    vistas al día   for each video of the window: views / days since it came out (at least 1);
                    the median of those. How much people watch the topic right now.
    frente a tus términos
                    that median / the median of all your terms that have one (2 or more terms).
    sugerencias     how many autocomplete suggestions the term has: people search it in more ways.
    tendencia       each run is saved by date (one reading per term and day). With 2 or more earlier
                    readings spread over 14 days or more: today / the median of the earlier ones.
                    1.25 or more: sube; 0.8 or less: baja; in between: estable.

Limits, said wherever the number is shown: views are what people watched, not what they searched;
the search returns the most-viewed videos first, so the median is of popular videos; a video two
days old has a rate that will drop. It compares your terms under the same rule; it is not a volume.
"""
from __future__ import annotations

import sqlite3
import statistics
from datetime import datetime, timezone

SUBE, BAJA = 1.25, 0.8
MIN_LECTURAS, MIN_DIAS = 2, 14

SCHEMA = """
CREATE TABLE IF NOT EXISTS interes_youtube (
    fecha TEXT NOT NULL,          -- day of the reading (UTC), from when the search was read
    termino TEXT NOT NULL,
    idioma TEXT,
    vistas_dia REAL,              -- median views per day; NULL = sin dato
    videos INTEGER,               -- videos with views in the window
    sugerencias INTEGER,          -- NULL when autocomplete was not read
    fuente TEXT,
    PRIMARY KEY (fecha, termino)
);
"""


def _fecha(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def vistas_dia(videos: list[dict], ahora: datetime) -> dict:
    """Median of views per day since publication, over the videos that have both numbers."""
    rates = []
    for v in videos:
        pub = _fecha(v.get("published"))
        if v.get("views") is None or pub is None:
            continue
        dias = max((ahora - pub).total_seconds() / 86400, 1.0)
        rates.append(v["views"] / dias)
    return {"vistas_dia": statistics.median(rates) if rates else None, "videos": len(rates)}


def lecturas(supply: dict[str, dict], suggestions: dict[str, dict], idiomas: dict[str, str]) -> dict[str, dict]:
    """One reading per term from the recent search (the "reciente" list) and the autocomplete."""
    out = {}
    for t, sp in supply.items():
        ahora = _fecha(sp.get("fetched_at")) or datetime.now(timezone.utc)
        r = vistas_dia(sp.get("reciente") or [], ahora)
        sug = suggestions.get(t)
        out[t] = {**r, "fecha": ahora.date().isoformat(), "idioma": idiomas.get(t, ""),
                  "sugerencias": len(sug["suggestions"]) if sug and sug.get("suggestions") is not None else None,
                  "fuente": sp.get("source", "")}
    return out


def guardar(con: sqlite3.Connection, ls: dict[str, dict]) -> None:
    con.executescript(SCHEMA)
    for t, r in ls.items():
        con.execute("INSERT OR REPLACE INTO interes_youtube VALUES (?,?,?,?,?,?,?)",
                    (r["fecha"], t, r["idioma"], r["vistas_dia"], r["videos"], r["sugerencias"], r["fuente"]))
    con.commit()


def tendencia(con: sqlite3.Connection, termino: str, fecha: str, hoy: float | None) -> str:
    con.executescript(SCHEMA)  # also creates the table when nothing was saved in this run
    rows = con.execute("SELECT fecha, vistas_dia FROM interes_youtube WHERE termino = ? AND fecha < ? "
                       "AND vistas_dia IS NOT NULL ORDER BY fecha", (termino, fecha)).fetchall()
    if hoy is None:
        return "sin dato"
    if len(rows) < MIN_LECTURAS:
        return f"sin tendencia aún ({len(rows) + 1} lectura{'s' if rows else ''}; hacen falta {MIN_LECTURAS + 1})"
    span = (datetime.fromisoformat(fecha) - datetime.fromisoformat(rows[0][0])).days
    if span < MIN_DIAS:
        return f"sin tendencia aún (las lecturas cubren {span} días; hacen falta {MIN_DIAS})"
    base = statistics.median(r[1] for r in rows)
    if not base:
        return "sin dato"
    x = hoy / base
    word = "sube" if x >= SUBE else "baja" if x <= BAJA else "estable"
    return f"{word} ({x:.2f}× la mediana de {len(rows)} lecturas desde {rows[0][0]})"


def resumen(con: sqlite3.Connection, ls: dict[str, dict], guardar_de: set[str] | None = None) -> dict[str, dict]:
    """Returns, per term, the text for the research page. Saves only the readings of guardar_de (the terms
    searched on YouTube in this run): a reading from a file (--busqueda), like the tutorial's, never
    becomes part of your history."""
    guardar(con, {t: r for t, r in ls.items() if guardar_de is None or t in guardar_de})
    medianas = [r["vistas_dia"] for r in ls.values() if r["vistas_dia"]]
    base = statistics.median(medianas) if len(medianas) >= 2 else None
    out = {}
    for t, r in ls.items():
        tend = tendencia(con, t, r["fecha"], r["vistas_dia"])
        if r["vistas_dia"] is None:
            text = f"sin dato (ningún video de la búsqueda reciente tiene vistas y fecha)"
        else:
            rel = f", {r['vistas_dia'] / base:.1f}× la mediana de tus términos" if base else ""
            text = f"{r['vistas_dia']:,.0f} vistas al día típicas en {r['videos']} videos recientes{rel}"
        sug = "sugerencias sin dato" if r["sugerencias"] is None else f"{r['sugerencias']} sugerencias"
        out[t] = {"text": f"{text}; {sug}; tendencia: {tend}", "valor": r["vistas_dia"], "tendencia": tend,
                  "source": f"{r['fuente']}, lista reciente, {r['fecha']}"}
    return out


NOTA = ("Vistas al día = vistas ÷ días desde que salió cada video de la búsqueda reciente, la mediana. Mide lo que la "
        "gente vio, no lo que buscó; la búsqueda trae primero los videos más vistos, y un video de pocos días tiene un "
        "ritmo que va a bajar. Sirve para comparar tus términos entre sí, no es un volumen.")
