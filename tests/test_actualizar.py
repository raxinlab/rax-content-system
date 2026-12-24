"""Tests for exercise A (raxcs.actualizar.es_mas_nueva). Run: python -m unittest tests.test_actualizar -v

The skip in setUp only matters if the function is replaced by a stub again."""
import unittest

from raxcs import actualizar

CASES = [
    ("0.11.0", "0.10.0", True),
    ("0.10.0", "0.9.0", True),     # the trap: as text, "0.10.0" < "0.9.0"
    ("0.10.0", "0.10.0", False),
    ("0.9.1", "0.10.0", False),
    ("1.0.0", "0.99.9", True),
    ("0.11", "0.11.0", False),     # a missing part counts as 0
]


class TestEsMasNueva(unittest.TestCase):
    def setUp(self):
        try:
            actualizar.es_mas_nueva("0.1.0", "0.1.0")
        except NotImplementedError:
            self.skipTest("Ejercicio A sin escribir todavía")

    def test_cases(self):
        for remota, local, want in CASES:
            with self.subTest(remota=remota, local=local):
                self.assertEqual(actualizar.es_mas_nueva(remota, local), want)

    def test_not_a_version(self):
        for bad in ("", "abc", "0.x.1", "<html>"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                actualizar.es_mas_nueva(bad, "0.10.0")


if __name__ == "__main__":
    unittest.main()


# ---------- the rest of `raxcs actualizar` (written by Claude, runs without exercise A) ----------
import contextlib
import io
import os
import subprocess
import tempfile
import tomllib
from pathlib import Path
from unittest import mock

from raxcs.errors import UserError

ORDER = ["0.8.0", "0.9.0", "0.10.0", "0.11.0", "0.12.0"]


def fake_newer(remota, local):
    """Stand-in for exercise A in these tests: a fixed list, so it gives nothing away."""
    return ORDER.index(remota) > ORDER.index(local)


class Proc:
    def __init__(self, code=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = code, out, err


EXAMPLE = """# Ejemplo
[channel]
name = "Demo"

# Radar
[radar]
temas = []
cada_horas = 6

[radar.sentidos]
python = { si = ["code"], no = ["snake"] }

# Base de conocimiento
[conocimiento]
revisar_dias = 30

[topics]
python = "Python"
"""


class TestActualizarPieces(unittest.TestCase):
    def test_version_in(self):
        self.assertEqual(actualizar.version_in('"""doc"""\n__version__ = "0.11.0"\n'), "0.11.0")
        with self.assertRaises(UserError):
            actualizar.version_in("<html>not found</html>")

    def test_remote_version_names_the_problem(self):
        def boom(url):
            raise OSError("sin conexión")
        with self.assertRaises(UserError) as cm:
            actualizar.remote_version(get=boom)
        self.assertIn("sin conexión", str(cm.exception))

    def test_changelog_between(self):
        log = "# Registro\n\n## 0.11.0 (24 de diciembre)\n\nx\n\n## 0.10.0 (20 de diciembre)\n\n## 0.9.0 (19)\n"
        with mock.patch.object(actualizar, "es_mas_nueva", fake_newer):
            self.assertEqual(actualizar.changelog_between(log, "0.9.0", "0.11.0"),
                             ["0.11.0 (24 de diciembre)", "0.10.0 (20 de diciembre)"])
            self.assertEqual(actualizar.changelog_between(log, "0.11.0", "0.11.0"), [])

    def test_missing_config_skips_your_own_tables(self):
        user = {"channel": {"name": "RaxLab"}, "radar": {"temas": ["redstone"]}, "topics": {"minecraft": "Minecraft"}}
        self.assertEqual(actualizar.missing_config(user, tomllib.loads(EXAMPLE)), ["radar.cada_horas", "conocimiento"])

    def test_section_blocks_keep_comments_and_subtables(self):
        block = actualizar.section_blocks(EXAMPLE, {"radar"})
        self.assertIn("# Radar\n[radar]", block)
        self.assertIn("[radar.sentidos]", block)
        self.assertNotIn("# Base de conocimiento", block)
        self.assertNotIn("[conocimiento]", block)

    def test_append_sections_backs_up_and_still_parses(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "config.toml"
            cfg.write_text('[channel]\nname = "RaxLab"\n', encoding="utf-8")
            backup = actualizar.append_sections(cfg, EXAMPLE, ["conocimiento"], Path(d) / "privado", "2026-12-24")
            self.assertEqual(backup.read_text(encoding="utf-8"), '[channel]\nname = "RaxLab"\n')
            new = tomllib.loads(cfg.read_text(encoding="utf-8"))
            self.assertEqual(new["channel"]["name"], "RaxLab")
            self.assertEqual(new["conocimiento"]["revisar_dias"], 30)
            second = actualizar.append_sections(cfg, EXAMPLE, [], Path(d) / "privado", "2026-12-24")
            self.assertTrue(second.name.endswith("-2.toml"))

    def test_append_sections_refuses_a_broken_result(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "config.toml"
            cfg.write_text('[conocimiento]\nrevisar_dias = 7\n', encoding="utf-8")
            with self.assertRaises(UserError):  # the section already exists: TOML would repeat it
                actualizar.append_sections(cfg, EXAMPLE, ["conocimiento"], Path(d) / "privado", "2026-12-24")
            self.assertEqual(cfg.read_text(encoding="utf-8"), '[conocimiento]\nrevisar_dias = 7\n')

    def test_check_clone(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaises(UserError) as cm:
                actualizar.check_clone(root)
            self.assertIn(".zip", str(cm.exception))
            (root / ".git").mkdir()
            other = lambda cmd, cwd: Proc(out="https://github.com/alguien/otro.git\n")
            with self.assertRaises(UserError):
                actualizar.check_clone(root, run=other)

            def dirty(cmd, cwd):
                if "remote" in cmd:
                    return Proc(out="https://github.com/raxinlab/rax-content-system.git\n")
                return Proc(out=" M raxcs/ideas.py\n")
            with self.assertRaises(UserError) as cm:
                actualizar.check_clone(root, run=dirty)
            self.assertIn("raxcs/ideas.py", str(cm.exception))

            def clean(cmd, cwd):
                return Proc(out="git@github.com:raxinlab/rax-content-system.git\n" if "remote" in cmd else "")
            actualizar.check_clone(root, run=clean)

    def test_pull_failure_says_nothing_changed(self):
        with self.assertRaises(UserError) as cm:
            actualizar.pull(Path("."), run=lambda cmd, cwd: Proc(1, err="fatal: Not possible to fast-forward"))
        self.assertIn("Nada cambió", str(cm.exception))

    def test_find_clone_order(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            (Path(b) / ".git").mkdir()
            self.assertEqual(actualizar.find_clone([Path(a), None, Path(b)]), Path(b).resolve())
            with self.assertRaises(UserError):
                actualizar.find_clone([Path(a), None])

    def test_pip_target_keeps_your_extras(self):
        self.assertEqual(actualizar.pip_target([]), ".")
        self.assertEqual(actualizar.pip_target(["transcribe", "embeddings"]), ".[transcribe,embeddings]")
        found = {"faster_whisper"}
        self.assertEqual(actualizar.installed_extras(lambda m: object() if m in found else None), ["transcribe"])


@unittest.skipUnless(subprocess.run(["git", "--version"], capture_output=True).returncode == 0, "sin git")
class TestActualizarCommand(unittest.TestCase):
    """A real git round trip in a temp folder: the 'GitHub' repo is a local bare repo."""

    def git(self, *args, cwd):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": os.devnull}
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=env)

    def test_update_pulls_code_and_leaves_your_config_alone(self):
        from raxcs.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            bare = d / "raxinlab" / "rax-content-system.git"
            bare.parent.mkdir()
            self.git("init", "--bare", "-b", "master", str(bare), cwd=d)
            work = d / "work"
            self.git("clone", str(bare), str(work), cwd=d)
            (work / ".gitignore").write_text("config.toml\n", encoding="utf-8")
            (work / "nuevo.txt").write_text("0.10\n", encoding="utf-8")
            self.git("add", "-A", cwd=work)
            self.git("commit", "-m", "0.10", cwd=work)
            self.git("push", "origin", "master", cwd=work)
            mine = d / "mine"
            self.git("clone", str(bare), str(mine), cwd=d)
            (mine / "config.toml").write_text('[channel]\nname = "RaxLab"\n', encoding="utf-8")
            (work / "nuevo.txt").write_text("0.11\n", encoding="utf-8")
            self.git("commit", "-am", "0.11", cwd=work)
            self.git("push", "origin", "master", cwd=work)

            out = io.StringIO()
            with mock.patch.object(actualizar, "es_mas_nueva", fake_newer), \
                 mock.patch("raxcs.__main__.__version__", "0.10.0"), \
                 mock.patch.object(actualizar, "_get", lambda url: '__version__ = "0.11.0"' if url.endswith(".py")
                                   else "## 0.11.0 (24 de diciembre)\n"), \
                 contextlib.redirect_stdout(out):
                code = main(["--config", str(mine / "config.toml"), "actualizar", "--carpeta", str(mine),
                             "--remoto", "raxinlab/rax-content-system", "--sin-pip"])
            self.assertEqual(code, 0, out.getvalue())
            self.assertEqual((mine / "nuevo.txt").read_text(encoding="utf-8"), "0.11\n", out.getvalue())
            self.assertEqual((mine / "config.toml").read_text(encoding="utf-8"), '[channel]\nname = "RaxLab"\n')
            self.assertIn("0.11.0 (24 de diciembre)", out.getvalue())

    def test_revisar_changes_nothing(self):
        from raxcs.__main__ import main
        out = io.StringIO()
        with mock.patch.object(actualizar, "es_mas_nueva", fake_newer), \
             mock.patch("raxcs.__main__.__version__", "0.10.0"), \
             mock.patch.object(actualizar, "_get", lambda url: '__version__ = "0.11.0"'), \
             mock.patch.object(actualizar, "pull") as pull, contextlib.redirect_stdout(out):
            main(["actualizar", "--revisar"])
        pull.assert_not_called()

    def test_without_exercise_a_it_says_so(self):
        from raxcs.__main__ import main
        err = io.StringIO()
        with mock.patch.object(actualizar, "es_mas_nueva", side_effect=NotImplementedError), \
             mock.patch.object(actualizar, "_get", lambda url: '__version__ = "0.11.0"'), \
             contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = main(["actualizar", "--revisar"])
        self.assertNotEqual(code, 0)
        self.assertIn("ejercicio A", err.getvalue())
