"""Niche relevance: does an item talk about YOUR niche, or only share a word with it?

"Python" is a programming language and a snake. The radar searches by words, so without this a
news story about a python in Florida counted as a mention of your topic. This module gives every
radar item a relevance score between 0 and 1 and a verdict (cuenta / fuera) with its reason.

Signals, in the order they decide:

1. Excluded and sense words. `niche.exclude` drops an item anywhere. `[radar.sentidos]` lists, per
   term, words that confirm the meaning you want ("si") and words of another meaning ("no"):
     - a "no" word and no "si" word  -> fuera
     - a "si" word                   -> cuenta
2. Trusted sources (`confiar_en`, default your watched YouTube channels and GitHub): you chose
   those channels, and everything on GitHub is code. They count, and their titles teach the
   profile new words.
3. Evidence from the title. Each word or phrase that points to your niche adds evidence, and the
   pieces are combined as independent clues (noisy-OR): score = 1 - (1 - w1)(1 - w2)...
     0.6  one of your search terms that is NOT ambiguous (not listed in [radar.sentidos])
     0.6  a declared niche word: [niche] keywords, nicho_en and the starter vocabularies in
          `lexicos` (raxcs/saber/lexicos.toml). The "si" sense words only act next to their term.
     0.6  a version number like 3.15 next to the term (a snake has no versions)
     0.3  a word learned from 2 or more reference titles (watched channels, trusted sources,
          niche.description, your own titles) that is not common in all titles
     0.15 a word learned from one reference title
   Words that point nowhere ("llega", "sale", "today") add nothing and take nothing away. An
   ambiguous term (one listed in [radar.sentidos]) adds nothing: every "python" search result
   contains "python", so it cannot say which python it is. A reference title is scored without its
   own words (leave-one-out), so it does not vote for itself.
4. Your marks (`raxcs radar --marcar URL si|no`): with `min_marcas` marks of each kind, a naive
   Bayes model (Laplace smoothing, equal priors) learned from YOUR judgments gives P(es de tu
   nicho). The score is then the mean of the evidence and that probability.
5. Optional embeddings (`usar_embeddings`, needs sentence-transformers and a one-time model
   download): the evidence becomes the cosine between the title and the niche description. Other
   scale: it has its own threshold.

cuenta = score >= umbral (0.4 by default: one declared word, or two learned ones). A title with no
other words (only "Python") has no context: it is counted or dropped by `sin_contexto` and marked
"sin contexto", never given a made-up score. The weights are starting settings, stated here and in
the report, not measured values.
"""
from __future__ import annotations

import math
import re
import tomllib
from collections import Counter
from importlib import resources

from . import signals
from .ideas import norm

STOP_EXTRA = set("""new nuevo nueva nuevos nuevas video videos via using use your tu tus our nuestro how why what que
como para por con sin del las los una uno the and for with from into this that are was is son esta este esto
hoy today now ahora vs ejemplo""".split())  # "ejemplo": the [EJEMPLO] marker of the practice files

W_TERM, W_DECLARED, W_VERSION, W_LEARNED, W_ONCE = 0.6, 0.6, 0.6, 0.3, 0.15
VERSION = re.compile(r"^v?\d+\.\d+(\.\d+)?$")

DEFAULTS = {"activar": True, "umbral": 0.4, "banda": 0.15, "dudosos": "aparte", "nicho_en": "",
            "confiar_en": ["youtube", "github"], "lexicos": ["programacion"], "sin_contexto": "contar", "min_marcas": 5,
            "usar_embeddings": False, "umbral_embeddings": 0.35, "perfil_viejo_dias": 90, "aviso_dudosos": 0.2,
            "dominios": []}
W_CONTEXT = 0.5  # a clue found only in the description or abstract weighs half


def dominio(texto: str) -> str:
    """"https://www.Minecraft.wiki/w/Redstone" -> "minecraft.wiki". The host is what Hacker News
    links carry, so a pasted address and a bare domain end up the same."""
    t = texto.strip().lower()
    t = re.sub(r"^[a-z][a-z0-9+.-]*://", "", t)
    t = re.split(r"[/?#:]", t, maxsplit=1)[0]
    return t.removeprefix("www.").strip(".")


