"""Facts library: the pages you saved on your PC, searchable, and the facts you take from them into a video.

raxcs does not download pages. Many wikis (the Minecraft Wiki among them) do not allow programs to
read them, so you open a page, read it and save it in the `fuentes` folder: Ctrl+S in the browser
(.html), a PDF (.pdf, needs `pip install pypdf`) or your own notes (.md or .txt, with a line
`Fuente: https://...`).

    importar   reads the folder: the page's address, title, license and its passages (paragraphs,
               list items and table rows, each under the heading it was in), into a local search
               index (SQLite FTS5, part of Python). A file that did not change is skipped; a file you
               deleted leaves the library.
    buscar     the best passages for your words (BM25), numbers and units marked.
    usar       writes YOUR sentence for one passage into the video's project.toml as [[facts]], with
               the passage number, the source and the section, and adds the source to [[sources]].
    lista      the sources in the library, with what is missing (address, license).

Why your own words: a fact cannot be owned, but a page's sentences can, and the Minecraft Wiki's
license (CC BY-NC-SA 3.0) does not allow commercial reuse of its text. `usar` warns if your sentence
copies 12 or more words in a row from the passage.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import tomllib
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

from .errors import UserError

EXT = (".html", ".htm", ".md", ".txt", ".pdf")
DEFAULTS = {"carpeta": "fuentes", "resultados": 8}
MIN_PASAJE = 40          # shorter blocks join the next one in the same section
MAX_PASAJE = 700         # longer blocks are cut at sentence ends
COPIA_PALABRAS = 12      # this many words in a row from the passage = copied

SCHEMA = """
CREATE TABLE IF NOT EXISTS hechos_fuentes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,   -- AUTOINCREMENT: a number is never given twice
    archivo TEXT UNIQUE NOT NULL,   -- path inside the fuentes folder
    huella TEXT NOT NULL,           -- sha256 of the file: unchanged files are skipped
    url TEXT, titulo TEXT, sitio TEXT, licencia TEXT,
    guardado TEXT,                  -- the file's date: when you saved the page
    importado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hechos_pasajes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,   -- so a passage number in a project never points to other text
    fuente INTEGER NOT NULL REFERENCES hechos_fuentes(id),
    orden INTEGER NOT NULL,
    seccion TEXT, texto TEXT NOT NULL
);
"""
FTS = "CREATE VIRTUAL TABLE IF NOT EXISTS hechos_fts USING fts5(texto, seccion, titulo, tokenize='unicode61 remove_diacritics 2')"

VACIAS = set("""a al ante con de del el en entre es la las lo los o para por que se sin su sus un una uno y
a an and are as at be by for from in is it of on or the to with como cual cuando donde mas muy pero""".split())

NUM = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)?)(\s*(?:%|ticks?|tics?|bloques?|blocks?|segundos?|seconds?|"
                 r"minutos?|minutes?|chunks?|niveles?|levels?|items?|ítems?|s\b|m\b))?", re.I)


# ---------- settings ----------

def settings(cfg: dict) -> dict:
    h = cfg.get("hechos", {})
    return {**DEFAULTS, **{k: v for k, v in (h.items() if isinstance(h, dict) else []) if k in DEFAULTS}}


def validate(cfg: dict) -> list[str]:
    h = cfg.get("hechos", {})
    if not isinstance(h, dict):
        return ["hechos debe ser una tabla [hechos]"]
    errs = []
    if "carpeta" in h and (not isinstance(h["carpeta"], str) or not h["carpeta"].strip()):
        errs.append("hechos.carpeta debe ser el nombre de una carpeta, como \"fuentes\"")
    if "resultados" in h and (not isinstance(h["resultados"], int) or isinstance(h["resultados"], bool)
                              or not 1 <= h["resultados"] <= 50):
        errs.append("hechos.resultados debe ser un entero de 1 a 50")
    return errs


# ---------- reading files ----------

def sitio(url: str | None) -> str:
    if not url:
        return ""
    t = re.sub(r"^[a-z][a-z0-9+.-]*://", "", url.strip().lower())
    return re.split(r"[/?#:]", t, maxsplit=1)[0].removeprefix("www.")


LICENCIA = re.compile(r"\b(CC[ -]BY(?:[ -](?:NC|SA|ND))*(?:[ -]\d\.\d)?|CC0(?: 1\.0)?|GFDL|dominio público|public domain)\b", re.I)


class _Html(HTMLParser):
    """Text blocks with the heading they are under. Skips scripts, menus, footers and the wiki parts
    that are not the article (table of contents, edit links, navigation boxes, categories)."""

    SKIP_TAGS = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "button", "svg"}
    # Whole class or id names, never a bare prefix: Wikipedia puts "vector-..." classes on <html> itself.
    SKIP_NAMES = {"toc", "mw-editsection", "navbox", "catlinks", "noprint", "mw-jump-link", "printfooter", "reflist",
                  "references", "reference", "sidebar", "mw-indicators", "cookie", "cookie-banner", "mw-navigation",
                  "mw-panel", "mw-head", "vector-menu", "vector-toc", "vector-header", "vector-header-container",
                  "vector-page-toolbar", "vector-column-start", "vector-column-end", "vector-main-menu",
                  "vector-sticky-header", "vector-dropdown", "vector-pinnable-header", "mw-footer", "siteSub",
                  "contentSub", "jump-to-nav", "mw-hidden-catlinks", "mw-normal-catlinks"}
    SKIP_STARTS = ("navbox", "vector-menu", "vector-toc", "vector-dropdown", "cookie")
    BLOCK = {"p", "li", "tr", "dd", "dt", "pre", "blockquote", "figcaption", "caption", "div"}
    HEAD = {"h1", "h2", "h3", "h4"}
    VOID = {"br", "img", "hr", "meta", "link", "input", "wbr", "source", "col", "area", "base"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []
        self.skip = 0
        self.blocks: list[tuple[str, str]] = []
        self.buf: list[str] = []
        self.heading: list[str] | None = None
        self.seccion = ""
        self.title = ""
        self.in_title = False
        self.url = ""
        self.h1 = ""
        self.headers: list[list[str]] = []   # one entry per open table: its column names, from a row of <th>
        self.rows: list[list[list]] = []     # one entry per open row: cells as [is_th, text parts]

    def _hidden(self, tag: str, at: dict) -> bool:
        if tag in self.SKIP_TAGS:
            return True
        names = (at.get("class") or "").split() + (at.get("id") or "").split()
        return any(n in self.SKIP_NAMES or n.startswith(self.SKIP_STARTS) for n in names)

    def handle_starttag(self, tag, attrs):
        at = dict(attrs)
        if tag == "link" and "canonical" in (at.get("rel") or "") and at.get("href", "").startswith("http"):
            self.url = self.url or at["href"]
        if tag == "meta" and at.get("property") == "og:url" and (at.get("content") or "").startswith("http"):
            self.url = self.url or at["content"]
        if tag in self.VOID:
            if tag == "br" and not self.skip:
                self._text(" ")
            return
        hide = self._hidden(tag, at)
        self.stack.append((tag, hide))
        if hide:
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "title":
            self.in_title = True
        elif tag in self.HEAD:
            self._flush()
            self.heading = []
        elif tag == "table":
            self._flush()
            self.headers.append([])
        elif tag == "tr":
            if not self.rows:
                self._flush()
            self.rows.append([])
        elif tag in ("td", "th") and self.rows:
            self.rows[-1].append([tag == "th", []])
        elif tag == "sup":
            self._text("^")          # 2<sup>31</sup> reads 2^31; a citation [1] is a "reference" and is skipped
        elif tag in self.BLOCK and not self.rows:
            self._flush()

    def handle_endtag(self, tag):
        if tag in self.VOID or tag not in (t for t, _ in self.stack):
            return  # a closing tag that was never opened (broken HTML) changes nothing
        was_hidden = False
        while self.stack:
            t, hide = self.stack.pop()
            if hide:
                self.skip -= 1
                was_hidden = True
            if t == tag:
                break
        if was_hidden or self.skip:
            return  # the end of something inside a skipped part (a navbox row) changes nothing
        if tag == "title":
            self.in_title = False
        elif tag == "table" and self.headers:
            self.headers.pop()
        elif tag == "tr" and self.rows:
            self._end_row(self.rows.pop())
        elif tag in self.HEAD and self.heading is not None:
            text = _clean(" ".join(self.heading))
            if tag == "h1":
                self.h1 = self.h1 or text
            else:
                self.seccion = text
            self.heading = None
        elif tag in self.BLOCK and not self.rows:
            self._flush()

    def _end_row(self, row: list[list]) -> None:
        cells = [(th, _clean("".join(parts))) for th, parts in row]
        header = self.headers[-1] if self.headers else []
        if cells and all(th for th, _ in cells):
            if self.headers:
                self.headers[-1] = [c for _, c in cells]
            return
        # a row reads as "Clics: 3 · Retardo: 4 ticks", so it makes sense alone
        named = [f"{header[i]}: {c}" if i < len(header) and header[i] and c else c for i, (_, c) in enumerate(cells)]
        text = " · ".join(x for x in named if x)
        if not text:
            return
        if self.rows and self.rows[-1]:
            self.rows[-1][-1][1].append(" " + text + " ")   # a table inside a cell stays in that cell
        else:
            self.blocks.append((self.seccion, text))

    def _text(self, data: str) -> None:
        if self.rows and self.rows[-1]:
            self.rows[-1][-1][1].append(data)
        elif self.heading is not None:
            self.heading.append(data)
        else:
            self.buf.append(data)

    def handle_data(self, data):
        if self.in_title:
            self.title += data
            return
        if self.skip:
            return
        self._text(data)

    def handle_comment(self, data):
        m = re.search(r"saved from url=\(\d+\)(\S+)", data)
        if m and m.group(1).startswith("http"):
            self.url = self.url or m.group(1)

    def _flush(self):
        text = _clean("".join(self.buf)).strip(" ·")
        self.buf = []
        if text:
            self.blocks.append((self.seccion, text))


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def leer_html(raw: str) -> dict:
    p = _Html()
    p.feed(raw)
    p.close()
    p._flush()
    lic = LICENCIA.search(raw)
    title = _clean(p.title) or p.h1
    return {"url": p.url, "titulo": title, "licencia": lic.group(1) if lic else "", "bloques": p.blocks}


def leer_texto(raw: str) -> dict:
    """Notes in .md or .txt. Lines `Fuente: URL`, `Título: ...` and `Licencia: ...` at the top are read
    as data; `#` headings become sections; blank lines separate passages."""
    url = titulo = lic = ""
    seccion, blocks, buf = "", [], []

    def flush():
        if buf:
            blocks.append((seccion, _clean(" ".join(buf))))
            buf.clear()

    for line in raw.splitlines():
        s = line.strip()
        m = re.match(r"^(fuente|url|source|t[ií]tulo|title|licencia|license)\s*:\s*(.+)$", s, re.I)
        if m and not blocks and not buf:
            k, v = m.group(1).lower(), m.group(2).strip()
            if k in ("fuente", "url", "source") and v.startswith("http"):
                url = v
            elif k in ("título", "titulo", "title"):
                titulo = v
            else:
                lic = v
            continue
        h = re.match(r"^#{1,4}\s+(.+)$", s)
        if h:
            flush()
            if not titulo and s.startswith("# "):
                titulo = h.group(1).strip()
            else:
                seccion = h.group(1).strip()
            continue
        if not s:
            flush()
        elif s.startswith(("- ", "* ", "|")):
            flush()
            buf.append(s.lstrip("-* ").strip("| ").replace(" | ", " · "))
            flush()
        else:
            buf.append(s)
    flush()
    return {"url": url, "titulo": titulo, "licencia": lic, "bloques": [b for b in blocks if b[1]]}


def leer_pdf(path: Path) -> dict:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise UserError(f"{path.name}: para leer PDF instala pypdf: pip install pypdf") from exc
    r = PdfReader(str(path))
    blocks = []
    for i, page in enumerate(r.pages, 1):
        for para in re.split(r"\n\s*\n", page.extract_text() or ""):
            if _clean(para):
                blocks.append((f"página {i}", _clean(para)))
    meta = r.metadata or {}
    raw = " ".join(b[1] for b in blocks[:50])
    lic = LICENCIA.search(raw)
    return {"url": "", "titulo": str(meta.get("/Title") or "") or path.stem, "licencia": lic.group(1) if lic else "",
            "bloques": blocks}


def pasajes(bloques: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Joins short blocks with the next one in the same section; cuts long ones at sentence ends."""
    out: list[tuple[str, str]] = []
    pend: tuple[str, str] | None = None
    for sec, text in bloques:
        if pend and pend[0] == sec:
            text = pend[1] + " " + text
        elif pend:
            out.append(pend)
        pend = None
        if len(text) < MIN_PASAJE:
            pend = (sec, text)
            continue
        while len(text) > MAX_PASAJE:
            cut = max(text.rfind(". ", 0, MAX_PASAJE), text.rfind("; ", 0, MAX_PASAJE))
            cut = cut + 1 if cut > MIN_PASAJE else MAX_PASAJE
            out.append((sec, text[:cut].strip()))
            text = text[cut:].strip()
        if text:
            out.append((sec, text))
    if pend:
        out.append(pend)
    return out


