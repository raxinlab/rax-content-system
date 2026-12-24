"""Tests for raxcs. Run: python -m unittest discover -s tests -t .

Every number in the fixtures is invented and labeled [EJEMPLO]; the tests check the math and the
rules (missing data stays missing, nothing is uploaded), not real results.
"""
import contextlib
import io
import json
import re
import os
import shutil
import sqlite3
import subprocess
import tempfile
import tomllib
import unittest
from datetime import datetime, timezone
from pathlib import Path

from unittest import mock

from raxcs import (analytics, brief, cache, conocimiento, config, db, evergreen, goal, idiomas, ideas, media, outliers, publish, research,
                   resolve, signals, studio)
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

    def test_resolve_handle_uses_page_own_channel(self):
        # A channel page lists other channels before its own id: the handle must resolve to the page's channel.
        page = ('<script>{"channelId":"UCriEZRMA_gLwgrD0cwwAagA"}</script>'
                '<link rel="canonical" href="https://www.youtube.com/channel/UCH-Z8ya93m7_RD02WsCSZYA">'
                '<script>{"externalId":"UCH-Z8ya93m7_RD02WsCSZYA"}</script>').encode()
        with mock.patch.object(ideas, "_get", return_value=page):
            self.assertEqual(ideas.resolve_channel_id("@Derivando"), "UCH-Z8ya93m7_RD02WsCSZYA")
        with mock.patch.object(ideas, "_get", return_value=b'<a href="/channel/UCH-Z8ya93m7_RD02WsCSZYA">'):
            self.assertEqual(ideas.resolve_channel_id("Derivando"), "UCH-Z8ya93m7_RD02WsCSZYA")
        self.assertEqual(ideas.resolve_channel_id("UCH-Z8ya93m7_RD02WsCSZYA"), "UCH-Z8ya93m7_RD02WsCSZYA")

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

    def test_loudnorm_json_is_last_block(self):
        log = ("[Parsed_loudnorm_0 @ 0x1] \n{\n\t\"input_i\" : \"-23.40\",\n\t\"input_tp\" : \"-5.10\",\n"
               "\t\"input_lra\" : \"3.20\",\n\t\"input_thresh\" : \"-33.80\",\n\t\"target_offset\" : \"0.30\"\n}\n")
        m = media._loudnorm_json("Input #0, {algo} raro\n" + log)
        self.assertEqual(m["input_i"], -23.4)
        self.assertEqual(m["target_offset"], 0.3)

    def test_loudnorm_silence_is_no_data(self):
        m = media._loudnorm_json('{"input_i" : "-inf", "input_tp" : "-inf"}')
        self.assertIsNone(m["input_i"])  # silence: no number is made up
        with self.assertRaises(UserError):
            media._loudnorm_json("sin medición")

    def test_missing_ffmpeg_message_names_windows_install(self):
        with mock.patch.object(media.shutil, "which", return_value=None):
            with self.assertRaises(UserError) as cm:
                media.measure_loudness(__file__)
            self.assertIn("winget install --id Gyan.FFmpeg -e", str(cm.exception))
            self.assertEqual(media.ffmpeg_info(), {"found": False})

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

    def test_volumen_reaches_target_and_keeps_video(self):
        clip = self.make_clip()
        rc, out, err = self.cli("volumen", clip, "--lufs", "-16")
        self.assertEqual(rc, 0, err)
        res = self.d / "rec.volumen.mp4"
        self.assertEqual(self.probe(res), "640,360")
        after = media.measure_loudness(res, -16)["input_i"]
        self.assertLess(abs(after - -16), 1.0)
        self.assertIn(f"{after:.1f} LUFS", out)   # what it prints is what ffmpeg measured

    def test_volumen_solo_medir_writes_nothing(self):
        clip = self.make_clip()
        rc, out, _ = self.cli("volumen", clip, "--solo-medir")
        self.assertEqual(rc, 0)
        self.assertIn("LUFS", out)
        self.assertFalse((self.d / "rec.volumen.mp4").exists())

    def test_volumen_on_silence_says_so(self):
        wav = self.d / "s.wav"
        ffmpeg("-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=2", wav)
        rc, _, err = self.cli("volumen", wav)
        self.assertEqual(rc, 2)
        self.assertIn("silencio", err)

    def test_volumen_never_overwrites_input(self):
        clip = self.make_clip()
        rc, _, err = self.cli("volumen", clip, "--out", clip)
        self.assertEqual(rc, 2)
        self.assertIn("mismo archivo", err)

    def test_quemar_path_with_spaces(self):
        clip = self.make_clip()
        folder = self.d / "carpeta con espacios"
        folder.mkdir()
        srt = folder / "mis subs.srt"
        srt.write_text("1\n00:00:00,500 --> 00:00:03,000\nHola, año\n", encoding="utf-8")
        rc, out, err = self.cli("quemar", clip, srt)
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.probe(self.d / "rec.subs.mp4"), "640,360")

    def test_short_quemar(self):
        clip = self.make_clip()
        proj = self.d / "projects" / "ejemplo"
        (proj / "shorts.json").write_text(json.dumps([{"start": 0.5, "end": 3.0, "text": "x", "score": 1}]), encoding="utf-8")
        segs = self.d / "rec.segments.json"
        segs.write_text(json.dumps([{"start": 0.6, "end": 2.5, "text": "Esto sale en la imagen"}]), encoding="utf-8")
        rc, out, err = self.cli("shorts", "ejemplo", clip, "--render", "--segments", segs, "--quemar")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.probe(proj / "shorts" / "short1.subs.mp4"), "1080,1920")
        self.assertTrue((proj / "shorts" / "short1.mp4").exists())   # the clean one stays too

    def test_short_quemar_needs_segments(self):
        clip = self.make_clip()
        proj = self.d / "projects" / "ejemplo"
        (proj / "shorts.json").write_text(json.dumps([{"start": 0.5, "end": 3.0, "text": "x"}]), encoding="utf-8")
        rc, _, err = self.cli("shorts", "ejemplo", clip, "--render", "--quemar")
        self.assertEqual(rc, 2)
        self.assertIn("--segments", err)

    def test_short_needs_video(self):
        wav = self.d / "a.wav"
        ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=2", wav)
        proj = self.d / "projects" / "ejemplo"
        (proj / "shorts.json").write_text(json.dumps([{"start": 0, "end": 1, "text": "x"}]), encoding="utf-8")
        rc, _, err = self.cli("shorts", "ejemplo", wav, "--render")
        self.assertEqual(rc, 2)
        self.assertIn("no tiene video", err)



# ---------------------------------------------------------------- knowledge base

HOY = datetime(2026, 12, 18, tzinfo=timezone.utc)


class TestConocimiento(unittest.TestCase):
    def setUp(self):
        self.kb = conocimiento.load()

    def test_packaged_file_is_valid(self):
        self.assertEqual(conocimiento.validate(self.kb), [])
        self.assertGreaterEqual(len(self.kb["datos"]), 30)

    def test_every_entry_has_a_dated_source(self):
        for d in self.kb["datos"]:
            f = self.kb["fuentes"][d["fuente"]]
            self.assertTrue(f["url"].startswith("https://"), d["id"])
            self.assertTrue(f["fecha"], d["id"])
            self.assertTrue(d["limites"].strip(), d["id"])

    def test_official_sources_are_youtube_only(self):
        for fid, f in self.kb["fuentes"].items():
            if f["tipo"] == "oficial":
                self.assertEqual(f["plataforma"], "youtube", fid)

    def test_other_platforms_never_direct(self):
        for d in self.kb["datos"]:
            if self.kb["fuentes"][d["fuente"]]["plataforma"] != "youtube":
                self.assertNotEqual(d["transferencia"], "directa", d["id"])

    def test_quotes_are_short(self):
        for d in self.kb["datos"]:
            self.assertLessEqual(len(d.get("cita", "").split()), 15, d["id"])

    def test_confidence_rule(self):
        def f(ev, fecha="2024-01", plat="youtube"):
            return {"evidencia": ev, "fecha": fecha, "plataforma": plat}
        conf = conocimiento.confianza
        self.assertEqual(conf({"transferencia": "directa"}, f("oficial"), HOY)[0], "alta")
        self.assertEqual(conf({"transferencia": "directa"}, f("preprint"), HOY)[0], "media")
        self.assertEqual(conf({"transferencia": "probable"}, f("revisado por pares"), HOY)[0], "media")
        self.assertEqual(conf({"transferencia": "directa"}, f("revisado por pares", "2016-09"), HOY)[0], "media")
        self.assertEqual(conf({"transferencia": "probable"}, f("preprint", "2012-08"), HOY)[0], "baja")
        self.assertEqual(conf({"transferencia": "incierta"}, f("revisado por pares", plat="tiktok"), HOY)[0], "baja")
        lvl, why = conf({"transferencia": "directa"}, f("oficial", "sin fecha"), HOY)
        self.assertEqual(lvl, "alta")
        self.assertIn("la página no tiene fecha", why)
        self.assertIn("de hace más de 5 años (2016)",
                      conf({"transferencia": "directa"}, f("revisado por pares", "2016-09"), HOY)[1])

    def test_summary_counts(self):
        r = conocimiento.resumen(self.kb, HOY)
        self.assertEqual(sum(r["niveles"].values()), len(self.kb["datos"]))
        self.assertEqual(sum(r["plataformas"].values()), len(self.kb["datos"]))

    def test_validate_catches_bad_entries(self):
        kb = conocimiento.load()
        kb["fuentes"]["x"] = {"tipo": "oficial", "plataforma": "tiktok", "titulo": "t", "url": "http://x",
                              "fecha": "ayer", "evidencia": "blog", "revisado": "2026-12-18"}
        kb["datos"].append({"id": "y", "fuente": "nada", "afirmacion": "a", "uso": "u", "limites": "l",
                            "transferencia": "segura", "aplica": ["tv"], "cita": " ".join(["w"] * 16),
                            "cuando": "siempre", "tension": [{"con": "nadie", "por": "p"}]})
        kb["datos"].append(dict(kb["datos"][0], id="z", fuente="boeker-2022", transferencia="directa"))
        errs = "\n".join(conocimiento.validate(kb))
        for text in ("no es de YouTube", "url https", "evidencia 'blog'", "AAAA-MM-DD", "fuente que no existe",
                     "transferencia 'segura'", "aplica a algo desconocido", "15 palabras", "cuando 'siempre'",
                     "no puede transferirse de forma directa", "tensión con un dato que no existe"):
            self.assertIn(text, errs)

    def test_filters(self):
        self.assertEqual({d["id"] for d in conocimiento.filtrar(self.kb, tema="MAYÚSCULAS")},
                         {"titulos-y-mayusculas", "lo-que-controla-el-creador"})
        tiktok = conocimiento.filtrar(self.kb, plataforma="tiktok")
        self.assertEqual(len(tiktok), 2)
        self.assertTrue(all(d["transferencia"] == "incierta" for d in tiktok))
        self.assertTrue(all("publish" in d["aplica"] for d in conocimiento.filtrar(self.kb, aplica="publish")))

    def test_lines_for_a_command(self):
        lines = conocimiento.lineas_para(self.kb, "publish", HOY)
        shown = [ln for ln in lines if ln.startswith("- ") and not ln.startswith("- … y")]
        self.assertEqual(len(shown), conocimiento.MAX_LINEAS)
        self.assertTrue(all("_(baja;" not in ln for ln in shown))
        self.assertTrue(shown[0].endswith(")_") and "_(alta;" in shown[0])
        self.assertIn("raxcs conocimiento --aplica publish", lines[-1])

    def test_trend_only_entry_skipped_for_evergreen(self):
        ev = "\n".join(conocimiento.lineas_para(self.kb, "brief", HOY, "evergreen"))
        tr = "\n".join(conocimiento.lineas_para(self.kb, "brief", HOY, "trend"))
        self.assertNotEqual(ev, tr)

    def test_stale_sources(self):
        self.assertEqual(conocimiento.por_revisar(self.kb, HOY, {}), [])
        later = datetime(2027, 7, 1, tzinfo=timezone.utc)
        stale = dict(conocimiento.por_revisar(self.kb, later, {}))
        self.assertIn("yt-ayuda-saber", stale)
        self.assertNotIn("covington-2016", stale)
        stale = dict(conocimiento.por_revisar(self.kb, later, {"yt-ayuda-saber": "2027-06-01"}))
        self.assertNotIn("yt-ayuda-saber", stale)

    def test_page_text_ignores_scripts(self):
        a = conocimiento.texto_de_pagina("<p>Hola</p><script>var t=1</script><div>Mundo</div>")
        b = conocimiento.texto_de_pagina("<p>Hola</p><script>var t=2</script><div>Mundo</div>")
        self.assertEqual(a, ["Hola", "Mundo"])
        self.assertEqual(a, b)

    def test_feed_rss_and_atom(self):
        rss = "<rss><channel><item><title>A</title><link>https://x/a</link><guid>1</guid></item></channel></rss>"
        atom = ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>B</title><id>2</id>'
                '<link href="https://x/b"/></entry></feed>')
        self.assertEqual(conocimiento.leer_feed(rss)[0]["titulo"], "A")
        self.assertEqual(conocimiento.leer_feed(atom)[0]["titulo"], "B")