def lexicons() -> dict:
    return tomllib.loads(resources.files("raxcs").joinpath("saber", "lexicos.toml").read_text(encoding="utf-8"))


def config(cfg: dict) -> dict:
    rc = cfg.get("radar", {}).get("relevancia", {})
    out = {**DEFAULTS, **{k: v for k, v in rc.items() if k in DEFAULTS}}
    out["sentidos"] = cfg.get("radar", {}).get("sentidos", {})
    niche = cfg.get("niche", {})
    out["descripcion"] = niche.get("description", "")
    out["keywords"] = niche.get("keywords", {})
    out["own_titles"] = niche.get("own_titles", [])
    out["exclude"] = niche.get("exclude", [])
    return out


def validate(cfg: dict) -> list[str]:
    radar = cfg.get("radar", {})
    rc = radar.get("relevancia", {}) if isinstance(radar, dict) else {}
    errs = []
    if not isinstance(rc, dict):
        return ["radar.relevancia debe ser una tabla [radar.relevancia]"]
    for k in ("umbral", "umbral_embeddings"):
        if k in rc and (not isinstance(rc[k], (int, float)) or isinstance(rc[k], bool) or not 0 <= rc[k] <= 1):
            errs.append(f"radar.relevancia.{k} debe ser un número entre 0 y 1")
    if "banda" in rc and (not isinstance(rc["banda"], (int, float)) or isinstance(rc["banda"], bool) or not 0 <= rc["banda"] < 1):
        errs.append("radar.relevancia.banda debe ser un número entre 0 y 1")
    if "aviso_dudosos" in rc and (not isinstance(rc["aviso_dudosos"], (int, float)) or not 0 < rc["aviso_dudosos"] <= 1):
        errs.append("radar.relevancia.aviso_dudosos debe ser un número entre 0 y 1")
    if "perfil_viejo_dias" in rc and (not isinstance(rc["perfil_viejo_dias"], int) or rc["perfil_viejo_dias"] < 1):
        errs.append("radar.relevancia.perfil_viejo_dias debe ser un entero mayor que 0")
    if "dudosos" in rc and rc["dudosos"] not in ("aparte", "contar"):
        errs.append("radar.relevancia.dudosos debe ser \"aparte\" o \"contar\"")
    for k in ("activar", "usar_embeddings"):
        if k in rc and not isinstance(rc[k], bool):
            errs.append(f"radar.relevancia.{k} debe ser true o false")
    if "sin_contexto" in rc and rc["sin_contexto"] not in ("contar", "descartar"):
        errs.append("radar.relevancia.sin_contexto debe ser \"contar\" o \"descartar\"")
    if "min_marcas" in rc and (not isinstance(rc["min_marcas"], int) or isinstance(rc["min_marcas"], bool)
                               or rc["min_marcas"] < 1):
        errs.append("radar.relevancia.min_marcas debe ser un entero mayor que 0")
    if "nicho_en" in rc and not isinstance(rc["nicho_en"], str):
        errs.append("radar.relevancia.nicho_en debe ser un texto con palabras separadas por comas")
    for k in ("confiar_en", "lexicos"):
        if k in rc and (not isinstance(rc[k], list) or any(not isinstance(x, str) for x in rc[k])):
            errs.append(f"radar.relevancia.{k} debe ser una lista de textos")
    if "dominios" in rc:
        if not isinstance(rc["dominios"], list) or any(not isinstance(x, str) for x in rc["dominios"]):
            errs.append("radar.relevancia.dominios debe ser una lista de textos, como [\"minecraft.wiki\"]")
        else:
            for x in rc["dominios"]:
                d = dominio(x)
                if "." not in d or " " in d:
                    errs.append(f"radar.relevancia.dominios: '{x}' no parece un sitio; escribe algo como \"minecraft.wiki\"")
    if isinstance(rc.get("lexicos"), list):
        known = lexicons()
        for x in rc["lexicos"]:
            if isinstance(x, str) and x not in known:
                errs.append(f"radar.relevancia.lexicos: '{x}' no existe; hay {', '.join(sorted(known))}")
    sent = radar.get("sentidos", {}) if isinstance(radar, dict) else {}
    if not isinstance(sent, dict):
        errs.append("radar.sentidos debe ser una tabla término = { si = [...], no = [...] }")
    else:
        for term, v in sent.items():
            if not isinstance(v, dict) or any(k not in ("si", "no") for k in v) or any(
                    not isinstance(v.get(k, []), list) or any(not isinstance(w, str) for w in v.get(k, []))
                    for k in ("si", "no")):
                errs.append(f"radar.sentidos.{term} debe ser {{ si = [palabras], no = [palabras] }}")
    return errs


