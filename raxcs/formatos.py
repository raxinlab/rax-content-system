"""Formats and series: ideas from videos that work across many channels, not from one channel.

The unit is the format, not the channel: a pattern counts only when 3 different channels or more use
it, so one channel changing its topic does not erase it. Design and the why of each step:
docs/diseno/0.11.0.md. Claude wrote this module at Raymond's request, with the why in comments.

    1. a pool of videos from Studio > Investigación, channel RSS or a CSV      (pool_*)
    2. the phrases of each title: 2 to 4 words in a row, numbers as {n}        (frases)
    3. groups: a phrase that min_canales channels or more use                   (agrupar)
    4. the skeleton shows a title with the format's words fixed                 (esqueleto)
    5. two lists, each ordered by a written rule, no combined score             (ordenar)
    6. series inside one channel: numbered titles or a playlist                 (series)

Why a separate tokenizer: signals.tokens() drops stop words ("en", "de", "la"), which is right
for relevance but wrong here, because "100 días EN minecraft" or "la matemática detrás DE x"
are part of the format itself.
"""
from __future__ import annotations

import csv
import hashlib
import re
import statistics
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from .errors import UserError
from .ideas import age_days

NUMERO = r"[0-9]+(?:[.,][0-9]+)*"          # 100, 3.14, 1,000
PALABRA = re.compile(rf"[a-z0-9]+(?:[.,][0-9]+)*")