class TestCLIConocimiento(Workspace):
    def test_change_detection_and_review(self):
        P = PRACTICA
        rc, out, err = self.cli("conocimiento", "--revisar-fuentes", "--offline", "--guardadas", P / "fuentes-antes.json",
                                "--hoy", "2026-12-18")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.count("primera vez"), 5)
        rc, out, err = self.cli("conocimiento", "--revisar-fuentes", "--offline", "--guardadas", P / "fuentes-despues.json",
                                "--hoy", "2026-12-19")
        self.assertEqual(rc, 0, err)
        self.assertIn("yt-ayuda-saber: CAMBIÓ", out)
        self.assertIn("yt-ayuda-sistema: sin cambios", out)
        self.assertIn("2 entradas nuevas, 1 sobre temas de la base", out)
        self.assertIn("Cambios por revisar: 2.", out)
        md = (self.d / "output" / "conocimiento.md").read_text(encoding="utf-8")
        self.assertIn("[EJEMPLO] How recommendations treat new creators", md)
        self.assertNotIn("[EJEMPLO] Una entrada nueva sobre conciertos", md)
        rc, out, err = self.cli("conocimiento", "--marcar-revisado", "yt-ayuda-saber", "--nota", "leída", "--hoy", "2026-12-19")
        self.assertEqual(rc, 0, err)
        self.assertIn("1 cambio cerrado", out)
        self.assertIn("Cambios por revisar: 1.", out)

    def test_errors(self):
        rc, _, err = self.cli("conocimiento", "--marcar-revisado", "no-existe")
        self.assertEqual(rc, 2)
        self.assertIn("no-existe", err)
        rc, _, err = self.cli("conocimiento", "--revisar-fuentes", "--offline")
        self.assertEqual(rc, 2)
        self.assertIn("--guardadas", err)

    def test_copy_and_use_own_file(self):
        dest = self.d / "mi-saber.toml"
        rc, out, err = self.cli("conocimiento", "--copiar", dest)
        self.assertEqual(rc, 0, err)
        self.assertIn("[conocimiento]", out)
        rc, _, err = self.cli("conocimiento", "--copiar", dest)
        self.assertEqual(rc, 2)
        text = dest.read_text(encoding="utf-8").replace('version = "2026-12-18"', 'version = "mi-copia"')
        dest.write_text(text, encoding="utf-8")
        cfg = self.cfg.read_text(encoding="utf-8")
        self.assertIn('archivo = ""', cfg)
        self.cfg.write_text(cfg.replace('archivo = ""', f'archivo = "{dest.as_posix()}"', 1), encoding="utf-8")
        rc, out, err = self.cli("conocimiento")
        self.assertEqual(rc, 0, err)
        self.assertIn("Base de conocimiento mi-copia", out)

    def test_sections_in_brief_and_publish(self):
        self.cli("new", "bb", "--title", "Búsqueda binaria")
        rc, _, err = self.cli("brief", "bb")
        self.assertEqual(rc, 0, err)
        brief_md = (self.d / "projects" / "bb" / "brief.md").read_text(encoding="utf-8")
        self.assertIn("Lo que se sabe de cómo recomienda YouTube", brief_md)
        rc, _, err = self.cli("publish", "bb")
        self.assertEqual(rc, 0, err)
        pack = (self.d / "projects" / "bb" / "upload_pack.md").read_text(encoding="utf-8")
        self.assertIn("Lo que se sabe antes de subir", pack)

    def test_caps_title_warning(self):
        p = brief.load_project(EXAMPLE)
        p["video"]["title_options"] = ["BÚSQUEDA BINARIA EN 20 PASOS"]
        errs = publish.validate(p, "desc")
        self.assertTrue(any("MAYÚSCULAS" in e for e in errs))
        p["video"]["title_options"] = ["Búsqueda binaria en 20 pasos con Python"]
        self.assertFalse(any("MAYÚSCULAS" in e for e in publish.validate(p, "desc")))


# ---------------------------------------------------------------- docs

DOCS = ROOT / "docs"
TUTORIAL = DOCS / "tutorial"
PRACTICA = TUTORIAL / "practica"


def _md_files():
    return [ROOT / "README.md", ROOT / "CHANGELOG.md", *sorted(DOCS.rglob("*.md"))]


# ---------------------------------------------------------------- research

def vid(ch, title, date, views, url=None):
    return {"source": f"youtube:{ch}", "channel": ch, "title": f"[EJEMPLO] {title}", "url": url or title,
            "published": f"{date}T00:00:00Z", "engagement": views, "source_ref": "RSS", "fetched_at": "2026-12-17T00:00:00+00:00"}