def leer(path: Path) -> dict:
    ext = path.suffix.lower()
    if ext == ".pdf":
        return leer_pdf(path)
    raw = path.read_bytes().decode("utf-8", errors="replace")
    return leer_html(raw) if ext in (".html", ".htm") else leer_texto(raw)


# ---------- the library ----------

def ensure(con: sqlite3.Connection) -> bool:
    """Creates the tables. Returns False when this Python's SQLite has no FTS5: search then falls back
    to counting words, slower and without BM25."""
    con.executescript(SCHEMA)
    try:
        con.execute(FTS)
    except sqlite3.OperationalError:
        return False
    # a library imported where SQLite had no FTS5 gets its index now
    n_fts = con.execute("SELECT COUNT(*) FROM hechos_fts").fetchone()[0]
    if n_fts != con.execute("SELECT COUNT(*) FROM hechos_pasajes").fetchone()[0]:
        con.execute("DELETE FROM hechos_fts")
        con.execute("INSERT INTO hechos_fts (rowid, texto, seccion, titulo) SELECT p.id, p.texto, p.seccion, f.titulo "
                    "FROM hechos_pasajes p JOIN hechos_fuentes f ON f.id = p.fuente")
        con.commit()
    return True


def importar(con: sqlite3.Connection, carpeta: Path, now: str | None = None) -> dict:
    if not carpeta.is_dir():
        raise UserError(f"No existe la carpeta {carpeta}. Créala y guarda ahí las páginas que leas "
                        "(Ctrl+S en el navegador, un PDF o tus notas .md)")
    fts = ensure(con)
    now = now or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    files = sorted(p for p in carpeta.rglob("*") if p.is_file() and p.suffix.lower() in EXT)
    seen, stats = set(), {"nuevos": 0, "cambiados": 0, "iguales": 0, "quitados": 0, "pasajes": 0, "errores": []}
    for f in files:
        rel = f.relative_to(carpeta).as_posix()
        seen.add(rel)
        try:
            huella = hashlib.sha256(f.read_bytes()).hexdigest()
            old = con.execute("SELECT id, huella FROM hechos_fuentes WHERE archivo = ?", (rel,)).fetchone()
            if old and old[1] == huella:
                stats["iguales"] += 1
                continue
            doc = leer(f)
        except UserError as exc:
            stats["errores"].append(str(exc))
            continue
        except Exception as exc:  # a broken or locked PDF, a file in use: skip it, keep the rest
            stats["errores"].append(f"{rel}: no se pudo leer ({type(exc).__name__}: {exc})")
            continue
        ps = pasajes(doc["bloques"])
        if old:
            _borrar(con, old[0], fts)
            stats["cambiados"] += 1
        else:
            stats["nuevos"] += 1
        guardado = datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).date().isoformat()
        cur = con.execute("INSERT INTO hechos_fuentes (archivo, huella, url, titulo, sitio, licencia, guardado, importado) "
                          "VALUES (?,?,?,?,?,?,?,?)", (rel, huella, doc["url"] or None, doc["titulo"] or f.stem,
                                                       sitio(doc["url"]), doc["licencia"] or None, guardado, now))
        fid = cur.lastrowid
        for i, (sec, text) in enumerate(ps):
            pid = con.execute("INSERT INTO hechos_pasajes (fuente, orden, seccion, texto) VALUES (?,?,?,?)",
                              (fid, i, sec, text)).lastrowid
            if fts:
                con.execute("INSERT INTO hechos_fts (rowid, texto, seccion, titulo) VALUES (?,?,?,?)",
                            (pid, text, sec, doc["titulo"] or f.stem))
        stats["pasajes"] += len(ps)
    for fid, rel in con.execute("SELECT id, archivo FROM hechos_fuentes").fetchall():
        if rel not in seen:
            _borrar(con, fid, fts)
            stats["quitados"] += 1
    con.commit()
    stats["total_fuentes"] = con.execute("SELECT COUNT(*) FROM hechos_fuentes").fetchone()[0]
    stats["total_pasajes"] = con.execute("SELECT COUNT(*) FROM hechos_pasajes").fetchone()[0]
    return stats


