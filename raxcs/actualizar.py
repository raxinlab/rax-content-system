"""raxcs actualizar: bring a local copy up to the newest version in the GitHub repository.

Why it exists: chapter 1 installs raxcs with `git clone` and `pip install .`. That `pip install .`
copies the code into Python's own folder, so a `git pull` alone updates the folder and leaves the
`raxcs` command on the old version. This module does both steps, in order, and checks each one:

    1. read the version on GitHub and compare it with this one        (remote_version, es_mas_nueva)
    2. check the folder is a clean clone of the repository            (check_clone)
    3. git pull --ff-only                                              (pull)
    4. python -m pip install ".[extras you already have]"             (pip_target)
    5. list the options of config.example.toml missing in config.toml (missing_config)
    6. only with --config: append the missing sections, after a backup (append_sections)

Your config.toml, data/, output/, projects/ and privado/ are in .gitignore, so git never touches them.
`es_mas_nueva` was exercise A (docs/diseno/0.11.0.md); Claude wrote it at Raymond's request, with the why in comments.
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import tomllib
import urllib.request
from pathlib import Path

from .errors import UserError

REPO = "raxinlab/rax-content-system"
BRANCH = "master"
RAW = "https://raw.githubusercontent.com/{repo}/{branch}/{path}"
VERSION_RE = re.compile(r'__version__\s*=\s*["\']([^"\']+)["\']')
HEADING_RE = re.compile(r"^##\s+(\d+(?:\.\d+)*)\b(.*)$", re.M)
SECTION_RE = re.compile(r"^\[([^\[\]]+)\]\s*$")
# module that shows the extra is installed -> extra name in pyproject.toml
# tables whose keys are your own data (your topics, pairs, senses), not options with a default
FREE = {"topics", "idiomas.pares", "radar.sentidos"}
EXTRAS = {"faster_whisper": "transcribe", "sentence_transformers": "embeddings", "argostranslate": "traducir"}


def _partes(version: str) -> tuple[int, int, int]:
    """ "0.10" -> (0, 10, 0). Raises ValueError for anything that is not a version."""
    trozos = version.strip().split(".")
    # every part must be only digits: "", "abc", "0.x.1" or an HTML error page all fail here
    if not 1 <= len(trozos) <= 3 or not all(t.isdigit() for t in trozos):
        raise ValueError(f"No es una versión MAYOR.MENOR.PARCHE: {version!r}")
    numeros = [int(t) for t in trozos]
    # a missing part counts as 0, so "0.11" and "0.11.0" are the same version
    numeros += [0] * (3 - len(numeros))
    return numeros[0], numeros[1], numeros[2]


def es_mas_nueva(remota: str, local: str) -> bool:
    """True when version `remota` is newer than version `local`.

    Versions look like "0.10.0" (MAYOR.MENOR.PARCHE). Compare them as numbers, part by part:
    "0.10.0" is newer than "0.9.0", even though the text "0.10.0" sorts before "0.9.0".
    A missing part counts as 0 ("0.11" equals "0.11.0"). Text that is not a version raises
    ValueError, so a broken download never looks like an update.
    """
    # Text compares letter by letter: "0.1" vs "0.9" already decides, so "0.10.0" < "0.9.0".
    # Tuples of numbers compare part by part, as numbers: (0, 10, 0) > (0, 9, 0).
    return _partes(remota) > _partes(local)


# ---------- 1. versions ----------

def _get(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "raxcs-actualizar"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def raw_url(path: str, repo: str = REPO, branch: str = BRANCH) -> str:
    return RAW.format(repo=repo, branch=branch, path=path)


def version_in(text: str) -> str:
    """The __version__ written in a copy of raxcs/__init__.py."""
    m = VERSION_RE.search(text)
    if not m:
        raise UserError("No encontré __version__ en el raxcs/__init__.py del repositorio")
    return m.group(1)


def remote_version(repo: str = REPO, branch: str = BRANCH, get=None) -> str:
    try:
        return version_in((get or _get)(raw_url("raxcs/__init__.py", repo, branch)))
    except UserError:
        raise
    except Exception as exc:
        raise UserError(f"No pude leer la versión de {repo} ({branch}): {exc}") from exc


def changelog_between(text: str, local: str, remota: str) -> list[str]:
    """Headings of the CHANGELOG entries newer than `local`, up to `remota`, newest first."""
    out = []
    for m in HEADING_RE.finditer(text):
        v = m.group(1)
        if es_mas_nueva(v, local) and not es_mas_nueva(v, remota):
            out.append(f"{v}{m.group(2)}".strip())
    return out


# ---------- 2-4. git and pip ----------

def installed_from(dist: str = "raxcs") -> Path | None:
    """The folder `pip install .` was run from, as pip wrote it in direct_url.json (PEP 610)."""
    import json
    from importlib import metadata
    from urllib.parse import unquote, urlparse
    from urllib.request import url2pathname
    try:
        info = json.loads(metadata.distribution(dist).read_text("direct_url.json") or "{}")
    except (metadata.PackageNotFoundError, ValueError):
        return None
    url = urlparse(info.get("url", ""))
    if url.scheme != "file":
        return None
    return Path(url2pathname(unquote(url.path)))


def find_clone(candidates: list[Path | None]) -> Path:
    """The first candidate folder that holds a git clone. Order: --carpeta, where you are,
    where pip installed from, the folder of your config.toml."""
    for c in candidates:
        if c and (Path(c) / ".git").exists():
            return Path(c).resolve()
    tried = ", ".join(str(c) for c in candidates if c) or "ninguna"
    raise UserError(f"No encontré el clon del repositorio (miré: {tried}). "
                    "Corre el comando dentro de esa carpeta o dila con --carpeta")

def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise UserError(f"No encontré {cmd[0]}: instálalo o agrégalo al PATH (capítulo 1)") from exc


def check_clone(root: Path, repo: str = REPO, run=None) -> None:
    """Stops unless `root` is a git clone of `repo` with no changes in files the repository tracks."""
    run = run or _run
    if not (root / ".git").exists():
        raise UserError(f"{root} no es un clon de git. Si bajaste un .zip, baja el nuevo de "
                        f"https://github.com/{repo} y copia tu config.toml, data/, projects/ y privado/ a la carpeta nueva")
    url = run(["git", "remote", "get-url", "origin"], root)
    if url.returncode != 0 or repo.lower() not in url.stdout.strip().lower().removesuffix(".git"):
        raise UserError(f"El origen de este clon no es {repo} ({url.stdout.strip() or 'sin origen'}). Usa --remoto si es otro")
    st = run(["git", "status", "--porcelain", "--untracked-files=no"], root)
    if st.returncode != 0:
        raise UserError(f"git status falló: {st.stderr.strip()}")
    changed = [ln[3:] for ln in st.stdout.splitlines() if ln.strip()]
    if changed:
        raise UserError("Cambiaste archivos del repositorio: " + ", ".join(changed) +
                        ". Guárdalos aparte o descártalos (git restore) antes de actualizar, para no perderlos")


def pull(root: Path, branch: str = BRANCH, run=None) -> str:
    r = (run or _run)(["git", "pull", "--ff-only", "origin", branch], root)
    if r.returncode != 0:
        raise UserError("git pull --ff-only no pudo avanzar: tu copia y el repositorio tomaron caminos distintos "
                        f"(o no hay conexión). Nada cambió. Detalle: {r.stderr.strip()}")
    return r.stdout.strip()


def installed_extras(find=importlib.util.find_spec) -> list[str]:
    return [extra for mod, extra in EXTRAS.items() if find(mod) is not None]


def pip_target(extras: list[str]) -> str:
    return f".[{','.join(extras)}]" if extras else "."


# ---------- 5-6. config ----------

def missing_config(user: dict, example: dict) -> list[str]:
    """Options in the example that the user's config lacks, as "section" or "section.key".
    Only two levels: a whole section, or a key inside a section the user already has."""
    out = []
    for sec, val in example.items():
        if sec in FREE:
            continue
        if sec not in user:
            out.append(sec)
        elif isinstance(val, dict) and isinstance(user[sec], dict):
            out += [f"{sec}.{k}" for k in val if k not in user[sec] and f"{sec}.{k}" not in FREE]
    return out


def section_blocks(example_text: str, sections: set[str]) -> str:
    """The text of the whole top-level `sections` in the example, subtables and comments above them included."""
    lines = example_text.splitlines()
    keep, out = False, []
    for i, ln in enumerate(lines):
        m = SECTION_RE.match(ln.strip())
        if m:
            was = keep
            keep = m.group(1).split(".")[0].strip() in sections
            if keep and not was:  # a new kept block: bring the comment lines just above its heading
                k = i - 1
                while k >= 0 and lines[k].lstrip().startswith("#"):
                    k -= 1
                out += [""] + lines[k + 1:i]
            elif not keep and was:  # comments above this heading were added to the block before it
                while out and out[-1].lstrip().startswith("#"):
                    out.pop()
        if keep:
            out.append(ln)
    return "\n".join(out).strip("\n")


def append_sections(config_path: Path, example_text: str, sections: list[str], backup_dir: Path, today: str) -> Path:
    """Backs up config.toml, appends the missing sections and checks the result still parses."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"config-antes-actualizar-{today}.toml"
    n = 2
    while backup.exists():
        backup = backup_dir / f"config-antes-actualizar-{today}-{n}.toml"
        n += 1
    old = config_path.read_text(encoding="utf-8")
    backup.write_text(old, encoding="utf-8")
    block = section_blocks(example_text, set(sections))
    new = old.rstrip("\n") + f"\n\n# Agregado por raxcs actualizar el {today}\n" + block + "\n"
    try:
        tomllib.loads(new)
    except tomllib.TOMLDecodeError as exc:
        raise UserError(f"El config quedaría mal escrito ({exc}); no cambié nada. Tu copia está en {backup}") from exc
    config_path.write_text(new, encoding="utf-8")
    return backup
