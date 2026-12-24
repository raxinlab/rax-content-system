"""Spanish and English at the same time.

The system researches a topic in both languages, puts them side by side and flags topics that are
strong in English and have little supply in Spanish. Four rules keep that honest:

1. The two languages' figures are never added or compared as if they were one market. English
   demand does not move to Spanish one to one; it is read as a sign of what may come, not as a
   Spanish number.
2. Every translated term says how it was translated, in this order of trust:
     par confirmado            you wrote or confirmed the pair (config [idiomas.pares] or `raxcs pares`)
     tu audiencia (Studio)     the Spanish side is a search your viewers made, copied from Studio
     Wikipedia                 the same article in the other language (a link made by people)
     traducción automática     Argos Translate, offline and free, only if you installed it
     sin traducción            none of the above; nothing is guessed
3. Every translated term is checked against YouTube's autocomplete in its own language. If no
   variant of it shows there, it is marked "sin validar" and the report says so: people may search
   that idea with other words.
4. Only your video's own results settle whether a topic works in Spanish. For a topic that is only
   strong in English, the report suggests a cheap test (a Short) before a long video.
"""
from __future__ import annotations

import csv
import os
import re
import sqlite3
import sys
from pathlib import Path

from . import signals
from .db import file_ref, now_iso
from .errors import UserError
from .ideas import norm, warn

LANGS = ("es", "en")
NAMES = {"es": "español", "en": "inglés"}
ARTICLES = {"es": ("el ", "la ", "los ", "las ", "un ", "una "), "en": ("the ", "a ", "an ")}

SCHEMA = """CREATE TABLE IF NOT EXISTS pares (
    en TEXT NOT NULL, es TEXT NOT NULL, source TEXT NOT NULL, confirmed INTEGER NOT NULL DEFAULT 0,
    added_at TEXT NOT NULL, PRIMARY KEY (en, es));
CREATE TABLE IF NOT EXISTS audiencia_es (
    es TEXT PRIMARY KEY, source TEXT NOT NULL, added_at TEXT NOT NULL)"""

HOW_TRUST = {"par confirmado": 4, "tu audiencia (Studio)": 3, "Wikipedia": 2, "traducción automática": 1}


def setup(cfg: dict) -> tuple[str, str]:
    """(principal, otro) from [idiomas]. For now only Spanish as the main language and English as the
    second one: the reports and scripts stay in Spanish."""
    ic = cfg.get("idiomas", {})
    main = ic.get("principal", "es")
    others = [x for x in ic.get("otros", ["en"]) if x != main]
    if main != "es" or others != ["en"]:
        raise UserError("Por ahora [idiomas] admite español como principal e inglés como segundo idioma: "
                        "principal = \"es\" y otros = [\"en\"]")
    return main, "en"


# ---------- pairs ----------

def pairs_db(con: sqlite3.Connection) -> sqlite3.Connection:
    con.executescript(SCHEMA)
    return con


def all_pairs(cfg: dict, con: sqlite3.Connection | None) -> list[dict]:
    """Pairs from the config (always confirmed) and from the database."""
    out = [{"en": en.strip(), "es": es.strip(), "source": "tu config [idiomas.pares]", "confirmed": True}
           for en, es in cfg.get("idiomas", {}).get("pares", {}).items() if isinstance(es, str)]
    if con is not None:
        pairs_db(con)
        out += [{"en": r[0], "es": r[1], "source": r[2], "confirmed": bool(r[3])}
                for r in con.execute("SELECT en, es, source, confirmed FROM pares ORDER BY en")]
    return out


def add_pair(con: sqlite3.Connection, en: str, es: str, source: str, confirmed: bool) -> None:
    pairs_db(con)
    en, es = en.strip(), es.strip()
    if not en or not es:
        raise UserError("Un par necesita los dos lados: raxcs pares --agregar \"en inglés\" \"en español\"")
    row = con.execute("SELECT confirmed FROM pares WHERE en=? AND es=?", (en, es)).fetchone()
    if row and row[0] and not confirmed:
        return  # never downgrade a pair you confirmed
    con.execute("INSERT OR REPLACE INTO pares(en, es, source, confirmed, added_at) VALUES(?,?,?,?,?)",
                (en, es, source, int(confirmed), now_iso()))
    con.commit()