def _borrar(con, fid: int, fts: bool) -> None:
    if fts:
        con.execute("DELETE FROM hechos_fts WHERE rowid IN (SELECT id FROM hechos_pasajes WHERE fuente = ?)", (fid,))
    con.execute("DELETE FROM hechos_pasajes WHERE fuente = ?", (fid,))
    con.execute("DELETE FROM hechos_fuentes WHERE id = ?", (fid,))


def palabras(consulta: str) -> list[str]:
    ws = re.findall(r"\w+", consulta.lower())
    kept = [w for w in ws if _sin_tildes(w) not in VACIAS]
    return kept or ws


def raiz(w: str) -> str:
    """A rough plural cut, so a search finds both forms: relojes -> reloj, ticks -> tick, bloques -> bloqu.
    The search then adds * (starts with), which finds the longer forms."""
    if len(w) >= 6 and w.endswith("es"):
        return w[:-2]
    if len(w) >= 5 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _sin_tildes(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def buscar(con: sqlite3.Connection, consulta: str, n: int = 8) -> dict:
    """Returns {"modo": "todas" | "alguna" | "contar", "resultados": [...]}. "todas": every word of the
    query is in the passage; "alguna": nothing had all of them, so any of them."""
    fts = ensure(con)
    ws = palabras(consulta)
    if not ws:
        raise UserError("Escribe qué buscar, por ejemplo: raxcs hechos buscar \"reloj de redstone\"")
    cols = ("SELECT p.id, p.seccion, p.texto, f.titulo, f.url, f.sitio, f.licencia, f.archivo, f.guardado "
            "FROM hechos_pasajes p JOIN hechos_fuentes f ON f.id = p.fuente")
    if fts:
        for modo, joiner in (("todas", " AND "), ("alguna", " OR ")):
            # a word of 4 letters or more finds its other forms: relojes -> "reloj"* -> reloj, relojes
            q = joiner.join('"' + raiz(w).replace('"', "") + '"' + ("*" if len(w) >= 4 else "") for w in ws)
            rows = con.execute(f"{cols} JOIN hechos_fts ON hechos_fts.rowid = p.id WHERE hechos_fts MATCH ? "
                               "ORDER BY bm25(hechos_fts, 1.0, 0.5, 0.3) LIMIT ?", (q, n)).fetchall()
            if rows or modo == "alguna":
                return {"modo": modo, "palabras": ws, "resultados": [_fila(r) for r in rows]}
    nws = [_sin_tildes(raiz(w)) for w in ws]
    scored = []
    for r in con.execute(cols).fetchall():
        t = _sin_tildes(r[2] + " " + (r[1] or "") + " " + (r[3] or ""))
        hits = sum(1 for w in nws if re.search(rf"\b{re.escape(w)}" + ("" if len(w) >= 4 else r"\b"), t))
        if hits:
            scored.append((-hits, r[0], r))
    scored.sort()
    return {"modo": "contar", "palabras": ws, "resultados": [_fila(r) for _, _, r in scored[:n]]}


def _fila(r) -> dict:
    keys = ("id", "seccion", "texto", "titulo", "url", "sitio", "licencia", "archivo", "guardado")
    return dict(zip(keys, tuple(r)))


def pasaje(con: sqlite3.Connection, pid: int) -> dict:
    ensure(con)
    r = con.execute("SELECT p.id, p.seccion, p.texto, f.titulo, f.url, f.sitio, f.licencia, f.archivo, f.guardado "
                    "FROM hechos_pasajes p JOIN hechos_fuentes f ON f.id = p.fuente WHERE p.id = ?", (pid,)).fetchone()
    if not r:
        raise UserError(f"No hay pasaje {pid}. Búscalo con raxcs hechos buscar; si cambiaste el archivo, "
                        "los números cambian al importar de nuevo")
    return _fila(r)


def lista(con: sqlite3.Connection) -> list[dict]:
    ensure(con)
    rows = con.execute("SELECT f.archivo, f.titulo, f.url, f.sitio, f.licencia, f.guardado, COUNT(p.id) "
                       "FROM hechos_fuentes f LEFT JOIN hechos_pasajes p ON p.fuente = f.id "
                       "GROUP BY f.id ORDER BY f.archivo").fetchall()
    return [dict(zip(("archivo", "titulo", "url", "sitio", "licencia", "guardado", "pasajes"), tuple(r))) for r in rows]


def no_comercial(lic: str | None) -> bool:
    return bool(lic) and bool(re.search(r"\bNC\b", lic.upper().replace("-", " ")))


# ---------- showing results ----------

def marcar(texto: str) -> str:
    """Numbers and their units in bold: 4 ticks -> **4 ticks**."""
    return NUM.sub(lambda m: f"**{m.group(0).strip()}**", texto)


def recorte(texto: str, ws: list[str], largo: int = 320) -> str:
    if len(texto) <= largo:
        return texto
    t = _sin_tildes(texto)
    pos = min((t.find(_sin_tildes(w)) for w in ws if _sin_tildes(w) in t), default=0)
    start = max(0, pos - largo // 3)
    cut = texto[start:start + largo]
    return ("… " if start else "") + cut.strip() + " …"


def fuente_label(r: dict) -> str:
    return f"{r['titulo']} ({r['sitio']})" if r.get("sitio") else r["titulo"]


def to_markdown(res: dict, consulta: str) -> str:
    L = [f"# Hechos para «{consulta}»", ""]
    modo = {"todas": "pasajes con todas tus palabras", "alguna": "ningún pasaje tenía todas tus palabras; "
            "estos tienen alguna", "contar": "búsqueda sin FTS5: ordenado por cuántas de tus palabras tiene"}[res["modo"]]
    L += [f"Palabras: {', '.join(res['palabras'])}. {modo.capitalize()}. Los números y sus unidades van en negrita.", ""]
    if not res["resultados"]:
        L += ["Nada. Prueba otras palabras, o guarda más páginas en tu carpeta de fuentes y corre `raxcs hechos importar`."]
    for r in res["resultados"]:
        src = f"[{fuente_label(r)}]({r['url']})" if r.get("url") else f"{fuente_label(r)} (sin dirección: {r['archivo']})"
        lic = f" · licencia {r['licencia']}" + (" (no comercial: usa el dato con tus palabras)" if no_comercial(r["licencia"]) else "") \
            if r.get("licencia") else ""
        L += [f"## Pasaje {r['id']}" + (f" · {r['seccion']}" if r.get("seccion") else ""), "",
              marcar(r["texto"]), "", f"Fuente: {src}{lic} · guardada el {r['guardado']}", ""]
    L += ["Para usar uno en un video, con tus palabras:", "",
          "```", "raxcs hechos usar NÚMERO --proyecto projects/tu-video --texto \"tu frase\" --seccion \"título de la sección\"", "```"]
    return "\n".join(L) + "\n"


# ---------- into a project ----------

def _norm_words(s: str) -> list[str]:
    return re.findall(r"\w+", _sin_tildes(s))


def copiado(frase: str, texto: str, n: int = COPIA_PALABRAS) -> bool:
    """True if the sentence shares n or more words in a row with the passage."""
    a, b = _norm_words(frase), _norm_words(texto)
    if len(a) < n:  # a short sentence counts as copied only if all of it, 6 words or more, is in the passage
        return len(a) >= 6 and any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))
    grams = {tuple(b[i:i + n]) for i in range(len(b) - n + 1)}
    return any(tuple(a[i:i + n]) in grams for i in range(len(a) - n + 1))


