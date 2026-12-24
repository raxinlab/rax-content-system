"""raxcs.idiomas and Argos Translate: no Stanza, and one clear message when PyTorch refuses its models.
Argos itself is not installed in CI; a fake module stands in for it."""
import contextlib
import io
import os
import sys
import types
import unittest
from unittest import mock

from raxcs import idiomas

TORCH_MSG = ("Cannot use ``weights_only=True`` with a checkpoint that is not in the zipfile format, such as one "
             "saved before PyTorch 1.6")


def fake_argos(fn):
    mod = types.ModuleType("argostranslate")
    mod.translate = types.SimpleNamespace(translate=fn)
    return {"argostranslate": mod, "argostranslate.translate": mod.translate}


class TestChunkType(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(idiomas.argos_chunk_type("1.11.0"), "MINISBD")
        self.assertEqual(idiomas.argos_chunk_type("2.0"), "MINISBD")
        self.assertEqual(idiomas.argos_chunk_type("1.10.0"), "SPACY")   # MINISBD would break 1.10 at import
        self.assertIsNone(idiomas.argos_chunk_type("1.9.6"))
        self.assertIsNone(idiomas.argos_chunk_type(""))
        self.assertIsNone(idiomas.argos_chunk_type(None))

    def test_prepare_sets_it_only_when_you_did_not(self):
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch.dict(sys.modules):
            os.environ.pop("ARGOS_CHUNK_TYPE", None)
            sys.modules.pop("argostranslate", None)
            with mock.patch("importlib.metadata.version", return_value="1.11.0"):
                idiomas._prepare_argos()
            self.assertEqual(os.environ["ARGOS_CHUNK_TYPE"], "MINISBD")
            os.environ["ARGOS_CHUNK_TYPE"] = "STANZA"
            with mock.patch("importlib.metadata.version", return_value="1.11.0"):
                idiomas._prepare_argos()
            self.assertEqual(os.environ["ARGOS_CHUNK_TYPE"], "STANZA")   # yours wins

    def test_prepare_without_argos_does_nothing(self):
        from importlib import metadata
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch.dict(sys.modules):
            os.environ.pop("ARGOS_CHUNK_TYPE", None)
            sys.modules.pop("argostranslate", None)
            with mock.patch("importlib.metadata.version", side_effect=metadata.PackageNotFoundError):
                idiomas._prepare_argos()
            self.assertNotIn("ARGOS_CHUNK_TYPE", os.environ)


class TestMachineTranslate(unittest.TestCase):
    def setUp(self):
        idiomas._ARGOS.update({"apagado": None, "pares": set()})
        self.addCleanup(idiomas._ARGOS.update, {"apagado": None, "pares": set()})

    def run_terms(self, fn, terms):
        err, calls = io.StringIO(), []

        def wrapped(text, src, dst):
            calls.append(text)
            return fn(text, src, dst)
        with mock.patch.dict(sys.modules, fake_argos(wrapped)), contextlib.redirect_stderr(err), \
             contextlib.redirect_stdout(err):
            out = [idiomas.machine_translate(t, "es", "en") for t in terms]
        return out, calls, err.getvalue()

    def test_stanza_torch_error_once_then_skip(self):
        def boom(text, src, dst):
            raise RuntimeError(TORCH_MSG)
        out, calls, err = self.run_terms(boom, ["reloj de redstone", "repetidor de redstone", "minecraft"])
        self.assertEqual(out, [None, None, None])
        self.assertEqual(len(calls), 1)                       # the next terms do not call Argos again
        self.assertEqual(err.count("pip install -U argostranslate"), 1)
        self.assertNotIn("weights_only", err)                 # no PyTorch wall of text

    def test_other_errors_once_per_pair(self):
        def missing(text, src, dst):
            raise AttributeError("'NoneType' object has no attribute 'get_translation'")
        out, calls, err = self.run_terms(missing, ["a", "b"])
        self.assertEqual(len(calls), 1)                       # the pair is skipped after the first error
        self.assertEqual(err.count("[traducción automática]"), 1)
        with mock.patch.dict(sys.modules, fake_argos(lambda t, s, d: "hola")), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(idiomas.machine_translate("hello", "en", "es"), "hola")   # the other pair still works

    def test_bad_chunk_type_does_not_stop_the_run(self):
        def broken_import(name, *args, **kwargs):
            if name == "argostranslate":
                raise KeyError("MINISBD")
            return real_import(name, *args, **kwargs)
        import builtins
        real_import = builtins.__import__
        err = io.StringIO()
        with mock.patch.dict(sys.modules), mock.patch.dict(os.environ), mock.patch("builtins.__import__", broken_import), \
             contextlib.redirect_stderr(err), contextlib.redirect_stdout(err):
            sys.modules.pop("argostranslate", None)
            sys.modules.pop("argostranslate.translate", None)
            os.environ.setdefault("ARGOS_CHUNK_TYPE", "MINISBD")
            self.assertIsNone(idiomas.machine_translate("x", "es", "en"))
            self.assertIsNone(idiomas.machine_translate("y", "es", "en"))
        self.assertEqual(err.getvalue().count("ARGOS_CHUNK_TYPE"), 1)

    def test_translation_still_works(self):
        out, _, _ = self.run_terms(lambda t, s, d: "redstone clock", ["reloj de redstone"])
        self.assertEqual(out, ["redstone clock"])

    def test_never_turns_off_the_pytorch_check(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            self.run_terms(lambda t, s, d: "x", ["y"])
            self.assertNotIn("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", os.environ)


if __name__ == "__main__":
    unittest.main()
