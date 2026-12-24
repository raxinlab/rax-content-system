"""Tests for raxcs.audiencia. Run: python -m unittest tests.test_audiencia -v
The practice exports are invented and marked [EJEMPLO]."""
import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from raxcs import audiencia
from raxcs.errors import UserError

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "docs" / "tutorial" / "practica" / "audiencia"


class TestLoad(unittest.TestCase):
    def test_spanish_export_with_total_row(self):
        b = audiencia.load_export(A / "paises.csv", "2026-12-20")
        self.assertEqual((b["campo"], b["metrica"], b["tipo"]), ("paises", "vistas", "medido"))
        self.assertEqual(b["filas"][0][0], "República Dominicana")
        self.assertAlmostEqual(b["filas"][0][2], 0.31)          # the Total row is not counted
        self.assertNotIn("Total", [f[0] for f in b["filas"]])

    def test_share_metric_and_english_headers(self):
        self.assertAlmostEqual(audiencia.load_export(A / "edad.csv")["filas"][0][2], 0.415)
        d = audiencia.load_export(A / "dispositivo.csv")
        self.assertEqual((d["campo"], d["filas"][0][0]), ("dispositivo", "Mobile phone"))

    def test_unknown_export_names_its_columns(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.csv"
            p.write_text("Contenido,Visualizaciones\nabc,3\n", encoding="utf-8")
            with self.assertRaises(UserError) as cm:
                audiencia.load_export(p)
            self.assertIn("Contenido", str(cm.exception))
            p.write_text("Edad del espectador,Visualizaciones (%)\n", encoding="utf-8")
            with self.assertRaises(UserError) as cm:
                audiencia.load_export(p)
            self.assertIn("oculta", str(cm.exception))

    def test_numbers(self):
        self.assertEqual(audiencia._num("12,5"), 12.5)
        self.assertEqual(audiencia._num("1,234"), 1234)
        self.assertEqual(audiencia._num("41.5%"), 41.5)
        self.assertIsNone(audiencia._num("—"))

    def test_cards(self):
        bs = {b["campo"]: b for b in audiencia.load_tarjetas(A / "tarjetas.csv")}
        self.assertEqual(set(bs), {"canales", "contenido", "formatos", "horario"})
        self.assertEqual(bs["formatos"]["filas"][0], ("Videos largos", 58.0, 0.58))
        self.assertEqual(bs["canales"]["metrica"], "lista")
        self.assertEqual(bs["canales"]["tipo"], "copiado")

    def test_bad_card(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.csv"
            p.write_text("tarjeta,elemento\nsecreto,algo\n", encoding="utf-8")
            with self.assertRaises(UserError):
                audiencia.load_tarjetas(p)

    def test_practice_files_are_marked_invented(self):
        for f in ("paises.csv", "edad.csv", "dispositivo.csv", "tarjetas.csv"):
            self.assertIn("[EJEMPLO]", (A / f).read_text(encoding="utf-8"))


class TestProfile(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")

    def edad(self, fecha, top_share):
        return {"campo": "edad", "metrica": "parte", "fuente": "t", "fecha": fecha, "tipo": "medido",
                "filas": [("13-17", top_share * 100, top_share), ("18-24", (1 - top_share) * 100, 1 - top_share)]}

    def test_readings_and_change(self):
        audiencia.guardar(self.con, [self.edad("2026-11-20", 0.30)])
        audiencia.guardar(self.con, [self.edad("2026-12-20", 0.45)])
        audiencia.guardar(self.con, [self.edad("2026-12-20", 0.42)])     # same date replaces
        p = audiencia.leer(self.con)
        self.assertEqual(p["edad"]["actual"]["fecha"], "2026-12-20")
        self.assertAlmostEqual(p["edad"]["actual"]["filas"][0][2], 0.42)
        self.assertIn("pasó de 30% a 42%", audiencia.to_markdown(p, []))

    def test_assumptions(self):
        audiencia.guardar(self.con, [self.edad("2026-12-20", 0.6)])
        p = audiencia.leer(self.con)
        got = {c["supuesto"]: c["veredicto"] for c in audiencia.contrastar(
            {"edad": "18-24", "paises": "México"}, p)}
        self.assertEqual(got["18-24"], "no coincide")
        self.assertEqual(got["México"], "sin dato")
        self.assertEqual(audiencia.contrastar({"edad": "13-17 años"}, p)[0]["veredicto"], "coincide")

    def test_summary_uses_measured_fields_only(self):
        self.assertEqual(audiencia.resumen({}), "")
        cards = audiencia.load_tarjetas(A / "tarjetas.csv")
        audiencia.guardar(self.con, cards)
        p = audiencia.leer(self.con)
        self.assertEqual(audiencia.resumen(p), "")                     # cards are copied, not measured
        self.assertEqual(audiencia.canales_que_ve(p), {"canal dos", "canal cinco", "canal ocho", "canal seis"})

    def test_brief_lines(self):
        audiencia.guardar(self.con, [audiencia.load_export(A / "dispositivo.csv", "2026-12-20")])
        lines = audiencia.brief_lines(audiencia.leer(self.con))
        self.assertEqual(lines[0], "## Tu audiencia")
        self.assertTrue(any("teléfono (62%)" in x for x in lines))


class TestCommand(unittest.TestCase):
    def test_audiencia_then_formatos_and_brief(self):
        from raxcs.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            with contextlib.redirect_stdout(io.StringIO()):
                main(["init", d])
            cfg = str(Path(d) / "config.toml")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(["--config", cfg, "audiencia", "--exportacion", str(A / "paises.csv"), "--exportacion",
                           str(A / "edad.csv"), "--tarjetas", str(A / "tarjetas.csv"), "--supuesto", "edad=18-24",
                           "--fecha", "2026-12-20"])
            self.assertEqual(rc, 0)
            self.assertIn("supuesto edad = 18-24: no coincide", out.getvalue())
            self.assertIn("República Dominicana (31%)", (Path(d) / "output" / "audiencia.md").read_text(encoding="utf-8"))
            with contextlib.redirect_stdout(io.StringIO()):
                main(["--config", cfg, "formatos", "--studio", str(ROOT / "docs/tutorial/practica/formatos/studio-formatos.csv"),
                      "--sin-relevancia", "--hoy", "2026-12-24"])
            self.assertIn("| 4 de 6 |", (Path(d) / "output" / "formatos.md").read_text(encoding="utf-8"))
            with contextlib.redirect_stdout(io.StringIO()):
                main(["--config", cfg, "brief", "ejemplo"])
            self.assertIn("## Tu audiencia", (Path(d) / "projects" / "ejemplo" / "brief.md").read_text(encoding="utf-8"))

    def test_bad_inputs(self):
        from raxcs.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            with contextlib.redirect_stdout(io.StringIO()):
                main(["init", d])
            cfg = str(Path(d) / "config.toml")
            for args, text in ((["audiencia"], "No hay datos"),
                               (["audiencia", "--exportacion", str(A / "edad.csv"), "--supuesto", "edad"], "campo=valor"),
                               (["audiencia", "--fecha", "ayer"], "AAAA-MM-DD")):
                err = io.StringIO()
                with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                    self.assertNotEqual(main(["--config", cfg, *args]), 0)
                self.assertIn(text, err.getvalue())


if __name__ == "__main__":
    unittest.main()
