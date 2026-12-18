"""What makes a video evergreen, written down in one place.

Three groups of criteria, each with its threshold in `[evergreen]` of config.toml:

  Tipo de video (title)   - an evergreen format, no news words, no recent year, no version number.
  Datos del video         - old enough, performs at least like an old video of its channel,
                            and still gets views today at a good share of its lifetime rate.
  Datos del tema          - stable interest (same rule as `raxcs topics`) and a supply that lasts.

Every criterion answers "pasa", "no pasa" or "sin dato" with its reason. The thresholds are initial
settings, not measurements: change them in the config once you have your own results.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from .ideas import EVERGREEN_MARKERS, TREND_MARKERS, _has, age_days, norm

DEFAULTS = {
    "min_age_days": 90,       # a video needs this many days before its data can say "evergreen"
    "min_x_median": 1.0,      # views / median of the channel's other videos of that age
    "min_rate_ratio": 0.3,    # views per day now / average views per day over its life
    "recent_years": 5,        # a year from the last N years in the title dates it
    "max_cv": 0.35,           # weekly variation of the topic's interest (same as topics)
    "max_spike_z": 3.0,       # last-week spike of the topic's interest
    "max_growth_pct": 10.0,   # weekly growth of the topic's interest
    "min_lasting": 3,         # videos over a year old that beat their channel's subscribers
}

PASA, FALLA, SIN = "pasa", "no pasa", "sin dato"

VERSION_RE = re.compile(r"(?<!\w)(v\d+(\.\d+)*|version \d+|([a-z]+) \d+\.\d+(\.\d+)*)(?![\w%])")
# "de 3.5 millones" is an amount, not a version: these words before the number do not count
NOT_A_PRODUCT = {"de", "en", "a", "con", "por", "y", "o", "los", "las", "el", "la", "un", "una", "solo", "only",
                 "of", "in", "and", "to", "the", "with", "para", "mas", "menos", "hasta", "unos", "unas"}


def _version(t: str) -> str | None:
    for m in VERSION_RE.finditer(t):
        amount = re.match(r"\s*(millones|millon|mil|veces|horas|minutos|segundos|dias|anos|metros|km|kg|dolares|usd"
                          r"|million|millions|times|hours|minutes|seconds|days|years)\b", t[m.end():])
        if not amount and (m.group(3) is None or m.group(3) not in NOT_A_PRODUCT):
            return m.group(0)
    return None


def settings(cfg: dict) -> dict:
    return {**DEFAULTS, **{k: v for k, v in cfg.get("evergreen", {}).items() if k in DEFAULTS}}


def criteria_table(s: dict) -> list[tuple[str, str, str]]:
    """(grupo, criterio, regla) for the report and the docs."""
    return [
        ("Tipo de video", "Formato evergreen",
         "el título tiene un formato que no caduca: " + ", ".join(f"«{m}»" for m in EVERGREEN_MARKERS[:10]) + "…"),
        ("Tipo de video", "Sin palabras de noticia",
         "no dice " + ", ".join(f"«{m}»" for m in TREND_MARKERS[:8]) + "…"),
        ("Tipo de video", "Sin año reciente", f"no nombra un año de los últimos {s['recent_years']:g} ni uno futuro"),
        ("Tipo de video", "Sin número de versión", "no dice «v2», «versión 3» ni «Python 3.13»"),
        ("Datos del video", "Edad", f"{s['min_age_days']:g} días o más"),
        ("Datos del video", "Rinde como un video viejo",
         f"{s['min_x_median']:g}x o más la mediana de los otros videos de {s['min_age_days']:g} días o más de su canal"),
        ("Datos del video", "Sigue vivo",
         f"vistas por día ahora ÷ vistas por día de toda su vida ≥ {s['min_rate_ratio']:g} (hacen falta dos revisiones)"),
        ("Datos del tema", "Interés estable",
         f"variación semanal ≤ {s['max_cv']:g}, pico < {s['max_spike_z']:g} y crecimiento < {s['max_growth_pct']:g} %/semana"),
        ("Datos del tema", "Demanda que dura",
         f"{s['min_lasting']:g} o más videos de más de un año rinden 3x sus suscriptores"),
    ]


def check_type(title: str, s: dict, now: datetime | None = None) -> dict[str, tuple[str, str]]:
    t = norm(title)
    year = (now or datetime.now(timezone.utc)).year
    years = [int(y) for y in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", t)]
    recent = [y for y in years if y > year - s["recent_years"]]
    version = _version(t)
    news = [m for m in TREND_MARKERS if _has(t, [m])]
    fmt = [m for m in EVERGREEN_MARKERS if _has(t, [m])]
    return {
        "Formato evergreen": (PASA, f"«{fmt[0]}»") if fmt else (FALLA, "ningún formato de la lista"),
        "Sin palabras de noticia": (FALLA, f"dice «{news[0]}»") if news else (PASA, ""),
        "Sin año reciente": (FALLA, f"dice {recent[0]}") if recent else (PASA, ""),
        "Sin número de versión": (FALLA, f"dice «{version}»") if version else (PASA, ""),
    }


def check_video(row: dict, s: dict, now: datetime | None = None) -> dict[str, tuple[str, str]]:
    """row: an `outliers.score` row (views, published, x_median, kind, per_day_now)."""
    age = age_days(row.get("published"), now)
    out = {}
    if age is None:
        out["Edad"] = (SIN, "sin fecha")
    else:
        out["Edad"] = (PASA if age >= s["min_age_days"] else FALLA, f"{age:.0f} días")
    old = age is not None and age >= s["min_age_days"]
    if not old:
        out["Rinde como un video viejo"] = (SIN, "todavía es reciente")
    elif row.get("x_median") is None:
        out["Rinde como un video viejo"] = (SIN, (row.get("why_median") or "sin dato").replace("sin dato ", "").strip("()"))
    else:
        out["Rinde como un video viejo"] = (PASA if row["x_median"] >= s["min_x_median"] else FALLA, f"{row['x_median']:g}x")
    now_rate = row.get("per_day_now")
    if not old:
        out["Sigue vivo"] = (SIN, "todavía es reciente")
    elif now_rate is None or not row.get("views"):
        out["Sigue vivo"] = (SIN, "hace falta una revisión anterior")
    else:
        life = row["views"] / max(age, 1)
        ratio = now_rate / life if life else 0
        out["Sigue vivo"] = (PASA if ratio >= s["min_rate_ratio"] else FALLA,
                             f"{now_rate:,.0f} al día ahora, {life:,.0f} de promedio ({ratio:.2f})")
    return out


def check_topic(features: dict | None, lasting: int | None, s: dict) -> dict[str, tuple[str, str]]:
    """features: `signals.ts_features` of the topic's daily interest; lasting: breakers over a year old."""
    out = {}
    if not features:
        out["Interés estable"] = (SIN, "sin serie de interés")
    else:
        spike = features.get("spike_z")
        bad = []
        if features["cv_weekly"] > s["max_cv"]:
            bad.append(f"variación {features['cv_weekly']:g}")
        if spike is not None and spike >= s["max_spike_z"]:
            bad.append(f"pico {spike:+g}")
        if features["slope_pct_week"] >= s["max_growth_pct"]:
            bad.append(f"crece {features['slope_pct_week']:+g} %/semana")
        out["Interés estable"] = (FALLA, ", ".join(bad)) if bad else (
            PASA, f"variación {features['cv_weekly']:g}, crecimiento {features['slope_pct_week']:+g} %/semana")
    if lasting is None:
        out["Demanda que dura"] = (SIN, "sin búsqueda de oferta")
    else:
        out["Demanda que dura"] = (PASA if lasting >= s["min_lasting"] else FALLA, f"{lasting} videos")
    return out


