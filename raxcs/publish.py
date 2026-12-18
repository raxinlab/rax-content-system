"""Upload pack: everything you paste into YouTube Studio, checked against YouTube's limits.

This module never uploads. You review the pack and upload by hand in Studio.

AI disclosure (YouTube help page "Disclosing use of altered or synthetic content", read 2026-12-17):
  - Cloning your own voice for voice-overs or dubs is listed as NOT requiring disclosure.
  - Using AI for outlines, scripts, titles, thumbnails, captions is NOT required either.
  - Realistic altered or synthetic people, events or scenes DO require "AI use: Yes".
YouTube's July 2026 clarification says AI personas of real people discussing finance, health or
legal topics are not monetizable. So when a cloned voice narrates most of a video on a finance
topic (`finance_topic = true`), this pack recommends a voluntary disclosure.

Limits checked: title 100 characters, description 5000, no < or > in the description, tags 500
characters in total, Shorts up to 180 seconds (YouTube Help, read 2026-12-17).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .brief import check_authenticity

LIMITS = {"title_max": 100, "description_max": 5000, "tags_total_max": 500, "short_max_seconds": 180}
CLONE_LINE = "Parte de la narración usa una versión de mi voz generada con IA, con mi consentimiento."
FIN_DISCLAIMER = "Contenido educativo. No es asesoría financiera."


def ai_disclosure(v: dict) -> tuple[str, str]:
    voice, finance = v.get("voice", "real"), v.get("finance_topic", False)
    if voice == "real":
        return "No", "Tu voz real: no hace falta marcar nada."
    if voice == "clone_fixes":
        return "No (opcional)", "Voz clonada solo en frases sueltas: YouTube no lo exige. Puedes marcarlo si prefieres."
    if finance:
        return ("Sí (voluntario)", "La voz clonada narra buena parte de un video de finanzas: marca "
                "\"Uso de IA: Sí\" en Atributos y deja la línea de la descripción.")
    return ("No (opcional)", "Clonar tu propia voz no requiere marcarlo según YouTube. La descripción "
            "lo dice igual, por transparencia.")


def build_description(p: dict, chapters_txt: str) -> str:
    v, links = p["video"], p.get("links", {})
    parts = [v.get("description_lead", "").strip(), ""]
    labels = {"demo": "Pruébalo tú", "repo": "Código", "site": "Sitio", "linkedin": "LinkedIn"}
    for k, lab in labels.items():
        if links.get(k):
            parts.append(f"{lab}: {links[k]}")
    if chapters_txt.strip():
        parts += ["", "Capítulos", chapters_txt.strip()]
    if v.get("disclaimer"):
        parts += ["", v["disclaimer"]]
    if v.get("finance_topic", False):
        parts.append(FIN_DISCLAIMER)
    if v.get("voice") == "clone_main":
        parts += ["", CLONE_LINE]
    srcs = p.get("sources", [])
    if srcs:
        parts += ["", "Fuentes"] + [f"{s['label']}: {s['url']}" for s in srcs]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(parts)).strip() + "\n"


def validate(p: dict, description: str) -> list[str]:
    errs = list(check_authenticity(p))
    v = p["video"]
    titles = v.get("title_options", [])
    if not titles:
        errs.append("Falta al menos un título en video.title_options")
    for t in titles:
        if len(t) > LIMITS["title_max"]:
            errs.append(f"Título de {len(t)} caracteres (máximo {LIMITS['title_max']}): {t[:40]}…")
        if "<" in t or ">" in t:
            errs.append(f"YouTube no acepta < ni > en el título: {t[:40]}")
        letters = [c for c in t if c.isalpha()]
        if len(letters) >= 10 and sum(c.isupper() for c in letters) / len(letters) > 0.6:
            errs.append(f"Título casi todo en MAYÚSCULAS: {t[:40]}. YouTube pide evitarlo "
                        "(raxcs conocimiento --tema mayusculas)")
    if len(description) > LIMITS["description_max"]:
        errs.append(f"Descripción de {len(description)} caracteres (máximo {LIMITS['description_max']})")
    if "<" in description or ">" in description:
        errs.append("YouTube no acepta < ni > en la descripción")
    tags = v.get("tags", [])
    if sum(len(t) for t in tags) + max(len(tags) - 1, 0) > LIMITS["tags_total_max"]:
        errs.append(f"Las etiquetas pasan de {LIMITS['tags_total_max']} caracteres")
    if v.get("voice", "real") not in ("real", "clone_fixes", "clone_main"):
        errs.append("video.voice debe ser real, clone_fixes o clone_main")
    return errs


def _mmss(t: float) -> str:
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def load_shorts(project_dir: str | Path) -> list[dict]:
    f = Path(project_dir) / "shorts.json"
    if not f.exists():
        return []
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [c for c in data if isinstance(c, dict) and "start" in c and "end" in c]


def shorts_section(shorts: list[dict], long_title: str) -> tuple[list[str], list[str]]:
    """Pack lines for the Shorts cut from this video, and their problems."""
    if not shorts:
        return (["## Shorts", "", "Todavía no hay candidatos. Corre `raxcs chapters` con la transcripción.", ""], [])
    lines, errs = ["## Shorts (cortes verticales de este video)", "",
                   "Escribe tú el título de cada uno: el sistema no lo inventa. Enlaza el video largo como "
                   "\"video relacionado\" en Studio.", ""], []
    for i, c in enumerate(shorts, 1):
        dur = c["end"] - c["start"]
        text = " ".join(str(c.get("text", "")).split())
        lines.append(f"{i}. {_mmss(c['start'])} a {_mmss(c['end'])} ({dur:.0f} s). Empieza: \"{text[:90]}{'…' if len(text) > 90 else ''}\"")
        if dur > LIMITS["short_max_seconds"]:
            errs.append(f"El Short {i} dura {dur:.0f} s (máximo {LIMITS['short_max_seconds']})")
    lines += ["", f"Descripción sugerida para cada Short: \"Video completo: {long_title}\" y el enlace al video largo.",
              "Render vertical 9:16: `raxcs shorts <proyecto> <grabación> --render`.", ""]
    return lines, errs


def build_pack(p: dict, chapters_txt: str = "", shorts: list[dict] | None = None,
               saber: list[str] | None = None) -> tuple[str, list[str]]:
    v = p["video"]
    desc = build_description(p, chapters_txt)
    errs = validate(p, desc)
    if shorts is None:
        shorts = load_shorts(p["_dir"]) if p.get("_dir") else []
    s_lines, s_errs = shorts_section(shorts, v["working_title"])
    errs += s_errs
    ai_value, ai_note = ai_disclosure(v)
    lines = [f"# Paquete de subida: {v['working_title']}", ""]
    if errs:
        lines += ["## Corrige antes de subir", ""] + [f"- {e}" for e in errs] + [""]
    lines += ["## Títulos (elige uno; prueba A/B de miniaturas en Studio)", ""]
    lines += [f"{i}. {t} ({len(t)} caracteres)" for i, t in enumerate(v.get("title_options", []), 1)] + [""]
    lines += ["## Descripción", "", "```", desc.rstrip(), "```", f"{len(desc)} de {LIMITS['description_max']} caracteres.", ""]
    if not chapters_txt.strip():
        lines += ["Sin capítulos: corre `raxcs chapters` con la transcripción para añadirlos.", ""]
    lines += ["## Etiquetas", "", ", ".join(v.get("tags", [])) or "sin etiquetas", ""]
    lines += ["## Atributos en YouTube Studio", "",
              f"- **Uso de IA (contenido alterado o sintético):** {ai_value}. {ai_note}",
              "- **Contenido para niños:** No",
              f"- **Idioma del video:** {v.get('language', 'Español')}",
              "- **Subtítulos:** sube el .srt revisado (no confíes solo en los automáticos)", ""]
    lines += s_lines
    lines += list(saber or [])
    lines += ["## Después de publicar", "",
              "- [ ] Fijar el comentario con la pregunta del cierre",
              "- [ ] Exportar el CSV de Studio a las 48 horas y correr `raxcs dashboard`",
              "- [ ] Registrar tus horas con `raxcs horas` y marcar el video `--terminado`", ""]
    return "\n".join(lines), errs