# ---------- words ----------

def words(text: str) -> list[str]:
    """Unigrams, accent-free, without stop words."""
    return [w for w in signals.tokens(text) if "_" not in w]


def context(title: str, remove: set[str]) -> list[str]:
    """The title's informative words other than the ambiguous search terms."""
    out = []
    for w in words(title):
        if w in STOP_EXTRA or w.isdigit() or any(f in remove for f in _forms(w)):
            continue
        if w not in out:
            out.append(w)
    return out


def _forms(w: str) -> list[str]:
    """A word and its singular, so "libraries"/"library" and "algoritmos"/"algoritmo" match."""
    out = [w]
    if w.endswith("ies") and len(w) > 4:
        out.append(w[:-3] + "y")
    if w.endswith("es") and len(w) > 4:
        out.append(w[:-2])
    if w.endswith("s") and len(w) > 3:
        out.append(w[:-1])
    return out


def _has(text_words: set[str], hint: str) -> bool:
    h = words(hint)
    if not h:
        return False
    return all(any(f in text_words for f in _forms(x)) or x in text_words for x in h)


def _phrase_in(ctx_forms: list[set[str]], phrase: list[str]) -> bool:
    return all(any(p in fs for fs in ctx_forms) for p in phrase)


# ---------- the profile ----------

class Perfil:
    """declared: phrases that point to the niche on their own (weight 0.6).
    refs: titles that teach words (0.3 if in 2+ of them, 0.15 if in one). corpus: all titles, to
    leave out words that are common everywhere."""

    def __init__(self, declared: list[str], refs: list[str], corpus: list[str], terms: list[str] = (),
                 dominios: list[str] = ()):
        self.dominios = [d.lower().strip(".") for d in dominios if d]
        self.declared = []
        for d in declared:
            ws = words(d)
            if ws and ws not in self.declared:
                self.declared.append(ws)
        self.terms = [(t, words(t)) for t in terms if words(t)]
        self.refs, self.ref_df = {}, Counter()
        for t in refs:
            key = norm(t)
            if key in self.refs:
                continue
            ws = {f for w in context(t, set()) for f in _forms(w)}
            self.refs[key] = ws
            self.ref_df.update(ws)
        docs = [{f for w in words(t) for f in _forms(w)} for t in set(corpus) | set(refs)]
        self.n = len(docs)
        self.df = Counter(w for d in docs for w in d)

    def common(self, w: str) -> bool:
        """In more than 10 % of all titles (once there are 30 or more): it says nothing."""
        return self.n >= 30 and self.df.get(w, 0) / self.n > 0.10

    def evidence(self, title: str, remove: set[str], factor: float = 1.0, where: str = "",
                 own_key: str | None = None) -> tuple[float | None, list[str]]:
        """factor < 1 for extra context (a description, an abstract): it hints, the title decides."""
        ctx = context(title, remove)
        tw = {f for w in words(title) for f in _forms(w)}
        clues, used = [], set()
        for t, ws in self.terms:
            if _phrase_in([tw], ws):
                clues.append((t, W_TERM, "tu término"))
                used.update(f for w in ws for f in _forms(w))
        for w in list(ctx):
            if "." in w and not VERSION.match(w):
                site = next((d for d in self.dominios if w == d or w.endswith("." + d)), None)
                if site:
                    clues.append((site, W_DECLARED, "sitio de tu nicho"))
                ctx.remove(w)
        if not ctx and not clues:
            return None, []
        fs = [set(_forms(w)) for w in ctx]
        for ws in self.declared:
            if _phrase_in(fs, ws) and not all(any(f in used for f in _forms(w)) for w in ws):
                clues.append((" ".join(ws), W_DECLARED, "declarada"))
                used.update(f for w in ws for f in _forms(w))
        own = self.refs.get(norm(own_key or title), set()) if factor == 1.0 else set()
        for w in ctx:
            if w in used or any(f in used for f in _forms(w)):
                continue
            if VERSION.match(w):
                clues.append((w, W_VERSION, "versión"))
                continue
            forms = _forms(w)
            if any(self.common(f) for f in forms):
                continue
            c = max(self.ref_df.get(f, 0) - (1 if f in own else 0) for f in forms)
            if c >= 2:
                clues.append((w, W_LEARNED, "aprendida"))
            elif c == 1:
                clues.append((w, W_ONCE, "aprendida una vez"))
        rest = 1.0
        for _, wt, _ in clues:
            rest *= 1 - wt * factor
        return round(1 - rest, 2), [f"{c} ({k}{where})" for c, _, k in clues]