TYPE_KEYS = ("Formato evergreen", "Sin palabras de noticia", "Sin año reciente", "Sin número de versión")


def verdict(checks: dict[str, tuple[str, str]]) -> str:
    """The order matters: measured data beats the title, and a dated title is never evergreen."""
    st = {k: v[0] for k, v in checks.items()}
    dated = [k for k in TYPE_KEYS[1:] if st.get(k) == FALLA]
    if st.get("Sigue vivo") == FALLA:
        return "tendencia (se apagó)"
    if dated:
        return "tendencia (el título caduca)"
    if st.get("Edad") == PASA and st.get("Sigue vivo") == PASA:
        return "evergreen comprobado"
    if st.get("Edad") == PASA and st.get("Rinde como un video viejo") == PASA:
        return "evergreen probable (falta ver si sigue vivo)"
    if st.get("Edad") == PASA and st.get("Rinde como un video viejo") == FALLA:
        return "no evergreen (rinde menos que sus videos viejos)"
    if st.get("Formato evergreen") == PASA:
        return "candidato evergreen (solo por el tipo)"
    return "sin dato"


def evaluate(rows: list[dict], s: dict, now: datetime | None = None) -> list[dict]:
    out = []
    for r in rows:
        checks = {**check_type(r["title"], s, now), **check_video(r, s, now)}
        out.append({**r, "checks": checks, "verdict": verdict(checks)})
    return out


def evaluate_titles(titles: list[str], s: dict, now: datetime | None = None) -> list[dict]:
    """Ideas without data yet: only the type of video can be judged."""
    return [{"title": t, "channel": "idea sin publicar", "published": None, "checks": check_type(t, s, now),
             "verdict": verdict(check_type(t, s, now))} for t in titles]


COUNTED = ("evergreen comprobado", "evergreen probable (falta ver si sigue vivo)")


def share(results: list[dict]) -> dict:
    """Share of evergreen among videos old enough to judge by their data."""
    judged = [r for r in results if r["checks"].get("Edad", (SIN,))[0] == PASA]
    ever = [r for r in judged if r["verdict"] in COUNTED]
    proven = [r for r in judged if r["verdict"] == COUNTED[0]]
    return {"judged": len(judged), "evergreen": len(ever), "proven": len(proven),
            "pct": round(100 * len(ever) / len(judged)) if judged else None}


