"""Tests for raxcs. Run: python -m unittest discover -s tests -t .

Every number in the fixtures is invented and labeled [EJEMPLO]; the tests check the math and the
rules (missing data stays missing, nothing is uploaded), not real results.
"""
import contextlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import tomllib
import unittest
from datetime import datetime, timezone
from pathlib import Path

from raxcs import analytics, brief, config, db, goal, ideas, media, publish, resolve, signals
from raxcs.__main__ import main
from raxcs.errors import UserError

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
EXAMPLE = ROOT / "raxcs" / "templates" / "proyecto" / "project.toml"
NOW = datetime(2026, 12, 17, tzinfo=timezone.utc)
CFG = {"niche": {"keywords": {"credito": 3, "python": 2, "fintech": 3}}, "mix": {}, "scoring": {}}
HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))

# Generic transcript that matches the example project (binary search video).
SEGS = [
    {"start": 0, "end": 8, "text": "Piensa un número entre uno y un millón"},
    {"start": 45, "end": 55, "text": "Cada pregunta parte la lista por la mitad"},
    {"start": 130, "end": 140, "text": "Dos a la veinte pasa del millón, por eso son veinte pasos"},
    {"start": 230, "end": 240, "text": "Ahora el código en Python"},
    {"start": 350, "end": 360, "text": "El error de los bordes que casi todos cometen"},
]


def run(*argv):
    """Runs the CLI in-process. Returns (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main([str(a) for a in argv])
    return rc, out.getvalue(), err.getvalue()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


class Workspace(unittest.TestCase):
    """A fresh `raxcs init` folder per test."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Path(self._tmp.name)
        rc, _, err = run("init", self.d)
        self.assertEqual(rc, 0, err)
        self.cfg = self.d / "config.toml"

    def tearDown(self):
        self._tmp.cleanup()

    def cli(self, *argv):
        return run("--config", self.cfg, *argv)

    def write_segments(self, segs=SEGS):
        p = self.d / "rec.segments.json"
        p.write_text(json.dumps(segs, ensure_ascii=False), encoding="utf-8")
        return p


# ---------------------------------------------------------------- ideas