# ---------- your marks ----------

class Marcas:
    """Multinomial naive Bayes on your marked titles, Laplace smoothing, equal priors."""

    def __init__(self, marks: list[tuple[str, str]], remove: set[str], minimo: int = 5):
        self.n = Counter(m for _, m in marks)
        self.minimo = minimo
        self.ready = self.n["si"] >= minimo and self.n["no"] >= minimo
        self.counts = {"si": Counter(), "no": Counter()}
        for title, m in marks:
            self.counts[m].update(context(title, remove))
        self.vocab = set(self.counts["si"]) | set(self.counts["no"])
        self.tot = {k: sum(c.values()) for k, c in self.counts.items()}

    def why_not(self) -> str:
        return (f"sin dato (hacen falta {self.minimo} marcas de cada tipo; hay {self.n['si']} sí y "
                f"{self.n['no']} no)")

    def prob(self, title: str, remove: set[str]) -> float | None:
        if not self.ready:
            return None
        ctx = [w for w in context(title, remove) if w in self.vocab]
        if not ctx:
            return None
        v = len(self.vocab)
        logp = {k: sum(math.log((self.counts[k][w] + 1) / (self.tot[k] + v)) for w in ctx) for k in ("si", "no")}
        m = max(logp.values())
        e = {k: math.exp(x - m) for k, x in logp.items()}
        return round(e["si"] / (e["si"] + e["no"]), 2)


# ---------- embeddings (optional) ----------