def remove_pair(con: sqlite3.Connection, en: str, es: str) -> bool:
    pairs_db(con)
    cur = con.execute("DELETE FROM pares WHERE en=? AND es=?", (en.strip(), es.strip()))
    con.commit()
    return cur.rowcount > 0


def audience_terms(con: sqlite3.Connection | None) -> set[str]:
    if con is None:
        return set()
    pairs_db(con)
    return {norm(r[0]) for r in con.execute("SELECT es FROM audiencia_es")}


# ---------- translation ----------

# Argos Translate splits text into sentences before translating, and it picks how when it is imported,
# from the ARGOS_CHUNK_TYPE setting. Its default for most language packages is Stanza, and the Stanza
# model files inside those packages are old pickles that PyTorch 2.6 and newer refuse to load
# (torch.load now defaults to weights_only=True). raxcs translates short search terms, so it asks
# Argos for a splitter that does not use Stanza. It never turns PyTorch's check off: loading a pickle
# with weights_only=False can run code hidden in the file.
_ARGOS = {"apagado": None, "pares": set()}   # after a failure, the rest of the run skips Argos (or that pair)


def argos_chunk_type(version: str | None) -> str | None:
    """The splitter to ask for: MINISBD from 1.11 (a small ONNX model), SPACY on 1.10 (no MiniSBD
    there, and an unknown name would break Argos at import), None before 1.10 (no such setting)."""
    nums = re.findall(r"\d+", version or "")[:2]
    if len(nums) < 2:
        return None
    major, minor = int(nums[0]), int(nums[1])
    if (major, minor) >= (1, 11):
        return "MINISBD"
    if (major, minor) == (1, 10):
        return "SPACY"
    return None


def _prepare_argos() -> None:
    """Sets the ARGOS_CHUNK_TYPE environment variable for this process only, before Argos is imported,
    unless you set it. (A value in Argos's own settings.json is overridden by it: say so in the docs.)"""
    if "argostranslate" in sys.modules or os.environ.get("ARGOS_CHUNK_TYPE"):
        return
    try:
        from importlib import metadata
        ct = argos_chunk_type(metadata.version("argostranslate"))
    except Exception:
        return
    if ct:
        os.environ["ARGOS_CHUNK_TYPE"] = ct


def _stanza_torch_error(exc: Exception) -> bool:
    text = str(exc)
    return "weights_only" in text or ("stanza" in text.lower() and "Cannot load model" in text)


ARGOS_FIX = ("[traducción automática] Argos Translate no pudo cargar su modelo de Stanza: tu PyTorch (2.6 o más "
             "nuevo) rechaza esos archivos viejos. Actualiza con  pip install -U argostranslate  (la 1.11 parte "
             "las frases con MiniSBD, sin Stanza) y vuelve a correr. Esta corrida sigue sin traducción automática; "
             "los pares confirmados, tu audiencia y Wikipedia siguen funcionando (capítulo 14).")


def machine_translate(text: str, src: str, dst: str) -> str | None:
    """Argos Translate (MIT), offline. Returns None when it or its language package is not installed,
    or when it already failed in this run with the Stanza/PyTorch problem (one message, not one per term)."""
    if _ARGOS["apagado"] or (src, dst) in _ARGOS["pares"]:
        return None
    _prepare_argos()
    try:
        from argostranslate import translate as argos
    except ImportError:
        return None
    except Exception as exc:   # e.g. a value of ARGOS_CHUNK_TYPE that this Argos does not know
        _ARGOS["apagado"] = str(exc)
        warn(f"[traducción automática] Argos Translate no arrancó ({exc!r}). Revisa ARGOS_CHUNK_TYPE "
             "o actualiza con  pip install -U argostranslate. Esta corrida sigue sin traducción automática.")
        return None
    try:
        out = argos.translate(text, src, dst)
    except Exception as exc:
        if _stanza_torch_error(exc):
            _ARGOS["apagado"] = str(exc)
            warn(ARGOS_FIX)
            return None
        # a missing language package, or the first run of MiniSBD/spaCy without internet: the same
        # error would repeat for every term, so say it once and skip this pair for the rest of the run
        _ARGOS["pares"].add((src, dst))
        warn(f"[traducción automática] {src}→{dst}, «{text}»: {exc}. Sigo sin traducción automática {src}→{dst} "
             "en esta corrida (¿falta el paquete de idioma, o la primera vez no hubo internet?)")
        return None
    return out.strip() if out and out.strip() and norm(out.strip()) != norm(text) else None