def _toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def usar(project_path: Path, r: dict, frase: str, seccion: str = "") -> dict:
    """Appends [[facts]] (and [[sources]] if the address is new) to project.toml. Keeps the file as it
    was if the result would not be valid."""
    from .brief import validate_project
    path = project_path / "project.toml" if project_path.is_dir() else project_path
    if not path.is_file():
        raise UserError(f"No existe el proyecto {path}. Crea uno con `raxcs new <nombre>`")
    frase = frase.strip()
    if not frase:
        raise UserError("Escribe el hecho con tus palabras en --texto")
    before = path.read_text(encoding="utf-8")
    p = tomllib.loads(before)
    titles = [s.get("title", "") for s in p.get("sections", [])]
    avisos = []
    if seccion and _sin_tildes(seccion) not in [_sin_tildes(t) for t in titles]:
        avisos.append(f"la sección «{seccion}» no está en el guion; secciones: {', '.join(titles) or 'ninguna'}")
    if copiado(frase, r["texto"]):
        avisos.append(f"tu frase copia {COPIA_PALABRAS} palabras o más seguidas de la página; escríbela con tus palabras"
                      + (f" (la licencia {r['licencia']} no permite usar su texto en un canal con ingresos)"
                         if no_comercial(r.get("licencia")) else ""))
    block = ["", "[[facts]]", f"texto = {_toml_str(frase)}", f"pasaje = {int(r['id'])}",
             f"fuente = {_toml_str(fuente_label(r))}"]
    if r.get("url"):
        block.append(f"url = {_toml_str(r['url'])}")
    if seccion:
        block.append(f"seccion = {_toml_str(seccion)}")
    if r.get("licencia"):
        block.append(f"licencia = {_toml_str(r['licencia'])}")
    nueva_fuente = bool(r.get("url")) and r["url"] not in [s.get("url") for s in p.get("sources", [])]
    if nueva_fuente:
        block += ["", "[[sources]]", f"label = {_toml_str(fuente_label(r))}", f"url = {_toml_str(r['url'])}"]
    if not r.get("url"):
        avisos.append("la fuente no tiene dirección: ábrela, copia la dirección y agrégala como url en [[facts]] y [[sources]]")
    after = before.rstrip("\n") + "\n" + "\n".join(block) + "\n"
    try:
        problems = validate_project(tomllib.loads(after))
    except tomllib.TOMLDecodeError as exc:
        problems = [str(exc)]
    if problems:
        raise UserError(f"No se cambió {path}: el resultado no sería válido ({'; '.join(problems)})")
    path.write_text(after, encoding="utf-8")
    return {"archivo": str(path), "nueva_fuente": nueva_fuente, "avisos": avisos}