def esqueleto(titulo: str, fijas: set[str]) -> str:
    """Turn a title into its skeleton: fixed words stay, the rest becomes a placeholder.

    Rules (see docs/diseno/0.11.0.md, exercise 1):
      1. Lowercase the title and remove accents ("Construí" -> "construi").
      2. Split it into words with a regular expression; punctuation is dropped.
         A number, also "3.14" or "1,000", is one word.
      3. A number becomes "{n}".
      4. A word in `fijas` stays as it is.
      5. Any other word becomes "{x}".
      6. Two or more "{x}" in a row become a single "{x}" ("{n}" never merges).
      7. Join with single spaces. An empty title gives "".

    `fijas` comes already lowercase and without accents.

    Hints: signals.tokens() shows how to remove accents with unicodedata.
    A pattern such as r"[a-z0-9]+(?:[.,][0-9]+)*" finds words and numbers.
    """
    # 1. lowercase and drop accents: "Construí" -> "construi", the same way signals.tokens() does
    texto = unicodedata.normalize("NFKD", titulo.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    salida: list[str] = []
    # 2. words and numbers; "¿", "?", "(" and the rest of the punctuation simply don't match
    for palabra in PALABRA.findall(texto):
        if re.fullmatch(NUMERO, palabra):
            pieza = "{n}"                      # 3. numbers: "100 días" and "30 días" are the same format
        elif palabra in fijas:
            pieza = palabra                    # 4. a fixed word is the format itself
        else:
            pieza = "{x}"                      # 5. anything else is the variable part
        # 6. "una computadora" and "un procesador" both become one {x}, or the format would
        #    split by how many words the subject has. {n} never merges: "{n} en {n}" is information.
        if pieza == "{x}" and salida and salida[-1] == "{x}":
            continue
        salida.append(pieza)
    return " ".join(salida)                    # 7. "" when the title had no words


def palabras(titulo: str) -> list[str]:
    """The words of a title as esqueleto() sees them (lowercase, no accents), numbers left out."""
    texto = unicodedata.normalize("NFKD", titulo.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return [w for w in PALABRA.findall(texto) if not re.fullmatch(NUMERO, w)]


# ---------- settings ----------

DEFAULTS = {"min_canales": 3, "min_videos": 3, "max_comun": 0.4, "reciente_dias": 90, "encaje_min": 0.5,
            "fuera_min_canales": 4, "fuera_min_veces": 2.0, "min_episodios": 3}


def settings(cfg: dict) -> dict:
    return {**DEFAULTS, **cfg.get("formatos", {})}


def validate(cfg: dict) -> list[str]:
    s, errs = cfg.get("formatos", {}), []
    for k in ("min_canales", "min_videos", "reciente_dias", "fuera_min_canales", "min_episodios"):
        if k in s and (not isinstance(s[k], int) or isinstance(s[k], bool) or s[k] < 1):
            errs.append(f"formatos.{k} debe ser un entero mayor que 0")
    for k in ("max_comun", "encaje_min"):
        if k in s and (not isinstance(s[k], (int, float)) or isinstance(s[k], bool) or not 0 < s[k] <= 1):
            errs.append(f"formatos.{k} debe ser un número mayor que 0 y hasta 1")
    if "fuera_min_veces" in s and (not isinstance(s["fuera_min_veces"], (int, float)) or s["fuera_min_veces"] <= 0):
        errs.append("formatos.fuera_min_veces debe ser un número mayor que 0")
    return errs


# ---------- 1. the pool of videos ----------
# Every video is a dict: title, channel, views, published, url, veces (times the usual views of its
# channel, or None), veces_fuente (who computed it), fuente (where the row came from).

STUDIO_X = re.compile(r"^(>)?\s*(\d+(?:[.,]\d+)?)\s*x$", re.I)


def _num(v) -> float | None:
    try:
        return float(str(v).replace(",", "")) if str(v).strip() else None
    except ValueError:
        return None


def pool_studio(path: str | Path) -> list[dict]:
    """A CSV written by `raxcs studio-import`. Studio's "19x" is kept as Studio's figure."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe {p}: corre raxcs studio-import primero")
    out = []
    with open(p, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or not {"title", "channel"} <= set(reader.fieldnames):
            raise UserError(f"{p.name} no parece un CSV de studio-import (faltan title y channel)")
        for row in reader:
            if not row.get("title") or not row.get("channel"):
                continue
            m = STUDIO_X.match((row.get("veces_habitual_studio") or "").strip())
            veces = float(m.group(2).replace(",", ".")) if m else None
            out.append({"title": row["title"], "channel": row["channel"], "views": _num(row.get("vistas_aprox")),
                        "published": row.get("publicado_aprox") or None, "url": row.get("url") or None,
                        "veces": veces, "veces_mas": bool(m and m.group(1)),
                        "veces_fuente": "Studio" if veces is not None else None,
                        "fuente": f"Studio, {p.name}", "formato_studio": row.get("formato") or ""})
    return out


def pool_rss(items: list[dict], scored: list[dict]) -> list[dict]:
    """Channel RSS items, with raxcs's own "times the median of the channel" from outliers.score()."""
    by_url = {r.get("url"): r for r in scored}
    out = []
    for it in items:
        r = by_url.get(it.get("url")) or {}
        out.append({"title": it["title"], "channel": it.get("channel") or it.get("source", ""),
                    "views": it.get("engagement"), "published": it.get("published"), "url": it.get("url"),
                    "veces": r.get("x_median"), "veces_mas": False,
                    "veces_fuente": "raxcs (mediana del canal)" if r.get("x_median") is not None else None,
                    "fuente": it.get("source_ref") or "YouTube RSS"})
    return out


def pool_csv(path: str | Path) -> list[dict]:
    """Your own CSV (for example a vidIQ export): title, channel, and optional views, published, url, veces."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el CSV {p}")
    out = []
    with open(p, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = {(f or "").strip().lower(): f for f in reader.fieldnames or []}
        title = cols.get("title") or cols.get("titulo") or cols.get("título")
        chan = cols.get("channel") or cols.get("canal")
        if not title or not chan:
            raise UserError(f"{p.name} necesita las columnas title (o titulo) y channel (o canal)")
        for row in reader:
            if not row.get(title) or not row.get(chan):
                continue
            veces = _num(row.get(cols.get("veces", ""), ""))
            out.append({"title": row[title], "channel": row[chan],
                        "views": _num(row.get(cols.get("views") or cols.get("vistas") or "", "")),
                        "published": row.get(cols.get("published") or cols.get("publicado") or "", "") or None,
                        "url": row.get(cols.get("url", ""), "") or None, "veces": veces, "veces_mas": False,
                        "veces_fuente": f"tu CSV ({p.name})" if veces is not None else None, "fuente": f"CSV, {p.name}"})
    return out


def dedupe(videos: list[dict]) -> list[dict]:
    """The same video from two sources counts once (same url, or same channel and title)."""
    seen, out = set(), []
    for v in videos:
        key = v.get("url") or (v["channel"].lower(), v["title"].lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(v)
    return out


# ---------- 2. phrases ----------
# The first plan grouped titles with the same whole skeleton. Measured on a real Studio paste (96 videos
# of 93 channels) it found nothing: small words like "a", "la", "el" make every skeleton unique. So a
# format is a phrase of 2 to 4 words that several channels use ("la historia de", "{n} dias en"),
# the same idea as frequent phrase mining. See docs/reports/0.11.0.md.

# a phrase cannot end in these (a phrase that ends in "de" is the start of a longer one)
BORDE = set("""a al de del el en la las lo los un una unos unas y o e con sin por para su sus mi mis tu tus
the an of in on to and for with at by""".split())
# a phrase needs one word that is not here, or "lo que" and "por que" would be formats
VACIAS = BORDE | set("""como que mas no es esta este esto se te me ya muy pero sobre cuando donde quien todo
todos nada algo asi eso ese esa le les nos is it this that you your my i what why how are be""".split())


def tokens_formato(titulo: str) -> list[str]:
    texto = unicodedata.normalize("NFKD", titulo.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return ["{n}" if re.fullmatch(NUMERO, w) else w for w in PALABRA.findall(texto)]


def frases(titulo: str, largo=(2, 3, 4), hueco: int = 3) -> set[str]:
    """Phrases of 2 to 4 words in a row, plus pairs of words with 1 to `hueco` words between them,
    written "construi … minecraft": that is how "Construí una computadora en Minecraft" and
    "Construí un procesador de 8 bits en Minecraft" share a format with different subjects."""
    w = tokens_formato(titulo)
    out = set()
    for n in largo:
        for i in range(len(w) - n + 1):
            g = w[i:i + n]
            if g[-1] in BORDE or not any(x not in VACIAS and x != "{n}" for x in g):
                continue
            out.add(" ".join(g))
    for i, a in enumerate(w):
        if a in VACIAS or a == "{n}":
            continue
        for j in range(i + 2, min(len(w), i + hueco + 2)):
            if w[j] not in VACIAS and w[j] != "{n}":
                out.add(f"{a} … {w[j]}")
    return out


# ---------- 3. groups ----------

def agrupar(videos: list[dict], s: dict, juez=None, now: datetime | None = None) -> list[dict]:
    """Phrases used by min_canales channels or more, in min_videos videos or more, and in at most
    max_comun of all the titles (more than that is the topic of the pool, like "en minecraft")."""
    now = now or datetime.now(timezone.utc)
    por_frase: dict[str, list[dict]] = {}
    for v in videos:
        for f in frases(v["title"]):
            por_frase.setdefault(f, []).append(v)
    n = max(1, len(videos))
    ok = {f: vids for f, vids in por_frase.items()
          if len({v["channel"].lower() for v in vids}) >= s["min_canales"] and len(vids) >= s["min_videos"]
          and len(vids) / n <= s["max_comun"]}
    # phrases with exactly the same videos are one format: keep the one that says most, a phrase in a
    # row before a pair with a gap, then the longer ("{n} dias en minecraft" over "dias … minecraft")
    mismo: dict[frozenset, list[str]] = {}
    for f, vids in ok.items():
        mismo.setdefault(frozenset(id(v) for v in vids), []).append(f)
    keep = [max(fs, key=lambda f: ("…" not in f, len(f.split()), f)) for fs in mismo.values()]
    return [medir(f, ok[f], s, juez, now) for f in sorted(keep)]


def medir(sk: str, vids: list[dict], s: dict, juez=None, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    veces = [v["veces"] for v in vids if v.get("veces") is not None]
    por_dia, recientes, con_fecha = [], 0, 0
    for v in vids:
        age = age_days(v.get("published"), now)
        if age is None:
            continue
        con_fecha += 1
        recientes += age <= s["reciente_dias"]
        if v.get("views") is not None:
            por_dia.append(v["views"] / max(age, 1.0))
    encaje, juicios = None, []
    if juez is not None:
        juicios = [juez.judge(v["title"]) for v in vids]
        encaje = sum(j["cuenta"] for j in juicios) / len(juicios)
    fuentes = sorted({v["veces_fuente"] for v in vids if v.get("veces_fuente")})
    ejemplos = sorted(vids, key=lambda v: -(v.get("veces") or 0))
    return {"id": hashlib.sha1(sk.encode()).hexdigest()[:8], "esqueleto": sk, "videos": len(vids),
            "canales": len({v["channel"].lower() for v in vids}),
            "nombres_canales": sorted({v["channel"] for v in vids}),
            "veces_mediana": round(statistics.median(veces), 1) if veces else None, "veces_n": len(veces),
            "veces_fuentes": fuentes, "veces_mas": any(v.get("veces_mas") for v in vids),
            "vistas_dia_mediana": round(statistics.median(por_dia)) if por_dia else None,
            "reciente": round(recientes / con_fecha, 2) if con_fecha else None,
            "encaje": round(encaje, 2) if encaje is not None else None, "ejemplos": ejemplos}


# ---------- 5. order ----------

def ordenar(formatos: list[dict], s: dict) -> tuple[list[dict], list[dict]]:
    """(yours, to adapt). Written rule, no combined score: channels, then times the usual, then recent.
    Without a relevance judge (encaje None) every format goes to the first list."""
    def key(f):  # channels your audience watches (0.12) break ties after channels
        return (-f["canales"], -(f.get("audiencia") or 0), -(f["veces_mediana"] or 0), -(f["reciente"] or 0))
    tuyos = [f for f in formatos if f["encaje"] is None or f["encaje"] >= s["encaje_min"]]
    fuera = [f for f in formatos if f["encaje"] is not None and f["encaje"] < s["encaje_min"]
             and f["canales"] >= s["fuera_min_canales"] and (f["veces_mediana"] or 0) >= s["fuera_min_veces"]]
    return sorted(tuyos, key=key), sorted(fuera, key=key)


def probar(titulo: str, formatos: list[dict]) -> str:
    mias = frases(titulo)
    hits = [f for f in formatos if f["esqueleto"] in mias]
    fijas = {w for f in hits for w in f["esqueleto"].split()}
    lines = [f"Frases del título: {', '.join(sorted(mias)) or 'ninguna'}"]
    if not hits:
        return "\n".join(lines + ["No cae en ningún formato de tu bolsa (todavía)"])
    lines.append(f"Esqueleto: {esqueleto(titulo, fijas)}")
    lines += [f"Cae en «{f['esqueleto']}»: {f['canales']} canales, {f['videos']} videos" for f in hits]
    return "\n".join(lines)


# ---------- 6. series ----------

MARCA = re.compile(r"(?:\b(parte|part|ep|episodio|episode|cap|capitulo|chapter|dia|day)\b\.?\s*|#)\s*(\d{1,4})\b")


def numero_de_serie(titulo: str) -> tuple[str, int, str] | None:
    """(marker, number, the rest of the title) for "Día 12: ...", "Parte 2", "Ep. 3", "#4"; else None."""
    texto = unicodedata.normalize("NFKD", titulo.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    m = MARCA.search(texto)
    if not m:
        return None
    resto = (texto[:m.start()] + " " + texto[m.end():]).strip()
    return (m.group(1) or "#"), int(m.group(2)), resto


def _parecidos(a: str, b: str) -> float:
    wa, wb = set(palabras(a)), set(palabras(b))
    return len(wa & wb) / len(wa | wb) if wa | wb else 1.0


def series(videos: list[dict], s: dict, now: datetime | None = None, playlists: dict[str, list[dict]] | None = None,
           similar: float = 0.3) -> list[dict]:
    """Numbered titles inside one channel, grouped by marker and similar text; plus playlists you name."""
    now = now or datetime.now(timezone.utc)
    grupos: list[dict] = []
    for v in videos:
        hit = numero_de_serie(v["title"])
        if not hit:
            continue
        marca, num, resto = hit
        for g in grupos:   # a series is one channel, one kind of marker, and titles that share words
            if g["canal"].lower() == v["channel"].lower() and g["marca"] == marca and _parecidos(g["resto"], resto) >= similar:
                g["episodios"].append({**v, "numero": num})
                break
        else:
            grupos.append({"canal": v["channel"], "marca": marca, "resto": resto, "origen": "títulos numerados",
                           "episodios": [{**v, "numero": num}]})
    for name, vids in (playlists or {}).items():
        ordered = sorted(vids, key=lambda v: v.get("published") or "")
        grupos.append({"canal": vids[0]["channel"] if vids else "", "marca": "lista", "resto": name,
                       "origen": f"lista de reproducción {name}",
                       "episodios": [{**v, "numero": i + 1} for i, v in enumerate(ordered)]})
    out = []
    for g in grupos:
        eps = sorted({e["numero"]: e for e in g["episodios"]}.values(), key=lambda e: e["numero"])
        if len(eps) < s["min_episodios"]:
            continue
        fechas = sorted(d for d in (_fecha(e.get("published")) for e in eps) if d)
        gaps = [(b - a).total_seconds() / 86400 for a, b in zip(fechas, fechas[1:])]
        cad = statistics.median(gaps) if gaps else None
        ultima = (now - fechas[-1]).total_seconds() / 86400 if fechas else None
        first, last = eps[0].get("views"), eps[-1].get("views")
        nombre = g["resto"]
        if g["marca"] != "lista":  # the words every episode shares, in order: the name of the series
            comunes = set.intersection(*(set(tokens_formato(numero_de_serie(e["title"])[2])) for e in eps))
            nombre = " ".join(w for w in dict.fromkeys(tokens_formato(g["resto"])) if w in comunes) or g["resto"]
        out.append({"canal": g["canal"], "nombre": nombre, "origen": g["origen"], "episodios": eps,
                    "cadencia_dias": round(cad, 1) if cad is not None else None,
                    "activa": (ultima <= 2 * cad) if cad and ultima is not None else None,
                    "retiene": round(last / first, 2) if first and last is not None else None,
                    "misma_edad": False})
    return sorted(out, key=lambda x: (-(x["retiene"] or 0), -len(x["episodios"])))


def parse_playlist(xml_bytes: bytes, label: str) -> tuple[str, list[dict]]:
    """A playlist feed (feeds/videos.xml?playlist_id=…): its title and its videos, the channel from <author>."""
    import xml.etree.ElementTree as ET
    from .ideas import ATOM, parse_youtube_rss
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise UserError(f"{label} no es un RSS de YouTube ({exc})") from exc
    name = root.findtext("a:title", label, ATOM) or label
    author = root.findtext("a:author/a:name", "", ATOM)
    vids = []
    for it in parse_youtube_rss(xml_bytes, label):
        vids.append({"title": it["title"], "channel": author or label, "views": it.get("engagement"),
                     "published": it.get("published"), "url": it.get("url"), "veces": None, "veces_mas": False,
                     "veces_fuente": None, "fuente": f"lista {label}"})
    return name, vids


def _fecha(p: str | None) -> datetime | None:
    if not p:
        return None
    try:
        d = datetime.fromisoformat(p.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# ---------- reports ----------

def _n(v) -> str:
    return f"{v:,.0f}" if v is not None else "sin dato"


def _veces(f) -> str:
    if f["veces_mediana"] is None:
        return "sin dato"
    return f"{'>' if f['veces_mas'] and f['veces_mediana'] >= 100 else ''}{f['veces_mediana']:g}x ({f['veces_n']} de {f['videos']})"


def _tabla(fs: list[dict], top: int) -> list[str]:
    if not fs:
        return ["_Ninguno._", ""]
    out = ["| Formato | Canales | Tu audiencia ve | Videos | Veces lo habitual (mediana) | Vistas por día (mediana) | Recientes | Encaje |",
           "|---|---|---|---|---|---|---|---|"]
    for f in fs[:top]:
        enc = f"{f['encaje']:.0%}" if f["encaje"] is not None else "sin dato"
        rec = f"{f['reciente']:.0%}" if f["reciente"] is not None else "sin dato"
        aud = f"{f['audiencia']} de {f['canales']}" if f.get("audiencia") is not None else "sin dato"
        out.append(f"| `{f['esqueleto']}` | {f['canales']} | {aud} | {f['videos']} | {_veces(f)} | {_n(f['vistas_dia_mediana'])} | {rec} | {enc} |")
    out.append("")
    for f in fs[:top]:
        out.append(f"**`{f['esqueleto']}`**: " + "; ".join(
            f"[{e['title']}]({e['url']}) ({e['channel']})" if e.get("url") else f"{e['title']} ({e['channel']})"
            for e in f["ejemplos"][:3]))
        out.append("")
    return out


def to_markdown(tuyos, fuera, n_videos, n_canales, fuentes, s, metodo, top=15) -> str:
    out = ["# Formatos", "",
           f"{n_videos} videos de {n_canales} canales. Un formato es una frase de título que usan "
           f"{s['min_canales']} canales o más, en {s['min_videos']} videos o más. `{{n}}` es un número y `…` son de 1 a 3 palabras que cambian.", "",
           "## 1. Formatos de tu nicho", "",
           f"Encaje de {s['encaje_min']:.0%} o más (relevancia: {metodo}). Orden: canales, luego cuántos ve tu audiencia, luego veces lo habitual, luego recientes.", ""]
    out += _tabla(tuyos, top)
    out += ["## 2. Formatos de fuera que podrías adaptar", "",
            f"Encaje bajo, pero {s['fuera_min_canales']} canales o más y {s['fuera_min_veces']:g}x o más: un formato de otro nicho que se puede llevar al tuyo.", ""]
    out += _tabla(fuera, top)
    out += ["## Fuentes", ""] + [f"- {f}" for f in fuentes] + [""]
    out += ["## Lo que no se puede medir desde fuera", "",
            "- La retención, el CTR y el tiempo de visualización de otros canales.",
            "- Quién ve otro canal.",
            "- Cómo calcula Studio su «Nx»: se guarda tal cual, en su propia fuente, y nunca se recalcula.",
            "- «Veces lo habitual» mezcla la cifra de Studio y la de raxcs cuando una bolsa tiene las dos: la columna dice cuántos videos tienen dato.",
            ""]
    return "\n".join(out)


def to_csv(formatos: list[dict], path: Path) -> None:
    cols = ["lista", "esqueleto", "canales", "videos", "veces_mediana", "veces_n", "vistas_dia_mediana", "reciente",
            "encaje", "canales_nombres", "ejemplo"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for lista, f in formatos:
            e = f["ejemplos"][0]
            w.writerow([lista, f["esqueleto"], f["canales"], f["videos"], f["veces_mediana"], f["veces_n"],
                        f["vistas_dia_mediana"], f["reciente"], f["encaje"], "; ".join(f["nombres_canales"]), e["title"]])


def series_markdown(ss: list[dict], s: dict, fuentes: list[str]) -> str:
    out = ["# Series", "",
           f"Videos de un mismo canal que van juntos: títulos numerados (parte, ep., día, #) o una lista de reproducción, "
           f"con {s['min_episodios']} episodios o más.", ""]
    if not ss:
        out += ["_Ninguna serie en lo leído._", ""]
    else:
        out += ["| Canal | Serie | Episodios | Cada cuántos días | Activa | Último ÷ primero (vistas) |", "|---|---|---|---|---|---|"]
        for x in ss:
            act = "sin dato" if x["activa"] is None else ("sí" if x["activa"] else "no")
            ret = f"{x['retiene']:g} (edades distintas)" if x["retiene"] is not None else "sin dato"
            cad = f"{x['cadencia_dias']:g}" if x["cadencia_dias"] is not None else "sin dato"
            out.append(f"| {x['canal']} | {x['nombre']} | {len(x['episodios'])} | {cad} | {act} | {ret} |")
        out.append("")
    out += ["**Cómo leer «último ÷ primero».** El primer episodio tuvo más tiempo para juntar vistas, así que el número "
            "castiga a las series jóvenes. Sirve para comparar series de edad parecida, no para decir cuánta gente volvió: "
            "eso solo lo sabe el dueño del canal.", "", "## Fuentes", ""] + [f"- {f}" for f in fuentes] + [""]
    return "\n".join(out)
