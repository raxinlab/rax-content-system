"""Editing chores: transcript, subtitles, silence cuts, chapters and Shorts candidates.

- Transcription: faster-whisper (MIT), runs on CPU; `pip install faster-whisper`.
- Silence cuts: ffmpeg's silencedetect filter. Output is a cut list you can check, plus an
  optional rendered file. You still edit the final video in DaVinci Resolve or CapCut.
- Shorts: candidate windows from the transcript, and an optional 9:16 render (center crop) with
  its own subtitles, for you to reframe and finish.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

from .errors import UserError


def _need_file(path: str | Path) -> Path:
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo {p}")
    return p


FFMPEG_INSTALL = ("En Windows: winget install --id Gyan.FFmpeg -e, y abre una terminal nueva. "
                  "En macOS: brew install ffmpeg. En Linux: el gestor de paquetes")


def _need_ffmpeg() -> None:
    if not shutil.which("ffmpeg"):
        raise UserError(f"Falta ffmpeg o no está en el PATH. {FFMPEG_INSTALL}")


def ffmpeg_info() -> dict:
    """What doctor shows: the version line and whether the two filters the system needs exist."""
    if not shutil.which("ffmpeg"):
        return {"found": False}
    ver = subprocess.run(["ffmpeg", "-hide_banner", "-version"], capture_output=True, text=True).stdout.splitlines()
    filt = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    names = {ln.split()[1] for ln in filt.splitlines() if len(ln.split()) > 2}
    return {"found": True, "version": (ver[0] if ver else "").replace("ffmpeg version ", "").split(" Copyright")[0],
            "loudnorm": "loudnorm" in names, "subtitles": "subtitles" in names}


def _run_ffmpeg(args: list[str], what: str) -> subprocess.CompletedProcess:
    proc = subprocess.run(["ffmpeg", "-hide_banner", *args], capture_output=True, text=True)
    if proc.returncode != 0:
        tail = " ".join(proc.stderr.strip().splitlines()[-2:])
        raise UserError(f"ffmpeg no pudo {what}: {tail}")
    return proc


# ---------- transcript ----------

def transcribe(media: str | Path, model_size: str = "small", language: str | None = "es") -> list[dict]:
    _need_file(media)
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise UserError("Falta faster-whisper: pip install faster-whisper (o pip install \".[transcribe]\" en la carpeta del repositorio)") from exc
    model = WhisperModel(model_size, device="auto", compute_type="int8")
    segments, _ = model.transcribe(str(media), language=language, vad_filter=True)
    return [{"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()} for s in segments]


def _ts(t: float, sep: str = ",") -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_srt(segments: list[dict], max_chars: int = 84) -> str:
    out, n = [], 1
    for seg in segments:
        text = seg["text"].strip()
        if not text:
            continue
        # split long segments into readable cues, time shared by length
        words, chunks, cur = text.split(), [], ""
        for w in words:
            if len(cur) + len(w) + 1 > max_chars and cur:
                chunks.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}".strip()
        chunks.append(cur)
        dur, total = seg["end"] - seg["start"], sum(len(c) for c in chunks)
        t = seg["start"]
        for c in chunks:
            end = t + dur * len(c) / total
            out.append(f"{n}\n{_ts(t)} --> {_ts(end)}\n{c}\n")
            n, t = n + 1, end
    return "\n".join(out)


# ---------- silence cuts ----------

SIL_START = re.compile(r"silence_start: (-?[\d.]+)")
SIL_END = re.compile(r"silence_end: ([\d.]+)")


def detect_silences(media: str | Path, noise_db: int = -35, min_silence: float = 0.6) -> tuple[list[tuple[float, float]], float]:
    _need_file(media)
    _need_ffmpeg()
    if min_silence <= 0:
        raise UserError("--min-silence debe ser mayor que 0")
    proc = _run_ffmpeg(["-i", str(media), "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
                        "-f", "null", "-"], "leer el audio")
    log = proc.stderr
    dur_m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    duration = int(dur_m.group(1)) * 3600 + int(dur_m.group(2)) * 60 + float(dur_m.group(3)) if dur_m else 0.0
    if duration <= 0:  # e.g. a raw stream with no duration in the header: take the last timestamp
        times = re.findall(r"time=(\d+):(\d+):([\d.]+)", log)
        if times:
            h, m, sec = times[-1]
            duration = int(h) * 3600 + int(m) * 60 + float(sec)
    if duration <= 0:
        raise UserError(f"ffmpeg no encontró la duración de {Path(media).name}; ¿tiene audio?")
    return parse_silences(log, duration), duration


def parse_silences(log: str, duration: float) -> list[tuple[float, float]]:
    sil, start = [], None
    for line in log.splitlines():
        if (m := SIL_START.search(line)):
            start = max(0.0, float(m.group(1)))
        elif (m := SIL_END.search(line)) and start is not None:
            sil.append((start, float(m.group(1))))
            start = None
    if start is not None:
        sil.append((start, duration))
    return sil


def keep_segments(silences: list[tuple[float, float]], duration: float, pad: float = 0.15, min_keep: float = 0.3) -> list[tuple[float, float]]:
    """Inverse of silences, with a little padding so words are not clipped."""
    keep, cur = [], 0.0
    for s, e in silences:
        a, b = cur, min(duration, s + pad)
        if b - a >= min_keep:
            keep.append((round(a, 3), round(b, 3)))
        cur = max(cur, e - pad)
    if duration - cur >= min_keep:
        keep.append((round(cur, 3), round(duration, 3)))
    return keep


def has_video(media: str | Path) -> bool:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(media)], capture_output=True, text=True)
    return "Video:" in proc.stderr


def render_cut(media: str | Path, keep: list[tuple[float, float]], out: str | Path) -> None:
    _need_file(media)
    _need_ffmpeg()
    if not keep:
        raise UserError("No quedó nada que conservar: baja --noise o sube --min-silence")
    sel = "+".join(f"between(t,{a},{b})" for a, b in keep)
    args = ["-y", "-i", str(media)]
    if has_video(media):
        args += ["-vf", f"select='{sel}',setpts=N/FRAME_RATE/TB"]
    args += ["-af", f"aselect='{sel}',asetpts=N/SR/TB", str(out)]
    _run_ffmpeg(args, "renderizar el corte")


# ---------- loudness ----------

def _loudnorm_json(stderr: str) -> dict:
    """loudnorm prints its measurement as the last JSON block of the log."""
    end = stderr.rfind("}")
    start = stderr.rfind("{", 0, end)
    if start < 0 or end < 0:
        raise UserError("ffmpeg no devolvió la medición de volumen (loudnorm)")
    try:
        data = json.loads(stderr[start:end + 1])
    except json.JSONDecodeError as exc:
        raise UserError(f"No pude leer la medición de volumen de ffmpeg: {exc}") from exc
    out = {}
    for k, v in data.items():
        try:
            f = float(v)
        except (TypeError, ValueError):
            f = None
        out[k] = f if f is not None and math.isfinite(f) else None   # "-inf" on silence: no data, not a number
    return out


def measure_loudness(media: str | Path, lufs: float = -14.0, tp: float = -1.5, lra: float = 11.0) -> dict:
    """EBU R128 measurement by ffmpeg: input_i (LUFS), input_tp (dBTP), input_lra (LU), input_thresh."""
    _need_file(media)
    _need_ffmpeg()
    proc = _run_ffmpeg(["-i", str(media), "-af", f"loudnorm=I={lufs}:TP={tp}:LRA={lra}:print_format=json",
                        "-vn", "-sn", "-f", "null", "-"], "medir el volumen")
    m = _loudnorm_json(proc.stderr)
    if m.get("input_i") is None:
        raise UserError(f"{Path(media).name} está en silencio o no tiene audio: no hay volumen que medir")
    return m


def normalize_audio(media: str | Path, out: str | Path, lufs: float = -14.0, tp: float = -1.5,
                    lra: float = 11.0) -> dict:
    """Two passes of loudnorm: measure, then correct with those numbers. The video is copied, not re-encoded.
    Returns the measurement before and after, both read from ffmpeg."""
    before = measure_loudness(media, lufs, tp, lra)
    f = (f"loudnorm=I={lufs}:TP={tp}:LRA={lra}:measured_I={before['input_i']}:measured_TP={before['input_tp']}"
         f":measured_LRA={before['input_lra']}:measured_thresh={before['input_thresh']}"
         f":offset={before['target_offset']}:linear=true:print_format=summary")
    args = ["-y", "-i", str(media), "-map", "0:a:0", "-af", f, "-ar", "48000"]
    if has_video(media):
        args = ["-y", "-i", str(media), "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af", f, "-ar", "48000"]
    ext = Path(out).suffix.lower()
    args += (["-c:a", "pcm_s16le"] if ext == ".wav" else ["-c:a", "aac", "-b:a", "192k"]) + [str(out)]
    _run_ffmpeg(args, "normalizar el volumen")
    after = measure_loudness(out, lufs, tp, lra)
    return {"before": before, "after": after}


# ---------- burned subtitles ----------

def burn_subtitles(media: str | Path, srt: str | Path, out: str | Path, size: int | None = None) -> None:
    """Draws the .srt into the picture (libass). The .srt is copied to a temporary folder with a plain name,
    because the subtitles filter breaks on Windows paths (C:\\ and spaces)."""
    import tempfile
    _need_file(media)
    _need_file(srt)
    _need_ffmpeg()
    if not has_video(media):
        raise UserError(f"{Path(media).name} no tiene video: no hay dónde poner los subtítulos")
    info = ffmpeg_info()
    if not info.get("subtitles"):
        raise UserError("Tu ffmpeg no trae el filtro subtitles (libass). En Windows, instala el de Gyan: "
                        "winget install --id Gyan.FFmpeg -e")
    w, h = video_size(media)
    vertical = h > w
    fs = size or (11 if vertical else 16)
    style = (f"FontName=Arial,FontSize={fs},PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
             f"BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV={60 if vertical else 20}")
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copyfile(srt, Path(tmp) / "subs.srt")
        proc = subprocess.run(["ffmpeg", "-hide_banner", "-y", "-i", str(Path(media).resolve()),
                               "-vf", f"subtitles=subs.srt:force_style='{style}'",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy",
                               "-movflags", "+faststart", str(Path(out).resolve())],
                              capture_output=True, text=True, cwd=tmp)
    if proc.returncode != 0:
        tail = " ".join(proc.stderr.strip().splitlines()[-2:])
        raise UserError(f"ffmpeg no pudo quemar los subtítulos: {tail}")


def video_size(media: str | Path) -> tuple[int, int]:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(media)], capture_output=True, text=True)
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", proc.stderr)
    if not m:
        raise UserError(f"No pude leer el tamaño del video de {Path(media).name}")
    return int(m.group(1)), int(m.group(2))


# ---------- chapters ----------

def _n(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def chapters_from_transcript(segments: list[dict], sections: list[dict]) -> list[dict]:
    """Finds where each planned section starts in the real recording: the first segment, after the
    previous chapter, that contains one of the section's `cue` words. When no cue is heard, it keeps
    the time from your plan and marks it "plan, sin confirmar" so you check it before publishing.
    YouTube rules: first chapter at 0:00, at least 3, each >= 10 s."""
    if not sections:
        return []
    chapters, last = [], -1.0
    for i, sec in enumerate(sections):
        if i == 0:
            chapters.append({"t": 0.0, "title": sec["title"], "how": "inicio"})
            last = 0.0
            continue
        cues = [_n(c) for c in sec.get("cues", [])]
        hit = next((seg["start"] for seg in segments
                    if seg["start"] > last + 10 and any(c in _n(seg["text"]) for c in cues)), None)
        how = "transcripción"
        if hit is None:
            hit, how = max(last + 10, sec["start"]), "plan, sin confirmar"
        chapters.append({"t": round(hit, 1), "title": sec["title"], "how": how})
        last = hit
    return chapters


def chapters_text(chapters: list[dict]) -> str:
    def fmt(t):
        t = int(t)
        return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"
    return "\n".join(f"{fmt(c['t'])} {c['title']}" for c in chapters)


def validate_chapters(chapters: list[dict]) -> list[str]:
    errs = []
    if not chapters or chapters[0]["t"] != 0:
        errs.append("El primer capítulo debe empezar en 0:00")
    if len(chapters) < 3:
        errs.append("YouTube necesita al menos 3 capítulos")
    for a, b in zip(chapters, chapters[1:]):
        if b["t"] - a["t"] < 10:
            errs.append(f"'{a['title']}' dura menos de 10 s")
    return errs


# ---------- Shorts candidates ----------

HOOK_WORDS = ["por que", "nadie", "secreto", "error", "cuanto", "como", "nunca", "siempre", "?"]


def shorts_candidates(segments: list[dict], min_len: float = 20, max_len: float = 55, top: int = 3,
                      hook_words: list[str] | None = None) -> list[dict]:
    """Windows of whole sentences, 20-55 s, ranked by speech density + hook words + numbers.
    A starting point for you to pick and reframe to 9:16, not a finished Short.
    `hook_words` adds words of your niche (config [shorts] hook_words)."""
    hooks = HOOK_WORDS + [_n(h) for h in (hook_words or [])]
    cands = []
    for i in range(len(segments)):
        text, j = "", i
        while j < len(segments) and segments[j]["end"] - segments[i]["start"] <= max_len:
            text += " " + segments[j]["text"]
            dur = segments[j]["end"] - segments[i]["start"]
            if dur >= min_len:
                t = _n(text)
                density = len(text.split()) / dur
                score = density / 3 + sum(t.count(h) for h in hooks) * 0.3 + len(re.findall(r"\d", t)) * 0.05
                cands.append({"start": segments[i]["start"], "end": segments[j]["end"], "score": round(score, 3), "text": text.strip()})
            j += 1
    cands.sort(key=lambda c: c["score"], reverse=True)
    picked = []
    for c in cands:  # no overlaps
        if all(c["end"] <= p["start"] or c["start"] >= p["end"] for p in picked):
            picked.append(c)
        if len(picked) == top:
            break
    return picked


def segments_between(segments: list[dict], start: float, end: float) -> list[dict]:
    """Transcript pieces inside [start, end], with times relative to start (for a Short's .srt)."""
    out = []
    for s in segments:
        a, b = max(s["start"], start), min(s["end"], end)
        if b - a > 0.05:
            out.append({"start": round(a - start, 3), "end": round(b - start, 3), "text": s["text"]})
    return out


def render_short(media: str | Path, start: float, end: float, out: str | Path) -> None:
    """9:16 vertical cut, center crop, 1080x1920. Reframe in your editor if the subject is off-center."""
    _need_file(media)
    _need_ffmpeg()
    if end <= start:
        raise UserError("El Short tiene duración 0")
    if not has_video(media):
        raise UserError(f"{Path(media).name} no tiene video: un Short necesita imagen")
    vf = "crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',scale=1080:1920,setsar=1"
    _run_ffmpeg(["-y", "-ss", f"{start:.3f}", "-i", str(media), "-t", f"{end - start:.3f}",
                 "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                 "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], "renderizar el Short")


def load_json(path: str | Path, what: str):
    p = _need_file(path)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UserError(f"{p.name} no es JSON válido ({what}): {exc}") from exc


def load_segments(path: str | Path) -> list[dict]:
    data = load_json(path, "transcripción")
    if not isinstance(data, list) or not all(isinstance(s, dict) and {"start", "end", "text"} <= s.keys() for s in data):
        raise UserError(f"{Path(path).name} no es una transcripción de `raxcs transcribe` (lista de start, end, text)")
    return data


def save_json(obj, path: str | Path) -> None:
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
