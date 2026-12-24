"""0.13: the facts library (raxcs hechos) and the interest measured on YouTube."""
import shutil
import sqlite3
import tempfile
import tomllib
import unittest
from datetime import datetime, timezone
from pathlib import Path

from raxcs import hechos, interes
from raxcs.errors import UserError

from tests.test_raxcs import ROOT, Workspace  # noqa: E402

PRACTICA = ROOT / "docs" / "tutorial" / "practica" / "hechos"


class TestLeer(unittest.TestCase):
    def test_saved_html_gives_address_title_license_and_sections(self):
        doc = hechos.leer(PRACTICA / "repetidor.html")
        self.assertEqual(doc["url"], "https://wiki.example.org/w/Repetidor_EJ")
        self.assertEqual(doc["licencia"], "CC BY-NC-SA 3.0")
        self.assertTrue(doc["titulo"].startswith("(EJEMPLO) Repetidor"))
        text = " ".join(t for _, t in doc["bloques"])
        for gone in ("no debe salir", "Portada", "Contenido", "[editar]"):
            self.assertNotIn(gone, text, "scripts, menús, índice y enlaces de edición no son el artículo")
        self.assertIn(("Retardo", "Clics: 3 · Retardo: 4 ticks · Segundos: 0,4"), doc["bloques"])

    def test_canonical_when_the_browser_wrote_no_comment(self):
        doc = hechos.leer_html('<html><head><title>T</title><meta property="og:url" content="https://a.example/x">'
                               '</head><body><p>Hola mundo con suficiente texto para un pasaje.</p></body></html>')
        self.assertEqual(doc["url"], "https://a.example/x")

    def test_broken_html_does_not_lose_text(self):
        doc = hechos.leer_html("<p>Uno dos tres</div> cuatro</span> cinco</p><p>seis</p>")
        self.assertEqual([t for _, t in doc["bloques"]], ["Uno dos tres cuatro cinco", "seis"])

    def test_notes(self):
        doc = hechos.leer(PRACTICA / "notas-reloj.md")
        self.assertEqual((doc["url"], doc["licencia"]), ("https://notas.example.org/reloj-ej", "mis notas"))
        self.assertEqual(doc["titulo"], "(EJEMPLO) Notas: reloj de redstone")
        self.assertEqual({s for s, _ in doc["bloques"]}, {"Medición"})

    def test_passages_join_short_and_cut_long(self):
        ps = hechos.pasajes([("A", "corto"), ("A", "x" * 50), ("B", "Frase uno. " * 100)])
        self.assertEqual(ps[0], ("A", "corto " + "x" * 50))
        self.assertTrue(all(len(t) <= hechos.MAX_PASAJE for _, t in ps))
        self.assertEqual(sum(1 for s, _ in ps if s == "B"), 2)


class TestRevision(unittest.TestCase):
    """What the review before the push found, each checked."""

    def test_wikipedia_vector_classes_do_not_hide_the_article(self):
        doc = hechos.leer_html('<html class="client-js vector-feature-zebra"><body><div class="vector-menu">MENU</div>'
                               '<div class="vector-body"><h2>Uso</h2><p>Un reloj tarda 4 ticks en dar la vuelta completa.</p>'
                               '</div></body></html>')
        self.assertEqual(doc["bloques"], [("Uso", "Un reloj tarda 4 ticks en dar la vuelta completa.")])

    def test_superscripts_stay_and_citations_go(self):
        doc = hechos.leer_html('<p>Hay 2<sup>31</sup> valores posibles<sup class="reference">[1]</sup>.</p>')
        self.assertEqual(doc["bloques"], [("", "Hay 2^31 valores posibles.")])

    def test_nested_and_skipped_tables(self):
        doc = hechos.leer_html('<table><tr><th>A</th><th>B</th></tr><tr><td>x<table><tr><td>in1</td><td>in2</td></tr>'
                               '</table></td><td>y</td></tr></table><div class="navbox"><table><tr><th></th></tr>'
                               '</table></div><table><tr><td>z</td></tr></table>')
        self.assertEqual([t for _, t in doc["bloques"]], ["A: x in1 · in2 · B: y", "z"])

    def test_short_copy_check_uses_whole_words(self):
        self.assertFalse(hechos.copiado("a b c d e f", "xa b c d e f"))
        self.assertTrue(hechos.copiado("a b c d e f", "z a b c d e f z"))

    def test_accented_stopwords(self):
        self.assertEqual(hechos.palabras("cómo funciona el reloj más rápido"), ["funciona", "reloj", "rápido"])

    def test_fact_types(self):
        from raxcs.brief import validate_project
        p = {"video": {"working_title": "x"}, "facts": [{"texto": "a", "seccion": 2}, {"texto": "b", "pasaje": "7"}]}
        errs = validate_project(p)
        self.assertTrue(any("seccion" in e for e in errs) and any("pasaje" in e for e in errs))


