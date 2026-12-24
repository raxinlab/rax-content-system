"""Tests for exercise 1 (raxcs.formatos.esqueleto). Run: python -m unittest tests.test_formatos -v

Titles are invented examples. The skip in setUp only matters if the function is replaced by a stub again.
"""
import unittest

from raxcs import formatos

CASES = [
    # (title, fixed words, expected skeleton)
    ("Construí una COMPUTADORA en Minecraft", {"construi", "en", "minecraft"}, "construi {x} en minecraft"),
    ("100 Días en Minecraft Hardcore", {"dias", "en", "minecraft"}, "{n} dias en minecraft {x}"),
    ("La matemática detrás de Tetris", {"la", "matematica", "detras", "de"}, "la matematica detras de {x}"),
    ("¿Cómo funciona la RAM? (Explicado)", {"como", "funciona", "la"}, "como funciona la {x}"),
    ("Python 3.14 en 10 minutos", {"en", "minutos"}, "{x} {n} en {n} minutos"),
    ("Todo variable aquí", set(), "{x}"),
    ("", set(), ""),
]


class TestEsqueleto(unittest.TestCase):
    def setUp(self):
        try:
            formatos.esqueleto("a", set())
        except NotImplementedError:
            self.skipTest("Ejercicio 1 sin escribir todavía")

    def test_cases(self):
        for title, fijas, want in CASES:
            with self.subTest(title=title):
                self.assertEqual(formatos.esqueleto(title, fijas), want)

    def test_fixed_words_keep_their_order(self):
        self.assertEqual(formatos.esqueleto("en minecraft en", {"en", "minecraft"}), "en minecraft en")


if __name__ == "__main__":
    unittest.main()


# ---------- the rest of raxcs.formatos ----------
import contextlib
import io
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from raxcs.errors import UserError

ROOT = Path(__file__).resolve().parent.parent
PRACTICA = ROOT / "docs" / "tutorial" / "practica" / "formatos"
NOW = datetime(2026, 12, 24, tzinfo=timezone.utc)
S = dict(formatos.DEFAULTS)


def v(title, channel, views=1000, veces=None, published="2026-12-01", url=None):
    return {"title": title, "channel": channel, "views": views, "published": published, "url": url,
            "veces": veces, "veces_mas": False, "veces_fuente": "Studio" if veces else None, "fuente": "test"}


class TestFrases(unittest.TestCase):
    def test_phrases_and_gaps(self):
        f = formatos.frases("Construí una computadora en Minecraft")
        self.assertIn("construi … minecraft", f)
        self.assertIn("en minecraft", f)
        self.assertNotIn("construi una", f)          # ends in "una": the start of a longer phrase
        self.assertIn("{n} dias", formatos.frases("100 días en Minecraft"))

    def test_empty_phrases_are_not_formats(self):
        f = formatos.frases("Lo que nadie te dice")
        self.assertNotIn("lo que", f)


class TestAgrupar(unittest.TestCase):
    VIDS = [v("La matemática detrás de Tetris", "A", veces=6), v("La matemática detrás de Catan", "B", veces=3),
            v("La matemática detrás de Mario Kart", "C", veces=100), v("La matemática detrás del ajedrez", "A", veces=2),
            v("Construí una CPU en Minecraft", "A"), v("Construí un reloj en Minecraft", "B"),
            v("Probé un ratón", "D"), v("Unboxing de un teclado", "E"), v("Mi escritorio", "F"),
            v("Respondo preguntas", "G"), v("Un día conmigo", "H"), v("Reacciono a memes", "I")]

    def test_a_format_needs_three_channels(self):
        got = {f["esqueleto"]: f for f in formatos.agrupar(self.VIDS, S, now=NOW)}
        self.assertIn("la matematica detras", got)
        self.assertEqual(got["la matematica detras"]["canales"], 3)
        self.assertEqual(got["la matematica detras"]["videos"], 4)       # channel A has two
        self.assertEqual(got["la matematica detras"]["veces_mediana"], 4.5)
        self.assertNotIn("construi … minecraft", got)                    # only 2 channels

    def test_same_videos_keep_the_phrase_that_says_most(self):
        vids = [v(f"100 días en Minecraft {x}", ch) for x, ch in (("solo", "A"), ("hardcore", "B"), ("ciudad", "C"))]
        names = [f["esqueleto"] for f in formatos.agrupar(vids, {**S, "max_comun": 1.0}, now=NOW)]
        self.assertIn("{n} dias en minecraft", names)
        self.assertNotIn("dias … minecraft", names)
        self.assertNotIn("{n} dias", names)

    def test_topic_phrases_are_not_formats(self):
        vids = [v(f"Minecraft {x}", ch) for x, ch in (("uno", "A"), ("dos", "B"), ("tres", "C"))]
        vids = [{**x, "title": x["title"] + " en minecraft"} for x in vids]
        self.assertEqual(formatos.agrupar(vids, S, now=NOW), [])        # in 100% of the titles

    def test_order_and_lists(self):
        a = {"esqueleto": "a", "canales": 3, "veces_mediana": 9, "reciente": 0.5, "encaje": 0.9}
        b = {"esqueleto": "b", "canales": 5, "veces_mediana": 2, "reciente": 0.1, "encaje": 0.6}
        c = {"esqueleto": "c", "canales": 4, "veces_mediana": 3, "reciente": 0.1, "encaje": 0.1}
        d = {"esqueleto": "d", "canales": 3, "veces_mediana": 9, "reciente": 0.1, "encaje": 0.0}
        tuyos, fuera = formatos.ordenar([a, b, c, d], S)
        self.assertEqual([f["esqueleto"] for f in tuyos], ["b", "a"])
        self.assertEqual([f["esqueleto"] for f in fuera], ["c"])        # d has only 3 channels

    def test_probar(self):
        fs = formatos.agrupar(self.VIDS, S, now=NOW)
        out = formatos.probar("La matemática detrás de Zelda", fs)
        self.assertIn("Cae en «la matematica detras»", out)
        self.assertIn("No cae", formatos.probar("Mi escritorio", fs))