class TestIdeas(unittest.TestCase):
    def items(self):
        return [
            {"source": "hackernews", "title": "New fintech launch", "url": "u1", "published": "2026-12-16T00:00:00Z", "engagement": 300},
            {"source": "hackernews", "title": "Random gadget", "url": "u2", "published": "2026-12-01T00:00:00Z", "engagement": 5},
            {"source": "csv", "title": "cómo funciona un score de crédito", "url": "u3", "engagement": 5400, "competition": 0.35, "kind": "evergreen"},
            {"source": "csv", "title": "python para finanzas desde cero", "url": "u4", "engagement": 3600, "competition": 0.55, "kind": "evergreen"},
            {"source": "csv", "title": "qué es un buró de crédito", "url": "u5", "engagement": 8100, "competition": 0.42, "kind": "evergreen"},
        ]

    def test_fit_ignores_accents(self):
        self.assertGreater(ideas.fit_score("Cómo funciona el CRÉDITO", {"credito": 1}), 0)

    def test_fit_symbols_in_keywords(self):
        self.assertGreater(ideas.fit_score("Tutorial de C# desde cero", {"c#": 1}), 0)
        self.assertGreater(ideas.fit_score("Qué es .NET", {".net": 1}), 0)
        self.assertEqual(ideas.fit_score("pythonista", {"python": 1}), 0)

    def test_fit_counts_plurals(self):
        self.assertGreater(ideas.fit_score("Algoritmos de ordenamiento", {"algoritmo": 1}), 0)
        self.assertGreater(ideas.fit_score("Diseño de APIs", {"api": 1}), 0)
        self.assertEqual(ideas.fit_score("Algoritmia avanzada", {"algoritmo": 1}), 0)

    def test_ranks_and_mix(self):
        ranked = ideas.score_ideas(self.items(), CFG, now=NOW)
        self.assertTrue(all(0 <= r["demand"] <= 1 for r in ranked))
        slate = ideas.build_slate(ranked, 4, 0.75)
        kinds = [s["kind"] for s in slate]
        self.assertEqual(kinds.count("evergreen"), 3)
        self.assertEqual(kinds.count("trend"), 1)

    def test_slate_reports_shortfall(self):
        ranked = ideas.score_ideas(self.items(), CFG, now=NOW)
        md = ideas.slate_markdown(ideas.build_slate(ranked, 10, 0.8), 0.8, 10)
        self.assertIn("Solo hubo 5 ideas para 10 lugares", md)

    def test_exclude_filters(self):
        cfg = dict(CFG, niche={"keywords": {"credito": 1}, "exclude": ["gadget"]})
        ranked = ideas.score_ideas(self.items(), cfg, now=NOW)
        self.assertNotIn("u2", [r["url"] for r in ranked])

    def test_classify_markers(self):
        self.assertEqual(ideas.classify({"source": "youtube", "title": "Cómo crear una API paso a paso"}, now=NOW), "evergreen")
        self.assertEqual(ideas.classify({"source": "youtube", "title": "Lanzamiento: nuevo modelo"}, now=NOW), "trend")

    def test_classify_whole_words(self):
        # "vs" must not fire inside "vscode"
        self.assertFalse(ideas._has(ideas.norm("trucos de vscode"), ["vs"]))
        self.assertTrue(ideas._has(ideas.norm("python vs java"), ["vs"]))

    def test_classify_year_is_dynamic(self):
        self.assertEqual(ideas.classify({"source": "youtube", "title": "Python en 2027"}, now=NOW), "trend")
        self.assertNotEqual(ideas.classify({"source": "youtube", "title": "Python en 2019"}, now=NOW), "trend")

    def test_youtube_rss_parse(self):
        xml = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">
        <entry><title>Video A</title><link rel="alternate" href="https://www.youtube.com/watch?v=x"/>
        <published>2026-12-10T00:00:00+00:00</published><media:group><media:community>
        <media:statistics views="1234"/></media:community></media:group></entry></feed>"""
        items = ideas.parse_youtube_rss(xml, "@demo")
        self.assertEqual(items[0]["engagement"], 1234.0)

    def test_sample_csv_loads(self):
        rows = ideas.load_csv(FIX / "vidiq_keywords_sample.csv", "vidiq")
        self.assertEqual(len(rows), 8)
        self.assertAlmostEqual(rows[0]["competition"], 0.35)

    def test_parse_number(self):
        self.assertEqual(ideas.parse_number("12,345"), 12345)
        self.assertEqual(ideas.parse_number("1.234.567"), 1234567)
        self.assertEqual(ideas.parse_number("4,5"), 4.5)
        self.assertEqual(ideas.parse_number("35%"), 35)
        self.assertIsNone(ideas.parse_number(""))
        self.assertIsNone(ideas.parse_number("n/a"))

    def test_csv_bad_cells_stay_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "k.csv"
            p.write_text("Title,Engagement,Competition,Kind\n"
                         "idea uno,abc,0.3,evergreen\nidea dos,1200,70,trend\nidea tres,500,,otro\n", encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rows = ideas.load_csv(p)
            self.assertIsNone(rows[0]["engagement"])           # unreadable -> None, never 0
            self.assertAlmostEqual(rows[1]["competition"], 0.7)  # 0-100 scale normalized
            self.assertIsNone(rows[2]["kind"])
            self.assertIn("aviso", err.getvalue())

    def test_csv_errors(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(UserError):
                ideas.load_csv(Path(d) / "no.csv")
            p = Path(d) / "x.csv"
            p.write_text("nombre,vistas\na,1\n", encoding="utf-8")
            with self.assertRaises(UserError):
                ideas.load_csv(p)
            p.write_bytes(b"title\n\xff\xfe\x00bad")
            with self.assertRaises(UserError):
                ideas.load_csv(p)


# ---------------------------------------------------------------- signals

class TestSignals(unittest.TestCase):
    def test_stable_vs_spike(self):
        stable = [100 + (i % 7) for i in range(140)]
        spike = [100 + (i % 7) for i in range(133)] + [900] * 7
        self.assertEqual(signals.classify_series(signals.ts_features(stable)), "evergreen")
        self.assertEqual(signals.classify_series(signals.ts_features(spike)), "trend")

    def test_short_history_is_sin_dato_not_zero(self):
        f = signals.ts_features([100 + (i % 7) for i in range(30)])
        self.assertIsNone(f["accel"])      # needs 12 weeks
        self.assertIsNone(f["spike_z"])    # needs 28 days before the last week
        self.assertEqual(signals.classify_series(f), "evergreen")
        self.assertIsNotNone(signals.ts_features([100 + (i % 7) for i in range(90)])["spike_z"])

    def test_robust_z_flags_outlier(self):
        z = signals.robust_z([1, 1.1, 0.9, 1.0, 1.05, 5.0])
        self.assertGreater(z[-1], 3)
        self.assertLess(abs(z[0]), 1)

    def test_tfidf_prefers_niche(self):
        r = signals.TfidfRelevance(["score de crédito con python y regresión logística"],
                                   ["cómo calcular un score de crédito", "receta de pizza"])
        self.assertGreater(r.score("cómo calcular un score de crédito"), r.score("receta de pizza"))

    def test_velocity_accel(self):
        self.assertEqual(signals.velocity_accel([(0, 100)]), (None, None))
        vel, acc = signals.velocity_accel([(0, 0), (1, 10), (2, 30)])
        self.assertEqual(vel, 20)
        self.assertGreater(acc, 0)


# ---------------------------------------------------------------- media

class TestMedia(unittest.TestCase):
    def test_srt(self):
        srt = media.to_srt([{"start": 0, "end": 2.5, "text": "Hola"}])
        self.assertIn("00:00:00,000 --> 00:00:02,500", srt)

    def test_silence_parse_and_keep(self):
        log = "[silencedetect] silence_start: 2.0\n[silencedetect] silence_end: 4.0 | silence_duration: 2.0\n"
        sil = media.parse_silences(log, 10.0)
        keep = media.keep_segments(sil, 10.0, pad=0.0)
        self.assertEqual(keep, [(0.0, 2.0), (4.0, 10.0)])

    def test_chapters_from_cues(self):
        p = brief.load_project(EXAMPLE)
        ch = media.chapters_from_transcript(SEGS, p["sections"])
        self.assertEqual([c["t"] for c in ch], [0.0, 45, 130, 230, 350])
        self.assertTrue(all(c["how"] != "plan, sin confirmar" for c in ch))
        self.assertEqual(media.validate_chapters(ch), [])

    def test_chapter_without_cue_keeps_plan(self):
        p = brief.load_project(EXAMPLE)
        ch = media.chapters_from_transcript(SEGS[:2], p["sections"])
        self.assertEqual(ch[2]["how"], "plan, sin confirmar")
        self.assertEqual(ch[2]["t"], 120)

    def test_validate_chapters(self):
        errs = media.validate_chapters([{"t": 5, "title": "a"}, {"t": 10, "title": "b"}])
        self.assertTrue(any("0:00" in e for e in errs))
        self.assertTrue(any("3 capítulos" in e for e in errs))

    def test_shorts(self):
        segs = [{"start": i * 10, "end": i * 10 + 9, "text": "¿Por qué la búsqueda binaria tarda 20 pasos?"} for i in range(12)]
        c = media.shorts_candidates(segs)
        self.assertTrue(1 <= len(c) <= 3)
        self.assertTrue(all(20 <= x["end"] - x["start"] <= 55 for x in c))
        for a, b in zip(c, c[1:]):
            self.assertTrue(a["end"] <= b["start"] or b["end"] <= a["start"])

    def test_shorts_hook_words_change_ranking(self):
        segs = [{"start": 0, "end": 25, "text": "texto normal sin nada especial aqui"},
                {"start": 30, "end": 55, "text": "hablemos del presupuesto mensual hoy"}]
        hooked = media.shorts_candidates(segs, max_len=30, top=1, hook_words=["presupuesto"])
        plain = media.shorts_candidates(segs, max_len=30, top=1)
        self.assertEqual(plain[0]["start"], 0)
        self.assertEqual(hooked[0]["start"], 30)

    def test_segments_between(self):
        out = media.segments_between(SEGS, 40, 60)
        self.assertEqual(out, [{"start": 5, "end": 15, "text": SEGS[1]["text"]}])

    def test_load_segments_errors(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.json"
            p.write_text("{no json", encoding="utf-8")
            with self.assertRaises(UserError):
                media.load_segments(p)
            p.write_text('[{"start": 0}]', encoding="utf-8")
            with self.assertRaises(UserError):
                media.load_segments(p)
            with self.assertRaises(UserError):
                media.load_segments(Path(d) / "nada.json")

    def test_missing_media_is_user_error(self):
        with self.assertRaises(UserError):
            media.detect_silences("/no/existe.wav")

    @unittest.skipUnless(HAS_FFMPEG, "ffmpeg not installed")
    def test_ffmpeg_silence_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "t.wav"
            ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=2", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=2",
                   "-f", "lavfi", "-i", "sine=f=440:d=2", "-filter_complex", "[0][1][2]concat=n=3:v=0:a=1", wav)
            sil, dur = media.detect_silences(wav)
            self.assertEqual(len(sil), 1)
            keep = media.keep_segments(sil, dur)
            self.assertLess(sum(b - a for a, b in keep), dur - 1.5)
            self.assertFalse(media.has_video(wav))


# ---------------------------------------------------------------- project, brief, publish

class TestProject(unittest.TestCase):
    def test_example_is_valid(self):
        p = brief.load_project(EXAMPLE)
        self.assertEqual(brief.validate_project(p), [])
        self.assertEqual(brief.check_authenticity(p), [])

    def test_folder_or_file(self):
        self.assertEqual(brief.load_project(EXAMPLE.parent)["video"]["working_title"],
                         brief.load_project(EXAMPLE)["video"]["working_title"])

    def test_validation_catches_problems(self):
        bad = {"video": {"working_title": "", "voice": "robot", "kind": "x", "title_options": "uno"},
               "sections": [{"start": 10, "title": "a"}, {"start": 5, "title": "b"}, {"start": 20}],
               "sources": [{"label": "x", "url": "ftp://x"}]}
        errs = " | ".join(brief.validate_project(bad))
        for frag in ("working_title", "voice", "kind", "title_options", "url"):
            self.assertIn(frag, errs)
        self.assertGreaterEqual(len(brief.validate_project(bad)), 7)

    def test_load_errors(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(UserError):
                brief.load_project(Path(d) / "nada.toml")
            p = Path(d) / "project.toml"
            p.write_text("[video\n", encoding="utf-8")
            with self.assertRaises(UserError):
                brief.load_project(p)

    def test_prompt_uses_niche(self):
        txt = brief.llm_prompt(brief.load_project(EXAMPLE), "canal de cocina dominicana")
        self.assertIn("canal de cocina dominicana", txt)
        self.assertNotIn("fintech", txt.lower())


class TestPublish(unittest.TestCase):
    def test_pack_ok(self):
        p = brief.load_project(EXAMPLE)
        pack, errs = publish.build_pack(p, "0:00 Inicio\n0:40 Idea\n2:00 Pasos", shorts=[])
        self.assertEqual(errs, [])
        self.assertIn("Uso de IA", pack)
        self.assertIn("Capítulos", pack)
        self.assertNotIn("No es asesoría financiera", pack)

    def test_finance_disclaimer(self):
        p = brief.load_project(EXAMPLE)
        p["video"]["finance_topic"] = True
        self.assertIn(publish.FIN_DISCLAIMER, publish.build_description(p, ""))

    def test_authenticity_guard(self):
        p = {"video": {"working_title": "x", "voice": "real"}, "sections": []}
        self.assertTrue(publish.validate(p, "desc"))

    def test_limits(self):
        p = brief.load_project(EXAMPLE)
        p["video"]["title_options"] = ["x" * 101, "a <b> c"]
        errs = publish.validate(p, "y" * 5001)
        self.assertTrue(any("100" in e for e in errs))
        self.assertTrue(any("5000" in e for e in errs))
        self.assertTrue(any("<" in e for e in errs))

    def test_clone_main_adds_line(self):
        p = brief.load_project(EXAMPLE)
        p["video"]["voice"] = "clone_main"
        self.assertIn(publish.CLONE_LINE, publish.build_description(p, ""))

    def test_ai_disclosure(self):
        self.assertEqual(publish.ai_disclosure({"voice": "real"})[0], "No")
        self.assertEqual(publish.ai_disclosure({"voice": "clone_fixes"})[0], "No (opcional)")
        self.assertEqual(publish.ai_disclosure({"voice": "clone_main", "finance_topic": True})[0], "Sí (voluntario)")
        self.assertEqual(publish.ai_disclosure({"voice": "clone_main"})[0], "No (opcional)")

    def test_shorts_section(self):
        lines, errs = publish.shorts_section([{"start": 0, "end": 30, "text": "hola"},
                                              {"start": 40, "end": 250, "text": "largo"}], "Video")
        self.assertIn("Video completo: Video", "\n".join(lines))
        self.assertEqual(len(errs), 1)


# ---------------------------------------------------------------- analytics and goal

class TestAnalytics(unittest.TestCase):
    def test_sample_export(self):
        rows = analytics.load_studio_csv(FIX / "studio_table_sample.csv")
        self.assertEqual(len(rows), 6)
        data = analytics.enrich(rows)
        self.assertEqual(data["totals"]["views"], 33400)
        self.assertIn("<svg", analytics.render_dashboard(data))

    def test_spanish_headers(self):
        cols = analytics.map_columns(["Contenido", "Título del video", "Vistas", "Porcentaje de clics de las impresiones (%)"])
        self.assertEqual(set(cols), {"video_id", "title", "views", "ctr"})

    def test_numbers(self):
        self.assertEqual(analytics._num("4:26"), 266)
        self.assertEqual(analytics._num("4,5"), 4.5)
        self.assertEqual(analytics._num("12,345"), 12345)

    def test_experiments(self):
        exps = analytics.load_experiments(FIX / "experiments_sample.csv")
        self.assertEqual(len(exps), 2)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "e.csv"
            p.write_text("video,variante\nx,a\n", encoding="utf-8")
            with self.assertRaises(UserError):
                analytics.load_experiments(p)

    def test_missing_file_and_zip(self):
        with self.assertRaises(UserError):
            analytics.load_studio_csv("/no/existe.csv")
        with tempfile.TemporaryDirectory() as d:
            z = Path(d) / "export.zip"
            z.write_bytes(b"PK\x03\x04")
            with self.assertRaises(UserError) as cm:
                analytics.load_studio_csv(z)
            self.assertIn("descomprime", str(cm.exception).lower())


class TestGoal(unittest.TestCase):
    def test_simulate(self):
        r = goal.simulate(800000, 12, 20000)
        self.assertIsNotNone(r["months"])
        self.assertGreaterEqual(r["videos"], 40)

    def test_parse_date(self):
        for s in ("2026-03-03", "Mar 3, 2026", "3 mar 2026", "3 de mar. de 2026"):
            self.assertEqual(goal.parse_date(s).date().isoformat(), "2026-03-03", s)
        self.assertIsNone(goal.parse_date("abc"))
        self.assertIsNone(goal.parse_date(""))

    def test_v_from_studio(self):
        rows = analytics.load_studio_csv(FIX / "studio_table_sample.csv")
        v, n, unread = goal.v_from_studio(rows, now=NOW)
        self.assertGreater(n, 0)
        self.assertGreater(v, 0)
        self.assertEqual(unread, 0)
        self.assertEqual(goal.v_from_studio([{"published": "no sé", "views": 10}], now=NOW), (None, 0, 1))

    def test_v_from_period_export(self):
        period = goal.parse_period("2026-11-01..2026-11-30")
        rows = [{"published": "2026-01-10", "views": 600}, {"published": "2026-10-20", "views": 9000}]
        v, n, _ = goal.v_from_studio(rows, now=NOW, period=period)
        self.assertEqual(n, 1)                               # the October video is too new for that month
        self.assertAlmostEqual(v, 600 / (30 / 30.4), places=3)
        self.assertIsNone(goal.parse_period("noviembre"))
        self.assertIsNone(goal.parse_period("2026-11-30..2026-11-01"))

    def test_capacity(self):
        self.assertEqual(goal.capacity(10, []), (None, 0))
        cap, n = goal.capacity(10, [10, 12, 14])
        self.assertEqual(n, 3)
        self.assertGreater(cap, 0)


# ---------------------------------------------------------------- the rule: no invented data

class TestNoInventedData(unittest.TestCase):
    def test_missing_values_stay_missing(self):
        items = [{"source": "csv", "title": "cómo funciona un score de crédito", "url": "u1",
                  "published": None, "engagement": None, "competition": None},
                 {"source": "csv", "title": "qué es un buró de crédito", "url": "u2",
                  "published": "2026-12-01T00:00:00Z", "engagement": 500.0, "competition": 0.3}]
        ranked = ideas.score_ideas(items, {"niche": {"keywords": {"crédito": 1}}})
        miss = next(i for i in ranked if i["url"] == "u1")
        self.assertIsNone(miss["demand"])
        self.assertIsNone(miss["fresh"])
        self.assertIn("demanda", miss["missing"])
        self.assertFalse(miss["complete"])
        self.assertEqual(ranked[0]["url"], "u2")  # complete data ranks first
        self.assertIn("sin dato", ideas.to_markdown(ranked))

    def test_keyword_list_without_dates_is_complete(self):
        rows = ideas.load_csv(FIX / "vidiq_keywords_sample.csv", "vidiq")
        ranked = ideas.score_ideas(rows, CFG, now=NOW)
        self.assertTrue(all("fecha" not in r["missing"] for r in ranked))

    def test_metric_needs_source(self):
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        con.executescript(db.SCHEMA)
        with self.assertRaises(ValueError):
            db.record(con, [{"platform": "youtube", "entity": "x", "metric": "views", "value": 1, "kind": "measured"}])
        with self.assertRaises(ValueError):
            db.record(con, [{"platform": "youtube", "entity": "x", "metric": "views", "value": 1,
                             "kind": "estimado", "source": "s", "fetched_at": "t"}])

    def test_totals_report_missing(self):
        rows = [{"title": "a", "views": 100.0, "subs": None, "ctr": None, "apv": None, "watch_hours": None},
                {"title": "b", "views": None, "subs": 3.0, "ctr": None, "apv": None, "watch_hours": None}]
        t = analytics.enrich(rows)["totals"]
        self.assertEqual((t["views"], t["views_missing"]), (100, 1))
        self.assertIsNone(t["watch_hours"])
        self.assertIsNone(rows[0]["subs_per_1k"])

    def test_pending_platform_does_not_guess(self):
        from raxcs.platforms import REGISTRY
        self.assertEqual(REGISTRY["youtube"].status, "lista")
        self.assertEqual(REGISTRY["youtube"].limits, publish.LIMITS)
        with self.assertRaises(NotImplementedError):
            REGISTRY["tiktok"].importer("x.csv")


# ---------------------------------------------------------------- Resolve

class TestResolve(unittest.TestCase):
    keep = [(0.0, 10.0), (12.0, 30.0), (35.0, 60.0)]

    def test_timecode_and_remap(self):
        self.assertEqual(resolve.tc(3600 + 61.5, 30), "01:01:01:15")
        self.assertEqual(resolve.remap(15.0, self.keep), 13.0)
        self.assertIsNone(resolve.remap(11.0, self.keep))
        self.assertEqual(resolve.remap_forward(11.0, self.keep), 10.0)

    def test_timeline_edl(self):
        edl = resolve.timeline_edl(self.keep, "rec.mp4", 30).splitlines()
        self.assertEqual(edl[0], "TITLE: raxcs")
        self.assertIn("00:00:12:00 00:00:30:00 01:00:10:00 01:00:28:00", edl[6])
        self.assertEqual(edl[7], "* FROM CLIP NAME: rec.mp4")

    def test_markers_edl_format(self):
        txt = resolve.markers_edl([{"t": 5, "name": "Intro | uno", "kind": "short", "dur": 4}], 30)
        lines = txt.splitlines()
        self.assertTrue(lines[3].startswith("001  001      V     C        01:00:05:00 01:00:05:01"))
        self.assertEqual(lines[4], " |C:ResolveColorGreen |M:Intro / uno |D:120")

    def test_build_moves_subtitles(self):
        p = {"sections": [{"start": 0, "title": "Inicio"}, {"start": 20, "title": "Demo", "cues": ["demo"], "show": "la app"}]}
        segs = [{"start": 1, "end": 4, "text": "hola"}, {"start": 36, "end": 40, "text": "ahora la demo"}]
        res = resolve.build(p, segs, self.keep, "rec.mp4", 30)
        self.assertIn("00:00:29,000 --> 00:00:33,000", res["files"]["subtitulos.srt"])
        self.assertIn("|M:Demo (transcripción)", res["files"]["marcadores.edl"])
        self.assertIn("|M:Pantalla: la app", res["files"]["marcadores.edl"])


# ---------------------------------------------------------------- config

class TestConfig(unittest.TestCase):
    def test_template_is_valid_and_generic(self):
        tpl = tomllib.loads(config.template_text())
        self.assertEqual(config.validate_config(tpl), [])
        self.assertEqual(tpl["sources"]["youtube_channels"], [])

    def test_fallback_to_template(self):
        with tempfile.TemporaryDirectory() as d:
            old, env = os.getcwd(), os.environ.pop("RAXCS_CONFIG", None)
            os.chdir(d)
            try:
                if (config.ROOT / "config.toml").exists():
                    self.skipTest("hay un config.toml privado en la raíz del repositorio")
                self.assertTrue(config.load_config()["_example"])
            finally:
                os.chdir(old)
                if env is not None:
                    os.environ["RAXCS_CONFIG"] = env

    def test_relative_paths_follow_config(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sub" / "config.toml"
            p.parent.mkdir()
            p.write_text('[paths]\ndata_dir = "datos"\n', encoding="utf-8")
            cfg = config.load_config(p)
            self.assertEqual(config.data_dir(cfg).resolve(), (p.parent / "datos").resolve())

    def test_errors(self):
        with self.assertRaises(UserError):
            config.load_config("/no/existe/config.toml")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.toml"
            p.write_text("[mix\n", encoding="utf-8")
            with self.assertRaises(UserError):
                config.load_config(p)

    def test_validation(self):
        bad = {"mix": {"evergreen_share": 1.5, "slate_size": 0, "source_kind": {"hn": "viral"}},
               "scoring": {"w_fit": -1, "half_life_days": 0},
               "niche": {"keywords": {"python": 0}},
               "goal": {"monthly_views_target": -5, "scenario_views_per_video": [1, "x"]},
               "sources": {"hn_queries": "python"}, "topics": {"x": 3}}
        errs = " | ".join(config.validate_config(bad))
        for frag in ("evergreen_share", "slate_size", "source_kind", "w_fit", "half_life_days",
                     "keywords", "monthly_views_target", "scenario_views_per_video", "hn_queries", "topics"):
            self.assertIn(frag, errs)


# ---------------------------------------------------------------- CLI end to end

class TestCLI(Workspace):
    def test_init_refuses_overwrite(self):
        rc, _, err = run("init", self.d)
        self.assertEqual(rc, 2)
        self.assertIn("--force", err)
        self.assertEqual(run("init", self.d, "--force")[0], 0)

    def test_doctor(self):
        rc, out, _ = self.cli("doctor")
        self.assertEqual(rc, 0)
        self.assertIn("Python", out)

    def test_bad_config_is_rejected(self):
        text = self.cfg.read_text(encoding="utf-8")
        self.assertIn("evergreen_share = 0.8", text)
        self.cfg.write_text(text.replace("evergreen_share = 0.8", "evergreen_share = 2"), encoding="utf-8")
        rc, _, err = self.cli("platforms")
        self.assertEqual(rc, 2)
        self.assertIn("evergreen_share", err)

    def test_new_and_brief(self):
        rc, _, err = self.cli("new", "mi video", "--title", 'Título con "comillas"')
        self.assertEqual(rc, 0, err)
        p = brief.load_project(self.d / "projects" / "mi-video")
        self.assertEqual(p["video"]["working_title"], 'Título con "comillas"')
        self.assertEqual(self.cli("new", "mi-video")[0], 2)
        self.assertEqual(self.cli("new", "../fuera")[0], 2)
        self.assertEqual(self.cli("brief", "mi-video")[0], 0)
        self.assertTrue((self.d / "projects" / "mi-video" / "brief.md").exists())
        self.assertTrue((self.d / "projects" / "mi-video" / "prompt.txt").exists())

    def test_missing_project(self):
        rc, _, err = self.cli("brief", "noexiste")
        self.assertEqual(rc, 2)
        self.assertIn("raxcs new", err)

    def test_ideas_offline(self):
        rc, out, err = self.cli("ideas", "--offline", "--csv", FIX / "vidiq_keywords_sample.csv")
        self.assertEqual(rc, 0, err)
        md = (self.d / "output" / "ideas.md").read_text(encoding="utf-8")
        self.assertIn("Selección de la semana", md)
        self.assertIn("vidiq_keywords_sample", md)
        self.assertEqual(self.cli("ideas", "--offline")[0], 2)  # no sources: clear error, not an empty list

    def test_topics_from_series(self):
        series = {"estable": [100 + (i % 7) for i in range(120)], "corto": [1, 2, 3]}
        f = self.d / "series.json"
        f.write_text(json.dumps(series), encoding="utf-8")
        cfg = self.cfg.read_text(encoding="utf-8")
        if "[topics]" in cfg:
            cfg = cfg[: cfg.index("[topics]")]
        self.cfg.write_text(cfg, encoding="utf-8")
        rc, out, err = self.cli("topics", "--series", f)
        self.assertEqual(rc, 0, err)
        self.assertIn("| estable | evergreen |", out)
        self.assertIn("solo 3 días", out)

    def test_topics_offline_uses_only_series(self):
        f = self.d / "series.json"
        f.write_text(json.dumps({"mio": [100 + (i % 7) for i in range(70)]}), encoding="utf-8")
        rc, out, err = self.cli("topics", "--series", f, "--offline")
        self.assertEqual(rc, 0, err)
        self.assertIn("| mio | evergreen |", out)
        self.assertNotIn("no se pudo leer", out)          # the config's Wikipedia topics were not tried
        self.assertIn("sin dato (hacen falta 12 semanas)", out)
        self.assertEqual(self.cli("topics", "--offline")[0], 2)

    def test_chapters_shorts_publish(self):
        long_segs = SEGS + [{"start": 362 + i * 6, "end": 367 + i * 6, "text": f"¿Por qué falla el paso {i}?"} for i in range(10)]
        segp = self.write_segments(long_segs)
        rc, out, err = self.cli("chapters", "ejemplo", segp)
        self.assertEqual(rc, 0, err)
        proj = self.d / "projects" / "ejemplo"
        self.assertIn("0:45 La idea: partir por la mitad", (proj / "chapters.txt").read_text(encoding="utf-8"))
        self.assertTrue(json.loads((proj / "shorts.json").read_text(encoding="utf-8")))
        rc, out, err = self.cli("shorts", "ejemplo", "--segments", segp)
        self.assertEqual(rc, 0, err)
        self.assertTrue((proj / "shorts" / "short1.srt").exists())
        self.assertEqual(self.cli("shorts", "ejemplo", "--n", "9")[0], 2)
        self.assertEqual(self.cli("shorts", "ejemplo", "--render")[0], 2)  # needs the recording
        rc, out, err = self.cli("publish", "ejemplo", "--strict")
        self.assertEqual(rc, 0, err)
        pack = (proj / "upload_pack.md").read_text(encoding="utf-8")
        self.assertIn("Capítulos", pack)
        self.assertIn("## Shorts (cortes verticales", pack)

    def test_publish_strict_fails_on_problems(self):
        proj = self.d / "projects" / "ejemplo" / "project.toml"
        text = proj.read_text(encoding="utf-8")
        old = '"El algoritmo que adivina tu número en 20 preguntas",'
        self.assertIn(old, text)
        proj.write_text(text.replace(old, f'"{"x" * 120}",'), encoding="utf-8")
        self.assertEqual(self.cli("publish", "ejemplo", "--strict")[0], 2)
        self.assertEqual(self.cli("publish", "ejemplo")[0], 0)

    def test_resolve(self):
        segp = self.write_segments()
        cuts = self.d / "rec.cuts.json"
        cuts.write_text(json.dumps({"media": "grabacion.mov", "keep": [[0, 100], [110, 400]]}), encoding="utf-8")
        rc, out, err = self.cli("resolve", "ejemplo", segp, "--cuts", cuts, "--fps", 25)
        self.assertEqual(rc, 0, err)
        rdir = self.d / "projects" / "ejemplo" / "resolve"
        edls = "".join(f.read_text(encoding="utf-8") for f in rdir.glob("*.edl"))
        self.assertIn("grabacion.mov", edls)
        self.assertTrue((rdir / "LEEME.txt").exists())
        cuts.write_text("[]", encoding="utf-8")
        self.assertEqual(self.cli("resolve", "ejemplo", segp, "--cuts", cuts)[0], 2)

    def test_dashboard(self):
        rc, out, err = self.cli("dashboard", FIX / "studio_table_sample.csv",
                                "--experiments", FIX / "experiments_sample.csv", "--period", "2026-11-01..2026-11-30")
        self.assertEqual(rc, 0, err)
        html = (self.d / "output" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("Mi canal: panel del canal", html)
        self.assertIn("2026-11-01..2026-11-30", html)
        con = sqlite3.connect(self.d / "data" / "raxcs.db")
        n = con.execute("SELECT COUNT(*) FROM metrics WHERE source IS NULL OR fetched_at IS NULL").fetchone()[0]
        con.close()
        self.assertEqual(n, 0)
        self.assertEqual(self.cli("dashboard", self.d / "nada.csv")[0], 2)

    def test_goal(self):
        rc, out, _ = self.cli("goal")
        self.assertEqual(rc, 0)
        self.assertIn("no los inventa", out)
        rc, out, _ = self.cli("goal", "--escenarios")
        self.assertIn("PROYECCIÓN, no dato", out)
        rc, out, _ = self.cli("goal", "--csv", FIX / "studio_table_sample.csv", "--per-month", 4)
        self.assertEqual(rc, 0)
        self.assertIn("medido: v =", out)
        self.assertEqual(self.cli("goal", "--v", 0, "--per-month", 4)[0], 2)
        rc, out, _ = self.cli("goal", "--csv", FIX / "studio_table_sample.csv", "--period", "2026-11-01..2026-11-30",
                              "--per-month", 4)
        self.assertEqual(rc, 0)
        self.assertIn("vistas del periodo 2026-11-01..2026-11-30", out)
        self.assertEqual(self.cli("goal", "--csv", FIX / "studio_table_sample.csv", "--period", "noviembre")[0], 2)

    def test_goal_needs_target(self):
        self.cfg.write_text('[paths]\ndata_dir = "data"\n', encoding="utf-8")
        rc, _, err = self.cli("goal")
        self.assertEqual(rc, 2)
        self.assertIn("monthly_views_target", err)

    def test_horas_and_capacity(self):
        rc, out, _ = self.cli("horas")
        self.assertIn("Todavía no hay horas", out)
        self.assertEqual(self.cli("horas", "v1", "guion", 2)[0], 0)
        self.assertEqual(self.cli("horas", "v1", "edicion", 4, "--terminado")[0], 0)
        self.assertEqual(self.cli("horas", "v1", "bailar", 1)[0], 2)
        self.assertEqual(self.cli("horas", "v1", "guion", 30)[0], 2)
        self.assertEqual(self.cli("horas", "v1")[0], 2)
        rc, out, _ = self.cli("horas")
        self.assertIn("v1: 6 h (terminado)", out)
        rc, out, _ = self.cli("goal", "--v", 1000)
        self.assertIn("capacidad =", out)

    def test_platforms(self):
        rc, out, _ = self.cli("platforms")
        self.assertEqual(rc, 0)
        self.assertIn("youtube", out.lower())


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg not installed")
class TestCLIMedia(Workspace):
    def make_clip(self, seconds=6):
        clip = self.d / "rec.mp4"
        ffmpeg("-f", "lavfi", "-i", f"testsrc=size=640x360:rate=30:d={seconds}",
               "-f", "lavfi", "-i", f"sine=f=440:d={seconds}",
               "-af", "volume=enable='between(t,2,3.5)':volume=0",
               "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", clip)
        return clip

    def probe(self, path):
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
        return r.stdout.strip()

    def test_cut_and_render(self):
        clip = self.make_clip()
        rc, out, err = self.cli("cut", clip, "--render")
        self.assertEqual(rc, 0, err)
        cuts = json.loads((self.d / "rec.cuts.json").read_text(encoding="utf-8"))
        self.assertEqual(cuts["media"], "rec.mp4")
        self.assertEqual(len(cuts["keep"]), 2)
        self.assertTrue((self.d / "rec_cut.mp4").exists())

    def test_short_render_is_vertical(self):
        clip = self.make_clip()
        proj = self.d / "projects" / "ejemplo"
        (proj / "shorts.json").write_text(json.dumps([{"start": 0.5, "end": 3.0, "text": "x", "score": 1}]), encoding="utf-8")
        rc, out, err = self.cli("shorts", "ejemplo", clip, "--render")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.probe(proj / "shorts" / "short1.mp4"), "1080,1920")

    def test_short_needs_video(self):
        wav = self.d / "a.wav"
        ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=2", wav)
        proj = self.d / "projects" / "ejemplo"
        (proj / "shorts.json").write_text(json.dumps([{"start": 0, "end": 1, "text": "x"}]), encoding="utf-8")
        rc, _, err = self.cli("shorts", "ejemplo", wav, "--render")
        self.assertEqual(rc, 2)
        self.assertIn("no tiene video", err)


# ---------------------------------------------------------------- docs

DOCS = ROOT / "docs"
TUTORIAL = DOCS / "tutorial"
PRACTICA = TUTORIAL / "practica"


def _md_files():
    return [ROOT / "README.md", ROOT / "CHANGELOG.md", *sorted(DOCS.rglob("*.md"))]


class TestDocs(unittest.TestCase):
    """Keeps docs/ in step with the code: every command documented, no broken links, the tutorial runs."""

    def test_every_command_is_documented(self):
        from raxcs.__main__ import build_parser
        sub = next(a for a in build_parser()._actions if a.dest == "cmd")
        tutorial = "\n".join(f.read_text(encoding="utf-8") for f in sorted(TUTORIAL.glob("*.md")))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        table = readme[readme.index("## 12. Referencia de comandos"):readme.index("## 13.")]
        for name in sub.choices:
            self.assertIn(f"raxcs {name}", tutorial, f"{name} no aparece en el tutorial")
            self.assertIn(f"| `{name}` |", table, f"{name} no aparece en la tabla de comandos del README")

    def test_every_option_is_in_the_readme_table(self):
        from raxcs.__main__ import build_parser
        sub = next(a for a in build_parser()._actions if a.dest == "cmd")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        table = readme[readme.index("## 12. Referencia de comandos"):readme.index("## 13.")]
        rows = {ln.split("|")[1].strip(" `"): ln for ln in table.splitlines() if ln.startswith("| `")}
        for name, parser in sub.choices.items():
            for act in parser._actions:
                for opt in act.option_strings:
                    if opt.startswith("--") and opt != "--help":
                        self.assertIn(opt, rows[name], f"{name} {opt} no aparece en la tabla de comandos")

    def test_links_resolve(self):
        import re
        for f in _md_files():
            self.assertTrue(f.exists(), f"falta {f.relative_to(ROOT)}")
            text = re.sub(r"```.*?```", "", f.read_text(encoding="utf-8"), flags=re.S)
            for target in re.findall(r"\]\(([^)\s]+)\)", text):
                if target.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                path = (f.parent / target.split("#")[0]).resolve()
                self.assertTrue(path.exists(), f"{f.relative_to(ROOT)}: enlace roto a {target}")

    def test_tutorial_chapters_are_all_listed(self):
        index = (TUTORIAL / "README.md").read_text(encoding="utf-8")
        for ch in sorted(TUTORIAL.glob("[0-9][0-9]-*.md")):
            self.assertIn(f"]({ch.name})", index, f"{ch.name} no está en el índice del tutorial")

    def test_practice_files_exist(self):
        for name in ("ideas.csv", "temas.json", "grabacion.segments.json", "studio.csv", "experimentos.csv"):
            self.assertTrue((PRACTICA / name).is_file(), f"falta practica/{name} (¿lo ignora .gitignore?)")

    def test_practice_files_are_marked_invented(self):
        for name in ("ideas.csv", "studio.csv", "experimentos.csv"):
            self.assertIn("[EJEMPLO]", (PRACTICA / name).read_text(encoding="utf-8"), name)

    def test_version_matches_tutorial(self):
        from raxcs import __version__
        self.assertIn(f"raxcs {__version__}", (TUTORIAL / "01-instalar.md").read_text(encoding="utf-8"))
        self.assertIn(f"## {__version__}", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))


class TestTutorialFlow(Workspace):
    """Runs the tutorial's commands with the practice files and checks the outputs it shows."""

    def chapter(self, name):
        return (TUTORIAL / name).read_text(encoding="utf-8")

    def ok(self, *argv):
        rc, out, err = self.cli(*argv)
        self.assertEqual(rc, 0, f"raxcs {' '.join(map(str, argv))}: {err}")
        return out

    def test_flow(self):
        out = self.ok("ideas", "--offline", "--csv", PRACTICA / "ideas.csv")
        self.assertIn(out.split(". Lista")[0], self.chapter("03-ideas.md"))
        self.assertNotIn("giveaway", (self.d / "output" / "ideas.md").read_text(encoding="utf-8").lower())
        out = self.ok("topics", "--series", PRACTICA / "temas.json", "--offline")
        ch04 = self.chapter("04-temas.md")
        for row in [ln for ln in out.splitlines() if ln.startswith("| [EJEMPLO]")]:
            self.assertIn(row.rsplit("| archivo", 1)[0], ch04, "la tabla de topics no coincide con el capítulo 4")
        self.ok("new", "busqueda-binaria", "--title", "Búsqueda binaria: 20 pasos para un millón")
        self.ok("brief", "busqueda-binaria")
        segs = PRACTICA / "grabacion.segments.json"
        self.ok("chapters", "busqueda-binaria", segs)
        self.ok("resolve", "busqueda-binaria", segs)
        self.ok("shorts", "busqueda-binaria", "--segments", segs)
        self.ok("publish", "busqueda-binaria")
        out = self.ok("dashboard", PRACTICA / "studio.csv", "--period", "2026-11-01..2026-11-30",
                      "--experiments", PRACTICA / "experimentos.csv")
        self.assertIn("(5 videos)", out)
        self.assertIn("(5 videos)", self.chapter("10-metricas.md"))

        ch11 = self.chapter("11-meta-y-horas.md")
        for etapa, h, extra in (("guion", "2", ()), ("grabacion", "1.5", ()), ("edicion", "3", ("--terminado",))):
            out = self.ok("horas", "busqueda-binaria", etapa, h, *extra)
            self.assertIn(out.strip(), ch11)
        self.assertIn(self.ok("horas").strip(), ch11)
        out = self.ok("goal", "--csv", PRACTICA / "studio.csv", "--period", "2026-11-01..2026-11-30")
        for line in out.splitlines():
            if "sha256" not in line and line.strip():
                self.assertIn(line.strip(), ch11, "la salida de goal no coincide con el capítulo 11")
        self.assertIn("v = 364", self.ok("goal", "--csv", PRACTICA / "studio.csv"))
        self.assertIn("v = 364", ch11)

    def test_goal_without_data_matches_chapter(self):
        out = self.ok("goal")
        ch11 = self.chapter("11-meta-y-horas.md")
        for line in out.splitlines():
            self.assertIn(line.strip(), ch11)


if __name__ == "__main__":
    unittest.main()