class Library(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name) / "fuentes"
        shutil.copytree(PRACTICA, self.dir)
        self.con = sqlite3.connect(":memory:")

    def tearDown(self):
        self.con.close()
        self._tmp.cleanup()


class TestBiblioteca(Library):
    def test_import_is_incremental(self):
        st = hechos.importar(self.con, self.dir)
        self.assertEqual((st["nuevos"], st["total_fuentes"], st["total_pasajes"]), (2, 2, 9))
        st = hechos.importar(self.con, self.dir)
        self.assertEqual((st["nuevos"], st["iguales"]), (0, 2))
        (self.dir / "notas-reloj.md").write_text("Fuente: https://n.example/x\n\nOtra nota distinta y bastante larga para ser un pasaje.\n",
                                                encoding="utf-8")
        (self.dir / "repetidor.html").unlink()
        st = hechos.importar(self.con, self.dir)
        self.assertEqual((st["cambiados"], st["quitados"], st["total_pasajes"]), (1, 1, 1))

    def test_one_unreadable_file_does_not_stop_the_rest(self):
        real = hechos.leer
        def leer(path):
            if path.suffix == ".md":
                raise ValueError("PDF dañado")
            return real(path)
        from unittest import mock
        with mock.patch.object(hechos, "leer", leer):
            st = hechos.importar(self.con, self.dir)
        self.assertEqual((st["nuevos"], len(st["errores"])), (1, 1))
        self.assertIn("notas-reloj.md: no se pudo leer (ValueError", st["errores"][0])

    def test_passage_numbers_are_never_reused(self):
        hechos.importar(self.con, self.dir)
        top = self.con.execute("SELECT MAX(id) FROM hechos_pasajes").fetchone()[0]
        (self.dir / "repetidor.html").write_text((self.dir / "repetidor.html").read_text(encoding="utf-8") + "<!-- -->",
                                                encoding="utf-8")
        hechos.importar(self.con, self.dir)
        self.assertGreater(self.con.execute("SELECT MIN(p.id) FROM hechos_pasajes p JOIN hechos_fuentes f ON f.id = p.fuente "
                                            "WHERE f.archivo = 'repetidor.html'").fetchone()[0], top)

    def test_index_rebuilt_when_it_falls_behind(self):
        hechos.importar(self.con, self.dir)
        self.con.execute("DELETE FROM hechos_fts")
        self.assertTrue(hechos.buscar(self.con, "retardo")["resultados"])

    def test_missing_folder(self):
        with self.assertRaises(UserError):
            hechos.importar(self.con, self.dir / "no")

    def test_search_all_words_then_any(self):
        hechos.importar(self.con, self.dir)
        res = hechos.buscar(self.con, "retardo del repetidor", 3)
        self.assertEqual(res["modo"], "todas")
        self.assertEqual(res["palabras"], ["retardo", "repetidor"], "las palabras vacías no cuentan")
        self.assertTrue(all("Retardo" in (r["seccion"] or "") for r in res["resultados"]))
        res = hechos.buscar(self.con, "retardo pistón")
        self.assertEqual(res["modo"], "alguna")
        self.assertTrue(res["resultados"])

    def test_search_ignores_accents_and_plurals(self):
        hechos.importar(self.con, self.dir)
        self.assertTrue(hechos.buscar(self.con, "medicion")["resultados"])
        self.assertEqual(hechos.buscar(self.con, "relojes")["modo"], "todas", "relojes encuentra reloj")
        self.assertEqual([hechos.raiz(w) for w in ("relojes", "ticks", "tres", "reloj")], ["reloj", "tick", "tres", "reloj"])

    def test_list_and_noncommercial(self):
        hechos.importar(self.con, self.dir)
        rows = {r["archivo"]: r for r in hechos.lista(self.con)}
        self.assertTrue(hechos.no_comercial(rows["repetidor.html"]["licencia"]))
        self.assertFalse(hechos.no_comercial(rows["notas-reloj.md"]["licencia"]))

    def test_numbers_marked(self):
        self.assertEqual(hechos.marcar("entre 1 y 4 ticks, 0,1 segundos"), "entre **1** y **4 ticks**, **0,1 segundos**")


