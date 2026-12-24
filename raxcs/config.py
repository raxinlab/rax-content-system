"""Finds, loads and checks the configuration.

Search order: --config, the RAXCS_CONFIG environment variable, ./config.toml in the current folder,
config.toml next to the package (a git clone), and last the example bundled with the package.
Relative paths in [paths] are relative to the folder that holds the config file, so the tool works
the same from a clone or from a `pip install`.
"""
from __future__ import annotations

import os
import tomllib
from importlib import resources
from pathlib import Path

from .errors import UserError

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = "config.example.toml"


def template_text(name: str = TEMPLATE) -> str:
    return resources.files("raxcs").joinpath("templates", name).read_text(encoding="utf-8")


def _candidates(path: str | Path | None) -> list[Path]:
    if path:
        return [Path(path)]
    out = []
    if os.environ.get("RAXCS_CONFIG"):
        out.append(Path(os.environ["RAXCS_CONFIG"]))
    out += [Path.cwd() / "config.toml", ROOT / "config.toml"]
    return out


def load_config(path: str | Path | None = None) -> dict:
    for p in _candidates(path):
        if p.exists():
            try:
                with open(p, "rb") as fh:
                    cfg = tomllib.load(fh)
            except tomllib.TOMLDecodeError as exc:
                raise UserError(f"{p} no es TOML válido: {exc}") from exc
            cfg["_path"] = str(p.resolve())
            cfg["_base"] = str(p.resolve().parent)
            cfg["_example"] = False
            return cfg
    if path:
        raise UserError(f"No existe el archivo de configuración {path}")
    cfg = tomllib.loads(template_text())
    cfg["_path"] = f"(ejemplo incluido: raxcs/templates/{TEMPLATE})"
    cfg["_base"] = str(Path.cwd())
    cfg["_example"] = True
    return cfg


def _dir(cfg: dict, key: str, default: str) -> Path:
    d = Path(cfg.get("paths", {}).get(key, default))
    if not d.is_absolute():
        d = Path(cfg.get("_base", Path.cwd())) / d
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise UserError(f"No pude crear la carpeta {d}: {exc}") from exc
    return d


def data_dir(cfg: dict) -> Path:
    return _dir(cfg, "data_dir", "data")


def out_dir(cfg: dict) -> Path:
    return _dir(cfg, "output_dir", "output")


def resolve_path(cfg: dict, p: str | Path) -> Path:
    """A path written in the config is relative to the config's folder."""
    p = Path(p)
    return p if p.is_absolute() else Path(cfg.get("_base", Path.cwd())) / p


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def validate_config(cfg: dict) -> list[str]:
    """Problems that would make a command fail or mislead. Empty list = fine."""
    errs = []
    mix = cfg.get("mix", {})
    share = mix.get("evergreen_share", 0.8)
    if not _num(share) or not 0 <= share <= 1:
        errs.append("mix.evergreen_share debe ser un número entre 0 y 1")
    size = mix.get("slate_size", 10)
    if not isinstance(size, int) or size < 1:
        errs.append("mix.slate_size debe ser un entero mayor que 0")
    for k, v in mix.get("source_kind", {}).items():
        if v not in ("evergreen", "trend"):
            errs.append(f"mix.source_kind.{k} debe ser \"evergreen\" o \"trend\"")
    sc = cfg.get("scoring", {})
    for k in ("w_demand", "w_fit", "w_fresh", "w_competition", "half_life_days", "evergreen_half_life_days"):
        if k in sc and (not _num(sc[k]) or sc[k] < 0):
            errs.append(f"scoring.{k} debe ser un número mayor o igual que 0")
    for k in ("half_life_days", "evergreen_half_life_days"):
        if _num(sc.get(k)) and sc[k] == 0:
            errs.append(f"scoring.{k} no puede ser 0")
    ev = cfg.get("evergreen", {})
    for k, v in ev.items():
        if not _num(v) or v < 0:
            errs.append(f"evergreen.{k} debe ser un número mayor o igual que 0")
    for k in ("min_age_days", "min_lasting", "recent_years"):
        if _num(ev.get(k)) and ev[k] != int(ev[k]):
            errs.append(f"evergreen.{k} debe ser un número entero")
    arch = cfg.get("conocimiento", {}).get("archivo", "")
    if not isinstance(arch, str):
        errs.append("conocimiento.archivo debe ser un texto con una ruta, o vacío")
    kw = cfg.get("niche", {}).get("keywords", {})
    if not isinstance(kw, dict) or any(not _num(w) or w <= 0 for w in kw.values()):
        errs.append("niche.keywords debe ser una tabla palabra = peso, con pesos mayores que 0")
    g = cfg.get("goal", {})
    for k in ("monthly_views_target", "hours_per_week"):
        if k in g and (not _num(g[k]) or g[k] <= 0):
            errs.append(f"goal.{k} debe ser un número mayor que 0")
    for k in ("scenario_views_per_video", "scenario_evergreen_per_month"):
        if k in g and (not isinstance(g[k], list) or any(not _num(x) or x <= 0 for x in g[k])):
            errs.append(f"goal.{k} debe ser una lista de números mayores que 0")
    src = cfg.get("sources", {})
    for k in ("youtube_channels", "hn_queries", "github_queries", "csv_files"):
        if k in src and not isinstance(src[k], list):
            errs.append(f"sources.{k} debe ser una lista")
    rs = cfg.get("research", {})
    if "terms" in rs and (not isinstance(rs["terms"], list) or any(not isinstance(t, str) for t in rs["terms"])):
        errs.append("research.terms debe ser una lista de textos")
    for k in ("lang", "region"):
        if k in rs and not isinstance(rs[k], str):
            errs.append(f"research.{k} debe ser un texto")
    ic = cfg.get("idiomas", {})
    if not isinstance(ic, dict):
        errs.append("idiomas debe ser una tabla [idiomas]")
        ic = {}
    if "principal" in ic and ic["principal"] != "es":
        errs.append("idiomas.principal admite por ahora solo \"es\" (los reportes y guiones están en español)")
    if "otros" in ic and ic["otros"] != ["en"]:
        errs.append("idiomas.otros admite por ahora solo [\"en\"]")
    if "investigar" in ic and (not isinstance(ic["investigar"], list) or not ic["investigar"]
                               or any(x not in ("es", "en") for x in ic["investigar"])):
        errs.append("idiomas.investigar debe ser [\"es\"] o [\"es\", \"en\"]")
    if "region_en" in ic and not isinstance(ic["region_en"], str):
        errs.append("idiomas.region_en debe ser un texto, p. ej. \"US\"")
    pares = ic.get("pares", {})
    if not isinstance(pares, dict) or any(not isinstance(v, str) or not v.strip() or not k.strip()
                                          for k, v in pares.items()):
        errs.append("idiomas.pares debe ser una tabla \"en inglés\" = \"en español\", sin lados vacíos")
    from .radar import validate as validate_radar
    errs += validate_radar(cfg)
    from .relevancia import validate as validate_relevancia
    errs += validate_relevancia(cfg)
    from .formatos import validate as validate_formatos
    errs += validate_formatos(cfg)
    from .audiencia import validate as validate_audiencia
    errs += validate_audiencia(cfg)
    from .hechos import validate as validate_hechos
    errs += validate_hechos(cfg)
    topics = cfg.get("topics", {})
    if not isinstance(topics, dict) or any(not isinstance(v, str) for v in topics.values()):
        errs.append("topics debe ser una tabla nombre = \"Artículo de Wikipedia\"")
    return errs