# ---------- in the brief ----------

def validate_facts(p: dict) -> list[str]:
    errs = []
    facts = p.get("facts", [])
    if not isinstance(facts, list):
        return ["facts debe ser una lista: [[facts]]"]
    for i, f in enumerate(facts, 1):
        if not isinstance(f, dict) or not str(f.get("texto", "")).strip():
            errs.append(f"el hecho {i} necesita texto")
        elif f.get("url") and not str(f["url"]).startswith(("http://", "https://")):
            errs.append(f"el hecho {i}: url debe empezar con http(s)")
        elif "seccion" in f and not isinstance(f["seccion"], str):
            errs.append(f"el hecho {i}: seccion debe ser el título de una sección, entre comillas")
        elif "pasaje" in f and (not isinstance(f["pasaje"], int) or isinstance(f["pasaje"], bool)):
            errs.append(f"el hecho {i}: pasaje debe ser un número")
    return errs


def por_seccion(p: dict) -> tuple[dict[str, list[dict]], list[dict], list[str]]:
    """Facts grouped under the script's sections; facts with no known section; sections with none."""
    titles = [s.get("title", "") for s in p.get("sections", [])]
    key = {_sin_tildes(t): t for t in titles}
    grupos: dict[str, list[dict]] = {t: [] for t in titles}
    sueltos = []
    for f in p.get("facts", []):
        t = key.get(_sin_tildes(f.get("seccion", "")))
        (grupos[t] if t else sueltos).append(f)
    vacias = [t for t in titles if not grupos[t]]
    return grupos, sueltos, vacias


def fact_line(f: dict) -> str:
    src = f"[{f.get('fuente') or 'fuente'}]({f['url']})" if f.get("url") else \
        f"{f.get('fuente') or 'fuente sin nombre'} (**sin dirección**)"
    return f"- {f['texto']} · {src}"