class TestUsar(Library):
    def setUp(self):
        super().setUp()
        hechos.importar(self.con, self.dir)
        self.proj = Path(self._tmp.name) / "p"
        self.proj.mkdir()
        (self.proj / "project.toml").write_text(
            '[video]\nworking_title = "Reloj"\n\n[[sections]]\nstart = 0\ntitle = "El retardo"\n\n'
            '[[sections]]\nstart = 60\ntitle = "Armarlo"\n', encoding="utf-8")

    def row(self, text):
        return next(r for r in hechos.buscar(self.con, "retardo repetidor", 9)["resultados"] if r["texto"] == text)

    def test_writes_fact_and_source_once(self):
        r = self.row("Clics: 3 · Retardo: 4 ticks · Segundos: 0,4")
        out = hechos.usar(self.proj, r, 'Un repetidor espera hasta 4 ticks, "0,4 s".', "el retardo")
        self.assertEqual((out["nueva_fuente"], out["avisos"]), (True, []))
        out = hechos.usar(self.proj, r, "Otra frase mía.", "Armarlo")
        self.assertFalse(out["nueva_fuente"])
        p = tomllib.loads((self.proj / "project.toml").read_text(encoding="utf-8"))
        self.assertEqual(len(p["sources"]), 1)
        self.assertEqual(p["facts"][0]["texto"], 'Un repetidor espera hasta 4 ticks, "0,4 s".')
        self.assertEqual(p["facts"][0]["pasaje"], r["id"])
        grupos, sueltos, vacias = hechos.por_seccion(p)
        self.assertEqual((len(grupos["El retardo"]), sueltos, vacias), (1, [], []))

    def test_copied_sentence_warns(self):
        r = self.row(next(t for t in (x["texto"] for x in hechos.buscar(self.con, "retardo repetidor", 9)["resultados"])
                          if t.startswith("Cada clic")))
        out = hechos.usar(self.proj, r, "Cada clic cambia el retardo entre 1 y 4 ticks de redstone. Un tick de redstone dura")
        self.assertTrue(any("copia" in w and "CC BY-NC-SA" in w for w in out["avisos"]))

    def test_unknown_section_and_empty_text(self):
        r = self.row("Clics: 3 · Retardo: 4 ticks · Segundos: 0,4")
        out = hechos.usar(self.proj, r, "Mi frase.", "No existe")
        self.assertTrue(any("no está en el guion" in w for w in out["avisos"]))
        with self.assertRaises(UserError):
            hechos.usar(self.proj, r, "   ")

    def test_bad_project_is_left_alone(self):
        before = (self.proj / "project.toml").read_text(encoding="utf-8")
        (self.proj / "project.toml").write_text(before + '\n[[facts]]\nurl = "ftp://x"\ntexto = "a"\n', encoding="utf-8")
        bad = (self.proj / "project.toml").read_text(encoding="utf-8")
        with self.assertRaises(UserError):
            hechos.usar(self.proj, self.row("Clics: 3 · Retardo: 4 ticks · Segundos: 0,4"), "Mi frase.")
        self.assertEqual((self.proj / "project.toml").read_text(encoding="utf-8"), bad)

    def test_copiado(self):
        self.assertTrue(hechos.copiado("uno dos tres cuatro cinco seis siete ocho nueve diez once doce",
                                       "x uno dos tres cuatro cinco seis siete ocho nueve diez once doce y"))
        self.assertFalse(hechos.copiado("Un repetidor espera hasta cuatro ticks", "Cada clic cambia el retardo entre 1 y 4 ticks"))


