"""DaVinci Resolve hand-off: files that Resolve imports by itself, with no scripting.

Since Resolve 21.1, Python scripting is a Studio-only feature (Blackmagic's 21.1 notes, as
reported by Puget Systems), so the free edition gets plain files instead:

- timeline.edl   CMX3600 edit list of the parts kept after cutting silences.
                 Resolve: File > Import > Timeline..., with the raw recording in the Media Pool.
- marcadores.edl Timeline markers (chapters, Shorts candidates, what to show on screen) in the
                 format Resolve itself exports: event line + " |C:ResolveColorX |M:name |D:frames".
                 Resolve: right-click the timeline in the Media Pool >
                 Timelines > Import > Timeline Markers from EDL...
- subtitulos.srt Subtitles moved to the cut timeline. Resolve: File > Import > Subtitle..., then
                 drag to the timeline.

Times are in seconds of the raw recording; `remap` moves them onto the cut timeline.
Non-drop-frame timecode on whole frame rates (24, 25, 30, 50, 60). 29.97 or 23.976 recordings are
written at the rounded rate, which drifts about 3.6 s per hour: record at a whole rate, or check
the timeline after import.
"""
from __future__ import annotations

from pathlib import Path

from . import media

COLORS = {"capitulo": "ResolveColorBlue", "short": "ResolveColorGreen", "pantalla": "ResolveColorYellow",
          "revisar": "ResolveColorRed"}
TIMELINE_START = 3600.0  # Resolve's default timeline start, 01:00:00:00


def tc(seconds: float, fps: int) -> str:
    f = int(round(seconds * fps))
    h, f = divmod(f, 3600 * fps)
    m, f = divmod(f, 60 * fps)
    s, f = divmod(f, fps)
    return f"{h:02d}:{m:02d}:{s:02d}:{f:02d}"


def remap(t: float, keep: list[tuple[float, float]]) -> float | None:
    """Raw time -> time on the cut timeline. None when t falls in a removed part."""
    acc = 0.0
    for a, b in keep:
        if t < a:
            return None
        if t <= b:
            return acc + (t - a)
        acc += b - a
    return None


def remap_forward(t: float, keep: list[tuple[float, float]]) -> float:
    """Like remap, but a time inside a removed part moves to the start of the next kept part."""
    acc = 0.0
    for a, b in keep:
        if t <= b:
            return acc + max(0.0, t - a)
        acc += b - a
    return acc


def timeline_edl(keep: list[tuple[float, float]], clip_name: str, fps: int, title: str = "raxcs") -> str:
    lines = [f"TITLE: {title}", "FCM: NON-DROP FRAME", ""]
    rec = TIMELINE_START
    for i, (a, b) in enumerate(keep, 1):
        d = b - a
        lines.append(f"{i:03d}  AX       AA/V  C        {tc(a, fps)} {tc(b, fps)} {tc(rec, fps)} {tc(rec + d, fps)}")
        lines.append(f"* FROM CLIP NAME: {clip_name}")
        lines.append("")
        rec += d
    return "\n".join(lines)


def markers_edl(markers: list[dict], fps: int, title: str = "raxcs marcadores") -> str:
    """markers: {t (seconds on the cut timeline), name, kind (capitulo|short|pantalla|revisar), dur (s)}."""
    lines = [f"TITLE: {title}", "FCM: NON-DROP FRAME", ""]
    for i, m in enumerate(sorted(markers, key=lambda m: m["t"]), 1):
        t = TIMELINE_START + m["t"]
        lines.append(f"{i:03d}  001      V     C        {tc(t, fps)} {tc(t + 1 / fps, fps)} {tc(t, fps)} {tc(t + 1 / fps, fps)}  ")
        name = " ".join(str(m["name"]).replace("|", "/").split())[:80]
        frames = max(1, int(round(m.get("dur", 0) * fps)))
        lines.append(f" |C:{COLORS.get(m.get('kind'), 'ResolveColorBlue')} |M:{name} |D:{frames}")
        lines.append("")
    return "\n".join(lines)


def remap_segments(segments: list[dict], keep: list[tuple[float, float]]) -> list[dict]:
    """Moves transcript segments onto the cut timeline, clipping the parts that were removed."""
    out = []
    for s in segments:
        a, b = remap_forward(s["start"], keep), remap_forward(s["end"], keep)
        if b - a >= 0.2:
            out.append({"start": round(a, 3), "end": round(b, 3), "text": s["text"]})
    return out


def build(project: dict, segments: list[dict], keep: list[tuple[float, float]] | None, clip_name: str,
          fps: int) -> dict:
    """Returns {filename: text} for the resolve/ folder, plus 'avisos'."""
    if keep is None:  # no cut list: the whole recording is one clip
        end = max((s["end"] for s in segments), default=0.0)
        keep = [(0.0, end)]
    avisos = []
    chapters = media.chapters_from_transcript(segments, project.get("sections", []))
    marks = []
    for c, sec in zip(chapters, project.get("sections", [])):
        t = remap_forward(c["t"], keep)
        kind = "capitulo" if c["how"] != "plan, sin confirmar" else "revisar"
        marks.append({"t": t, "name": f"{c['title']} ({c['how']})", "kind": kind, "dur": 0})
        if sec.get("show"):
            marks.append({"t": t + 1, "name": f"Pantalla: {sec['show']}", "kind": "pantalla", "dur": 5})
    for i, s in enumerate(media.shorts_candidates(segments), 1):
        a, b = remap_forward(s["start"], keep), remap_forward(s["end"], keep)
        marks.append({"t": a, "name": f"Short {i}: {s['text'][:50]}", "kind": "short", "dur": b - a})
    if any(m["kind"] == "revisar" for m in marks):
        avisos.append("Hay marcadores rojos: capítulos con el tiempo del plan porque no se oyó su palabra clave")
    files = {
        "timeline.edl": timeline_edl(keep, clip_name, fps),
        "marcadores.edl": markers_edl(marks, fps),
        "subtitulos.srt": media.to_srt(remap_segments(segments, keep)),
    }
    files["LEEME.txt"] = readme(clip_name, fps, len(keep), len(marks))
    return {"files": files, "avisos": avisos}


def readme(clip_name: str, fps: int, n_cuts: int, n_marks: int) -> str:
    return f"""Importar en DaVinci Resolve (versión gratis, sin scripts)

Grabación: {clip_name} · {fps} fps · {n_cuts} partes · {n_marks} marcadores

1. Crea un proyecto con la misma frecuencia ({fps} fps) en Ajustes del proyecto.
2. Importa la grabación original al Media Pool (el nombre debe ser exactamente {clip_name}).
3. File > Import > Timeline... y elige timeline.edl. Resolve arma la línea de tiempo con los cortes.
4. En el Media Pool, clic derecho sobre esa línea de tiempo >
   Timelines > Import > Timeline Markers from EDL... y elige marcadores.edl.
   Azul = capítulo · Rojo = capítulo sin confirmar · Verde = candidato a Short · Amarillo = qué mostrar.
5. File > Import > Subtitle... y elige subtitulos.srt; arrástralo a la línea de tiempo.
6. Edita. Si mueves partes, los capítulos cambian: exporta el video final y corre
   `python -m raxcs transcribe` y `python -m raxcs chapters` sobre el video final antes de publicar.

Si un paso falla, anota la versión de Resolve y el mensaje: el formato EDL se ajusta en raxcs/resolve.py.
"""


def write(files: dict, out_dir: str | Path) -> Path:
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8")
    return d