class TestOutliers(unittest.TestCase):
    def channel(self):
        old = [vid("a", f"viejo {i}", "2026-06-01", v) for i, v in enumerate([100, 200, 300, 400, 500, 5000])]
        new = [vid("a", f"nuevo {i}", "2026-12-01", v) for i, v in enumerate([100, 100, 100, 1000])]
        return old + new + [vid("a", "hoy", "2026-12-15", 50)]

    def rows(self, **kw):
        return {r["title"].split("] ")[1]: r for r in outliers.score(self.channel(), now=NOW, **kw)}

    def test_median_multiple_and_groups(self):
        r = self.rows()
        # evergreen peers: the other 5 old videos (100..500) -> median 300
        self.assertEqual(r["viejo 5"]["kind"], "evergreen")
        self.assertEqual(r["viejo 5"]["median"], 300)
        self.assertEqual(r["viejo 5"]["x_median"], 16.7)
        # recent peers: every other video at least 7 days old (9 videos)
        self.assertEqual(r["nuevo 3"]["kind"], "reciente")
        self.assertEqual(r["nuevo 3"]["median"], statistics_median([100, 200, 300, 400, 500, 5000, 100, 100, 100]))

    def test_missing_data_says_why(self):
        r = self.rows()
        self.assertIsNone(r["hoy"]["x_median"])
        self.assertIn("hacen falta 7", r["hoy"]["why_median"])
        self.assertIn("faltan los suscriptores", r["hoy"]["why_subs"])
        few = outliers.score([vid("b", "x", "2026-11-01", 10), vid("b", "y", "2026-11-02", 20)], now=NOW)
        self.assertTrue(all(x["x_median"] is None and "hacen falta 5" in x["why_median"] for x in few))
        none = outliers.score([{**vid("c", "z", "2026-11-01", 1), "engagement": None}], now=NOW)
        self.assertIn("no trae sus vistas", none[0]["why_median"])

    def test_evergreen_needs_old_peers(self):
        vids = [vid("d", "viejo", "2026-06-01", 9000)] + [vid("d", f"n{i}", "2026-12-01", 100) for i in range(6)]
        r = outliers.score(vids, now=NOW)[0]
        self.assertEqual(r["kind"], "evergreen")
        self.assertIsNone(r["x_median"], "no debe compararse con videos jóvenes")
        self.assertIn("de 90 días o más", r["why_median"])

    def test_subscribers_measure(self):
        r = self.rows(subs={"a": {"subs": 250, "source": "manual", "fetched_at": "2026-12-15"}})
        self.assertEqual(r["viejo 5"]["x_subs"], 20.0)
        r = self.rows(subs={"a": {"subs": 0, "source": "manual", "fetched_at": "2026-12-15"}})
        self.assertIsNone(r["viejo 5"]["x_subs"])

    def test_flag_needs_min_views(self):
        rows = self.rows()
        self.assertTrue(outliers.flagged(rows["viejo 5"], 3, 1000))
        self.assertFalse(outliers.flagged(rows["viejo 5"], 3, 10000))

    def test_per_day_now(self):
        self.assertIsNone(outliers.per_day_now([(1.0, 100)]))
        self.assertIsNone(outliers.per_day_now([(1.0, 100), (1.2, 150)]), "dos lecturas el mismo día no cuentan")
        self.assertAlmostEqual(outliers.per_day_now([(1.0, 100), (3.0, 300), (3.1, 310)]), (310 - 100) / 2.1)

    def test_ideas_csv_kinds(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "o.csv"
            n = outliers.write_ideas_csv(list(self.rows().values()), 3, 500, path)
            got = ideas.load_csv(path)
        self.assertEqual(n, 2)
        kinds = {g["title"].split("] ")[1]: g["kind"] for g in got}
        self.assertEqual(kinds, {"viejo 5": "evergreen", "nuevo 3": "trend"})

    def test_api_library(self):
        pages = {
            "channels": {"items": [{"id": "UCx", "statistics": {"subscriberCount": "1500"},
                                    "contentDetails": {"relatedPlaylists": {"uploads": "UUx"}}}]},
            "playlistItems": {"items": [{"contentDetails": {"videoId": "v1"}}, {"contentDetails": {"videoId": "v2"}}]},
            "videos": {"items": [{"id": "v1", "snippet": {"title": "[EJEMPLO] uno", "publishedAt": "2026-01-01T00:00:00Z"},
                                  "statistics": {"viewCount": "900"}},
                                 {"id": "v2", "snippet": {"title": "[EJEMPLO] dos", "publishedAt": "2026-02-01T00:00:00Z"},
                                  "statistics": {}}]}}

        def fake(url, timeout=20):
            self.assertIn("key=K", url)
            return json.dumps(pages[url.split("/v3/")[1].split("?")[0]]).encode()

        with mock.patch.object(outliers, "_get", fake):
            items, sub = outliers.fetch_library("UCx", "K")
        self.assertEqual(sub["subs"], 1500)
        self.assertEqual([i["engagement"] for i in items], [900.0, None])

    def test_load_subs_errors(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.csv"
            p.write_text("canal,suscriptores\na,mil\n", encoding="utf-8")
            with self.assertRaises(UserError):
                outliers.load_subs(p)
            p.write_text("nombre,subs\na,1\n", encoding="utf-8")
            with self.assertRaises(UserError):
                outliers.load_subs(p)


def statistics_median(xs):
    import statistics
    return statistics.median(xs)


class TestResearch(unittest.TestCase):
    def test_parse_suggestions(self):
        raw = json.dumps(["python", ["python curso", "python desde cero"]]).encode("latin-1", "ignore")
        self.assertEqual(research.parse_suggestions(raw), ["python curso", "python desde cero"])
        self.assertEqual(research.parse_suggestions(b"[]"), [])

    def test_fetch_suggestions_dedupes_and_survives_errors(self):
        calls = []

        def fake(url, timeout=20):
            calls.append(url)
            if "+b" in url:
                raise OSError("sin red")
            return json.dumps(["q", ["python curso", "Python Curso", "python a"]]).encode()

        with mock.patch.object(research, "_get", fake), mock.patch.object(research.time, "sleep"):
            out = research.fetch_suggestions("python", expand=True)
        self.assertEqual(len(calls), 27)
        self.assertEqual(out["suggestions"], ["python curso", "python a"])

    def test_supply_summary_rules(self):
        vids = [{"title": "a", "channel": "c", "views": 30000, "subs": 1000},
                {"title": "b", "channel": "c", "views": 20000, "subs": 2000},
                {"title": "c", "channel": "c", "views": 9000, "subs": 1000},
                {"title": "d", "channel": "c", "views": 2000, "subs": 100},  # 20x but under min_views
                {"title": "e", "channel": "c", "views": 50000, "subs": None}]
        s = research.supply_summary(vids, "reciente", 3, 5000, 3, 90)
        self.assertEqual([b["title"] for b in s["breakers"]], ["a", "b", "c"])
        self.assertEqual(s["median_views"], 20000)
        self.assertEqual(s["no_subs"], 1)
        self.assertEqual(s["signals"], ["poca oferta reciente (5 videos en 90 días)", "canales pequeños rompen"])
        s = research.supply_summary(vids * 10, "evergreen", 3, 5000, 3, 90)
        self.assertEqual(s["signals"], ["demanda que dura"])

    def test_fetch_supply_shapes_results(self):
        def fake(url, timeout=20):
            ep = url.split("/v3/")[1].split("?")[0]
            if ep == "search":
                return json.dumps({"items": [{"id": {"videoId": "v1"}, "snippet": {
                    "title": "[EJEMPLO] t", "channelId": "UCa", "channelTitle": "A", "publishedAt": "2026-12-01T00:00:00Z"}}]}).encode()
            if ep == "videos":
                return json.dumps({"items": [{"id": "v1", "statistics": {"viewCount": "7000"}}]}).encode()
            return json.dumps({"items": [{"id": "UCa", "statistics": {"hiddenSubscriberCount": True}}]}).encode()

        with mock.patch.object(research, "_get", fake):
            out = research.fetch_supply("python", "K", now=NOW)
        self.assertEqual(out["reciente"][0]["views"], 7000)
        self.assertIsNone(out["reciente"][0]["subs"], "suscriptores ocultos = sin dato")

    def test_audience_cross(self):
        rows = [{"term": "búsqueda binaria python"}, {"term": "qué es un compilador"}]
        out = research.cross_audience(rows, ["Búsqueda binaria en Python, paso a paso"],
                                      {"x": {"suggestions": ["que es un compilador facil"]}})
        self.assertTrue(out[0]["covered_by"])
        self.assertFalse(out[0]["in_autocomplete"])
        self.assertIsNone(out[1]["covered_by"])
        self.assertTrue(out[1]["in_autocomplete"])

    def test_interest_needs_28_days(self):
        self.assertIn("hacen falta 28", research.interest([1.0] * 10, "x")["text"])
        self.assertIn("sin dato", research.interest(None, None)["text"])


class TestCache(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        cache.enable(self.con)
        self.calls = []

    def tearDown(self):
        cache.disable()
        self.con.close()

    def get(self, url):
        self.calls.append(url)
        return b"respuesta"

    def test_hit_miss_and_original_date(self):
        url = "https://www.googleapis.com/youtube/v3/search?q=x&key=SECRETO123"
        body, first = cache.fetch(url, "youtube_api", self.get)
        body2, second = cache.fetch(url.replace("SECRETO123", "OTRA"), "youtube_api", self.get)
        self.assertEqual(len(self.calls), 1, "la segunda consulta sale de la caché, con cualquier clave")
        self.assertEqual(second, first, "se informa la fecha real de descarga, no la de hoy")
        self.assertEqual(cache.stats, {"requests": 2, "reused": 1, "quota_saved": 100})
        self.assertIn("1 de 2 consultas reusadas (100 unidades", cache.summary())

    def test_key_is_never_stored(self):
        cache.fetch("https://www.googleapis.com/youtube/v3/videos?id=a&key=SECRETO123", "youtube_api", self.get)
        dump = "\n".join(str(r) for r in self.con.execute("SELECT * FROM cache"))
        self.assertNotIn("SECRETO123", dump)

    def test_expired_answer_is_downloaded_again(self):
        url = "https://suggestqueries.google.com/x?q=a"
        cache.fetch(url, "autocompletar", self.get)
        later = datetime.now(timezone.utc) + __import__("datetime").timedelta(days=8)
        cache.fetch(url, "autocompletar", self.get, now=later)
        self.assertEqual(len(self.calls), 2, "pasados 7 días, el autocompletar se vuelve a leer")

    def test_fresh_skips_the_cache_and_off_stores_nothing(self):
        url = "https://es.wikipedia.org/w/api.php?x=1"
        cache.fetch(url, "wikipedia", self.get)
        cache.enable(self.con, fresh=True)
        cache.fetch(url, "wikipedia", self.get)
        self.assertEqual(len(self.calls), 2)
        cache.disable()
        cache.fetch("https://otro/", "wikipedia", self.get)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM cache").fetchone()[0], 1)


class TestIdiomas(unittest.TestCase):
    CFG = {"idiomas": {"pares": {"binary search": "búsqueda binaria"}}}

    def setUp(self):
        self.con = sqlite3.connect(":memory:")

    def tearDown(self):
        self.con.close()

    def test_translate_order(self):
        tr = idiomas.translate("Binary Search", "en", "es", self.CFG, self.con, online=False)
        self.assertEqual((tr["term"], tr["how"]), ("búsqueda binaria", "par confirmado"))
        with mock.patch.object(signals, "fetch_langlink", return_value="Recursión"):
            tr = idiomas.translate("recursion", "en", "es", self.CFG, self.con, online=True)
        self.assertEqual((tr["term"], tr["how"]), ("recursión", "Wikipedia"))
        with mock.patch.object(signals, "fetch_langlink", return_value=None), \
                mock.patch.object(idiomas, "machine_translate", return_value="pila de llamadas"):
            tr = idiomas.translate("call stack", "en", "es", self.CFG, self.con, online=True)
        self.assertEqual((tr["term"], tr["how"]), ("pila de llamadas", "traducción automática"))
        with mock.patch.object(idiomas, "machine_translate", return_value=None):
            tr = idiomas.translate("call stack", "en", "es", self.CFG, self.con, online=False)
        self.assertIsNone(tr["term"], "sin par ni traducción, no se inventa nada")
        self.assertEqual(tr["how"], "sin traducción")

    def test_confirmed_pair_beats_wikipedia_and_is_not_downgraded(self):
        idiomas.add_pair(self.con, "stack", "pila", "tú", confirmed=True)
        idiomas.add_pair(self.con, "stack", "pila", "otra fuente", confirmed=False)
        with mock.patch.object(signals, "fetch_langlink", return_value="Pila (informática)") as ll:
            tr = idiomas.translate("stack", "en", "es", {}, self.con, online=True)
        self.assertEqual(tr["how"], "par confirmado")
        ll.assert_not_called()

    def test_argos_not_installed_returns_none(self):
        with mock.patch.dict("sys.modules", {"argostranslate": None}):
            self.assertIsNone(idiomas.machine_translate("hello", "en", "es"))

    def test_variants(self):
        self.assertEqual(idiomas.variants("La Recursión", "es", "recursion"),
                         ["la recursión", "la recursion", "recursión", "recursion"])

    def test_validate(self):
        lookup = lambda q, lang: {"recursion": ["recursion python"]}.get(q, [])
        chk = idiomas.validate("la recursión", "es", lookup)
        self.assertEqual((chk["status"], chk["term"]), ("validado", "recursion"))
        chk = idiomas.validate("pila de llamadas", "es", lookup)
        self.assertEqual(chk["status"], "sin validar")
        self.assertIn("ninguna variante", chk["evidence"])
        chk = idiomas.validate("x", "es", lambda q, lang: None)
        self.assertIn("no se pudo leer", chk["evidence"])
        chk = idiomas.validate("y", "es", lambda q, lang: [], audience={"y"})
        self.assertEqual(chk["status"], "validado", "lo que buscó tu audiencia cuenta como validado")
        self.assertEqual(idiomas.validate(None, "es", lookup)["status"], "sin dato")

    def _supply(self, recent_n, breakers):
        good = {"title": "t", "channel": "c", "views": 50000, "subs": 1000}
        meh = {"title": "t", "channel": "c", "views": 100, "subs": 100000}
        return {"reciente": [good] * breakers + [meh] * (recent_n - breakers), "evergreen": []}

    def summarize(self, videos, variant):
        return research.supply_summary(videos, variant, 3, 5000, 3, 90)

    def test_cross_market_rule_and_no_sums(self):
        pairs = [{"es": "a", "en": "a [en]", "es_label": "a", "en_label": "a", "es_check": {"status": "validado"}},
                 {"es": "b", "en": "b [en]", "es_label": "b", "en_label": "b", "es_check": {"status": "sin validar"},
                  "how": "traducción automática"},
                 {"es": "c", "en": "c [en]", "es_label": "c", "en_label": "c", "es_check": {"status": "validado"}},
                 {"es": "d", "en": None, "es_label": "d", "en_label": None, "es_check": {"status": "validado"}}]
        supply = {"a": self._supply(10, 0), "a [en]": self._supply(60, 4),
                  "b": self._supply(10, 0), "b [en]": self._supply(60, 4),
                  "c": self._supply(60, 0), "c [en]": self._supply(60, 4), "d": self._supply(5, 0)}
        rows = idiomas.cross_market(pairs, supply, self.summarize)
        self.assertEqual([r["short_test"] for r in rows], [True, True, False, False])
        self.assertIn("ya hay oferta", rows[2]["verdict"])
        self.assertIn("sin dato", rows[3]["verdict"])
        self.assertTrue(any("sin validar" in n for n in rows[1]["notes"]))
        self.assertTrue(any("automática" in n for n in rows[1]["notes"]))
        self.assertEqual(rows[0]["es_recent"], 10, "la cifra en español es solo la del español")
        rows = idiomas.cross_market([{**pairs[0]}], {"a": self._supply(10, 0)}, self.summarize)
        self.assertIn("falta la oferta en inglés", rows[0]["verdict"])
        md = idiomas.cross_markdown(rows, 90)
        self.assertIn("no se suman", md)

    def test_setup_only_es_en(self):
        self.assertEqual(idiomas.setup({}), ("es", "en"))
        with self.assertRaises(UserError):
            idiomas.setup({"idiomas": {"principal": "en"}})


class TestBriefLanguages(unittest.TestCase):
    def test_english_instructions_spanish_content(self):
        p = brief.load_project(EXAMPLE)
        en, es = brief.llm_prompt(p, "", "en"), brief.llm_prompt(p, "", "es")
        self.assertIn("Write your whole answer in Spanish", en)
        self.assertIn(p["video"]["working_title"], en, "tu contenido no se traduce")
        self.assertIn("Eres editor", es)

    def test_ollama_token_counts_are_read_not_guessed(self):
        p = brief.load_project(EXAMPLE)
        with mock.patch.object(brief, "_ollama", return_value={"response": "x", "prompt_eval_count": 210}):
            d = brief.draft_with_ollama(p)
        self.assertEqual((d["prompt_tokens"], d["output_tokens"]), (210, None))
        with mock.patch.object(brief, "_ollama", side_effect=[{"prompt_eval_count": 250}, {"prompt_eval_count": 230}]):
            m = brief.measure_prompts(p)
        self.assertEqual((m["es"]["tokens"], m["en"]["tokens"]), (250, 230))


class TestEvergreen(unittest.TestCase):
    NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)
    S = evergreen.settings({})

    def title(self, t):
        return evergreen.verdict(evergreen.check_type(t, self.S, self.NOW))

    def test_type_of_video(self):
        self.assertEqual(self.title("Búsqueda binaria explicada"), "candidato evergreen (solo por el tipo)")
        self.assertEqual(self.title("Qué es una API"), "candidato evergreen (solo por el tipo)")
        for t in ("Lo nuevo de Python 3.13", "Mejores laptops 2026", "React v19", "Lanzan la versión 4 de X"):
            self.assertEqual(self.title(t), "tendencia (el título caduca)", t)
        self.assertEqual(self.title("Recursión sin miedo"), "sin dato")

    def test_old_year_and_amounts_are_not_dated(self):
        for t in ("La crisis de 2008 explicada", "Cómo ganó 3.5 millones", "El error de 1996 que tumbó un cohete"):
            c = evergreen.check_type(t, self.S, self.NOW)
            self.assertEqual(c["Sin año reciente"][0], evergreen.PASA, t)
            self.assertEqual(c["Sin número de versión"][0], evergreen.PASA, t)

    def row(self, **kw):
        base = {"title": "Recursión sin miedo", "channel": "c", "published": "2026-06-01T00:00:00Z",
                "views": 10000, "x_median": 1.5, "per_day_now": None}
        return {**base, **kw}

    def check(self, **kw):
        r = self.row(**kw)
        c = {**evergreen.check_type(r["title"], self.S, self.NOW), **evergreen.check_video(r, self.S, self.NOW)}
        return c, evergreen.verdict(c)

    def test_data_beats_title(self):
        self.assertEqual(self.check()[1], "evergreen probable (falta ver si sigue vivo)")
        # 10000 views over 197 days = 50.8/day; 30/day now is 0.59 of that
        c, v = self.check(per_day_now=30)
        self.assertEqual(v, "evergreen comprobado")
        self.assertEqual(c["Sigue vivo"][0], evergreen.PASA)
        self.assertEqual(self.check(per_day_now=5)[1], "tendencia (se apagó)")
        self.assertEqual(self.check(x_median=0.6)[1], "no evergreen (rinde menos que sus videos viejos)")
        self.assertEqual(self.check(title="Qué es una API", x_median=0.6)[1],
                         "no evergreen (rinde menos que sus videos viejos)")

    def test_young_video_is_not_judged_by_data(self):
        c, v = self.check(published="2026-11-01T00:00:00Z")
        self.assertEqual(c["Edad"][0], evergreen.FALLA)
        self.assertEqual(c["Rinde como un video viejo"][0], evergreen.SIN)
        self.assertEqual(v, "sin dato")

    def test_missing_data_stays_missing(self):
        c, _ = self.check(x_median=None)
        self.assertEqual(c["Rinde como un video viejo"][0], evergreen.SIN)
        self.assertEqual(c["Sigue vivo"][0], evergreen.SIN)

    def test_share_is_per_channel_and_counts_old_videos_only(self):
        rows = [self.row(channel="mio"), self.row(channel="mio", x_median=0.5),
                self.row(channel="mio", published="2026-12-01T00:00:00Z"), self.row(channel="otro")]
        by = evergreen.share_by_channel(evergreen.evaluate(rows, self.S, self.NOW))
        self.assertEqual(by["mio"], {"judged": 2, "evergreen": 1, "proven": 0, "pct": 50})
        self.assertEqual(by["otro"]["pct"], 100)

    def test_topic(self):
        flat = signals.ts_features([1000.0 + (i % 7) for i in range(70)])
        c = evergreen.check_topic(flat, 4, self.S)
        self.assertEqual([v[0] for v in c.values()], [evergreen.PASA, evergreen.PASA])
        spike = signals.ts_features([100.0] * 63 + [5000.0] * 7)
        self.assertEqual(evergreen.check_topic(spike, 1, self.S)["Interés estable"][0], evergreen.FALLA)
        self.assertEqual(evergreen.check_topic(None, None, self.S)["Demanda que dura"][0], evergreen.SIN)

    def test_settings_come_from_config(self):
        s = evergreen.settings({"evergreen": {"min_age_days": 250, "otra": 1}})
        self.assertEqual(s["min_age_days"], 250)
        self.assertNotIn("otra", s)
        c = evergreen.check_video(self.row(), s, self.NOW)
        self.assertEqual(c["Edad"][0], evergreen.FALLA)

    def test_declared_share_skips_the_sample(self):
        with tempfile.TemporaryDirectory() as d:
            for name, kind in (("ejemplo", "evergreen"), ("a", "evergreen"), ("b", "trend"), ("c", None)):
                (Path(d) / name).mkdir()
                (Path(d) / name / "project.toml").write_text(
                    "[video]\n" + (f'kind = "{kind}"\n' if kind else ""), encoding="utf-8")
            got = evergreen.declared_share(Path(d))
        self.assertEqual(got, {"evergreen": 1, "trend": 1, "sin marcar": 1, "pct": 50})

    def test_config_validation(self):
        errs = config.validate_config({"evergreen": {"min_age_days": 90.5, "max_cv": "alto"}})
        self.assertTrue(any("evergreen.min_age_days" in e for e in errs))
        self.assertTrue(any("evergreen.max_cv" in e for e in errs))


class TestCLIEvergreen(Workspace):
    def test_titles_only(self):
        rc, out, err = self.cli("evergreen", "--titulos", PRACTICA / "ideas.csv", "--offline")
        self.assertEqual(rc, 0, err)
        self.assertIn("Evergreen medido: sin dato", out)
        page = (self.d / "output" / "evergreen.md").read_text(encoding="utf-8")
        for part in ("## Los criterios", "tendencia (el título caduca)", "Declarado en tus proyectos: sin dato",
                     "sin dato (sin serie de interés)"):
            self.assertIn(part, page)

    def test_with_channels(self):
        rc, out, err = self.cli("evergreen", "--rss", PRACTICA / "canal-ciencia.xml", "--hoy", "2026-12-15", "--offline")
        self.assertEqual(rc, 0, err)
        self.assertIn("Evergreen medido en canal-ciencia:", out)
        self.assertNotIn("sin canal", out)

    def test_bad_series(self):
        bad = self.d / "s.json"
        bad.write_text("[1, 2]", encoding="utf-8")
        rc, _, err = self.cli("evergreen", "--series", bad, "--offline")
        self.assertEqual(rc, 2)
        self.assertIn("--series", err)


class TestStudio(unittest.TestCase):
    """What you copy from YouTube Studio > Investigación. Invented text, Studio's Spanish layout."""
    SAMPLE = """Vídeos con más visualizaciones de lo habitual
vidIQ badgeOutliers

Analizar vídeos

Ver todo
1:02:13
[EJEMPLO] Curso de prueba
Canal Demo y 2 más
•
48,3 K suscriptores
&gt;100x
1,2 M de visualizaciones
•
hace 2 meses
7:58
[EJEMPLO] Otro video
Canal Demo B
•
1.234 suscriptores
19x
402 K visualizaciones
•
hace 1 semana
Shorts subidos recientemente en tu nicho

Analizar vídeos

Ver todo
[EJEMPLO] Un short &#34;corto&#34;
Canal Demo C
•
1,18 M de suscriptores
27 K visualizaciones
•
"""

    def test_parse_sections_and_numbers(self):
        rows, warns = studio.parse(self.SAMPLE)
        self.assertEqual(warns, [])
        self.assertEqual([(r["seccion"], r["formato"], r["posicion"]) for r in rows],
                         [("atipicos", "video", 1), ("atipicos", "video", 2), ("recientes", "short", 1)])
        a, b, c = rows
        self.assertEqual((a["title"], a["channel"], a["duracion_s"]), ("[EJEMPLO] Curso de prueba", "Canal Demo y 2 más", 3733))
        self.assertEqual((a["suscriptores_aprox"], a["vistas_aprox"], a["veces_habitual_studio"]), (48300, 1_200_000, ">100x"))
        self.assertEqual((a["antiguedad_dias"], a["vistas_por_suscriptor"]), (60, 24.84))
        self.assertEqual((b["suscriptores_aprox"], b["antiguedad_dias"]), (1234, 7))
        self.assertEqual((c["title"], c["duracion"], c["veces_habitual_studio"]), ('[EJEMPLO] Un short "corto"', "", ""))
        self.assertEqual((c["suscriptores_aprox"], c["antiguedad_texto"], c["antiguedad_dias"]), (1_180_000, "", None))

    def test_missing_age_and_multiplier_stay_missing(self):
        rows, _ = studio.parse(self.SAMPLE)
        studio.enrich(rows, datetime(2026, 12, 17).date())
        self.assertEqual(rows[0]["publicado_aprox"], "2026-10-18")
        self.assertEqual(rows[2]["publicado_aprox"], "")
        md = studio.to_markdown(rows, [], "prueba", datetime(2026, 12, 17).date())
        self.assertIn("| >100x |", md)
        self.assertIn("| sin dato | 0.02 | sin dato |", md)

    def test_not_a_studio_copy(self):
        with self.assertRaises(UserError):
            studio.parse("título\nsin secciones")

    def test_broken_card_is_reported(self):
        text = self.SAMPLE.replace("402 K visualizaciones\n", "")
        rows, warns = studio.parse(text)
        self.assertEqual(len(rows), 2)
        self.assertTrue(any("sin línea de visualizaciones" in w for w in warns))


class TestCLIStudio(Workspace):
    def test_import_writes_dated_csv_and_never_overwrites(self):
        src = PRACTICA / "studio-investigacion.txt"
        rc, out, err = self.cli("studio-import", src, "--fecha", "2026-12-17")
        self.assertEqual(rc, 0, err)
        folder = self.d / "output" / "studio"
        self.assertTrue((folder / "investigacion-2026-12-17.csv").exists())
        self.assertTrue((folder / "investigacion-2026-12-17.md").exists())
        rc, out, err = self.cli("studio-import", src, "--fecha", "2026-12-17")
        self.assertEqual(rc, 0, err)
        self.assertIn("investigacion-2026-12-17-2.csv", out)
        rows = ideas.load_csv(folder / "investigacion-2026-12-17.csv")
        self.assertTrue(all(r["title"].startswith("[EJEMPLO]") for r in rows))

    def test_errors(self):
        rc, _, err = self.cli("studio-import", self.d / "no-existe.txt")
        self.assertEqual(rc, 2)
        self.assertIn("No existe", err)
        rc, _, err = self.cli("studio-import", PRACTICA / "studio-investigacion.txt", "--fecha", "ayer")
        self.assertEqual(rc, 2)
        self.assertIn("--fecha", err)
        bad = self.d / "otra.txt"
        bad.write_text("una lista cualquiera", encoding="utf-8")
        rc, _, err = self.cli("studio-import", bad)
        self.assertEqual(rc, 2)
        self.assertIn("Analizar vídeos", err)


class TestCLIResearch(Workspace):
    def test_outliers_needs_channels(self):
        rc, _, err = self.cli("outliers", "--offline")
        self.assertEqual(rc, 2)
        self.assertIn("No hay canales", err)

    def test_bad_hoy(self):
        rc, _, err = self.cli("outliers", "--rss", PRACTICA / "canal-chico.xml", "--hoy", "ayer", "--offline")
        self.assertEqual(rc, 2)
        self.assertIn("--hoy", err)

    def test_investigar_without_anything_still_writes_page(self):
        rc, out, err = self.cli("investigar", "--tema", "python", "--offline")
        self.assertEqual(rc, 0, err)
        page = (self.d / "output" / "investigacion.html").read_text(encoding="utf-8")
        for part in ("sin dato: no hay canales", "no se leyó el autocompletar", "YOUTUBE_API_KEY", "solo existe en YouTube Studio"):
            self.assertIn(part, page)

    def test_api_key_never_written(self):
        with mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": "SECRETO123"}):
            rc, _, err = self.cli("investigar", "--tema", "python", "--offline")
        self.assertEqual(rc, 0, err)
        for f in (self.d / "output").iterdir():
            self.assertNotIn("SECRETO123", f.read_text(encoding="utf-8", errors="ignore"))


    def _investigar_online(self, supply):
        sug = self.d / "s.json"
        sug.write_text(json.dumps({"zzz": ["zzz a"]}), encoding="utf-8")
        with mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": "SECRETO123"}), \
                mock.patch.object(outliers, "fetch_library", return_value=([], None)), \
                mock.patch.object(outliers, "fetch_channels", return_value=[]), \
                mock.patch.object(research, "fetch_supply", side_effect=supply):
            return self.cli("investigar", "--tema", "zzz", "--sugerencias", sug)

    def test_fetched_supply_is_saved_for_reuse(self):
        vids = {"reciente": [{"title": "[EJEMPLO] a", "channel": "c", "url": None, "published": "2026-12-01T00:00:00Z", "views": 9000, "subs": 1000}], "evergreen": [], "fetched_at": "2026-12-15T00:00:00+00:00",
                "source": "YouTube Data API"}
        rc, out, err = self._investigar_online(lambda *a, **k: vids)
        self.assertEqual(rc, 0, err)
        saved = self.d / "output" / "busqueda.json"
        self.assertIn("--busqueda", out)
        again = research.load_supply(saved)
        self.assertEqual(again["zzz"]["fetched_at"], "2026-12-15T00:00:00+00:00")
        self.assertEqual(len(again["zzz"]["reciente"]), 1)

    def test_api_error_hides_the_key(self):
        def boom(*a, **k):
            raise ValueError("https://www.googleapis.com/youtube/v3/search?q=zzz&key=SECRETO123")
        rc, out, err = self._investigar_online(boom)
        self.assertEqual(rc, 0, err)
        self.assertIn("sin oferta para este término", err)
        self.assertNotIn("SECRETO123", out + err)


class TestCLIBilingual(Workspace):
    def investigar(self, *extra):
        return self.cli("investigar", "--tema", "búsqueda binaria", "recursión", "--tema-en", "big o notation",
                        "--idiomas", "es", "en", "--sugerencias", PRACTICA / "sugerencias-bilingue.json",
                        "--busqueda", PRACTICA / "busqueda-bilingue.json", "--offline", *extra)

    def test_cross_market_page_and_file(self):
        rc, _, err = self.cli("pares", "--agregar", "big o notation", "notación big o")
        self.assertEqual(rc, 0, err)
        rc, out, err = self.investigar()
        self.assertEqual(rc, 0, err)
        self.assertIn("2 oportunidades de 3 temas; 1 sin validar", out)
        md = (self.d / "output" / "entre-mercados.md").read_text(encoding="utf-8")
        self.assertIn("sin traducción", md)
        self.assertIn("Prueba barata", md)
        page = (self.d / "output" / "investigacion.html").read_text(encoding="utf-8")
        self.assertIn("5. Entre mercados", page)

    def test_tema_en_needs_both_languages(self):
        rc, _, err = self.cli("investigar", "--tema-en", "x", "--offline")
        self.assertEqual(rc, 2)
        self.assertIn("--idiomas es en", err)

    def test_pares_list_import_and_bad_csv(self):
        rc, out, _ = self.cli("pares")
        self.assertIn("binary search", out)
        rc, out, err = self.cli("pares", "--importar", PRACTICA / "audiencia.csv", "--offline")
        self.assertEqual(rc, 0, err)
        self.assertIn("3 búsquedas de tu audiencia guardadas", out)
        with contextlib.closing(sqlite3.connect(self.d / "data" / "raxcs.db")) as con:
            seen = idiomas.audience_terms(con)
        chk = idiomas.validate("recursión explicación fácil", "es", lambda q, lang: [], audience=seen)
        self.assertEqual(chk["status"], "validado", "sin traducción, lo que buscó tu audiencia se guarda igual")
        bad = self.d / "malo.csv"
        bad.write_text("otra\nx\n", encoding="utf-8")
        rc, _, err = self.cli("pares", "--importar", bad)
        self.assertEqual(rc, 2)
        self.assertIn("columna busqueda", err)

    def test_bad_idiomas_config(self):
        self.cfg.write_text(self.cfg.read_text(encoding="utf-8").replace('investigar = ["es"]', 'investigar = ["fr"]'),
                            encoding="utf-8")
        rc, _, err = self.cli("pares")
        self.assertEqual(rc, 2)
        self.assertIn("idiomas.investigar", err)

    def test_cache_reuses_api_answers_between_runs(self):
        calls = []

        def fake(url, timeout=20):
            calls.append(url)
            ep = url.split("/v3/")[1].split("?")[0]
            if ep == "search":
                return json.dumps({"items": [{"id": {"videoId": "v1"}, "snippet": {
                    "title": "[EJEMPLO] t", "channelId": "UCa", "channelTitle": "A",
                    "publishedAt": "2026-12-01T00:00:00Z"}}]}).encode()
            if ep == "videos":
                return json.dumps({"items": [{"id": "v1", "statistics": {"viewCount": "7000"}}]}).encode()
            return json.dumps({"items": [{"id": "UCa", "statistics": {"subscriberCount": "100"}}]}).encode()

        sug = self.d / "s.json"
        sug.write_text(json.dumps({"zzz": ["zzz a"]}), encoding="utf-8")
        args = ("investigar", "--tema", "zzz", "--sugerencias", sug)
        with mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": "SECRETO123"}), \
                mock.patch.object(outliers, "fetch_library", return_value=([], None)), \
                mock.patch.object(outliers, "fetch_channels", return_value=[]), \
                mock.patch.object(research, "_get", fake):
            rc, out1, err = self.cli(*args)
            n = len(calls)
            rc2, out2, _ = self.cli(*args)
            rc3, out3, _ = self.cli(*args, "--sin-cache")
        self.assertEqual((rc, rc2, rc3), (0, 0, 0), err)
        # Two searches, then views and subscribers for each window. The second window asks for the same
        # video and channel, so those two answers already come from the cache in the first run.
        self.assertEqual(n, 4)
        self.assertIn("2 de 6 consultas reusadas (2 unidades", out1)
        self.assertIn("6 de 6 consultas reusadas (204 unidades", out2)
        self.assertEqual(len(calls), 10, "la segunda vez no descarga nada; --sin-cache descarga todo otra vez")
        db_text = (self.d / "data" / "raxcs.db").read_bytes()
        self.assertNotIn(b"SECRETO123", db_text)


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
        for name in ("ideas.csv", "studio.csv", "experimentos.csv", "canal-ciencia.xml", "canal-chico.xml",
                     "suscriptores.csv", "sugerencias.json", "interes.json", "busqueda.json", "audiencia.csv", "sugerencias-bilingue.json",
                     "busqueda-bilingue.json", "fuentes-antes.json", "fuentes-despues.json", "radar/fuentes.json",
                     "radar/manana/canal-ia.xml", "radar/tarde/canal-ia.xml", "radar/wikipedia.json",
                     "radar/fuentes-python.json"):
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
        self.assertIn("(5 videos)", self.chapter("11-metricas.md"))

        ch11 = self.chapter("12-meta-y-horas.md")
        for etapa, h, extra in (("guion", "2", ()), ("grabacion", "1.5", ()), ("edicion", "3", ("--terminado",))):
            out = self.ok("horas", "busqueda-binaria", etapa, h, *extra)
            self.assertIn(out.strip(), ch11)
        self.assertIn(self.ok("horas").strip(), ch11)
        out = self.ok("goal", "--csv", PRACTICA / "studio.csv", "--period", "2026-11-01..2026-11-30")
        for line in out.splitlines():
            if "sha256" not in line and line.strip():
                self.assertIn(line.strip(), ch11, "la salida de goal no coincide con el capítulo 11")
        # Sin --period, v se divide entre la edad de cada video, así que cambia de un día a otro.
        m = re.search(r"v = ([\d,]+)", self.ok("goal", "--csv", PRACTICA / "studio.csv"))
        self.assertIsNotNone(m)
        self.assertLess(int(m.group(1).replace(",", "")), 2787)
        self.assertIn("cambia de un día a otro", ch11)

    def test_research_matches_chapter(self):
        ch = self.chapter("05-investigacion.md")
        P = PRACTICA
        out = self.ok("outliers", "--rss", P / "canal-ciencia.xml", P / "canal-chico.xml", "--subs", P / "suscriptores.csv",
                      "--hoy", "2026-12-15", "--offline")
        self.assertIn(out.splitlines()[0], ch)
        table = (self.d / "output" / "outliers.md").read_text(encoding="utf-8")
        research_part, evergreen_part = ch.split("## Qué cuenta como evergreen")
        research_part = research_part.split("### Guardar lo que copias de Investigación")[0]
        shown = [ln for ln in research_part.splitlines() if ln.startswith("| ") and "[EJEMPLO]" in ln]
        self.assertGreaterEqual(len(shown), 6)
        for ln in shown:
            self.assertIn(ln, table, "la tabla de outliers no coincide con el capítulo 5")
        out = self.ok("ideas", "--offline", "--csv", self.d / "output" / "outliers.csv")
        self.assertIn("2 ideas", out)
        out = self.ok("investigar", "--rss", P / "canal-ciencia.xml", P / "canal-chico.xml", "--subs", P / "suscriptores.csv",
                      "--tema", "búsqueda binaria", "recursión", "--sugerencias", P / "sugerencias.json",
                      "--series", P / "interes.json", "--busqueda", P / "busqueda.json",
                      "--audiencia", P / "audiencia.csv", "--hoy", "2026-12-15", "--offline")
        self.assertIn(out.splitlines()[0], ch)
        page = (self.d / "output" / "investigacion.html").read_text(encoding="utf-8")
        for text in ("1,202 vistas al día, estable (evergreen)", "647 vistas al día, pico o crecimiento (tendencia)",
                     "poca oferta reciente (6 videos en 90 días), canales pequeños rompen", "demanda que dura"):
            self.assertIn(text, page)
            self.assertIn(text, ch)

    def test_evergreen_matches_chapter(self):
        ch = self.chapter("05-investigacion.md").split("## Qué cuenta como evergreen")[1]
        P = PRACTICA
        out = self.ok("evergreen", "--rss", P / "canal-ciencia.xml", P / "canal-chico.xml", "--titulos", P / "ideas.csv",
                      "--series", P / "interes.json", "--busqueda", P / "busqueda.json",
                      "--tema", "búsqueda binaria", "recursión", "--hoy", "2026-12-15", "--offline")
        self.assertIn(out.splitlines()[0], ch)
        page = (self.d / "output" / "evergreen.md").read_text(encoding="utf-8")
        shown = [ln for ln in ch.splitlines() if ln.startswith("| ") and ("[EJEMPLO]" in ln or "| búsqueda binaria |" in ln
                                                                          or "| recursión |" in ln)]
        self.assertGreaterEqual(len(shown), 6)
        for ln in shown:
            self.assertIn(ln, page, "la tabla de evergreen no coincide con el capítulo 5")
        for _, crit, rule in evergreen.criteria_table(evergreen.settings({})):
            self.assertIn(f"| {crit} |", ch, f"el criterio {crit} no está en el capítulo 5")
        cfg = tomllib.loads((ROOT / "raxcs" / "templates" / "config.example.toml").read_text(encoding="utf-8"))
        self.assertEqual(cfg["evergreen"], evergreen.DEFAULTS, "[evergreen] del ejemplo no coincide con DEFAULTS")
        self.assertIn("Fíjate en \"Qué es una API\"", ch)

    def test_studio_import_matches_chapter(self):
        ch = self.chapter("05-investigacion.md").split("### Guardar lo que copias de Investigación")[1].split("\n## ")[0]
        out = self.ok("studio-import", PRACTICA / "studio-investigacion.txt", "--fecha", "2026-12-17")
        for line in out.splitlines()[:5]:
            self.assertIn(line.strip(), ch, "la salida de studio-import no coincide con el capítulo 5")
        page = (self.d / "output" / "studio" / "investigacion-2026-12-17.md").read_text(encoding="utf-8")
        shown = [ln for ln in ch.splitlines() if ln.startswith("| ") and "[EJEMPLO]" in ln]
        self.assertGreaterEqual(len(shown), 3)
        for ln in shown:
            self.assertIn(ln, page, "la tabla de studio-import no coincide con el capítulo 5")

    def test_bilingual_matches_chapter(self):
        ch = self.chapter("05-investigacion.md").split("## Español e inglés a la vez")[1].split("\n## ")[0]
        out = self.ok("pares", "--agregar", "big o notation", "notación big o")
        self.assertIn(out.strip(), ch)
        out = self.ok("investigar", "--tema", "búsqueda binaria", "recursión", "--tema-en", "big o notation",
                      "--idiomas", "es", "en", "--sugerencias", PRACTICA / "sugerencias-bilingue.json",
                      "--busqueda", PRACTICA / "busqueda-bilingue.json", "--offline")
        for line in out.splitlines():
            self.assertIn(line.split(str(self.d))[0].strip(), ch)
        table = (self.d / "output" / "entre-mercados.md").read_text(encoding="utf-8")
        shown = [ln for ln in ch.splitlines()
                 if ln.startswith(("| búsqueda binaria |", "| recursión |", "| notación big o |"))]
        self.assertEqual(len(shown), 3)
        for ln in shown:
            self.assertIn(ln, table, "la tabla Entre mercados no coincide con el capítulo 5")
        self.ok("new", "busqueda-binaria", "--title", "Búsqueda binaria: 20 pasos para un millón")
        out = self.ok("brief", "busqueda-binaria", "--medir-prompts")
        self.assertIn(out.splitlines()[-1], self.chapter("06-guion.md"))

    def test_knowledge_matches_chapter(self):
        ch = self.chapter("15-conocimiento.md")
        P = PRACTICA
        for argv in (("conocimiento", "--hoy", "2026-12-18"),
                     ("conocimiento", "--tema", "mayusculas", "--hoy", "2026-12-18"),
                     ("conocimiento", "--revisar-fuentes", "--offline", "--guardadas", P / "fuentes-antes.json",
                      "--hoy", "2026-12-18"),
                     ("conocimiento", "--revisar-fuentes", "--offline", "--guardadas", P / "fuentes-despues.json",
                      "--hoy", "2026-12-19"),
                     ("conocimiento", "--marcar-revisado", "yt-ayuda-saber", "--nota", "agregué el párrafo nuevo",
                      "--hoy", "2026-12-19"),
                     ("conocimiento", "--hoy", "2027-07-01")):
            out = self.ok(*argv)
            for line in out.splitlines():
                self.assertIn(line.split(str(self.d))[0].strip(), ch, f"{' '.join(map(str, argv))}: {line}")
        for nivel, n in conocimiento.resumen(conocimiento.load(), HOY)["niveles"].items():
            self.assertIn(f"{nivel} {n}", ch)

    def test_goal_without_data_matches_chapter(self):
        out = self.ok("goal")
        ch11 = self.chapter("12-meta-y-horas.md")
        for line in out.splitlines():
            self.assertIn(line.strip(), ch11)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------- radar (0.9)

from raxcs import radar  # noqa: E402

RNOW = datetime(2026, 12, 15, 16, 0, tzinfo=timezone.utc)
RADAR = PRACTICA / "radar"


def ritem(fam, title, hours_ago, url=None, **kw):
    pub = (RNOW - __import__("datetime").timedelta(hours=hours_ago)).isoformat()
    return {**radar._item(fam, title, url or f"https://ej.example/{fam}/{abs(hash(title))}", pub, "en"), **kw}


class TestRadarSources(unittest.TestCase):
    """The parsers read the real formats of each source (saved samples, invented content)."""

    def test_hn(self):
        raw = json.dumps({"hits": [{"title": "[EJEMPLO] Show HN: a thing", "objectID": "42", "points": 17,
                                    "created_at": "2026-12-15T10:00:00Z"}, {"title": None, "objectID": "43"}]}).encode()
        got = radar.parse_hn(raw)
        self.assertEqual(len(got), 1, "un elemento sin título se salta")
        self.assertEqual((got[0]["url"], got[0]["valor"], got[0]["metrica"]),
                         ("https://news.ycombinator.com/item?id=42", 17.0, "puntos"))

    def test_hn_without_points_is_sin_dato(self):
        got = radar.parse_hn(json.dumps({"hits": [{"title": "x", "objectID": "1"}]}).encode())
        self.assertIsNone(got[0]["valor"])

    def test_arxiv(self):
        xml = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2612.00001v1</id>
        <published>2026-12-14T17:00:00Z</published><title>[EJEMPLO] Learned
          indexes</title></entry></feed>"""
        got = radar.parse_arxiv(xml)
        self.assertEqual(got[0]["titulo"], "[EJEMPLO] Learned indexes", "los saltos de línea del título se juntan")
        self.assertIsNone(got[0]["valor"], "arXiv no publica lecturas: no se inventan")

    def test_news(self):
        xml = """<rss><channel><item><title>[EJEMPLO] Llega Python 3.15 - Diario Tecnológico</title>
        <link>https://news.google.com/rss/articles/x</link><pubDate>Mon, 15 Dec 2026 05:00:00 GMT</pubDate>
        <source url="https://ej.example">Diario Tecnológico</source></item></channel></rss>""".encode()
        it = radar.parse_news(xml, "es")[0]
        self.assertEqual(it["titulo"], "[EJEMPLO] Llega Python 3.15", "el nombre del medio sale del título")
        self.assertEqual(it["publicado"], "2026-12-15T05:00:00+00:00")
        self.assertIn("Diario Tecnológico", it["fuente"])

    def test_github(self):
        raw = json.dumps({"items": [{"full_name": "ej/repo", "description": None, "html_url": "https://github.com/ej/repo",
                                     "created_at": "2026-12-14T09:00:00Z", "stargazers_count": 5}]}).encode()
        self.assertEqual(radar.parse_github(raw)[0]["titulo"], "ej/repo", "sin descripción no se agrega nada")

    def test_wikipedia_keeps_the_api_dates(self):
        raw = json.dumps({"items": [{"timestamp": "2026121300", "views": 5}, {"timestamp": "2026121400", "views": 9}]}).encode()
        self.assertEqual(radar.parse_wikipedia(raw), [("2026-12-13", 5.0), ("2026-12-14", 9.0)])

    def test_arxiv_waits_three_seconds_between_real_downloads(self):
        con = sqlite3.connect(":memory:")
        cache.enable(con)
        waits, clock = [], [100.0]
        radar._ultima.clear()
        try:
            with mock.patch.object(radar, "_get", return_value=b"<feed xmlns='http://www.w3.org/2005/Atom'/>"):
                for q in ("a", "b", "a"):
                    radar._bajar(f"https://export.arxiv.org/api/query?q={q}", "radar_arxiv", "arxiv",
                                 sleep=waits.append, clock=lambda: clock[0])
        finally:
            cache.disable()
            con.close()
        self.assertEqual(len(waits), 1, "la tercera consulta sale de la caché: no espera ni descarga")
        self.assertAlmostEqual(waits[0], 3.1)

    def test_a_failing_term_does_not_stop_the_source(self):
        radar.fallos.clear()

        def get(url):
            if "malo" in url:
                raise OSError("429")
            return json.dumps({"hits": [{"title": "ok", "objectID": "1"}]}).encode()
        with mock.patch.object(radar, "_get", side_effect=get), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            got = radar.fetch_hn(["bueno", "malo"], RNOW, 48)
        self.assertEqual(len(got), 1)
        self.assertEqual(radar.fallos["hackernews"], ["malo"])
        self.assertIn("sigo sin este término", err.getvalue())

    def test_cache_ttl_in_hours(self):
        self.assertAlmostEqual(cache.TTL_DAYS["radar_hackernews"], 1 / 24)
        self.assertAlmostEqual(cache.TTL_DAYS["radar_arxiv"], 6 / 24)


class TestRadarMath(unittest.TestCase):
    def test_views_at_age_interpolates_between_real_readings(self):
        pub = datetime(2026, 12, 1, tzinfo=timezone.utc)
        snaps = [(radar.jd(pub) + 10 / 24, 1000), (radar.jd(pub) + 20 / 24, 3000)]
        self.assertAlmostEqual(radar.views_at_age(snaps, pub, 15), 2000)
        self.assertIsNone(radar.views_at_age(snaps, pub, 30), "nunca extrapola")
        far = [(radar.jd(pub) + 2 / 24, 100), (radar.jd(pub) + 30 / 24, 5000)]
        self.assertIsNone(radar.views_at_age(far, pub, 10), "lecturas a más de 12 horas no se interpolan")

    def test_per_hour(self):
        t = radar.jd(RNOW)
        self.assertIsNone(radar.per_hour([(t, 10)]))
        self.assertAlmostEqual(radar.per_hour([(t - 4 / 24, 100), (t, 500)]), 100, places=3)
        self.assertIsNone(radar.per_hour([(t - 0.2 / 24, 100), (t, 500)]), "menos de una hora no cuenta")

    def _vids(self, young_views):
        old = [radar._item("youtube", f"[EJEMPLO] viejo {i}", f"u{i}", (RNOW - __import__("datetime").timedelta(days=10 + i)).isoformat(),
                           "", "vistas", v) for i, v in enumerate([4000, 5000, 6000])]
        young = radar._item("youtube", "[EJEMPLO] nuevo", "nuevo", "2026-12-14T20:00:00+00:00", "", "vistas", young_views)
        vids = old + [young]
        for v in vids:
            v["canal"] = "c"
        return vids

    def test_x_total_works_from_the_first_run(self):
        rows = radar.early_speed(self._vids(7500), {}, {}, RNOW)
        r = rows[0]
        self.assertEqual(r["x_total"], 1.5)
        self.assertTrue(r["despega"])
        self.assertIn("sin dato (0 videos del canal medidos", r["why_inicio"])
        self.assertIsNone(r["por_hora"])

    def test_x_inicio_from_history(self):
        hist = {"c": []}
        snaps = {}
        for i, at20 in enumerate([1000, 1200, 1500]):
            pub = datetime(2026, 11, 1 + i, tzinfo=timezone.utc)
            url = f"h{i}"
            hist["c"].append({"url": url, "publicado": pub.isoformat()})
            snaps[url] = [(radar.jd(pub) + 16 / 24, at20 * 0.8), (radar.jd(pub) + 24 / 24, at20 * 1.2)]
        r = radar.early_speed(self._vids(3600), snaps, hist, RNOW)[0]
        self.assertEqual(r["n_inicio"], 3)
        self.assertAlmostEqual(r["base_inicio"], 1200, places=3)
        self.assertEqual(r["x_inicio"], 3.0)
        self.assertTrue(r["despega"], "3x su inicio normal, aunque no pase la mediana total")
        self.assertLess(r["x_total"], 1)

    def test_too_few_old_videos_is_sin_dato(self):
        vids = self._vids(9000)[2:]
        r = radar.early_speed(vids, {}, {}, RNOW)[0]
        self.assertIsNone(r["x_total"])
        self.assertIn("1 video de 7 días o más en el RSS; hacen falta 3", r["why_total"])
        self.assertFalse(r["despega"])

    def test_below_min_views_never_flags(self):
        r = radar.early_speed(self._vids(400) [:0] + self._vids(400), {}, {}, RNOW, min_vistas=500)[0]
        self.assertFalse(r["despega"])

    def test_daily_spike(self):
        base = [("2026-09-%02d" % (i % 28 + 1), 100.0 + (i % 5)) for i in range(60)]
        s = radar.daily_spike(base + [("2026-12-14", 300.0)])
        self.assertEqual(s["fecha"], "2026-12-14")
        self.assertGreater(s["z"], 3)
        self.assertEqual(s["x"], round(300 / s["mediana"], 2))
        short = radar.daily_spike(base[:10] + [("2026-12-14", 300.0)])
        self.assertIsNone(short["z"])
        self.assertIn("solo 10 días de base", short["why"])

    def test_pace(self):
        self.assertIn("2 días anteriores revisados", radar.pace([(3, True), (2, True), (9, False)], 5)["why"])
        self.assertEqual(radar.pace([(2, True), (2, True), (4, True), (0, False)], 6)["x"], 3.0)
        self.assertEqual(radar.pace([(0, True)] * 3, 2)["why"], "nuevo (0 por día antes)")

    def test_topics_pair_spanish_and_english(self):
        tps = radar.build_topics(["búsqueda binaria", "python"], ["binary search", "python", "rust"],
                                 {"binary search": "búsqueda binaria"})
        self.assertEqual([t["variantes"] for t in tps], [["búsqueda binaria", "binary search"], ["python"], ["rust"]])
        self.assertTrue(radar.matches("Binary search is broken", tps[0]["variantes"]))
        self.assertTrue(radar.matches("La búsqueda binaria explicada", tps[0]["variantes"]))
        self.assertFalse(radar.matches("Binary trees", tps[0]["variantes"]))

    def test_topic_rows_count_families_and_coverage(self):
        items = [ritem("hackernews", "Python 4 is out", 3), ritem("noticias", "Python 4 llega", 5),
                 ritem("arxiv", "Old python paper", 60)]
        stored = [(i["titulo"], i["publicado"]) for i in items]
        rows = radar.topic_rows(radar.build_topics(["python"], [], {}), items, RNOW, 48, stored, [RNOW], {}, 3)
        r = rows[0]
        self.assertEqual((r["fuentes"], r["menciones"], r["por_familia"]["arxiv"]), (2, 2, 0),
                         "lo de fuera de la ventana no cuenta")
        self.assertIn("0 días anteriores revisados", r["ritmo"]["why"])

    def test_emergent_needs_several_families(self):
        items = [ritem("hackernews", "Gemma 4 runs offline", 2), ritem("noticias", "Google presenta Gemma 4", 3),
                 ritem("youtube", "Probé Gemma 4", 4), ritem("arxiv", "Graph networks for chemistry", 5),
                 ritem("arxiv", "Graph networks in physics", 6), ritem("hackernews", "Python news", 1)]
        got = radar.emergent(items, RNOW, 48, ["python"], min_fuentes=2)
        self.assertEqual(got[0]["tema"], "gemma")
        self.assertEqual(got[0]["fuentes"], 3)
        self.assertNotIn("graph", [c["tema"] for c in got], "una sola fuente no es un tema emergente")
        self.assertNotIn("python", [c["tema"] for c in got], "tus términos de búsqueda no cuentan como emergentes")

    def test_emergent_merges_overlapping_phrases(self):
        items = [ritem("hackernews", "The Gemma leak", 2), ritem("noticias", "Gemma leak confirmado", 3),
                 ritem("arxiv", "Graph networks for chemistry", 5), ritem("arxiv", "Protein folding at scale", 6)]
        got = radar.emergent(items, RNOW, 48, [], min_fuentes=2)
        self.assertEqual(len(got), 1, "gemma, leak y gemma leak son el mismo grupo de elementos")
        self.assertIn("_", got[0]["clave"], "gana la frase de dos palabras")

    def test_common_words_are_not_clusters(self):
        items = [ritem("hackernews", f"Rust thing {i}", 1) for i in range(3)] + [ritem("noticias", "Rust cosa", 2)]
        self.assertEqual(radar.emergent(items, RNOW, 48, []), [], "rust está en más de la mitad de los títulos")

    def test_schedule_lines_are_printed_never_run(self):
        lines = "\n".join(radar.schedule_lines(4, r"C:\Python\python.exe", r"C:\raxlab", r"C:\raxlab\config.toml"))
        self.assertIn("schtasks /Create /SC HOURLY /MO 4", lines)
        self.assertIn("0 */4 * * *", lines)
        self.assertIn("No se programó nada", lines)

    def test_config_validation(self):
        errs = config.validate_config({"radar": {"fuentes": ["reddit"], "cada_horas": 0, "temas": "python",
                                                 "min_vistas": -1}})
        text = "; ".join(errs)
        for part in ("radar.fuentes", "radar.cada_horas", "radar.temas", "radar.min_vistas"):
            self.assertIn(part, text)
        self.assertEqual(radar.validate({"radar": {"fuentes": ["youtube", "arxiv"], "cada_horas": 4}}), [])

    def test_saved_file_is_checked(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            p.write_text(json.dumps({"items": [{"familia": "reddit", "titulo": "x", "url": "u"}]}), encoding="utf-8")
            with self.assertRaises(UserError):
                radar.load_saved(p)


class TestCLIRadar(Workspace):
    def radar(self, when, feed, *extra):
        return self.cli("radar", "--offline", "--guardado", RADAR / "fuentes.json", "--rss", RADAR / feed / "canal-ia.xml",
                        "--series", RADAR / "wikipedia.json", "--tema", "búsqueda binaria", "python", "--hoy", when, *extra)

    def test_two_runs(self):
        rc, out, err = self.radar("2026-12-15T08:00", "manana")
        self.assertEqual(rc, 0, err)
        md = (self.d / "output" / "radar.md").read_text(encoding="utf-8")
        self.assertIn("Primera revisión", md)
        self.assertIn("sin dato (primera revisión)", md)
        self.assertIn("sin dato (hace falta una revisión anterior)", md)
        self.assertNotIn("video despega", out, "a las 08:00 el video todavía no pasó la mediana de su canal")
        rc, out, err = self.radar("2026-12-15T16:00", "tarde")
        self.assertEqual(rc, 0, err)
        self.assertIn("1 video despega", out)
        md = (self.d / "output" / "radar.md").read_text(encoding="utf-8")
        self.assertIn("| 7,400 | 538 |", md, "(7,400 - 3,100) ÷ 8 horas = 537.5 vistas por hora")
        self.assertIn("| gemma | 4 (YouTube, Hacker News, Google Noticias, GitHub) | 5 | no |", md)
        self.assertNotIn("Quantum", md, "lo de más de 48 horas no entra")
        resumen = (self.d / "output" / "radar-resumen.txt").read_text(encoding="utf-8")
        self.assertTrue(resumen.startswith("Radar 2026-12-15 16:00 UTC"))
        saved = json.loads((self.d / "output" / "radar-items.json").read_text(encoding="utf-8"))
        self.assertTrue(saved["items"] and all(i["familia"] != "youtube" for i in saved["items"]))
        con = sqlite3.connect(self.d / "data" / "raxcs.db")
        try:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM radar_runs").fetchone()[0], 2)
        finally:
            con.close()

    def test_replay_saved_items(self):
        self.radar("2026-12-15T08:00", "manana")
        rc, out, err = self.cli("radar", "--offline", "--guardado", self.d / "output" / "radar-items.json",
                                "--tema", "python", "--hoy", "2026-12-15T09:00")
        self.assertEqual(rc, 0, err)
        self.assertIn("python", out)

    def test_nothing_read_is_an_error(self):
        rc, _, err = self.cli("radar", "--offline")
        self.assertEqual(rc, 2)
        self.assertIn("El radar no leyó nada", err)

    def test_programar_only_prints(self):
        with mock.patch("subprocess.run") as sp, mock.patch("os.system") as osys:
            rc, out, _ = self.cli("radar", "--programar", "--cada", "3")
        self.assertEqual(rc, 0)
        self.assertIn("/MO 3", out)
        sp.assert_not_called()
        osys.assert_not_called()

    def test_wikipedia_only(self):
        rc, out, err = self.cli("radar", "--offline", "--fuentes", "wikipedia", "--series", RADAR / "wikipedia.json",
                                "--tema", "python", "--hoy", "2026-12-15")
        self.assertEqual(rc, 0, err)
        self.assertIn("1 pico en Wikipedia", out)


class TestRadarChapter(Workspace):
    """Chapter 16 shows the real outputs of the practice runs."""

    def test_chapter_matches(self):
        ch = (TUTORIAL / "16-radar.md").read_text(encoding="utf-8")
        P = "../rax-content-system/docs/tutorial/practica/radar/"
        for when, feed in (("2026-12-15T08:00", "manana"), ("2026-12-15T16:00", "tarde")):
            cmd = (f'raxcs radar --offline --guardado {P}fuentes.json --rss {P}{feed}/canal-ia.xml '
                   f'--series {P}wikipedia.json --tema "búsqueda binaria" python --hoy {when}')
            self.assertIn(cmd, ch, "el capítulo muestra el comando que se prueba")
            rc, out, err = self.cli("radar", "--offline", "--guardado", RADAR / "fuentes.json", "--rss",
                                    RADAR / feed / "canal-ia.xml", "--series", RADAR / "wikipedia.json",
                                    "--tema", "búsqueda binaria", "python", "--hoy", when)
            self.assertEqual(rc, 0, err)
            shown = out.split("Reporte en")[0].strip().splitlines()
            for ln in shown[:3]:
                self.assertIn(ln, ch, f"la salida de las {when[-5:]} no coincide con el capítulo 16")
            md = (self.d / "output" / "radar.md").read_text(encoding="utf-8")
            if feed == "manana":
                for ln in md.splitlines():
                    if ln.startswith(("| python |", "| búsqueda binaria", "| no | [(EJEMPLO) Gemma")):
                        self.assertIn(ln, ch)
                self.assertEqual(out.split("Reporte en")[0].strip(), ch.split("--hoy 2026-12-15T08:00\n```\n\n```\n")[1].split("\n```")[0])
            else:
                for ln in md.splitlines():
                    if ln.startswith(("| **sí** | [(EJEMPLO) Gemma", "| no | [(EJEMPLO) Big O")):
                        self.assertIn(ln, ch)
        rc, out, _ = self.cli("radar", "--programar")
        self.assertIn("No se programó nada", ch)
        self.assertIn("schtasks /Create /SC HOURLY /MO 4", out)



# ---------------------------------------------------------------- relevancia (0.10)

from raxcs import relevancia  # noqa: E402

RCFG = {"niche": {"keywords": {"algoritmo": 2}, "description": "Programación y matemáticas", "exclude": ["casino"]},
        "radar": {"sentidos": {"python": {"si": ["library", "language"], "no": ["snake", "serpiente", "monty"]}},
                  "relevancia": {"lexicos": ["programacion"]}}}


def juez(refs=(), corpus=(), marks=None, terms=("python", "búsqueda binaria"), cfg=None, embed=None):
    return relevancia.Juez(relevancia.config(cfg or RCFG), list(terms), list(refs), list(corpus), marks, embed)


class TestRelevancia(unittest.TestCase):
    def test_python_the_language_and_the_snake(self):
        j = juez()
        self.assertTrue(j.judge("Python 3.14 ships an experimental JIT compiler")["cuenta"])
        self.assertFalse(j.judge("Python swallows a deer whole in Florida")["cuenta"])
        self.assertEqual(j.judge("Python swallows a deer whole in Florida")["motivo"], "ninguna pista de tu nicho")

    def test_ambiguous_term_is_not_a_clue_but_a_clear_term_is(self):
        j = juez()
        r = j.judge("Por qué la búsqueda binaria sale en entrevistas")
        self.assertTrue(r["cuenta"])
        self.assertIn("búsqueda binaria (tu término)", r["pistas"])
        self.assertEqual(j.judge("Python news roundup")["valor"], 0.0, "python solo no prueba nada: está en sentidos")

    def test_sense_words(self):
        j = juez()
        r = j.judge("Una serpiente python en un garaje")
        self.assertEqual((r["cuenta"], r["motivo"]), (False, "otro sentido del término: serpiente"))
        r = j.judge("Python: the most popular language")
        self.assertEqual((r["cuenta"], r["valor"]), (True, 1.0))
        self.assertTrue(j.judge("Monty Python library for snake game")["cuenta"], "una palabra de tu sentido gana")
        self.assertFalse(j.judge("Casino de Python")["cuenta"], "niche.exclude deja fuera")

    def test_sense_words_only_act_next_to_their_term(self):
        j = juez()
        self.assertFalse(j.judge("Language exchange meetup in Madrid")["cuenta"])

    def test_noisy_or_and_learned_words(self):
        refs = ["Gemma 4 en tu laptop", "ej/gemma-local: Gemma CPU"]
        j = juez(refs=refs)
        r = j.judge("Gemma 4 runs offline")
        self.assertIn("gemma (aprendida)", r["pistas"])
        self.assertAlmostEqual(r["valor"], 0.3)
        r = j.judge("Gemma runs on a laptop")
        self.assertAlmostEqual(r["valor"], round(1 - 0.7 * 0.85, 2), msg="indicios independientes: 1 - (1-0.3)(1-0.15)")

    def test_leave_one_out(self):
        j = juez(refs=["Quaternions para animadores"])
        self.assertEqual(j.judge("Quaternions para animadores")["valor"], 0.0, "un título no vota por sí mismo")
        self.assertGreater(juez(refs=["Quaternions para animadores", "Quaternions otra vez"]).judge(
            "Quaternions para animadores")["valor"], 0)

    def test_common_words_are_not_learned(self):
        corpus = [f"Today in news {i}" for i in range(40)]
        j = juez(refs=["Today launch", "Today again"], corpus=corpus)
        self.assertEqual(j.judge("Today is the day")["valor"], 0.0, "today está en casi todos los títulos")

    def test_version_number(self):
        self.assertTrue(juez().judge("Python 3.15 llega sin el candado global")["cuenta"])

    def test_no_context(self):
        r = juez().judge("Python")
        self.assertIsNone(r["valor"])
        self.assertTrue(r["cuenta"])
        cfg = json.loads(json.dumps(RCFG))
        cfg["radar"]["relevancia"]["sin_contexto"] = "descartar"
        self.assertFalse(juez(cfg=cfg).judge("Python")["cuenta"])

    def test_trusted_source(self):
        self.assertTrue(juez().judge("ej/thing: Python snake", "github")["cuenta"] is False,
                        "una palabra de otro sentido gana incluso en una fuente de confianza")
        self.assertEqual(juez().judge("ej/thing: Python stuff", "github")["valor"], 1.0)

    def test_marks_need_both_kinds_then_learn(self):
        few = [("Python async tips", "si")] * 5
        j = juez(marks=few)
        self.assertIsNone(j.judge("Florida python hunting")["marcas"])
        self.assertIn("hay 5 sí y 0 no", j.marcas.why_not())
        marks = [(f"Python {w} tips", "si") for w in ("async", "typing", "testing", "packaging", "profiling")]
        marks += [(f"Python {w} in Florida", "no") for w in ("hunting", "sighting", "capture", "removal", "bite")]
        j = juez(marks=marks)
        r = j.judge("Florida python hunting season")
        self.assertIsNotNone(r["marcas"])
        self.assertLess(r["marcas"], 0.5)
        self.assertGreater(j.judge("Python typing and testing tips")["marcas"], 0.5)

    def test_embeddings_replace_the_clues(self):
        j = juez(embed=lambda t: 0.5)
        r = j.judge("Anything at all")
        self.assertEqual((r["valor"], r["cuenta"]), (0.5, True))
        self.assertIn("embeddings", j.metodo)

    def test_embedder_without_package_is_none(self):
        with mock.patch.dict("sys.modules", {"sentence_transformers": None}):
            self.assertIsNone(relevancia.embedder("x"))

    def test_lexicons_load_and_validation(self):
        self.assertIn("programacion", relevancia.lexicons())
        errs = relevancia.validate({"radar": {"relevancia": {"umbral": 2, "lexicos": ["cocina"], "sin_contexto": "x"},
                                              "sentidos": {"python": {"si": "code"}}}})
        text = "; ".join(errs)
        for part in ("umbral", "cocina", "sin_contexto", "radar.sentidos.python"):
            self.assertIn(part, text)
        self.assertEqual(relevancia.validate(RCFG), [])


class TestCLIRelevancia(Workspace):
    def run_python(self):
        return self.cli("radar", "--offline", "--guardado", RADAR / "fuentes-python.json", "--tema", "python",
                        "--hoy", "2026-12-15T08:00")

    def test_filters_and_lists(self):
        rc, out, err = self.run_python()
        self.assertEqual(rc, 0, err)
        self.assertIn("9 de 19 elementos de la ventana cuentan para tu nicho, 1 dudoso y 9 fuera", out)
        md = (self.d / "output" / "radar.md").read_text(encoding="utf-8")
        self.assertIn("| python | 0 | 4 | 0 | 3 | 2 |", md, "solo cuentan los de tu nicho")
        self.assertIn("otro sentido del término: serpiente", md)
        self.assertIn("| qiskit | 2 (hackernews, noticias) | 2 | sin dato (primera revisión) |", md,
                      "lo nuevo fuera de tu perfil sigue a la vista")
        self.assertIn("1 tema en varias fuentes fuera de tu perfil", out)
        self.assertIn("(declarada, en la descripción)", md)
        rows = (self.d / "output" / "radar-relevancia.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(rows), 20)
        self.assertTrue(rows[1].startswith("fuera,"))
        rc, out, _ = self.cli("radar", "--offline", "--guardado", RADAR / "fuentes-python.json", "--tema", "python",
                              "--hoy", "2026-12-15T09:00", "--sin-relevancia")
        self.assertNotIn("Relevancia", out)
        self.assertIn("python (4 fuentes, 19 menciones)", out)

    def test_mark_and_probe(self):
        self.run_python()
        rc, out, err = self.cli("radar", "--marcar", "https://news.ycombinator.com/item?id=900000103", "no")
        self.assertEqual(rc, 0, err)
        self.assertIn("Tus marcas: 0 sí y 1 no", out)
        rc, _, err = self.cli("radar", "--marcar", "https://ej.example/nada", "si")
        self.assertEqual(rc, 2)
        rc, out, _ = self.cli("radar", "--probar", "Python swallows a deer whole in Florida")
        self.assertTrue(out.startswith("Fuera (0.00, umbral 0.4)"))


class TestRelevanciaChapter(Workspace):
    def test_chapter_matches(self):
        ch = (TUTORIAL / "17-relevancia.md").read_text(encoding="utf-8")
        rc, out, err = self.cli("radar", "--offline", "--guardado", RADAR / "fuentes-python.json", "--tema", "python",
                                "--hoy", "2026-12-15T08:00")
        self.assertEqual(rc, 0, err)
        for ln in out.splitlines():
            if not ln.startswith("Reporte en") and "Lista en" not in ln:
                self.assertIn(ln, ch)
        self.assertIn(out.split("fuera.")[0].split("): ")[1], ch)
        md = (self.d / "output" / "radar.md").read_text(encoding="utf-8")
        shown = [ln for ln in ch.splitlines() if ln.startswith(("| 0.", "| 1.", "| qiskit")) and "(EJEMPLO)" in ln]
        self.assertGreaterEqual(len(shown), 8)
        for ln in shown:
            self.assertIn(ln, md, "la tabla de relevancia no coincide con el capítulo 17")
        for title in ("Python: the most popular language of 2026", "Python found inside a server room in Texas"):
            rc, out, _ = self.cli("radar", "--probar", title)
            self.assertIn(out.splitlines()[0], ch)
        rc, out, _ = self.cli("radar", "--marcar", "https://example.com/news/python-credit", "si")
        for ln in out.splitlines():
            self.assertIn(ln, ch)
        rc, out, _ = self.cli("radar", "--calibrar", "--hoy", "2026-12-15T09:00")
        for ln in out.splitlines():
            if ln.startswith("| 0."):
                self.assertIn(ln, ch, "la calibración no coincide con el capítulo 17")
        cfg = self.cfg.read_text(encoding="utf-8").replace('python = { si = ["code",', 'python = { si = ["language", "code",')
        self.cfg.write_text(cfg, encoding="utf-8")
        rc, out, _ = self.cli("radar", "--probar", "Python: the most popular language of 2026")
        self.assertTrue(out.startswith("Cuenta (1.00, umbral 0.4)"))
        self.assertIn("palabra de tu sentido: language", out)


class TestDominios(unittest.TestCase):
    """0.12.2: radar.relevancia.dominios adds your own sites to the starter vocabularies' sites."""

    CFG = {"niche": {"keywords": {}, "description": "Minecraft técnico"},
           "radar": {"relevancia": {"lexicos": ["programacion"], "dominios": ["https://www.Minecraft.wiki/w/Redstone"]}}}

    def test_dominio_normalizes_an_address(self):
        self.assertEqual(relevancia.dominio("https://www.Minecraft.wiki/w/Redstone?x=1"), "minecraft.wiki")
        self.assertEqual(relevancia.dominio("es.minecraft.wiki"), "es.minecraft.wiki")
        self.assertEqual(relevancia.dominio("minecraft.wiki:443"), "minecraft.wiki")

    def test_your_site_and_its_subdomains_are_a_clue(self):
        j = relevancia.Juez(relevancia.config(self.CFG), ["redstone"], [], [])
        r = j.judge("Ask HN: a clock that ticks every 4 seconds", "hackernews", "sitio es.minecraft.wiki")
        self.assertIn("minecraft.wiki (sitio de tu nicho, en la descripción)", r["pistas"])
        self.assertEqual((r["valor"], r["estado"]), (0.3, "dudoso"), "el enlace es contexto: pesa la mitad")
        r = j.judge("Ask HN: redstone clock that ticks every 4 seconds", "hackernews", "sitio minecraft.wiki")
        self.assertTrue(r["cuenta"], "con una pista más en el título, cuenta")
        self.assertEqual(j.judge("Ask HN: a clock", "hackernews", "sitio notminecraft.wiki")["pistas"], [])

    def test_without_the_option_nothing_changes(self):
        cfg = {"niche": {}, "radar": {"relevancia": {"lexicos": ["programacion"]}}}
        j = relevancia.Juez(relevancia.config(cfg), [], [], [])
        self.assertEqual(j.judge("Ask HN: a clock", "hackernews", "sitio minecraft.wiki")["pistas"], [])
        self.assertNotIn("#minecraft", j.huella_texto, "la huella del perfil no cambia sin dominios")
        self.assertIn("minecraft.wiki", relevancia.Juez(relevancia.config(self.CFG), [], [], []).huella_texto)

    def test_validation(self):
        bad = lambda v: relevancia.validate({"radar": {"relevancia": {"dominios": v}}})
        self.assertEqual(bad(["minecraft.wiki", "https://es.minecraft.wiki/"]), [])
        self.assertTrue(any("lista de textos" in e for e in bad("minecraft.wiki")))
        self.assertTrue(any("no parece un sitio" in e for e in bad(["minecraft"])))


class TestRelevanciaFixes(unittest.TestCase):
    """The five weak spots listed before launch, and what 0.10 does about each."""

    def test_description_rescues_a_short_title_at_half_weight(self):
        j = juez()
        self.assertFalse(j.judge("Python is everywhere now")["cuenta"])
        r = j.judge("Python is everywhere now", "hackernews", "Developers moved their web backends to it")
        self.assertTrue(r["cuenta"])
        self.assertIn("developer (declarada, en la descripción)", r["pistas"])
        self.assertAlmostEqual(j.judge("Snake story", "", "a developer")["valor"], 0.3, msg="0.6 x 0.5")

    def test_description_is_not_used_when_the_title_is_enough(self):
        r = juez().judge("Python 3.14 ships a JIT compiler", "", "snake snake")
        self.assertNotIn("en la descripción", " ".join(r["pistas"]))

    def test_unsure_band(self):
        j = juez(refs=["a credit thing", "credit again"])
        r = j.judge("Python credit model")
        self.assertEqual((r["valor"], r["estado"], r["cuenta"]), (0.3, "dudoso", False))
        cfg = json.loads(json.dumps(RCFG))
        cfg["radar"]["relevancia"]["dudosos"] = "contar"
        self.assertTrue(juez(refs=["a credit thing", "credit again"], cfg=cfg).judge("Python credit model")["cuenta"])
        self.assertEqual(juez(refs=["a credit thing", "credit again"], cfg=cfg).judge("Python credit model")["estado"], "dudoso")

    def test_threshold_override(self):
        j = relevancia.Juez(relevancia.config(RCFG), ["python"], [], [], None, None, 0.7)
        self.assertEqual(j.judge("Python developers")["estado"], "dudoso")

    def test_calibrate_grades_marks_without_the_marks_model(self):
        rows = [("Python 3.14 JIT compiler", "hackernews", ""), ("Python swallows a deer", "noticias", "")]
        marks = [("Python 3.14 JIT compiler", "si"), ("Python swallows a deer", "no")]
        table = relevancia.calibrate(lambda u: relevancia.Juez(relevancia.config(RCFG), ["python"], [], [], None, None, u),
                                     rows, marks, (0.4, 0.99))
        self.assertEqual(table[0]["cuenta"], 1)
        self.assertEqual(table[0]["si_cuentan"], (1, 1))
        self.assertEqual(table[0]["no_fuera"], (1, 1))
        self.assertEqual(table[1]["si_cuentan"], (0, 1), "con un umbral muy alto, lo bueno deja de contar")

    def test_profile_fingerprint_changes_with_the_niche(self):
        a = relevancia.huella(juez())
        cfg = json.loads(json.dumps(RCFG))
        cfg["niche"]["keywords"]["rust"] = 1
        self.assertNotEqual(a, relevancia.huella(juez(cfg=cfg)))
        self.assertEqual(a, relevancia.huella(juez(refs=["otra cosa"])), "lo aprendido de tus canales no cuenta como editar")

    def test_warnings(self):
        j = juez()
        now = datetime(2026, 12, 20, tzinfo=timezone.utc)
        old = relevancia.warnings(j, [], "2026-08-01T00:00:00+00:00", now, 0.2, 90)
        self.assertIn("no cambia desde 2026-08-01", old[0])
        self.assertEqual(relevancia.warnings(j, [], "2026-12-01T00:00:00+00:00", now, 0.2, 90), [])
        items = [{"relevancia": {"valor": 0.3, "perfil": 0.3, "estado": "dudoso"}}] * 3 + \
                [{"relevancia": {"valor": 0.9, "perfil": 0.9, "estado": "cuenta"}}]
        self.assertIn("3 de 4 elementos puntuados quedaron dudosos", relevancia.warnings(j, items, None, now, 0.2, 90)[0])

    def test_sources_give_context(self):
        hn = radar.parse_hn(json.dumps({"hits": [{"title": "x", "objectID": "1", "url": "https://docs.python.org/3/x"}]}).encode())
        self.assertEqual(hn[0]["contexto"], "sitio docs.python.org")
        self.assertTrue(juez().judge("Python is out", "hackernews", hn[0]["contexto"])["estado"] != "fuera")
        ax = radar.parse_arxiv(b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/1</id>
            <title>T</title><summary>We train a neural network.</summary></entry></feed>""")
        self.assertEqual(ax[0]["contexto"], "We train a neural network.")
        yt = ideas.parse_youtube_rss((PRACTICA / "radar" / "manana" / "canal-ia.xml").read_bytes())
        self.assertIn("description", yt[0])

    def test_database_from_09_gets_the_new_column(self):
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE radar_items (url TEXT PRIMARY KEY, familia TEXT NOT NULL, titulo TEXT NOT NULL, "
                    "publicado TEXT, visto_primero TEXT NOT NULL, visto_ultimo TEXT NOT NULL)")
        radar.ensure_schema(con)
        self.assertIn("contexto", {r[1] for r in con.execute("PRAGMA table_info(radar_items)")})
        con.close()

    def test_novel_items_are_not_silently_dropped(self):
        items = [ritem("hackernews", "Qiskit runs on new chips", 2), ritem("noticias", "Qiskit llega", 3),
                 ritem("noticias", "Otra cosa distinta", 4)]
        got = radar.emergent(items, RNOW, 48, ["python"], 2, max_share=1.0)
        self.assertEqual(got[0]["tema"], "qiskit")


class TestCLICalibrar(Workspace):
    def test_calibrar(self):
        rc, _, err = self.cli("radar", "--calibrar")
        self.assertEqual(rc, 2)
        self.cli("radar", "--offline", "--guardado", RADAR / "fuentes-python.json", "--tema", "python", "--hoy", "2026-12-15T08:00")
        rc, out, err = self.cli("radar", "--calibrar", "--hoy", "2026-12-15T09:00")
        self.assertEqual(rc, 0, err)
        self.assertIn("| 0.4 ← | 9 | 1 | 9 | sin marcas | sin marcas |", out)
        rc, out, _ = self.cli("radar", "--probar", "Python developers", "--umbral", "0.7")
        self.assertTrue(out.startswith("Dudoso (0.60, umbral 0.7)"))
