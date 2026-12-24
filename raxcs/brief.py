"""Research brief + script draft for one video, from a project.toml.

The brief is the skeleton you correct and say in your own words. It enforces the parts YouTube
treats as "your own contribution": a demo, your code or data, and your opinion. A brief whose
project lacks them fails `check_authenticity` and the publish step refuses to build the pack.
Optional: `--llm ollama` asks a local model (http://localhost:11434) for a first draft of the
spoken lines. Nothing leaves your PC.
"""
from __future__ import annotations

import json
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

from .errors import UserError

REQUIRED_OWN = {
    "demo": "una demo o resultado tuyo en pantalla",
    "own_take": "tu opinión o conclusión, no un resumen de otros",
}


VOICES = ("real", "clone_fixes", "clone_main")


def load_project(path: str | Path) -> dict:
    """Reads and checks a project.toml. Accepts the file or the folder that holds it."""
    path = Path(path)
    if path.is_dir():
        path = path / "project.toml"
    if not path.exists():
        raise UserError(f"No existe el proyecto {path}. Crea uno con `raxcs new <nombre>`")
    try:
        with open(path, "rb") as fh:
            p = tomllib.load(fh)
    except tomllib.TOMLDecodeError as exc:
        raise UserError(f"{path} no es TOML válido: {exc}") from exc
    problems = validate_project(p)
    if problems:
        raise UserError(f"{path}: " + "; ".join(problems))
    p["_dir"] = str(path.resolve().parent)
    p["_path"] = str(path.resolve())
    return p


def validate_project(p: dict) -> list[str]:
    """Structural problems that would break a command. Missing own contribution is not here:
    that is check_authenticity, a warning in brief and an error in publish."""
    errs = []
    v = p.get("video")
    if not isinstance(v, dict):
        return ["falta la tabla [video]"]
    if not str(v.get("working_title", "")).strip():
        errs.append("falta video.working_title")
    if v.get("voice", "real") not in VOICES:
        errs.append(f"video.voice debe ser uno de {list(VOICES)}")
    if v.get("kind", "evergreen") not in ("evergreen", "trend"):
        errs.append("video.kind debe ser \"evergreen\" o \"trend\"")
    for k in ("title_options", "tags"):
        if k in v and (not isinstance(v[k], list) or not all(isinstance(x, str) for x in v[k])):
            errs.append(f"video.{k} debe ser una lista de textos")
    secs = p.get("sections", [])
    if not isinstance(secs, list):
        return errs + ["sections debe ser una lista de [[sections]]"]
    last = -1
    for i, sec in enumerate(secs, 1):
        st = sec.get("start")
        if not isinstance(st, (int, float)) or isinstance(st, bool) or st < 0:
            errs.append(f"la sección {i} necesita start en segundos (número)")
            continue
        if not str(sec.get("title", "")).strip():
            errs.append(f"la sección {i} necesita title")
        if st <= last:
            errs.append(f"la sección {i} empieza antes o igual que la anterior")
        if "cues" in sec and not isinstance(sec["cues"], list):
            errs.append(f"la sección {i}: cues debe ser una lista de palabras")
        last = st
    from .hechos import validate_facts
    errs += validate_facts(p)
    for i, src in enumerate(p.get("sources", []), 1):
        if not src.get("label") or not str(src.get("url", "")).startswith(("http://", "https://")):
            errs.append(f"la fuente {i} necesita label y una url http(s)")
    return errs


def check_authenticity(p: dict) -> list[str]:
    v = p.get("video", {})
    problems = [f"Falta {desc} (campo video.{k})" for k, desc in REQUIRED_OWN.items() if not v.get(k)]
    if not p.get("sections"):
        problems.append("El guion no tiene secciones")
    return problems