def _clean_title(title: str) -> str:
    """Wikipedia title → search phrase: drops "(disambiguation)" and lowers the first letter."""
    t = title.split(" (")[0].strip()
    return t[:1].lower() + t[1:] if t[1:2].islower() or len(t) == 1 else t


def translate(term: str, src: str, dst: str, cfg: dict, con: sqlite3.Connection | None = None,
              online: bool = True) -> dict:
    """{"term": text or None, "how": one of the five labels, "detail": where it came from}."""
    if src == dst:
        return {"term": term, "how": "mismo idioma", "detail": ""}
    nt = norm(term)
    pairs = all_pairs(cfg, con)

    def match(p, confirmed):
        return p["confirmed"] == confirmed and norm(p[src]) == nt

    for p in pairs:
        if match(p, True):
            return {"term": p[dst], "how": "par confirmado", "detail": p["source"]}
    for p in pairs:  # an unconfirmed pair whose target side your audience searched
        if match(p, False) and p["source"].startswith("tu audiencia") and dst == "es":
            return {"term": p[dst], "how": "tu audiencia (Studio)", "detail": p["source"]}
    if online:
        for title in dict.fromkeys([term, term[:1].upper() + term[1:]]):
            try:
                got = signals.fetch_langlink(title, src, dst)
            except Exception as exc:
                warn(f"[wikipedia] {term}: {exc}")
                break
            if got:
                return {"term": _clean_title(got), "how": "Wikipedia",
                        "detail": f"enlace entre idiomas del artículo «{title}» ({src}.wikipedia.org)"}
    for p in pairs:
        if match(p, False):
            return {"term": p[dst], "how": "traducción automática" if "automática" in p["source"] else "par sin confirmar",
                    "detail": p["source"]}
    mt = machine_translate(term, src, dst)
    if mt:
        return {"term": mt, "how": "traducción automática", "detail": "Argos Translate, offline"}
    return {"term": None, "how": "sin traducción",
            "detail": f"agrega el par con: raxcs pares --agregar \"{term if src == 'en' else '…'}\" "
                      f"\"{term if src == 'es' else '…'}\""}


# ---------- validation ----------

def variants(term: str, lang: str, source_term: str | None = None) -> list[str]:
    """The ways a phrase is commonly typed: as is, without accents, without a leading article, and the
    original term (many people search technical terms in English even when they speak Spanish)."""
    t = " ".join(term.lower().split())
    out = [t, norm(t)]
    for art in ARTICLES.get(lang, ()):
        if t.startswith(art):
            out += [t[len(art):], norm(t[len(art):])]
    if source_term:
        out.append(" ".join(source_term.lower().split()))
    seen, uniq = set(), []
    for v in out:
        if v and v not in seen:
            seen.add(v)
            uniq.append(v)
    return uniq


def validate(term: str | None, lang: str, lookup, source_term: str | None = None,
             audience: set[str] | None = None) -> dict:
    """Checks a term in its language's YouTube autocomplete. lookup(phrase, lang) returns the list of
    suggestions or None when it could not be read. Rule: a variant counts when at least one suggestion
    contains the whole phrase."""
    if not term:
        return {"status": "sin dato", "term": None, "evidence": "no hay término que validar", "tried": []}
    if audience and norm(term) in audience:
        return {"status": "validado", "term": term, "evidence": "lo buscó tu audiencia, según Studio", "tried": [term]}
    tried, unread = [], 0
    for v in variants(term, lang, source_term):
        got = lookup(v, lang)
        tried.append(v)
        if got is None:
            unread += 1
            continue
        hit = next((s for s in got if norm(v) in norm(s)), None)
        if hit:
            return {"status": "validado", "term": v,
                    "evidence": f"el autocompletar en {NAMES.get(lang, lang)} sugiere «{hit}»", "tried": tried}
    if unread == len(tried):
        return {"status": "sin validar", "term": term, "evidence": "no se pudo leer el autocompletar", "tried": tried}
    return {"status": "sin validar", "term": term,
            "evidence": f"ninguna variante sale en el autocompletar en {NAMES.get(lang, lang)}", "tried": tried}