def share_by_channel(results: list[dict]) -> dict[str, dict]:
    """The mix is measured per channel: your channel and a competitor's are not one library."""
    chans = sorted({r.get("channel") or "" for r in results if r["checks"].get("Edad", (SIN,))[0] == PASA})
    return {c: share([r for r in results if (r.get("channel") or "") == c]) for c in chans}


def declared_share(projects_dir: Path) -> dict:
    """kind = "evergreen" | "trend" in each projects/<video>/project.toml."""
    import tomllib
    counts = {"evergreen": 0, "trend": 0, "sin marcar": 0}
    for f in sorted(Path(projects_dir).glob("*/project.toml")):
        if f.parent.name == "ejemplo":      # the sample from `raxcs init`, not one of your videos
            continue
        try:
            kind = tomllib.loads(f.read_text(encoding="utf-8")).get("video", {}).get("kind")
        except (tomllib.TOMLDecodeError, UnicodeDecodeError):
            kind = None
        counts[kind if kind in ("evergreen", "trend") else "sin marcar"] += 1
    marked = counts["evergreen"] + counts["trend"]
    counts["pct"] = round(100 * counts["evergreen"] / marked) if marked else None
    return counts


def _cell(c: tuple[str, str]) -> str:
    if c[0] == SIN:
        return f"sin dato ({c[1]})" if c[1] else "sin dato"
    mark = {PASA: "✓", FALLA: "✗"}[c[0]]
    return f"{mark} {c[1]}".strip()


def to_markdown(results: list[dict], s: dict, target: float, declared: dict | None, sources: list[str],
                top: int = 30, topics: list[dict] | None = None, saber: list[str] | None = None) -> str:
    lines = ["# Evergreen: criterios y revisión", "",
             "Un video cuenta como evergreen cuando sus datos lo muestran, no por su título. El título solo dice "
             "si es un buen candidato. Los umbrales son ajustes iniciales: cámbialos en `[evergreen]` del config.", "",
             "## Los criterios", "", "| Grupo | Criterio | Regla |", "|---|---|---|"]
    lines += [f"| {g} | {c} | {r} |" for g, c, r in criteria_table(s)]
    lines += ["", "**Veredicto**, en este orden: si dejó de recibir vistas, es tendencia (se apagó). Si el título "
              "lleva una noticia, un año reciente o una versión, es tendencia (el título caduca). Con edad y ritmo "
              "que se mantiene, evergreen comprobado. Con edad y rinde como un video viejo, evergreen probable. "
              "Con edad pero por debajo de sus videos viejos, no evergreen. Con solo un formato evergreen, "
              "candidato. El porcentaje cuenta solo videos de la edad mínima, comprobados o probables, "
              "y se mide por canal.", ""]
    lines += list(saber or [])
    by = share_by_channel(results)
    lines += ["## Tu mezcla", ""]
    for ch, sh in by.items():
        lines.append(f"- Medido en {ch or 'sin canal'}: {sh['evergreen']} de {sh['judged']} videos de "
                     f"{s['min_age_days']:g} días o más son evergreen ({sh['pct']} %; {sh['proven']} comprobados). "
                     f"Meta: {target * 100:g} %.")
    if not by:
        lines.append(f"- Medido: sin dato (ningún video tiene {s['min_age_days']:g} días o más).")
    if declared is not None:
        if declared["pct"] is None:
            lines.append("- Declarado en tus proyectos: sin dato (ningún proyecto tiene kind).")
        else:
            lines.append(f"- Declarado en tus proyectos: {declared['evergreen']} evergreen y {declared['trend']} de "
                         f"tendencia ({declared['pct']} % evergreen). Meta: {target * 100:g} %."
                         + (f" {declared['sin marcar']} sin marcar." if declared["sin marcar"] else ""))
    lines += ["", "## Cada video", "",
              "| Veredicto | Video | Canal | Formato | Noticia | Año | Versión | Edad | Rinde como viejo | Sigue vivo |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    order = {"evergreen comprobado": 0, "evergreen probable (falta ver si sigue vivo)": 1,
             "candidato evergreen (solo por el tipo)": 2, "sin dato": 3,
             "no evergreen (rinde menos que sus videos viejos)": 4}
    for r in sorted(results, key=lambda r: order.get(r["verdict"], 5))[:top]:
        c = r["checks"]
        cells = [_cell(c[k]) if k in c else "" for k in TYPE_KEYS + ("Edad", "Rinde como un video viejo", "Sigue vivo")]
        lines.append(f"| {r['verdict']} | {r['title']} | {r.get('channel') or ''} | " + " | ".join(cells) + " |")
    if topics:
        lines += ["", "## Cada tema", "", "| Tema | Interés estable | Demanda que dura | ¿Tema evergreen? |", "|---|---|---|---|"]
        for t in topics:
            c = t["checks"]
            sts = [v[0] for v in c.values()]
            ok = "no" if FALLA in sts else ("sí" if all(x == PASA for x in sts) else "sin dato completo")
            lines.append(f"| {t['term']} | {_cell(c['Interés estable'])} | {_cell(c['Demanda que dura'])} | {ok} |")
    if sources:
        lines += ["", "Fuentes:"] + [f"- {x}" for x in sources]
    return "\n".join(lines) + "\n"