class TestSeries(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(formatos.numero_de_serie("Hardcore - Día 12: el nether")[:2], ("dia", 12))
        self.assertEqual(formatos.numero_de_serie("Construí una CPU (Parte 2)")[:2], ("parte", 2))
        self.assertEqual(formatos.numero_de_serie("Mi setup #3")[:2], ("#", 3))
        self.assertIsNone(formatos.numero_de_serie("100 días en Minecraft"))

    def test_series_inside_one_channel(self):
        eps = [v(f"Hardcore ingeniero - Día {n}: {t}", "A", views=x, published=d)
               for n, t, x, d in ((1, "refugio", 1000, "2026-12-01"), (2, "diamantes", 700, "2026-12-08"),
                                  (3, "nether", 500, "2026-12-15"))]
        other = [v("Hardcore ingeniero - Día 1: refugio", "B")]
        ss = formatos.series(eps + other, S, NOW)
        self.assertEqual(len(ss), 1)
        self.assertEqual(ss[0]["cadencia_dias"], 7)
        self.assertEqual(ss[0]["retiene"], 0.5)
        self.assertTrue(ss[0]["activa"])            # 9 days since the last, cadence 7

    def test_playlist_feed(self):
        name, vids = formatos.parse_playlist((PRACTICA / "canal-nueve.xml").read_bytes(), "x")
        self.assertIn("[EJEMPLO]", name)
        self.assertEqual(len(vids), 6)


class TestPool(unittest.TestCase):
    def test_studio_csv_keeps_studio_figure(self):
        vids = formatos.pool_studio(PRACTICA / "studio-formatos.csv")
        kart = next(x for x in vids if "Mario Kart" in x["title"])
        self.assertEqual((kart["veces"], kart["veces_mas"], kart["veces_fuente"]), (100.0, True, "Studio"))

    def test_csv_needs_title_and_channel(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.csv"
            p.write_text("nombre,vistas\na,1\n", encoding="utf-8")
            with self.assertRaises(UserError):
                formatos.pool_csv(p)
            p.write_text("titulo,canal,vistas,veces\nUno,A,100,3\n", encoding="utf-8")
            self.assertEqual(formatos.pool_csv(p)[0]["veces"], 3.0)

    def test_dedupe(self):
        self.assertEqual(len(formatos.dedupe([v("A", "x", url="u"), v("A b", "y", url="u"), v("C", "z")])), 2)

    def test_validate(self):
        self.assertEqual(formatos.validate({"formatos": {"min_canales": 3, "max_comun": 0.5}}), [])
        self.assertEqual(len(formatos.validate({"formatos": {"min_canales": 0, "max_comun": 2}})), 2)

    def test_practice_files_are_marked_invented(self):
        for name in ("studio-formatos.csv", "canal-nueve.xml"):
            self.assertIn("[EJEMPLO]", (PRACTICA / name).read_text(encoding="utf-8"))


class TestCommands(unittest.TestCase):
    def test_formatos_and_series_on_the_practice_files(self):
        from raxcs.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            with contextlib.redirect_stdout(io.StringIO()):
                main(["init", d])
            cfg = str(Path(d) / "config.toml")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(["--config", cfg, "formatos", "--studio", str(PRACTICA / "studio-formatos.csv"),
                           "--hoy", "2026-12-24", "--sin-relevancia"])
            self.assertEqual(rc, 0)
            self.assertIn("6 de tu nicho", out.getvalue())
            md = (Path(d) / "output" / "formatos.md").read_text(encoding="utf-8")
            self.assertIn("`construi … minecraft`", md)
            self.assertTrue((Path(d) / "output" / "formatos.csv").is_file())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(["--config", cfg, "series", "--rss", str(PRACTICA / "canal-nueve.xml"), "--hoy", "2026-12-24"])
            self.assertEqual(rc, 0)
            self.assertIn("1 series", out.getvalue())

    def test_no_videos_says_what_to_do(self):
        from raxcs.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            with contextlib.redirect_stdout(io.StringIO()):
                main(["init", d])
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = main(["--config", str(Path(d) / "config.toml"), "formatos", "--offline"])
            self.assertNotEqual(rc, 0)
            self.assertIn("studio-import", err.getvalue())