# ---------- your audience → pairs ----------

def import_audience(path: str | Path, con: sqlite3.Connection, cfg: dict, online: bool) -> list[dict]:
    """Spanish searches from your audience CSV (column busqueda) become pairs. The Spanish side is
    real (your viewers searched it); the English side is translated and stays unconfirmed until you
    confirm it with `raxcs pares --agregar`."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo {p}")
    with open(p, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = {(f or "").strip().lower() for f in reader.fieldnames or []}
        if "busqueda" not in cols:
            raise UserError(f"{p.name} necesita la columna busqueda (el CSV de tu audiencia del capítulo 5)")
        terms = [((row.get("busqueda") or row.get("Busqueda") or "").strip()) for row in reader]
    terms = [t for t in dict.fromkeys(terms) if t]
    if not terms:
        raise UserError(f"{p.name} no tiene ninguna búsqueda")
    ref = file_ref(p)
    pairs_db(con)
    out = []
    for es in terms:
        con.execute("INSERT OR REPLACE INTO audiencia_es(es, source, added_at) VALUES(?,?,?)",
                    (es, f"tu audiencia (Studio), {ref}", now_iso()))
        tr = translate(es, "es", "en", cfg, con, online)
        if tr["term"]:
            src = f"tu audiencia (Studio), {ref}; inglés por {tr['how']}"
            add_pair(con, tr["term"], es, src, confirmed=tr["how"] == "par confirmado")
        out.append({"es": es, "en": tr["term"], "how": tr["how"]})
    con.commit()
    return out


# ---------- the two markets side by side ----------

def cross_market(pairs: list[dict], supply: dict, summarize) -> list[dict]:
    """pairs: [{"es": key, "en": key or None, "es_check": validation, "en_how": how}]. supply holds
    each language's search results under its key. summarize(videos, variant) is supply_summary.

    Rule, written out:
      fuerte en inglés      the English results show "canales pequeños rompen" (recent) or
                            "demanda que dura" (over a year old)
      poca oferta en español fewer than 50 Spanish videos in the recent window
    Nothing is added across languages; each column is its own market."""
    out = []
    for p in pairs:
        en_sp = supply.get(p["en"]) if p.get("en") else None
        es_sp = supply.get(p["es"])
        row = {**p, "en_signals": None, "es_recent": None, "es_signals": None}
        if en_sp:
            row["en_signals"] = (summarize(en_sp["reciente"], "reciente")["signals"]
                                 + summarize(en_sp["evergreen"], "evergreen")["signals"])
        if es_sp:
            rec = summarize(es_sp["reciente"], "reciente")
            row["es_recent"] = rec["n"]
            row["es_signals"] = rec["signals"] + summarize(es_sp["evergreen"], "evergreen")["signals"]
        strong = None if row["en_signals"] is None else any(
            s in ("canales pequeños rompen", "demanda que dura") for s in row["en_signals"])
        low = None if row["es_recent"] is None else row["es_recent"] < 50
        if not p.get("en"):
            verdict, test = "sin dato: el término no tiene traducción al inglés", False
        elif strong is None or low is None:
            missing = " y ".join(n for n, x in (("inglés", strong), ("español", low)) if x is None)
            verdict, test = f"sin dato: falta la oferta en {missing}", False
        elif strong and low:
            verdict, test = "oportunidad: fuerte en inglés, poca oferta en español", True
        elif strong:
            verdict, test = "fuerte en inglés, pero ya hay oferta en español", False
        else:
            verdict, test = "sin señal fuerte en inglés", False
        notes = []
        if p.get("es_check", {}).get("status") == "sin validar":
            notes.append("el término en español está sin validar: puede que se busque con otras palabras")
        if p.get("en_check", {}).get("status") == "sin validar":
            notes.append("el término en inglés está sin validar: las señales en inglés pueden ser de otro tema")
        if p.get("how") == "traducción automática":
            notes.append("la traducción es automática: revísala y, si está bien, confírmala con raxcs pares --agregar")
        row.update(verdict=verdict, short_test=test, notes=notes)
        out.append(row)
    return out


def translation_label(r: dict) -> str:
    """Which side was translated, how, and from what."""
    if not r.get("origin"):
        return ""
    target = "en" if r["origin"] == "es" else "es"
    return f"{NAMES[r['origin']]} → {NAMES[target]}: {r['how']}" + (f" ({r['detail']})" if r.get("detail") else "")


def cross_html(rows: list[dict], days: float) -> str:
    from html import escape as e

    def sig(x):
        return "sin dato" if x is None else (", ".join(x) or "sin señal")
    trs = []
    for r in rows:
        chk = r.get("es_check", {})
        cls = " class='hot'" if r["short_test"] else ""
        lect = e(r["verdict"]) + "".join(f"<br><small>{e(n)}</small>" for n in r["notes"])
        trs.append(f"<tr><td>{e(r['es_label'])}</td><td>{e(chk.get('status', 'sin dato'))}: {e(chk.get('evidence', ''))}</td>"
                   f"<td>{e(r.get('en_label') or 'sin traducción')}</td><td>{e(translation_label(r))}</td>"
                   f"<td>{e(sig(r['en_signals']))}</td><td>{'sin dato' if r['es_recent'] is None else r['es_recent']}</td>"
                   f"<td>{e(sig(r['es_signals']))}</td><td{cls}>{lect}</td></tr>")
    tests = [r for r in rows if r["short_test"]]
    out = ("<p class='note'>Cada columna es un mercado aparte: las cifras de los dos idiomas no se suman ni se comparan "
           "como si fueran una sola. La demanda en inglés es una señal de lo que puede venir, no una cifra de demanda en "
           "español. Fuerte en inglés = la oferta en inglés muestra «canales pequeños rompen» o «demanda que dura». "
           "Poca oferta en español = menos de 50 videos en español en la ventana reciente.</p>"
           "<table><tr><th>Tema (español)</th><th>Validación en español</th><th>Tema (inglés)</th><th>Traducción</th>"
           f"<th>Señales en inglés</th><th>Videos en español, últimos {days:g} días</th><th>Señales en español</th>"
           "<th>Lectura</th></tr>" + "".join(trs) + "</table>")
    if tests:
        out += ("<h3>Prueba barata antes de un video largo</h3><ul>" + "".join(
            f"<li><b>{e(r['es_label'])}:</b> haz primero un Short sobre el tema. Si en español responde, sigue con el "
            "video largo; si no, perdiste poco.</li>" for r in tests) + "</ul>")
    return out + ("<p class='note'>La única prueba definitiva es cómo rinde tu propio video. Estas señales bajan el "
                  "riesgo, pero no lo dejan en cero.</p>")


def cross_markdown(rows: list[dict], days: float) -> str:
    def sig(x):
        return "sin dato" if x is None else (", ".join(x) or "sin señal")
    lines = ["# Entre mercados: inglés y español", "",
             "Cada columna es un mercado aparte: las cifras de los dos idiomas no se suman ni se comparan como si "
             "fueran una sola. La demanda en inglés es una señal de lo que puede venir, no una cifra de demanda en "
             "español.", "",
             "| Tema (español) | Validación en español | Tema (inglés) | Traducción | Señales en inglés | "
             f"Videos en español, últimos {days:g} días | Señales en español | Lectura |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        chk = r.get("es_check", {})
        lect = r["verdict"] + ("; " + "; ".join(r["notes"]) if r["notes"] else "")
        lines.append(f"| {r['es_label']} | {chk.get('status', 'sin dato')}: {chk.get('evidence', '')} | "
                     f"{r.get('en_label') or 'sin traducción'} | {translation_label(r)} | {sig(r['en_signals'])} | "
                     f"{'sin dato' if r['es_recent'] is None else r['es_recent']} | {sig(r['es_signals'])} | {lect} |")
    tests = [r for r in rows if r["short_test"]]
    if tests:
        lines += ["", "## Prueba barata antes de un video largo", ""]
        lines += [f"- **{r['es_label']}:** haz primero un Short sobre el tema. Si en español responde, sigue con el "
                  "video largo; si no, perdiste poco." for r in tests]
    lines += ["", "La única prueba definitiva es cómo rinde tu propio video. Estas señales bajan el riesgo, pero no "
              "lo dejan en cero.", ""]
    return "\n".join(lines)