def _fmt(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def brief_markdown(p: dict, saber: list[str] | None = None) -> str:
    """saber: lines from conocimiento.seccion(); empty when nothing applies."""
    v = p["video"]
    out = [f"# Brief: {v['working_title']}", "",
           f"**Tipo:** {v.get('kind', 'evergreen')} · **Duración objetivo:** {v.get('target_minutes', 10)} min · "
           f"**Voz:** {v.get('voice', 'real')}", "",
           f"**Promesa al espectador:** {v.get('promise', '')}", "",
           f"**Tu aporte propio:** demo: {v.get('demo', '—')}; opinión: {v.get('own_take', '—')}", ""]
    problems = check_authenticity(p)
    if problems:
        out += ["> **Antes de grabar:** " + "; ".join(problems), ""]
    out += ["## Gancho (primeros 30 segundos)", "", v.get("hook", "_Escribe el gancho: un caso concreto y el resultado antes de explicar._"), ""]
    from .hechos import fact_line, por_seccion
    grupos, sueltos, vacias = por_seccion(p)
    out += ["## Estructura", ""]
    if p.get("facts") and vacias:
        out += [f"> **Secciones sin hechos ({len(vacias)} de {len(p.get('sections', []))}):** " + "; ".join(vacias)
                + ". Busca con `raxcs hechos buscar` o di en pantalla que es tu opinión.", ""]
    for s in p.get("sections", []):
        out.append(f"### {_fmt(s['start'])} · {s['title']}")
        out.append(s.get("notes", ""))
        if s.get("show"):
            out.append(f"_En pantalla:_ {s['show']}")
        if grupos.get(s["title"]):
            out += ["", "_Hechos:_"] + [fact_line(f) for f in grupos[s["title"]]]
        out.append("")
    if sueltos:
        out += ["## Hechos sin sección", "", "Ponles `seccion` con el título de una sección del guion.", ""] + \
            [fact_line(f) for f in sueltos] + [""]
    srcs = p.get("sources", [])
    if srcs:
        out += ["## Fuentes a citar", ""] + [f"- [{s['label']}]({s['url']})" for s in srcs] + [""]
    out += list(saber or [])
    out += ["## Lista antes de grabar", "",
            "- [ ] Cada dato del guion tiene fuente abierta y leída",
            "- [ ] Los ejemplos con personas o negocios son inventados y se dice en pantalla",
            "- [ ] La demo carga antes de grabar (plan gratis tarda en despertar)", ""]
    return "\n".join(out)


LANG_NAMES = {"español": "Spanish", "espanol": "Spanish", "english": "English", "inglés": "English",
              "ingles": "English", "portugués": "Portuguese", "portugues": "Portuguese"}


def llm_prompt(p: dict, niche: str = "", lang: str = "en") -> str:
    """The prompt for a local model. lang="en" writes the instructions in English and asks for the answer
    in the video's language; lang="es" writes everything in Spanish. Your content (title, hook, sections,
    demo, opinion) is never translated: it goes in as you wrote it."""
    v = p["video"]
    secs = "\n".join(f"- {s['title']}: {s.get('notes','')}" for s in p.get("sections", []))
    language = v.get("language", "Español")
    if lang == "es":
        about = f" El canal trata de: {niche.strip()}" if niche.strip() else ""
        return (
            f"Eres editor de guiones para un canal de YouTube en {language.lower()}.{about} "
            "Escribe las frases habladas de cada sección, cortas, en primera persona, "
            "sin relleno ni saludos. No inventes datos: donde falte un número escribe [DATO]. "
            f"Título de trabajo: {v['working_title']}. Gancho: {v.get('hook','')}. Secciones:\n{secs}\n"
            f"Demo propia que se muestra: {v.get('demo','')}. Opinión del autor: {v.get('own_take','')}."
        )
    out_lang = LANG_NAMES.get(language.strip().lower(), language)
    about = f" Channel topic: {niche.strip()}" if niche.strip() else ""
    return (
        f"You edit scripts for a YouTube channel in {out_lang}.{about} Write the spoken lines for each section: "
        "short, first person, no filler, no greetings. Never invent data: where a number is missing write [DATO]. "
        f"Write your whole answer in {out_lang}. Working title: {v['working_title']}. Hook: {v.get('hook','')}. "
        f"Sections:\n{secs}\nOwn demo shown: {v.get('demo','')}. Author's view: {v.get('own_take','')}."
    )


def _ollama(body: dict, host: str, model: str) -> dict:
    req = urllib.request.Request(f"{host}/api/generate", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        hint = f" ¿Descargaste el modelo? ollama pull {model}" if exc.code == 404 else ""
        raise UserError(f"Ollama respondió {exc.code}.{hint}") from exc
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise UserError(f"No pude hablar con Ollama en {host} ({exc}). Ábrelo o instala desde ollama.com; "
                        "el brief y el prompt ya están escritos sin él.") from exc


def draft_with_ollama(p: dict, model: str = "llama3.1:8b", host: str = "http://localhost:11434",
                      niche: str = "", lang: str = "en") -> dict:
    """Local model only: the prompt goes to Ollama on this machine, nothing leaves it. Returns the text
    and the token counts Ollama itself reports (prompt_eval_count, eval_count), or None when it does not."""
    data = _ollama({"model": model, "prompt": llm_prompt(p, niche, lang), "stream": False}, host, model)
    if not data.get("response"):
        raise UserError(f"Ollama no devolvió texto: {data.get('error', 'respuesta vacía')}")
    return {"text": data["response"], "prompt_tokens": data.get("prompt_eval_count"),
            "output_tokens": data.get("eval_count")}


def measure_prompts(p: dict, model: str = "llama3.1:8b", host: str = "http://localhost:11434",
                    niche: str = "") -> dict:
    """Counts the prompt tokens of both versions with the model's own tokenizer: each prompt is sent with
    num_predict = 1, so the model writes one token only. Characters are counted here, without a model."""
    out = {}
    for lang in ("es", "en"):
        text = llm_prompt(p, niche, lang)
        data = _ollama({"model": model, "prompt": text, "stream": False, "options": {"num_predict": 1}}, host, model)
        out[lang] = {"chars": len(text), "tokens": data.get("prompt_eval_count")}
    return out