def embedder(text: str):
    """Returns a function title -> cosine with `text`, or None when sentence-transformers is missing."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return None
    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    base = model.encode([text], normalize_embeddings=True)[0]
    return lambda title: round(float(sum(a * b for a, b in zip(model.encode([title], normalize_embeddings=True)[0], base))), 2)


# ---------- the judge ----------

class Juez:
    def __init__(self, rc: dict, terms: list[str], refs: list[str], corpus: list[str],
                 marks: list[tuple[str, str]] | None = None, embed=None, umbral: float | None = None):
        self.rc = rc
        self.sentidos = {norm(k): v for k, v in rc.get("sentidos", {}).items()}
        ambiguous = set(self.sentidos)
        self.terms = [t for t in terms if t]
        self.remove = set()
        clear = []
        for t in self.terms:
            if norm(t) in ambiguous:
                self.remove.update(words(t))
            else:
                clear.append(t)
        lex = lexicons()
        declared = [*rc.get("keywords", {}), *[x.strip() for x in rc.get("nicho_en", "").split(",") if x.strip()],
                    *[w for name in rc.get("lexicos", []) for w in lex.get(name, {}).get("palabras", [])]]
        declared = [d for d in declared if norm(d) not in ambiguous]
        learn = [*refs, rc.get("descripcion", ""), *rc.get("own_titles", [])]
        # sites of the starter vocabularies, plus your own (radar.relevancia.dominios)
        dominios = [d for name in rc.get("lexicos", []) for d in lex.get(name, {}).get("dominios", [])]
        dominios += [dominio(d) for d in rc.get("dominios", []) if dominio(d) and dominio(d) not in dominios]
        self.perfil = Perfil(declared, [x for x in learn if x], corpus, clear, dominios)
        self.huella_texto = "|".join(sorted(declared)) + "#" + "|".join(sorted(x for x in learn[len(refs):] if x)) + "#" + \
            repr(sorted((k, sorted(v.get("si", [])), sorted(v.get("no", []))) for k, v in rc.get("sentidos", {}).items())) + \
            ("#" + "|".join(sorted(dominio(d) for d in rc.get("dominios", []))) if rc.get("dominios") else "")
        self.marcas = Marcas(marks or [], self.remove, rc.get("min_marcas", 5))
        self.embed = embed
        self.metodo = "embeddings (coseno con la descripción del nicho)" if embed else "pistas del título"
        self.umbral = umbral if umbral is not None else (rc.get("umbral_embeddings", 0.35) if embed else rc.get("umbral", 0.4))
        self.banda = rc.get("banda", 0.15)
        self.exclude = [norm(x) for x in rc.get("exclude", [])]

    def _senses(self, title: str):
        tw = {f for w in words(title) for f in _forms(w)}
        si, no = [], []
        for term, v in self.sentidos.items():
            if not _has(tw, term):
                continue
            si += [w for w in v.get("si", []) if _has(tw, w)]
            no += [w for w in v.get("no", []) if _has(tw, w)]
        return si, no

    def judge(self, title: str, familia: str = "", contexto: str = "") -> dict:
        """estado: cuenta | dudoso | fuera. `cuenta` (bool) says whether it counts in the radar."""
        t = norm(title)
        out = {"valor": None, "perfil": None, "marcas": None, "estado": "cuenta", "cuenta": True, "motivo": "",
               "pistas": [], "veto": False}
        blocked = [x for x in self.exclude if x and x in t]
        si, no = self._senses(title)
        if blocked:
            return {**out, "estado": "fuera", "cuenta": False, "veto": True, "motivo": f"palabra excluida de tu nicho: {blocked[0]}"}
        if no and not si:
            return {**out, "estado": "fuera", "cuenta": False, "valor": 0.0, "veto": True,
                    "motivo": f"otro sentido del término: {no[0]}"}
        if si:
            return {**out, "valor": 1.0, "motivo": f"palabra de tu sentido: {si[0]}"}
        if familia and familia in self.rc.get("confiar_en", []):
            return {**out, "valor": 1.0, "motivo": f"fuente de tu nicho ({familia})"}
        if self.embed:
            p, clues = self.embed(title + (". " + contexto if contexto else "")), []
        else:
            p, clues = self.perfil.evidence(title, self.remove)
            if contexto and (p is None or p < self.umbral):
                p2, clues2 = self.perfil.evidence(contexto, self.remove | set(words(title)), W_CONTEXT,
                                                  ", en la descripción")
                clues2 = [c for c in clues2 if "tu término" not in c]
                if p2:
                    p = round(1 - (1 - (p or 0)) * (1 - p2), 2)
                    clues += clues2
        if p is None:
            keep = self.rc.get("sin_contexto", "contar") == "contar"
            return {**out, "estado": "cuenta" if keep else "fuera", "cuenta": keep,
                    "motivo": "sin contexto (el título no tiene otras palabras)"}
        m = self.marcas.prob(title, self.remove)
        val = p if m is None else round((p + m) / 2, 2)
        if val >= self.umbral:
            estado = "cuenta"
        elif val >= self.umbral - self.banda:
            estado = "dudoso"
        else:
            estado = "fuera"
        cuenta = estado == "cuenta" or (estado == "dudoso" and self.rc.get("dudosos", "aparte") == "contar")
        motivo = ", ".join(clues) if clues else "ninguna pista de tu nicho"
        if m is not None:
            motivo += f"; pistas {p:.2f}, tus marcas {m:.2f}"
        return {**out, "valor": val, "perfil": p, "marcas": m, "estado": estado, "cuenta": cuenta, "motivo": motivo,
                "pistas": clues}


def apply(juez: Juez, items: list[dict]) -> tuple[list[dict], list[dict]]:
    """Adds `relevancia` to every item. Returns (count, dropped)."""
    keep, drop = [], []
    for it in items:
        it["relevancia"] = juez.judge(it["titulo"], it.get("familia", ""), it.get("contexto") or "")
        (keep if it["relevancia"]["cuenta"] else drop).append(it)
    return keep, drop


def section(juez: Juez, items: list[dict], novel: list[dict] | None = None, avisos: list[str] | None = None,
            top: int = 15) -> list[str]:
    """Part 5 of radar.md: the score of each item, what was left out, the unsure band and what is new."""
    def v(r):
        return "sin contexto" if r["valor"] is None else f"{r['valor']:.2f}"

    def link(it):
        t = it["titulo"].replace("|", "/").replace("[", "(").replace("]", ")")
        return f"[{t}]({it['url']})" if str(it.get("url", "")).startswith("http") else t

    def row(it):
        return f"| {v(it['relevancia'])} | {link(it)} | {it.get('fuente') or it['familia']} | {it['relevancia']['motivo']} |"
    head = ["| Puntaje | Título | Fuente | Por qué |", "|---|---|---|---|"]
    by = {e: [i for i in items if i["relevancia"]["estado"] == e] for e in ("cuenta", "dudoso", "fuera")}
    low = juez.umbral - juez.banda
    dud = "cuentan" if juez.rc.get("dudosos", "aparte") == "contar" else "no cuentan, pero se muestran"
    L = ["", "## 5. Relevancia para tu nicho", "",
         "Cada elemento recibe un puntaje de 0 a 1 con las pistas de su título que apuntan a tu nicho: un término claro, "
         "una palabra declarada o una versión valen 0.6; una palabra aprendida de tus canales, 0.3 (o 0.15 si salió una "
         "sola vez); una pista que solo está en la descripción o el resumen vale la mitad. Las pistas se combinan como "
         "indicios independientes. Un término ambiguo de [radar.sentidos] no cuenta como pista.", "",
         f"- **Método:** {juez.metodo}.",
         f"- **Cuenta:** {juez.umbral:g} o más. **Dudoso:** de {max(low, 0):g} a {juez.umbral:g} ({dud}). **Fuera:** menos de {max(low, 0):g}.",
         "- **Tus marcas:** " + (f"{juez.marcas.n['si']} sí y {juez.marcas.n['no']} no, en uso."
                                 if juez.marcas.ready else juez.marcas.why_not() + "."),
         "- **Lista completa:** `output/radar-relevancia.csv`. Para probar otro umbral con lo ya leído: "
         "`raxcs radar --calibrar`.", "",
         f"{len(by['cuenta'])} de {len(items)} elementos de la ventana cuentan para tu nicho, {len(by['dudoso'])} "
         f"dudoso{'' if len(by['dudoso']) == 1 else 's'} y {len(by['fuera'])} fuera."]
    for a in avisos or []:
        L += ["", f"**Aviso:** {a}"]
    if by["fuera"]:
        L += ["", "### Fuera de tu nicho", ""] + head
        L += [row(it) for it in sorted(by["fuera"], key=lambda i: i["relevancia"]["valor"] or 0, reverse=True)[:top]]
        if len(by["fuera"]) > top:
            L.append(f"\n{len(by['fuera']) - top} más en `output/radar-relevancia.csv`.")
    if by["dudoso"]:
        L += ["", "### Dudosos", "", "Cerca del umbral. Revísalos: si uno es de tu nicho, márcalo con "
              "`raxcs radar --marcar URL si`; si no, con `no`. Con tus marcas el radar aprende.", ""] + head
        L += [row(it) for it in sorted(by["dudoso"], key=lambda i: i["relevancia"]["valor"], reverse=True)[:top]]
    near = sorted([i for i in by["cuenta"] if i["relevancia"]["perfil"] is not None and i["relevancia"]["valor"] < 1],
                  key=lambda i: i["relevancia"]["valor"])[:5]
    if near:
        L += ["", "### Cuentan, pero por poco", "", "Los de puntaje más bajo que sí cuentan. Si alguno no es de tu "
              "nicho, márcalo con `raxcs radar --marcar URL no`.", ""] + head
        L += [row(it) for it in near]
    L += ["", "### Nuevo y fuera de tu perfil", "",
          "Palabras que aparecen en varias fuentes a la vez entre lo que quedó dudoso o fuera (menos lo descartado por "
          "otro sentido o por niche.exclude). Tu perfil describe tu nicho de hoy, así que algo de verdad nuevo puede no "
          "parecerse a él: esta lista es para no perderlo."]
    if novel:
        L += ["", "| Tema | Fuentes | Menciones | Nuevo | Ejemplos |", "|---|---|---|---|---|"]
        for c in novel:
            nuevo = "sin dato (primera revisión)" if c.get("nuevo") is None else ("sí" if c["nuevo"] else "no")
            L.append(f"| {c['tema']} | {c['fuentes']} ({', '.join(c['familias'])}) | {c['menciones']} | {nuevo} | "
                     + "<br>".join(link(e) for e in c["ejemplos"]) + " |")
    else:
        L += ["", "Nada en esta revisión."]
    return L


def huella(juez: Juez) -> str:
    import hashlib
    return hashlib.sha256(juez.huella_texto.encode("utf-8")).hexdigest()[:16]


def warnings(juez: Juez, items: list[dict], perfil_desde: str | None, now, aviso: float, viejo_dias: int) -> list[str]:
    out = []
    if perfil_desde:
        from datetime import datetime
        days = (now - datetime.fromisoformat(perfil_desde)).days
        if days >= viejo_dias:
            out.append(f"tu perfil de nicho no cambia desde {perfil_desde[:10]} ({days} días): la descripción, las "
                       "palabras clave, los sentidos y los vocabularios son los mismos. Si tu canal cambió de enfoque, "
                       "ponlos al día en config.toml.")
    judged = [i for i in items if i["relevancia"]["valor"] is not None and i["relevancia"]["perfil"] is not None]
    dud = sum(1 for i in judged if i["relevancia"]["estado"] == "dudoso")
    if judged and dud / len(judged) > aviso:
        out.append(f"{dud} de {len(judged)} elementos puntuados quedaron dudosos (más del {aviso:.0%}). El perfil no "
                   "distingue bien lo de esta revisión: marca algunos con --marcar o agrega palabras a nicho_en o "
                   "[radar.sentidos].")
    return out


def calibrate(juez_factory, rows: list[tuple[str, str, str]], marks: list[tuple[str, str]],
              umbrales=(0.2, 0.3, 0.4, 0.5, 0.6, 0.7)) -> list[dict]:
    """rows: (titulo, familia, contexto) already stored. For each threshold, how many count, are unsure or
    are left out, and how the verdicts agree with your marks (judged WITHOUT the marks, so a mark
    does not grade itself)."""
    out = []
    for u in umbrales:
        j = juez_factory(u)
        st = Counter(j.judge(t, f, c)["estado"] for t, f, c in rows)
        si = [j.judge(t)["estado"] for t, m in marks if m == "si"]
        no = [j.judge(t)["estado"] for t, m in marks if m == "no"]
        out.append({"umbral": u, "cuenta": st["cuenta"], "dudoso": st["dudoso"], "fuera": st["fuera"],
                    "si_cuentan": (sum(1 for e in si if e == "cuenta"), len(si)),
                    "no_fuera": (sum(1 for e in no if e == "fuera"), len(no))})
    return out