class TestCLIHechos(Workspace):
    def test_chapter_20(self):
        ch = (ROOT / "docs" / "tutorial" / "20-hechos.md").read_text(encoding="utf-8")
        shutil.copytree(PRACTICA, self.d / "fuentes")
        rc, out, err = self.cli("hechos", "importar")
        self.assertEqual(rc, 0, err)
        self.assertIn(out.strip(), ch)
        rc, out, err = self.cli("hechos", "buscar", "retardo", "repetidor")
        for line in out.splitlines()[:-1]:
            self.assertIn(line, ch)
        rc, out, err = self.cli("hechos", "usar", "8", "--proyecto", self.d / "projects" / "ejemplo")
        self.assertNotEqual(rc, 0, "sin --texto no escribe nada")
        rc, out, err = self.cli("hechos", "usar", "8", "--proyecto", self.d / "projects" / "ejemplo", "--texto",
                                "Al máximo, un repetidor espera 4 ticks: 0,4 segundos.", "--seccion", "Por qué son 20 pasos")
        self.assertEqual(rc, 0, err)
        self.assertIn("Hecho agregado a", out)
        toml = (self.d / "projects" / "ejemplo" / "project.toml").read_text(encoding="utf-8")
        block = ch.split("Al final de `project.toml` quedó:\n\n```toml\n")[1].split("```")[0]
        self.assertTrue(toml.rstrip().endswith(block.rstrip()))
        rc, out, err = self.cli("brief", self.d / "projects" / "ejemplo")
        brief = (self.d / "projects" / "ejemplo" / "brief.md").read_text(encoding="utf-8")
        line = next(ln for ln in brief.splitlines() if ln.startswith("> **Secciones sin hechos"))
        self.assertIn(line, ch)
        self.assertIn("_Hechos:_", brief)
        rc, out, err = self.cli("hechos", "lista")
        self.assertIn("CC BY-NC-SA 3.0 (no comercial)", out)

    def test_config_validation(self):
        self.assertEqual(hechos.validate({"hechos": {"carpeta": "fuentes", "resultados": 8}}), [])
        self.assertEqual(len(hechos.validate({"hechos": {"carpeta": "", "resultados": 0}})), 2)


class TestInteres(unittest.TestCase):
    NOW = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)

    def videos(self, *pairs):
        return [{"views": v, "published": f"2026-12-{d:02d}T12:00:00Z"} for v, d in pairs]

    def test_views_per_day_is_a_median_with_a_one_day_floor(self):
        r = interes.vistas_dia(self.videos((1000, 5), (900, 14), (50, 15)) + [{"views": None, "published": "x"}], self.NOW)
        self.assertEqual((r["vistas_dia"], r["videos"]), (100.0, 3))

    def test_relative_suggestions_and_trend(self):
        con = sqlite3.connect(":memory:")
        def run(day, a, b):
            supply = {"a": {"reciente": self.videos((a, 14)), "fetched_at": f"2026-12-{day:02d}T12:00:00Z", "source": "s"},
                      "b": {"reciente": self.videos((b, 14)), "fetched_at": f"2026-12-{day:02d}T12:00:00Z", "source": "s"}}
            return interes.resumen(con, interes.lecturas(supply, {"a": {"suggestions": ["x", "y"]}}, {"a": "es"}))
        out = run(15, 100, 300)
        self.assertIn("100 vistas al día típicas en 1 videos recientes, 0.5× la mediana de tus términos", out["a"]["text"])
        self.assertIn("2 sugerencias", out["a"]["text"])
        self.assertIn("sugerencias sin dato", out["b"]["text"])
        self.assertIn("sin tendencia aún (1 lectura", out["a"]["text"])
        con.execute("DELETE FROM interes_youtube")
        for day, v in ((1, 100), (5, 100)):
            interes.guardar(con, {"a": {"fecha": f"2026-12-{day:02d}", "idioma": "es", "vistas_dia": v, "videos": 1,
                                        "sugerencias": 1, "fuente": "s"}})
        self.assertTrue(interes.tendencia(con, "a", "2026-12-20", 130).startswith("sube (1.30×"))
        self.assertTrue(interes.tendencia(con, "a", "2026-12-20", 80).startswith("baja"))
        self.assertTrue(interes.tendencia(con, "a", "2026-12-20", 100).startswith("estable"))
        self.assertIn("cubren 9 días", interes.tendencia(con, "a", "2026-12-10", 100))

    def test_file_readings_are_not_saved(self):
        con = sqlite3.connect(":memory:")
        supply = {"a": {"reciente": self.videos((100, 14)), "fetched_at": "2026-12-15T12:00:00Z", "source": "archivo x"}}
        out = interes.resumen(con, interes.lecturas(supply, {}, {}), guardar_de=set())
        self.assertIn("100 vistas al día", out["a"]["text"])
        self.assertEqual(con.execute("SELECT COUNT(*) FROM interes_youtube").fetchone()[0], 0)

    def test_same_day_replaces(self):
        con = sqlite3.connect(":memory:")
        for v in (100, 200):
            interes.guardar(con, {"a": {"fecha": "2026-12-15", "idioma": "", "vistas_dia": v, "videos": 1,
                                        "sugerencias": None, "fuente": "s"}})
        self.assertEqual(con.execute("SELECT COUNT(*), MAX(vistas_dia) FROM interes_youtube").fetchone(), (1, 200))


if __name__ == "__main__":
    unittest.main()
