"""raxcs command line. Run `python -m raxcs --help` (or `raxcs --help` after pip install)."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from . import (__version__, actualizar, analytics, audiencia, formatos, brief, hechos, interes, cache, conocimiento, evergreen, goal, idiomas, ideas, media, outliers, publish,
               radar, relevancia, research, signals, studio)
from .config import data_dir, load_config, out_dir, resolve_path, template_text, validate_config
from .db import connect, file_ref, history, now_iso, record, snapshot, upsert_ideas
from .errors import UserError

STAGES = ["ideas", "guion", "grabacion", "edicion", "miniatura", "publicacion", "shorts", "analisis"]


_OPEN: list[sqlite3.Connection] = []


def _db(cfg):
    con = connect(data_dir(cfg) / "raxcs.db")
    _OPEN.append(con)
    return con


def _projects_dir(cfg) -> Path:
    return resolve_path(cfg, cfg.get("paths", {}).get("projects_dir", "projects"))


def _project_path(cfg, name_or_path: str) -> Path:
    """A project can be given as a path (file or folder) or as a name under projects/."""
    p = Path(name_or_path)
    if p.exists():
        return p
    cand = _projects_dir(cfg) / name_or_path
    return cand if cand.exists() else p


# ---------- setup ----------

def cmd_init(a, cfg):
    dest = Path(a.dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    conf = dest / "config.toml"
    if conf.exists() and not a.force:
        raise UserError(f"Ya existe {conf}. Usa --force para reemplazarlo")
    conf.write_text(template_text(), encoding="utf-8")
    ex = dest / "projects" / "ejemplo" / "project.toml"
    if not ex.exists():
        ex.parent.mkdir(parents=True, exist_ok=True)
        ex.write_text(template_text("proyecto/project.toml"), encoding="utf-8")
    for d in ("data", "output"):
        (dest / d).mkdir(exist_ok=True)
    print(f"Listo en {dest}:\n  config.toml        edítalo con tu nicho, tus fuentes y tu meta\n"
          f"  projects/ejemplo/  un proyecto de video de ejemplo\n"
          f"Siguiente: `raxcs doctor` para revisar qué tienes instalado.")


def cmd_new(a, cfg):
    name = a.name.strip().replace(" ", "-")
    if not name or any(c in name for c in "/\\:") or name.startswith("."):
        raise UserError("Usa un nombre simple para el proyecto, sin barras")
    d = _projects_dir(cfg) / name
    f = d / "project.toml"
    if f.exists():
        raise UserError(f"Ya existe {f}")
    d.mkdir(parents=True, exist_ok=True)
    text = template_text("proyecto/project.toml")
    if a.title:
        text = text.replace('working_title = "Búsqueda binaria: encuentra un número en 20 pasos entre un millón"',
                            f"working_title = {json.dumps(a.title, ensure_ascii=False)}", 1)
    f.write_text(text, encoding="utf-8")
    print(f"Proyecto en {f}. Es el ejemplo: reemplaza cada campo con tu video.")


def cmd_doctor(a, cfg):
    ok = True

    def line(good, label, note=""):
        print(f"  {'✓' if good else '✗'} {label}{(': ' + note) if note else ''}")

    def opt(good, label, note=""):
        print(f"  {'✓' if good else '·'} {label}{(': ' + note) if note else ''}")

    print(f"raxcs {__version__}")
    py = sys.version_info >= (3, 11)
    line(py, f"Python {sys.version.split()[0]}", "" if py else "se necesita 3.11 o más nuevo")
    ok &= py
    line(True, "Configuración", cfg["_path"] + (" (corre `raxcs init` para tener la tuya)" if cfg.get("_example") else ""))
    problems = validate_config(cfg)
    for pr in problems:
        line(False, "config", pr)
    ok &= not problems
    try:
        con = _db(cfg)
        con.execute("SELECT 1")
        line(True, "Base de datos", str(data_dir(cfg) / "raxcs.db"))
    except (sqlite3.Error, UserError) as exc:
        line(False, "Base de datos", str(exc))
        ok = False
    print("Opcional (solo para los comandos que lo usan):")
    ff = media.ffmpeg_info()
    if ff["found"]:
        opt(True, f"ffmpeg {ff['version']}", "cut, volumen, quemar, shorts --render")
        opt(ff["loudnorm"], "  filtro loudnorm", "volumen" if ff["loudnorm"] else "falta: volumen no funcionará")
        opt(ff["subtitles"], "  filtro subtitles", "quemar, shorts --quemar" if ff["subtitles"]
            else "falta: tu ffmpeg no trae libass; instala el de Gyan (winget install --id Gyan.FFmpeg -e)")
    else:
        opt(False, "ffmpeg", f"falta: lo necesitan cut, volumen, quemar y shorts --render. {media.FFMPEG_INSTALL}")
    for mod, pkg, use in (("faster_whisper", "faster-whisper", "transcribe"),
                          ("sentence_transformers", "sentence-transformers", "use_embeddings = true"),
                          ("argostranslate", "argostranslate", "la traducción automática de pares e investigar --idiomas"),
                          ("pypdf", "pypdf", "hechos importar con archivos PDF")):
        try:
            __import__(mod)
            opt(True, pkg, use)
        except ImportError:
            opt(False, pkg, f"no instalado; lo usa {use}")
    try:
        import urllib.request
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as r:
            models = [m.get("name") for m in json.loads(r.read()).get("models", [])]
        opt(True, "Ollama", ", ".join(models) or "abierto, sin modelos descargados")
    except Exception:
        opt(False, "Ollama", "no responde en localhost:11434; lo usa brief --llm ollama")
    if not ok:
        raise UserError("Hay problemas que corregir arriba")


# ---------- ideas and topics ----------

def cmd_ideas(a, cfg):
    src = cfg.get("sources", {})
    items = []
    if not a.offline:
        print("Buscando ideas en las fuentes públicas…")
        items += ideas.fetch_youtube(src.get("youtube_channels", []))
        items += ideas.fetch_hackernews(src.get("hn_queries", []))
        items += ideas.fetch_github(src.get("github_queries", []))
        if not items:
            ideas.warn("ninguna fuente de internet respondió; sigo con tus CSV")
    for c in a.csv or []:
        items += ideas.load_csv(c, label=Path(c).stem)
    for c in src.get("csv_files", []):
        p = resolve_path(cfg, c)
        if p.exists():
            items += ideas.load_csv(p, label=p.stem)
        else:
            ideas.warn(f"el CSV {p} de sources.csv_files no existe; lo salto")
    if not items:
        raise UserError("No hay ideas: revisa la conexión o pasa un CSV con --csv")
    con = _db(cfg)
    snapshot(con, items)
    for it in items:
        if it["source"].startswith("youtube"):
            vel, acc = signals.velocity_accel(history(con, it["url"]))
            it["velocity"], it["accel"] = vel, acc
    ranked = ideas.score_ideas(items, cfg)
    if not ranked:
        raise UserError("Todas las ideas quedaron fuera por niche.exclude o no tenían título")
    mix = cfg.get("mix", {})
    share, n = mix.get("evergreen_share", 0.8), mix.get("slate_size", 10)
    slate = ideas.build_slate(ranked, n, share)
    new = upsert_ideas(con, ranked)
    out = Path(a.out) if a.out else out_dir(cfg) / "ideas.md"
    out.write_text(ideas.slate_markdown(slate, share, n) + "\n" + ideas.to_markdown(ranked, a.top), encoding="utf-8")
    print(f"{len(ranked)} ideas ({new} nuevas). Lista en {out}")


def cmd_topics(a, cfg):
    topics = dict(cfg.get("topics", {}))
    lang = topics.pop("_lang", "es")
    series = {}
    if a.series:
        series = media.load_json(a.series, "series de temas")
        if not isinstance(series, dict):
            raise UserError("--series debe ser un JSON {tema: [vistas diarias]}")
        for name in series:
            topics.setdefault(name, name)
    if a.offline:
        if not series:
            raise UserError("--offline necesita --series con tus datos: sin internet no hay otra fuente")
        topics = {name: name for name in series}
    if not topics:
        raise UserError("No hay temas: agrega [topics] al config (nombre = \"Artículo de Wikipedia\") o usa --series")
    lines = ["# Temas: demanda estable o pico", "",
             f"Generado {now_iso()[:10]}. Fuente y fecha de lectura por tema en la última columna. Evergreen = demanda estable; "
             "tendencia = pico o crecimiento fuerte; mixto = ni estable ni pico. Es interés público en Wikipedia "
             "(o tu serie), no búsquedas de YouTube.", "",
             "| Tema | Tipo | Vistas/día | Variación semanal (CV) | Crecimiento %/semana | Aceleración | Pico (z) | Fuente |",
             "|---|---|---|---|---|---|---|---|"]
    con = _db(cfg)
    cache.enable(con, fresh=a.sin_cache)
    for name, article in topics.items():
        cache.last_fetched_at = None
        try:
            if name in series:
                daily = [float(x) for x in series[name]]
                src = f"archivo {file_ref(a.series)}"
            else:
                daily = signals.fetch_wikipedia_daily(article, lang)
                src = f"Wikimedia Pageviews API, {lang}.wikipedia/{article}, leído {(cache.last_fetched_at or now_iso())[:10]}"
        except (TypeError, ValueError) as exc:
            ideas.warn(f"{name}: la serie no son números ({exc})")
            lines.append(f"| {name} | sin dato | | | | | | serie inválida |")
            continue
        except Exception as exc:  # network or API error: say so, never fill in
            ideas.warn(f"[wikipedia] {name}: {exc}")
            lines.append(f"| {name} | sin dato | | | | | | no se pudo leer |")
            continue
        if len(daily) < 28:
            lines.append(f"| {name} | sin dato (solo {len(daily)} días; hacen falta 28) | | | | | | {src} |")
            continue
        f = signals.ts_features(daily)
        record(con, [{"platform": "wikipedia" if name not in series else "archivo", "entity": article,
                      "entity_title": name, "metric": "pageviews_dia", "value": f["level"], "unit": "vistas/día",
                      "kind": "derived", "source": src, "period": f"últimos {len(daily)} días",
                      "fetched_at": cache.last_fetched_at or now_iso(),
                      "inputs": {"formula": "promedio diario del periodo; cv, pendiente y pico según signals.ts_features",
                                 **{k: (None if v is None else round(v, 4)) for k, v in f.items()}}}])
        kind = signals.classify_series(f)
        acc = "sin dato (hacen falta 12 semanas)" if f["accel"] is None else f"{f['accel']:+.3f}"
        spk = "sin dato (hacen falta 35 días)" if f["spike_z"] is None else f"{f['spike_z']:+.1f}"
        lines.append(f"| {name} | {kind} | {f['level']:,.0f} | {f['cv_weekly']:.2f} | {f['slope_pct_week']:+.1f} | "
                     f"{acc} | {spk} | {src} |")
    out = out_dir(cfg) / "topics.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nGuardado en {out}")
    if cache.summary():
        print(cache.summary())
    cache.disable()


# ---------- radar ----------

def cmd_radar(a, cfg):
    rc = radar.config_section(cfg)
    if a.programar:
        cada = a.cada or rc["cada_horas"]
        print("\n".join(radar.schedule_lines(cada, sys.executable, cfg.get("_base") or str(Path.cwd()),
                                             None if cfg.get("_example") else cfg.get("_path"))))
        return
    now = _hoy(a) or datetime.now(timezone.utc).replace(microsecond=0)
    if a.marcar or a.probar or a.calibrar:
        _radar_tools(a, cfg, rc, now)
        return
    horas = a.horas or rc["horas"]
    fams = a.fuentes or rc["fuentes"]
    temas = a.tema or rc["temas"]
    temas_en = a.tema_en if a.tema_en is not None else rc["temas_en"]
    con = _db(cfg)
    radar.ensure_schema(con)
    cache.enable(con, fresh=a.sin_cache)
    radar.fallos.clear()
    items, fuentes, ok = [], [], []
    for g in a.guardado or []:
        got = [i for i in radar.load_saved(g) if i["familia"] in fams]
        items += got
        ok += sorted({i["familia"] for i in got})
        fuentes.append(f"Guardado: {got[0]['ref'] if got else g} ({len(got)} elementos)")
    if "youtube" in fams:
        yt = []
        for f in a.rss or []:
            yt += outliers.load_rss(resolve_path(cfg, f) if not Path(f).exists() else f)
        chans = [] if a.offline else (a.channel or cfg.get("sources", {}).get("youtube_channels", []))
        if chans:
            print(f"Leyendo {len(chans)} canales por RSS…")
            yt += outliers.fetch_channels(chans)
        for v in yt:
            it = radar._item("youtube", v["title"], v["url"], v["published"], "", "vistas", v["engagement"],
                             fuente=f"YouTube RSS {v['channel']}", leido=v.get("fetched_at"), contexto=v.get("description"))
            it["canal"], it["ref"] = v["channel"], v.get("source_ref")
            items.append(it)
        if yt:
            ok.append("youtube")
            for ref in sorted({v.get("source_ref") or "" for v in yt}):
                n = sum(1 for v in yt if (v.get("source_ref") or "") == ref)
                fuentes.append(f"YouTube: {ref} ({n} videos; las vistas no se guardan en caché)")
        elif chans or a.rss:
            fuentes.append("YouTube: ningún canal respondió; no se rellena")
    if not a.offline:
        region = rc["region"]
        plan = [("hackernews", temas_en, lambda: radar.fetch_hn(temas_en, now, horas)),
                ("arxiv", temas_en, lambda: radar.fetch_arxiv(temas_en, rc["arxiv_categorias"])),
                ("noticias", temas + temas_en,
                 lambda: radar.fetch_news(temas, "es", region) + radar.fetch_news(temas_en, "en")),
                ("github", temas_en, lambda: radar.fetch_github(temas_en, now))]
        for fam, terms, read in plan:
            if fam not in fams:
                continue
            if not terms:
                fuentes.append(f"{radar.FAMILIAS[fam]}: sin términos en inglés (agrega radar.temas_en o [idiomas.pares])")
                continue
            print(f"Leyendo {radar.FAMILIAS[fam]}…")
            got = read()
            items += got
            bad = radar.fallos.get(fam, [])
            when = sorted({i["leido"][:16].replace("T", " ") for i in got})
            fuentes.append(f"{radar.FAMILIAS[fam]}: {len(got)} elementos"
                           + (f", leído {when[0]}" + (f" a {when[-1]}" if len(when) > 1 else "") + " UTC" if when else "")
                           + (f"; no respondió para: {', '.join(bad)} (no se rellena)" if bad else ""))
            if len(bad) < len(terms):
                ok.append(fam)
    spikes = {}
    if "wikipedia" in fams:
        series = {}
        if a.series:
            series = radar.load_series(a.series, now)
            fuentes.append(f"Wikipedia: archivo {file_ref(a.series)} (la última cifra de cada serie = el día antes de --hoy)")
        elif not a.offline:
            topics = dict(cfg.get("topics", {}))
            lang = topics.pop("_lang", "es")
            for name, art in topics.items():
                try:
                    series[name] = radar.fetch_wikipedia_dated(art, lang, now)
                except Exception as exc:
                    ideas.warn(f"[wikipedia] {name}: {exc.__class__.__name__}; sigo")
                    spikes[name] = {"fecha": None, "vistas": None, "mediana": None, "z": None, "x": None,
                                    "why": "sin dato (no se pudo leer)"}
            if topics:
                fuentes.append(f"Wikipedia: Wikimedia Pageviews API, {lang}.wikipedia, {len(series)} de {len(topics)} artículos")
        for k, v in series.items():
            spikes[k] = radar.daily_spike(v)
        if series:
            ok.append("wikipedia")
    if not items and not spikes:
        cache.disable()
        raise UserError("El radar no leyó nada: revisa la conexión, o usa --guardado, --rss o --series sin internet")
    runs = radar.earlier_runs(con, now)
    run_id = radar.store(con, items, now, sorted(set(ok)))
    juez = None if a.sin_relevancia else _juez(cfg, con, now, temas + temas_en, a.umbral)
    if juez:
        cuentan, fuera = relevancia.apply(juez, items)
        keep = lambda t, f, c: juez.judge(t, f, c)["cuenta"]  # noqa: E731
    else:
        cuentan, fuera, keep = items, [], None
    stored = radar.stored_items(con, now, keep)
    yt_items = [i for i in items if i["familia"] == "youtube"]
    snaps = radar.snaps_for(con, {i["url"] for i in yt_items} | {h["url"] for hs in radar.channel_history(con).values() for h in hs})
    videos = radar.early_speed(yt_items, snaps, radar.channel_history(con), now, horas, rc["min_x"], rc["min_vistas"],
                               rc["min_historial"])
    topics = radar.build_topics(temas, temas_en, rc["pares"])
    ventana = [i for i in items if radar.in_window(i, now, horas)]
    out_urls = {i["url"] for i in fuera}
    videos = [v for v in videos if v["url"] not in out_urls]
    temas_rows = radar.topic_rows(topics, cuentan, now, horas, stored, runs + [now], spikes, rc["min_z"])
    emer = radar.emergent(cuentan, now, horas, temas + temas_en, rc["min_fuentes"], top=a.top * 2)
    prev = radar.previous_clusters(con, run_id)
    for c in emer:
        c["nuevo"] = None if prev is None else c["clave"] not in prev
    radar.save_clusters(con, run_id, emer)
    novel, avisos = [], []
    if juez:
        loose = [i for i in ventana if not i["relevancia"]["cuenta"] and not i["relevancia"]["veto"]]
        novel = radar.emergent(loose, now, horas, temas + temas_en, rc["min_fuentes"], max_share=1.0, top=a.top)
        for c in novel:
            c["nuevo"] = None if prev is None else ("fuera:" + c["clave"]) not in prev
        radar.save_clusters(con, run_id, [{**c, "clave": "fuera:" + c["clave"]} for c in novel])
        rel = relevancia.config(cfg)
        desde = radar.profile_since(con, relevancia.huella(juez), now)
        avisos = relevancia.warnings(juez, ventana, desde, now, rel["aviso_dudosos"], rel["perfil_viejo_dias"])
    out = out_dir(cfg)
    fuentes.append(f"Revisiones anteriores guardadas: {len(runs)}")
    md = radar.to_markdown(now=now, horas=horas, videos=videos, temas=temas_rows, emergentes=emer, spikes=spikes,
                           fuentes=fuentes, min_fuentes=rc["min_fuentes"], min_x=rc["min_x"], min_vistas=rc["min_vistas"],
                           min_z=rc["min_z"], top=a.top, primera=not runs,
                           extra=relevancia.section(juez, ventana, novel, avisos) if juez else None)
    (out / "radar.md").write_text(md, encoding="utf-8")
    resumen = radar.summary_lines(videos, temas_rows, emer, spikes, rc["min_fuentes"], rc["min_z"], top=a.top, novel=novel)
    head = f"Radar {radar.iso(now)[:16].replace('T', ' ')} UTC, últimas {horas:g} horas, {len(items)} elementos de {len(set(ok))} fuentes."
    (out / "radar-resumen.txt").write_text(head + "\n" + "\n".join(resumen) + "\n", encoding="utf-8")
    (out / "radar-items.json").write_text(json.dumps(
        {"_nota": "Lo que leyó la última revisión del radar, menos YouTube (sus vistas se leen de nuevo en cada revisión). Sirve para repetirla sin internet: raxcs radar --offline --guardado este-archivo",
         "items": [{k: v for k, v in i.items() if k not in ("ref", "relevancia")} for i in items if i["familia"] != "youtube"]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(head)
    print("\n".join(resumen))
    print(f"Reporte en {out / 'radar.md'}")
    if juez:
        _relevance_csv(ventana, out / "radar-relevancia.csv")
        st = {e: sum(1 for i in ventana if i["relevancia"]["estado"] == e) for e in ("cuenta", "dudoso", "fuera")}
        print(f"Relevancia ({juez.metodo}, umbral {juez.umbral:g}): {st['cuenta']} de {len(ventana)} elementos "
              f"de la ventana cuentan para tu nicho, {st['dudoso']} dudoso{'' if st['dudoso'] == 1 else 's'} y {st['fuera']} fuera. "
              f"Lista en {out / 'radar-relevancia.csv'}")
        for av in avisos:
            print(f"Aviso: {av}")
    if cache.summary():
        print(cache.summary())
    cache.disable()


def _juez(cfg, con, now, terms, umbral=None, with_marks=True):
    rel = relevancia.config(cfg)
    if not rel["activar"]:
        return None
    refs = radar.reference_titles(con, now, rel["confiar_en"])
    corpus = radar.corpus_titles(con, now)  # this run's items are already stored
    embed = None
    if rel["usar_embeddings"]:
        text = " ".join(x for x in (rel["descripcion"], rel["nicho_en"], " ".join(rel["keywords"])) if x)
        embed = relevancia.embedder(text)
        if embed is None:
            ideas.warn("usar_embeddings = true, pero sentence-transformers no está instalado; uso el perfil de palabras")
    return relevancia.Juez(rel, terms, refs, corpus, radar.marks(con) if with_marks else None, embed, umbral)


def _relevance_csv(items, path):
    import csv
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["estado", "puntaje", "pistas", "tus_marcas", "fuente", "titulo", "url", "motivo"])
        order = {"fuera": 0, "dudoso": 1, "cuenta": 2}
        for i in sorted(items, key=lambda i: (order[i["relevancia"]["estado"]], i["relevancia"]["valor"] or 0)):
            r = i["relevancia"]
            f = lambda x: "" if x is None else f"{x:.2f}"  # noqa: E731
            w.writerow([r["estado"], f(r["valor"]) if r["valor"] is not None else "sin contexto",
                        f(r["perfil"]), f(r["marcas"]), i.get("fuente") or i["familia"], i["titulo"], i["url"], r["motivo"]])


def _radar_tools(a, cfg, rc, now):
    con = _db(cfg)
    radar.ensure_schema(con)
    for url, marca in a.marcar or []:
        title = radar.mark(con, url, marca.lower().replace("í", "i"), now)
        print(f"Marcado {'de tu nicho' if marca.lower().startswith('s') else 'fuera de tu nicho'}: {title}")
    if a.marcar:
        n = {m: c for m, c in con.execute("SELECT marca, COUNT(*) FROM radar_marcas GROUP BY marca")}
        need = relevancia.config(cfg)["min_marcas"]
        print(f"Tus marcas: {n.get('si', 0)} sí y {n.get('no', 0)} no. Se usan desde {need} de cada tipo.")
    terms = (a.tema or rc["temas"]) + (a.tema_en if a.tema_en is not None else rc["temas_en"])
    if (a.probar or a.calibrar) and not relevancia.config(cfg)["activar"]:
        raise UserError("La relevancia está apagada: radar.relevancia.activar = false")
    for title in a.probar or []:
        juez = _juez(cfg, con, now, terms, a.umbral)
        r = juez.judge(title)
        val = "sin contexto" if r["valor"] is None else f"{r['valor']:.2f}"
        print(f"{ {'cuenta': 'Cuenta', 'dudoso': 'Dudoso', 'fuera': 'Fuera'}[r['estado']]} ({val}, umbral {juez.umbral:g}): {title}")
        print(f"  {r['motivo']}")
    if a.calibrar:
        rows = radar.stored_for_calibration(con, now, a.calibrar)
        if not rows:
            raise UserError(f"No hay nada leído en los últimos {a.calibrar} días: corre raxcs radar primero")
        marks = radar.marks(con)
        base = _juez(cfg, con, now, terms, a.umbral)
        umbrales = sorted({0.2, 0.3, 0.4, 0.5, 0.6, 0.7, round(base.umbral, 2)})
        table = relevancia.calibrate(lambda u: _juez(cfg, con, now, terms, u, with_marks=False), rows, marks, umbrales)
        print(f"Calibración con {len(rows)} elementos leídos en los últimos {a.calibrar} días ({base.metodo}, "
              f"banda de dudosos {base.banda:g}). Tu umbral: {base.umbral:g}.")
        print("")
        print("| Umbral | Cuentan | Dudosos | Fuera | Marcados sí que cuentan | Marcados no que quedan fuera |")
        print("|---|---|---|---|---|---|")
        for r in table:
            si = f"{r['si_cuentan'][0]} de {r['si_cuentan'][1]}" if r["si_cuentan"][1] else "sin marcas"
            no = f"{r['no_fuera'][0]} de {r['no_fuera'][1]}" if r["no_fuera"][1] else "sin marcas"
            mark = " ←" if abs(r["umbral"] - base.umbral) < 1e-9 else ""
            print(f"| {r['umbral']:g}{mark} | {r['cuenta']} | {r['dudoso']} | {r['fuera']} | {si} | {no} |")
        print("")
        print("Tus marcas se juzgan aquí sin el modelo que aprende de ellas, para que una marca no se califique a sí misma.")


# ---------- research ----------

def _outlier_items(a, cfg, required: bool = True):
    """Videos and subscriber counts for `outliers` and `investigar`, with what was read from where."""
    items, subs = [], {}
    for f in a.rss or []:
        items += outliers.load_rss(resolve_path(cfg, f) if not Path(f).exists() else f)
    channels = [] if a.offline else (a.channel or cfg.get("sources", {}).get("youtube_channels", []))
    key = os.environ.get(outliers.API_KEY_ENV, "").strip()
    if channels:
        print(f"Leyendo {len(channels)} canales {'con la API de YouTube' if key else 'por RSS'}…")
    for ch in channels:
        if key:
            try:
                got, sub = outliers.fetch_library(ch, key, a.biblioteca)
                items += got
                if sub:
                    subs[ch] = sub
                continue
            except Exception as exc:
                ideas.warn(f"[youtube api] {ch}: {str(exc).replace(key, '***')}; uso su RSS")
        items += outliers.fetch_channels([ch])
    if a.subs:
        for k, v in outliers.load_subs(a.subs).items():
            subs.setdefault(k, v)
    if not items and required:
        if not a.rss and not channels:
            raise UserError("No hay canales: agrega sources.youtube_channels al config o usa --channel o --rss")
        raise UserError("Ningún canal respondió: revisa la conexión o usa --rss con un feed guardado")
    return items, subs


def _hoy(a):
    if not a.hoy:
        return None
    try:
        return datetime.fromisoformat(a.hoy).replace(tzinfo=timezone.utc)
    except ValueError:
        raise UserError(f"--hoy debe ser una fecha AAAA-MM-DD, no '{a.hoy}'")


def _outlier_rows(a, cfg, items, subs):
    now = _hoy(a)
    con = _db(cfg)
    snapshot(con, items)
    vel = {it["url"]: outliers.per_day_now(history(con, it["url"])) for it in items if it.get("url")}
    rows = outliers.score(items, subs, now=now, min_age=a.min_age, evergreen_days=a.evergreen_dias,
                          velocity={k: v for k, v in vel.items() if v is not None})
    record(con, outliers.to_metrics(rows))
    return rows


def cmd_outliers(a, cfg):
    items, subs = _outlier_items(a, cfg)
    rows = _outlier_rows(a, cfg, items, subs)
    out = out_dir(cfg)
    (out / "outliers.md").write_text(
        outliers.to_markdown(rows, a.min_x, a.min_views, a.top, a.orden, a.evergreen_dias), encoding="utf-8")
    n = outliers.write_ideas_csv(rows, a.min_x, a.min_views, out / "outliers.csv")
    rec = sum(1 for r in rows if r["kind"] == "reciente" and outliers.flagged(r, a.min_x, a.min_views))
    print(f"{len(rows)} videos de {len({r['channel'] for r in rows})} canales. Atípicos ({a.min_x:g}x o más): "
          f"{rec} recientes, {n - rec} evergreen.")
    print(f"Tabla en {out / 'outliers.md'}; para ideas: raxcs ideas --csv {out / 'outliers.csv'}")


def cmd_evergreen(a, cfg):
    s = evergreen.settings(cfg)
    if a.evergreen_dias is None:            # old videos are compared with peers of the same minimum age
        a.evergreen_dias = s["min_age_days"]
    now = _hoy(a)
    target = cfg.get("mix", {}).get("evergreen_share", 0.8)
    items, subs = _outlier_items(a, cfg, required=False)
    rows = _outlier_rows(a, cfg, items, subs) if items else []
    results = evergreen.evaluate(rows, s, now)
    sources = sorted({f"Vistas: {r['source_ref']}, {(r.get('fetched_at') or '')[:10]}" for r in rows if r.get("source_ref")})
    if a.titulos:
        ideas_ = ideas.load_csv(a.titulos)
        results += evergreen.evaluate_titles([i["title"] for i in ideas_], s, now)
        sources.append(f"Títulos: {file_ref(a.titulos)}")
    # the topic criteria
    rcfg, topics_cfg = cfg.get("research", {}), {k: v for k, v in cfg.get("topics", {}).items() if not k.startswith("_")}
    series = media.load_json(a.series, "series de temas") if a.series else {}
    if not isinstance(series, dict):
        raise UserError("--series debe ser un JSON {tema: [vistas diarias]}")
    series = {k: v for k, v in series.items() if not k.startswith("_")}
    supply = research.load_supply(a.busqueda) if a.busqueda else {}
    terms = a.tema or list(dict.fromkeys([*(rcfg.get("terms") or topics_cfg), *series, *supply]))
    topic_rows = []
    for t in terms:
        daily, feats = None, None
        if t in series:
            daily = [float(x) for x in series[t]]
            sources.append(f"Interés de «{t}»: archivo {file_ref(a.series)}")
        elif t in topics_cfg and not a.offline:
            try:
                daily = signals.fetch_wikipedia_daily(topics_cfg[t], cfg["topics"].get("_lang", "es"))
                sources.append(f"Interés de «{t}»: Wikimedia Pageviews API, artículo {topics_cfg[t]}, {now_iso()[:10]}")
            except Exception as exc:
                ideas.warn(f"[wikipedia] {t}: {exc}")
        if daily and len(daily) >= 28:
            feats = signals.ts_features(daily)
        lasting = None
        if t in supply:
            lasting = len(research.supply_summary(supply[t]["evergreen"], "evergreen", 3.0, 5000, s["min_lasting"],
                                                  365)["breakers"])
            sources.append(f"Oferta de «{t}»: {supply[t]['source']}, {supply[t]['fetched_at'][:10]}")
        topic_rows.append({"term": t, "checks": evergreen.check_topic(feats, lasting, s)})
    declared = evergreen.declared_share(_projects_dir(cfg))
    out = out_dir(cfg)
    (out / "evergreen.md").write_text(
        evergreen.to_markdown(results, s, target, declared, sources, a.top, topic_rows,
                              saber=conocimiento.seccion(_kb(cfg), "evergreen", now or datetime.now(timezone.utc),
                                                         "En qué se apoyan los criterios")), encoding="utf-8")
    by = evergreen.share_by_channel(results)
    for ch, sh in by.items():
        print(f"Evergreen medido en {ch or 'sin canal'}: {sh['evergreen']} de {sh['judged']} videos de "
              f"{s['min_age_days']:g} días o más ({sh['pct']} %; {sh['proven']} comprobados). Meta: {target * 100:g} %.")
    if not by:
        print(f"Evergreen medido: sin dato (ningún video de {s['min_age_days']:g} días o más).")
    if declared["pct"] is not None:
        print(f"Declarado en tus proyectos: {declared['evergreen']} evergreen y {declared['trend']} de tendencia "
              f"({declared['pct']} %).")
    print(f"Criterios y revisión de cada video en {out / 'evergreen.md'}")


def cmd_studio_import(a, cfg):
    if a.archivo == "-":
        text, source = sys.stdin.read(), "pegado por la entrada estándar"
    else:
        p = Path(a.archivo)
        if not p.is_file():
            raise UserError(f"No existe {p}: guarda lo que copiaste de Studio en un archivo .txt")
        try:
            text = p.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise UserError(f"{p.name} no está en UTF-8; guárdalo como texto UTF-8") from exc
        source = file_ref(p)
    if a.fecha:
        try:
            copied = datetime.fromisoformat(a.fecha).date()
        except ValueError:
            raise UserError(f"--fecha debe ser una fecha AAAA-MM-DD, no '{a.fecha}'")
    else:
        copied = datetime.now().date()
    rows, warns = studio.parse(text)
    if not rows:
        raise UserError("Encontré las secciones, pero ningún video. Revisa que copiaste las tarjetas completas")
    s = evergreen.settings(cfg)
    now = datetime(copied.year, copied.month, copied.day, tzinfo=timezone.utc)
    studio.enrich(rows, copied, lambda t: evergreen.verdict(evergreen.check_type(t, s, now)))
    folder = out_dir(cfg) / "studio"
    folder.mkdir(parents=True, exist_ok=True)
    csv_path = studio.free_path(folder, f"investigacion-{copied.isoformat()}", ".csv")
    studio.write_csv(rows, csv_path, f"YouTube Studio > Investigación, {source}")
    md_path = csv_path.with_suffix(".md")
    md_path.write_text(studio.to_markdown(rows, warns, source, copied, a.top), encoding="utf-8")
    secs = list(dict.fromkeys(r["seccion_texto"] for r in rows))
    print(f"{len(rows)} videos de {len(secs)} secciones de Investigación, copia del {copied.isoformat()}:")
    for sec in secs:
        print(f"  {sec}: {sum(1 for r in rows if r['seccion_texto'] == sec)}")
    for w in warns:
        ideas.warn(w)
    print(f"Guardado en {csv_path} y resumen en {md_path.name}. Es local y privado: output/ no va al repositorio.")


def cmd_investigar(a, cfg):
    con = _db(cfg)
    cache.enable(con, fresh=a.sin_cache)
    try:
        _investigar(a, cfg, con)
    finally:
        msg = cache.summary()
        if msg:
            print(msg)
        cache.disable()


def _bilingual_terms(a, cfg, con, terms, file_sug):
    """Pairs every term with the other language, then validates each side in its own autocomplete.
    Returns (pairs, keys) where keys maps each research key to (query, lang)."""
    online = not a.offline
    audience = idiomas.audience_terms(con)

    def lookup(phrase, lang):
        k = phrase if lang == "es" else f"{phrase} [en]"
        if k in file_sug:
            return file_sug[k]["suggestions"]
        if not online:
            return None
        got = research.fetch_suggestions(phrase, lang)
        return got["suggestions"] if got["read"] else None

    pairs = []
    for t in terms:
        tr = idiomas.translate(t, "es", "en", cfg, con, online)
        pairs.append({"es": t, "en": tr["term"], "origin": "es", "how": tr["how"], "detail": tr["detail"]})
    for t in a.tema_en or []:
        tr = idiomas.translate(t, "en", "es", cfg, con, online)
        pairs.append({"es": tr["term"], "en": t, "origin": "en", "how": tr["how"], "detail": tr["detail"]})
    keys = {}
    for p in pairs:
        p["es_label"] = p["es"] or f"sin traducción (de «{p['en']}»)"
        p["en_label"] = p["en"]
        p["es_check"] = idiomas.validate(p["es"], "es", lookup, p["en"] if p["origin"] == "en" else None, audience)
        found = p["es_check"]["term"]
        if p["es_check"]["status"] == "validado" and p["origin"] == "en" and found and ideas.norm(found) != ideas.norm(p["es"]):
            p["es_label"] = f"{found} (así se busca; traducido: «{p['es']}»)"
            p["es"] = found  # research the phrase people really type
        if p["origin"] == "es" and p["en"]:
            p["en_check"] = idiomas.validate(p["en"], "en", lookup)
        if p["es"]:
            keys.setdefault(p["es"], (p["es"], "es"))
        if p["en"]:
            p["en"] = f"{p['en']} [en]"
            keys.setdefault(p["en"], (p["en_label"], "en"))
    return pairs, keys


def _investigar(a, cfg, con):
    rcfg = cfg.get("research", {})
    topics = {k: v for k, v in cfg.get("topics", {}).items() if not k.startswith("_")}
    terms = a.tema or rcfg.get("terms") or list(topics)
    lang = rcfg.get("lang", "es")
    langs = a.idiomas or cfg.get("idiomas", {}).get("investigar") or [lang]
    bilingual = len(set(langs)) > 1
    if bilingual:
        idiomas.setup(cfg)
        if set(langs) != {"es", "en"}:
            raise UserError("--idiomas admite por ahora es y en: raxcs investigar --idiomas es en")
    elif a.tema_en:
        raise UserError("--tema-en necesita los dos idiomas: agrega --idiomas es en")
    key = os.environ.get(outliers.API_KEY_ENV, "").strip()
    # 1
    items, subs = _outlier_items(a, cfg, required=False)
    rows = _outlier_rows(a, cfg, items, subs) if items else []
    note = "sin dato: no hay canales. Agrega sources.youtube_channels al config o usa --channel o --rss."
    # 2
    file_sug = research.load_suggestions(a.sugerencias) if a.sugerencias else {}
    pairs = []
    if bilingual:
        pairs, keys = _bilingual_terms(a, cfg, con, terms, file_sug)
    else:
        keys = {t: (t, lang) for t in terms}
    terms = list(keys)
    suggestions = dict(file_sug)
    if not a.offline:
        for t, (q, lg) in keys.items():
            if t not in suggestions:
                suggestions[t] = research.fetch_suggestions(q, lg, expand=a.expandir)
    series = media.load_json(a.series, "series de temas") if a.series else {}
    if not isinstance(series, dict):
        raise UserError("--series debe ser un JSON {tema: [vistas diarias]}")
    wiki_lang = cfg.get("topics", {}).get("_lang", "es")
    interests = {}
    for t, (q, lg) in keys.items():
        art, art_lang = topics.get(t), wiki_lang
        if not art and lg == "en" and bilingual:  # the English article of the Spanish topic it is paired with
            es_t = next((p["es"] for p in pairs if p["en"] == t and p["es"] in topics), None)
            if es_t and not a.offline:
                try:
                    art, art_lang = signals.fetch_langlink(topics[es_t], wiki_lang, "en"), "en"
                except Exception as exc:
                    ideas.warn(f"[wikipedia] {t}: {exc}")
        if t in series:
            interests[t] = research.interest([float(x) for x in series[t]], f"archivo {file_ref(a.series)}")
        elif art and not a.offline:
            try:
                daily = signals.fetch_wikipedia_daily(art, art_lang)
                interests[t] = research.interest(daily, f"Wikimedia Pageviews API, {art_lang}.wikipedia, artículo {art}, "
                                                        f"{(cache.last_fetched_at or now_iso())[:10]}")
            except Exception as exc:
                ideas.warn(f"[wikipedia] {t}: {exc}")
                interests[t] = {"text": "sin dato (Wikipedia no respondió)", "source": None}
        else:
            interests[t] = research.interest(None, None)
    # 3
    supply = research.load_supply(a.busqueda) if a.busqueda else {}
    fetched = {}
    if key and not a.offline:
        for t, (q, lg) in keys.items():
            if t not in supply:
                region = rcfg.get("region", "") if lg == lang else cfg.get("idiomas", {}).get("region_en", "")
                try:
                    fetched[t] = supply[t] = research.fetch_supply(q, key, a.dias, lg, region)
                except Exception as exc:
                    ideas.warn(f"[youtube api] {t}: {str(exc).replace(key, '***')}; sin oferta para este término")
    if fetched:  # saved so the next run can reuse it with --busqueda instead of spending quota again
        saved = out_dir(cfg) / "busqueda.json"
        saved.write_text(json.dumps(fetched, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Oferta guardada en {saved}; para no gastar cuota otra vez: --busqueda {saved}")
    # readings are saved only for terms searched on YouTube now, never from a --busqueda file
    yt_interest = interes.resumen(con, interes.lecturas(supply, suggestions, {t: lg for t, (_, lg) in keys.items()}),
                                  guardar_de=set(fetched)) if supply else {}
    # 4
    audience = []
    if a.audiencia:
        audience = research.cross_audience(research.load_audience(a.audiencia),
                                           cfg.get("niche", {}).get("own_titles", []), suggestions)
    # 5
    cross = cross_rows = None
    if bilingual:
        def summarize(videos, variant):
            return research.supply_summary(videos, variant, a.min_x, a.min_views, a.min_rompen, a.dias)
        cross_rows = idiomas.cross_market(pairs, supply, summarize)
        cross = idiomas.cross_html(cross_rows, a.dias)
    out = out_dir(cfg)
    title = f"{cfg.get('channel', {}).get('name', 'Mi canal')}: investigación"
    page = research.render_page(outlier_rows=rows, outlier_note=note, terms=terms, interests=interests,
                                suggestions=suggestions, supply=supply, audience=audience, min_x=a.min_x,
                                min_views=a.min_views, min_rompen=a.min_rompen, days=a.dias,
                                evergreen_days=a.evergreen_dias, by=a.orden, top=a.top, title=title, cross=cross,
                                cross_sources=[f"Traducción de «{p['es_label']}» / «{p['en_label']}»: {p['how']}"
                                               + (f", {p['detail']}" if p['detail'] else "") for p in pairs],
                                yt_interest=yt_interest)
    (out / "investigacion.html").write_text(page, encoding="utf-8")
    if rows:
        (out / "outliers.md").write_text(
            outliers.to_markdown(rows, a.min_x, a.min_views, a.top, a.orden, a.evergreen_dias), encoding="utf-8")
        outliers.write_ideas_csv(rows, a.min_x, a.min_views, out / "outliers.csv")
    parts = [f"{len(rows)} videos" if rows else "sin canales",
             f"{sum(1 for t in terms if suggestions.get(t, {}).get('suggestions'))} de {len(terms)} términos con sugerencias",
             f"{len(supply)} con oferta" if supply else "oferta sin dato (falta la clave de la API)",
             f"{len(audience)} búsquedas de tu audiencia" if audience else "audiencia sin dato"]
    print("Investigación: " + "; ".join(parts) + ".")
    if yt_interest:
        top = sorted(((v["valor"], t) for t, v in yt_interest.items() if v["valor"]), reverse=True)[:3]
        if top:
            print("Más vistos al día en YouTube: " + ", ".join(f"{t} ({v:,.0f})" for v, t in top)
                  + ". Detalle y tendencia en la sección 2 de la página.")
    if cross_rows is not None:
        (out / "entre-mercados.md").write_text(idiomas.cross_markdown(cross_rows, a.dias), encoding="utf-8")
        unval = sum(1 for p in cross_rows if p["es_check"]["status"] != "validado")
        print(f"Entre mercados: {sum(1 for r in cross_rows if r['short_test'])} oportunidades de {len(cross_rows)} temas; "
              f"{unval} sin validar en español. Detalle en {out / 'entre-mercados.md'}")
    print(f"Página en {out / 'investigacion.html'}. Ábrela en el navegador.")


def cmd_pares(a, cfg):
    con = _db(cfg)
    cache.enable(con, fresh=a.sin_cache)
    try:
        _pares(a, cfg, con)
    finally:
        if cache.summary():
            print(cache.summary())
        cache.disable()


def _pares(a, cfg, con):
    online = not a.offline
    if a.agregar:
        idiomas.add_pair(con, a.agregar[0], a.agregar[1], "tú, con raxcs pares --agregar", confirmed=True)
        print(f"Par confirmado: «{a.agregar[0].strip()}» (inglés) = «{a.agregar[1].strip()}» (español)")
        return
    if a.quitar:
        ok = idiomas.remove_pair(con, a.quitar[0], a.quitar[1])
        print("Par quitado." if ok else "Ese par no estaba guardado (los de [idiomas.pares] se quitan del config).")
        return
    if a.importar:
        got = idiomas.import_audience(a.importar, con, cfg, online)
        print(f"{len(got)} búsquedas de tu audiencia guardadas. El español es real (lo buscaron tus espectadores) y "
              "cuenta como validado; el inglés queda sin confirmar hasta que lo confirmes con raxcs pares --agregar.")
        for g in got:
            print(f"  {g['es']} → " + (f"{g['en']} ({g['how']})" if g["en"] else "sin traducción al inglés"))
        return
    if a.probar:
        src = a.de
        dst = "en" if src == "es" else "es"
        tr = idiomas.translate(a.probar, src, dst, cfg, con, online)

        def lookup(phrase, lang):
            if not online:
                return None
            got = research.fetch_suggestions(phrase, lang)
            return got["suggestions"] if got["read"] else None
        print(f"«{a.probar}» ({idiomas.NAMES[src]}) → {tr['term'] or 'sin traducción'} ({idiomas.NAMES[dst]})")
        print(f"  Cómo: {tr['how']}" + (f", {tr['detail']}" if tr["detail"] else ""))
        if tr["term"]:
            chk = idiomas.validate(tr["term"], dst, lookup, a.probar, idiomas.audience_terms(con))
            print(f"  Validación: {chk['status']}: {chk['evidence']}")
            print(f"  Variantes probadas: {', '.join(chk['tried']) or 'ninguna'}")
        return
    pairs = idiomas.all_pairs(cfg, con)
    if not pairs:
        print("No hay pares. Agrega uno con: raxcs pares --agregar \"en inglés\" \"en español\"")
        return
    print("| Inglés | Español | Estado | De dónde |\n|---|---|---|---|")
    for p in pairs:
        print(f"| {p['en']} | {p['es']} | {'confirmado' if p['confirmed'] else 'sin confirmar'} | {p['source']} |")


# ---------- one video ----------

def cmd_brief(a, cfg):
    p = brief.load_project(_project_path(cfg, a.project))
    d = Path(p["_dir"])
    niche = cfg.get("niche", {}).get("description", "")
    saber = conocimiento.seccion(_kb(cfg), "brief", datetime.now(timezone.utc),
                                 "Lo que se sabe de cómo recomienda YouTube", p["video"].get("kind", "evergreen"))
    aud = audiencia.brief_lines(audiencia.leer(_db(cfg)))
    (d / "brief.md").write_text(brief.brief_markdown(p, saber) + ("\n" + "\n".join(aud) if aud else ""), encoding="utf-8")
    (d / "prompt.txt").write_text(brief.llm_prompt(p, niche, a.prompt_lang), encoding="utf-8")
    print(f"Brief en {d / 'brief.md'}; prompt para un modelo en {d / 'prompt.txt'} "
          f"(instrucciones en {'inglés' if a.prompt_lang == 'en' else 'español'}, respuesta en el idioma del video)")
    for prob in brief.check_authenticity(p):
        print("  ⚠", prob)
    if a.medir_prompts:
        if a.llm != "ollama":
            es, en = (len(brief.llm_prompt(p, niche, x)) for x in ("es", "en"))
            print(f"Prompt en español: {es:,} caracteres; en inglés: {en:,}. Son caracteres, no tokens: para contar tokens "
                  "con el modelo que usas agrega --llm ollama.")
        else:
            m = brief.measure_prompts(p, a.model, niche=niche)
            for lg, name in (("es", "español"), ("en", "inglés")):
                print(f"Prompt en {name}: {m[lg]['chars']:,} caracteres, "
                      f"{m[lg]['tokens'] if m[lg]['tokens'] is not None else 'sin dato'} tokens según Ollama ({a.model})")
            if m["es"]["tokens"] and m["en"]["tokens"]:
                diff = m["es"]["tokens"] - m["en"]["tokens"]
                print(f"Diferencia medida: {diff:+d} tokens por llamada ({diff / m['es']['tokens']:+.0%}). Tu contenido va "
                      "igual en los dos; solo cambian las instrucciones.")
    if a.llm == "ollama":
        draft = brief.draft_with_ollama(p, model=a.model, niche=niche, lang=a.prompt_lang)
        (d / "draft.md").write_text(draft["text"], encoding="utf-8")
        print(f"Borrador del modelo local en {d / 'draft.md'}. Corrígelo antes de grabar.")
        if draft["prompt_tokens"] is not None:
            print(f"Tokens según Ollama: {draft['prompt_tokens']} de entrada, "
                  f"{draft['output_tokens'] if draft['output_tokens'] is not None else 'sin dato'} de salida.")


def cmd_transcribe(a, cfg):
    segs = media.transcribe(a.media, a.model, None if a.lang == "auto" else a.lang)
    base = Path(a.out) if a.out else Path(a.media).with_suffix("")
    media.save_json(segs, base.with_name(base.name + ".segments.json"))
    base.with_name(base.name + ".srt").write_text(media.to_srt(segs), encoding="utf-8")
    base.with_name(base.name + ".txt").write_text("\n".join(s["text"] for s in segs), encoding="utf-8")
    print(f"{len(segs)} segmentos → {base}.segments.json / .srt / .txt")
    if not segs:
        print("  ⚠ No se oyó voz. Revisa el audio o el idioma (--lang)")


def cmd_cut(a, cfg):
    sil, dur = media.detect_silences(a.media, a.noise, a.min_silence)
    keep = media.keep_segments(sil, dur)
    kept = sum(b - x for x, b in keep)
    base = Path(a.media).with_suffix("")
    out_json = base.with_name(base.name + ".cuts.json")
    media.save_json({"media": Path(a.media).name, "duration": dur, "silences": sil, "keep": keep,
                     "settings": {"noise_db": a.noise, "min_silence": a.min_silence}}, out_json)
    print(f"Duración {dur:.1f}s → {kept:.1f}s sin silencios ({100 * (1 - kept / dur):.0f}% menos). Lista en {out_json}")
    if not keep:
        print("  ⚠ Todo el archivo quedó como silencio: baja --noise (p. ej. -45)")
    if a.render:
        out = base.with_name(base.name + "_cut" + (Path(a.media).suffix or ".mp4"))
        media.render_cut(a.media, keep, out)
        print(f"Video cortado en {out}")


def _side(path: str | Path, tag: str, out: str | None, suffix: str | None = None) -> Path:
    """<name>.<tag><ext> next to the input, unless --out names it. Never writes over the input."""
    src = Path(path)
    dest = Path(out) if out else src.with_name(f"{src.stem}.{tag}{suffix or src.suffix or '.mp4'}")
    if dest.resolve() == src.resolve():
        raise UserError("La salida no puede ser el mismo archivo de entrada")
    return dest


def cmd_volumen(a, cfg):
    if a.out and len(a.media) > 1:
        raise UserError("--out sirve con un solo archivo; con varios, cada uno queda como <nombre>.volumen.<ext>")
    print(f"Meta: {a.lufs:g} LUFS integrados, pico real máximo {a.tp:g} dBTP (medido por ffmpeg, filtro loudnorm)")
    for m in a.media:
        if a.solo_medir:
            r = media.measure_loudness(m, a.lufs, a.tp)
            print(f"  {Path(m).name}: {r['input_i']:.1f} LUFS, pico {r['input_tp']:.1f} dBTP, rango {r['input_lra']:.1f} LU")
            continue
        out = _side(m, "volumen", a.out)
        r = media.normalize_audio(m, out, a.lufs, a.tp)
        b, f = r["before"], r["after"]
        print(f"  {Path(m).name}: {b['input_i']:.1f} → {f['input_i']:.1f} LUFS, pico {b['input_tp']:.1f} → "
              f"{f['input_tp']:.1f} dBTP → {out}")
        if abs(f["input_i"] - a.lufs) > 1:
            print(f"    ⚠ quedó a más de 1 LU de la meta: suele pasar con audio muy corto o casi todo silencio")


def cmd_quemar(a, cfg):
    out = _side(a.video, "subs", a.out, ".mp4")
    media.burn_subtitles(a.video, a.srt, out, a.tamano)
    print(f"Video con subtítulos quemados en {out}")


def cmd_chapters(a, cfg):
    p = brief.load_project(_project_path(cfg, a.project))
    segs = media.load_segments(a.segments)
    ch = media.chapters_from_transcript(segs, p.get("sections", []))
    d = Path(p["_dir"])
    (d / "chapters.txt").write_text(media.chapters_text(ch), encoding="utf-8")
    hooks = cfg.get("shorts", {}).get("hook_words", [])
    shorts = media.shorts_candidates(segs, hook_words=hooks)
    media.save_json(shorts, d / "shorts.json")
    for c in ch:
        print(f"  {media.chapters_text([c])}   ({c['how']})")
    for e in media.validate_chapters(ch):
        print("  ⚠", e)
    unconfirmed = [c["title"] for c in ch if c["how"] == "plan, sin confirmar"]
    if unconfirmed:
        print(f"  ⚠ {len(unconfirmed)} capítulos usan el tiempo del plan porque no se oyó su palabra clave: revísalos antes de publicar")
    print(f"Capítulos en {d / 'chapters.txt'}; {len(shorts)} candidatos a Shorts en {d / 'shorts.json'}")


def cmd_shorts(a, cfg):
    p = brief.load_project(_project_path(cfg, a.project))
    d = Path(p["_dir"])
    cands = publish.load_shorts(d)
    if not cands:
        raise UserError(f"No hay {d / 'shorts.json'}: corre `raxcs chapters` primero")
    pick = a.n or list(range(1, len(cands) + 1))
    bad = [i for i in pick if not 1 <= i <= len(cands)]
    if bad:
        raise UserError(f"Hay {len(cands)} candidatos; no existe el número {bad[0]}")
    if a.quemar and not (a.render and a.segments):
        raise UserError("--quemar necesita --render y --segments: quema el .srt de cada Short en su video")
    segs = media.load_segments(a.segments) if a.segments else None
    out = d / "shorts"
    out.mkdir(exist_ok=True)
    limit = publish.LIMITS["short_max_seconds"]
    for i in pick:
        c = cands[i - 1]
        dur = c["end"] - c["start"]
        print(f"  Short {i}: {c['start']:.1f}s a {c['end']:.1f}s ({dur:.0f} s)" + (f"  ⚠ pasa de {limit} s" if dur > limit else ""))
        if segs:
            (out / f"short{i}.srt").write_text(media.to_srt(media.segments_between(segs, c["start"], c["end"])), encoding="utf-8")
        if a.render:
            media.render_short(a.media, c["start"], c["end"], out / f"short{i}.mp4")
            if a.quemar:
                media.burn_subtitles(out / f"short{i}.mp4", out / f"short{i}.srt", out / f"short{i}.subs.mp4", a.tamano)
    made = ((["subtítulos .srt"] if segs else []) + (["videos 9:16"] if a.render else [])
            + (["videos 9:16 con subtítulos quemados (.subs.mp4)"] if a.quemar else []))
    print(f"En {out}: " + (", ".join(made) if made else "nada que generar; usa --segments y/o --render"))


def cmd_resolve(a, cfg):
    from . import resolve
    p = brief.load_project(_project_path(cfg, a.project))
    segs = media.load_segments(a.segments)
    keep, cuts = None, None
    if a.cuts:
        cuts = media.load_json(a.cuts, "lista de cortes")
        if not isinstance(cuts, dict) or "keep" not in cuts:
            raise UserError(f"{a.cuts} no es una lista de cortes de `raxcs cut`")
        keep = [tuple(k) for k in cuts["keep"]]
    if a.clip:
        clip = a.clip
    elif cuts and cuts.get("media"):
        clip = cuts["media"]
    elif a.cuts:
        clip = Path(a.cuts).name.replace(".cuts.json", "") + ".mp4"
    else:
        clip = "grabacion.mp4"
    res = resolve.build(p, segs, keep, clip, a.fps)
    d = resolve.write(res["files"], Path(p["_dir"]) / "resolve")
    for w in res["avisos"]:
        print("  ⚠", w)
    print(f"Archivos para DaVinci Resolve en {d}: " + ", ".join(res["files"]) + ". Pasos en LEEME.txt")


def cmd_publish(a, cfg):
    p = brief.load_project(_project_path(cfg, a.project))
    d = Path(p["_dir"])
    ch_file = d / "chapters.txt"
    saber = conocimiento.seccion(_kb(cfg), "publish", datetime.now(timezone.utc),
                                 "Lo que se sabe antes de subir", p["video"].get("kind", "evergreen"))
    pack, errs = publish.build_pack(p, ch_file.read_text(encoding="utf-8") if ch_file.exists() else "", saber=saber)
    (d / "upload_pack.md").write_text(pack, encoding="utf-8")
    print(f"Paquete en {d / 'upload_pack.md'} (no se sube nada).")
    for e in errs:
        print("  ⚠", e)
    if errs and a.strict:
        raise UserError(f"{len(errs)} cosas por corregir antes de subir")


# ---------- numbers ----------

def cmd_dashboard(a, cfg):
    rows = analytics.load_studio_csv(a.csv)
    if not rows:
        raise UserError(f"{a.csv} no tiene filas de videos")
    data = analytics.enrich(rows)
    ref, fetched = file_ref(a.csv), now_iso()
    no_data = [k for k in analytics.ALIASES if all(r.get(k) is None for r in rows) and k not in ("video_id", "title", "published")]
    data["provenance"] = {"Fuente": "YouTube Studio, exportación CSV", "Archivo": ref,
                          "Periodo": a.period or "sin dato (pásalo con --period)", "Leído por el sistema": fetched,
                          "Columnas sin dato": ", ".join(no_data) or "ninguna"}
    record(_db(cfg), analytics.to_metrics(rows, ref, fetched, a.period))
    exps = analytics.load_experiments(a.experiments) if a.experiments else None
    if exps is not None:
        data["provenance"]["Pruebas A/B"] = file_ref(a.experiments)
    out = Path(a.out) if a.out else out_dir(cfg) / "dashboard.html"
    title = f"{cfg.get('channel', {}).get('name', 'Mi canal')}: panel del canal"
    out.write_text(analytics.render_dashboard(data, exps, title), encoding="utf-8")
    print(f"Panel en {out} ({len(rows)} videos). Ábrelo en el navegador.")


def cmd_goal(a, cfg):
    g = cfg.get("goal", {})
    target = a.target or g.get("monthly_views_target")
    if not target or target <= 0:
        raise UserError("Falta la meta: pon goal.monthly_views_target en el config o usa --target")
    hours_week = a.hours_week or g.get("hours_per_week")
    share = cfg.get("mix", {}).get("evergreen_share", 0.8)
    con = _db(cfg)
    measured = []
    v_opts = list(a.v or [])
    if a.csv:
        period = None
        if a.period:
            period = goal.parse_period(a.period)
            if not period:
                raise UserError("--period debe ser AAAA-MM-DD..AAAA-MM-DD, el rango que elegiste en Studio")
        v, n, unread = goal.v_from_studio(analytics.load_studio_csv(a.csv), period=period)
        if unread:
            print(f"  ⚠ {unread} videos sin fecha legible quedaron fuera del cálculo de v")
        if v:
            how = (f"vistas del periodo {a.period} entre su duración, videos con 90 días o más al empezar el periodo"
                   if period else "vistas de toda su vida entre su edad (exportación de toda la vida; "
                                  "si exportaste un periodo, pásalo con --period)")
            measured.append(f"v = {v:,.0f} vistas al mes por video: mediana de {n} videos tuyos ({how}; {file_ref(a.csv)})")
            v_opts = sorted(set(v_opts + [round(v)]))
        else:
            print("Tu exportación no tiene videos de más de 90 días con vistas: todavía no hay v medido.")
    hrs = [r[0] for r in con.execute(
        "SELECT SUM(value) FROM metrics WHERE metric='horas_trabajo' GROUP BY entity HAVING MAX(entity_title='terminado')")]
    per = list(a.per_month or [])
    per_measured = None
    if hrs and not hours_week:
        print("  ⚠ Hay horas registradas pero no sé cuántas horas a la semana tienes: pon goal.hours_per_week o --hours-week")
    elif hrs:
        cap, n_cap = goal.capacity(hours_week, hrs)
        measured.append(f"capacidad = {cap:.1f} videos largos al mes con {hours_week:g} h/semana "
                        f"(mediana de horas de {n_cap} {'video terminado' if n_cap == 1 else 'videos terminados'}, "
                        f"de tu registro `raxcs horas`)")
        per_measured = round(cap * share, 1)
        per = sorted(set(per + [per_measured]))
    if a.escenarios:
        v_opts = sorted(set(v_opts + g.get("scenario_views_per_video", [])))
        per = sorted(set(per + g.get("scenario_evergreen_per_month", [])))
    if any(x <= 0 for x in v_opts + per):
        raise UserError("--v y --per-month deben ser mayores que 0")
    if not v_opts or not per:
        print("No hay datos suficientes para proyectar, y el sistema no los inventa. Falta:")
        if not v_opts:
            print("  - v: exporta de YouTube Studio tus videos evergreen y corre `raxcs goal --csv archivo.csv`")
        if not per:
            print("  - ritmo: registra horas por video con `raxcs horas`, o escribe un ritmo con --per-month")
        print("Para ver escenarios hipotéticos (no datos) usa --escenarios.")
        return
    print("PROYECCIÓN, no dato. Entradas:")
    print(f"  meta: {target:,.0f} vistas al mes solo de la biblioteca evergreen ({round(share * 100)}% de lo que publicas)")
    for m_ in measured:
        print(f"  medido: {m_}")
    typed = [x for x in v_opts if not any(f"{x:,.0f}" in m_ for m_ in measured)]
    if typed:
        print(f"  supuesto: v = {', '.join(f'{x:,.0f}' for x in typed)} (escenarios que escribiste o del config, no medidos)")
    print(f"  supuesto: cada video llega a su nivel con rampa de 2 meses; crecimiento {a.growth:g}% al mes")
    print("  ritmo evergreen al mes: " + ", ".join(
        f"{p:g} ({'medido' if p == per_measured else 'supuesto'})" for p in per) + "\n")
    print(goal.table(target, per, v_opts, growth_pct=a.growth))
    record(con, [{"platform": "raxcs", "entity": "meta", "metric": "proyeccion_meta", "value": None, "kind": "projection",
                  "source": "raxcs goal", "fetched_at": now_iso(),
                  "inputs": {"target": target, "v": v_opts, "per_month": per, "growth_pct": a.growth, "measured": measured}}])


def cmd_horas(a, cfg):
    con = _db(cfg)
    if a.horas is None:
        rows = con.execute("SELECT entity, SUM(value), MAX(entity_title='terminado') FROM metrics "
                           "WHERE metric='horas_trabajo' GROUP BY entity ORDER BY entity").fetchall()
        if not rows:
            print("Todavía no hay horas registradas. Ejemplo: raxcs horas mi-video guion 1.5")
            return
        for ent, total, done in rows:
            by = con.execute("SELECT source_ref, SUM(value) FROM metrics WHERE metric='horas_trabajo' AND entity=? "
                             "GROUP BY source_ref ORDER BY source_ref", (ent,)).fetchall()
            print(f"- {ent}: {total:g} h{' (terminado)' if done else ''}  " + ", ".join(f"{s} {h:g}" for s, h in by))
        return
    if a.etapa not in STAGES:
        raise UserError(f"Etapa desconocida {a.etapa}. Usa una de: {', '.join(STAGES)}")
    if a.horas <= 0 or a.horas > 24:
        raise UserError("Las horas deben estar entre 0 y 24 por registro")
    record(con, [{"platform": "raxcs", "entity": a.project, "entity_title": "terminado" if a.terminado else "en curso",
                  "metric": "horas_trabajo", "value": a.horas, "unit": "horas", "kind": "measured",
                  "source": "registro manual (raxcs horas)", "source_ref": a.etapa, "fetched_at": now_iso()}])
    if a.terminado:
        con.execute("UPDATE metrics SET entity_title='terminado' WHERE metric='horas_trabajo' AND entity=?", (a.project,))
        con.commit()
    total = con.execute("SELECT SUM(value) FROM metrics WHERE metric='horas_trabajo' AND entity=?", (a.project,)).fetchone()[0]
    print(f"{a.horas:g} h en {a.etapa}. Total de {a.project}: {total:g} h{' (terminado)' if a.terminado else ''}")


def _kb(cfg):
    """The knowledge base: the file in [conocimiento] archivo of config.toml, or the one that ships with raxcs."""
    path = cfg.get("conocimiento", {}).get("archivo")
    return conocimiento.load(resolve_path(cfg, path) if path else None)


def cmd_conocimiento(a, cfg):
    if a.copiar:
        dest = Path(a.copiar)
        if dest.exists():
            raise UserError(f"Ya existe {dest}; no lo reemplazo")
        dest.write_text(conocimiento.DATA.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Copia en {dest}. Para que raxcs use tu copia, pon en config.toml:\n"
              f"  [conocimiento]\n  archivo = \"{dest.as_posix()}\"")
        return
    kb = _kb(cfg)
    hoy = _hoy(a) or datetime.now(timezone.utc)
    now = hoy.replace(microsecond=0).isoformat() if a.hoy else now_iso()
    con = _db(cfg)
    if a.marcar_revisado:
        n = conocimiento.marcar_revisado(con, kb, a.marcar_revisado, now, a.nota)
        print(f"{a.marcar_revisado}: leída de nuevo el {now[:10]}. "
              f"{n} cambio{'s' if n != 1 else ''} cerrado{'s' if n != 1 else ''}.")
    if a.revisar_fuentes:
        if a.guardadas:
            with open(a.guardadas, encoding="utf-8") as fh:
                pages = json.load(fh)

            def getter(url):
                if url not in pages:
                    raise LookupError("no está en el archivo guardado")
                return pages[url]
        elif a.offline:
            raise UserError("--revisar-fuentes --offline necesita --guardadas con las páginas guardadas")
        else:
            cache.enable(con, a.sin_cache)

            def getter(url):
                return cache.fetch(url, "fuentes", conocimiento.descargar)[0]
        labels = {"linea_base": "primera vez", "sin_cambios": "sin cambios", "cambio": "CAMBIÓ", "sin_dato": "sin dato"}
        print("Fuentes oficiales vigiladas:")
        for r in conocimiento.revisar_fuentes(con, kb, getter, now):
            print(f"  {r['fuente']}: {labels[r['estado']]}. {r['detalle']}")
        if not a.guardadas and cache.summary():
            print(cache.summary())
    revisadas = conocimiento.revisiones(con)
    cambios = conocimiento.pendientes(con)
    out = out_dir(cfg)
    (out / "conocimiento.md").write_text(conocimiento.to_markdown(kb, hoy, revisadas, cambios), encoding="utf-8")
    if any([a.tema, a.aplica, a.plataforma, a.tipo]):
        rows = conocimiento.filtrar(kb, a.tema, a.aplica, a.plataforma, a.tipo)
        print(f"{len(rows)} dato{'s' if len(rows) != 1 else ''}:")
        for d in rows:
            f = kb["fuentes"][d["fuente"]]
            lvl, _ = conocimiento.confianza(d, f, hoy)
            print(f"- [{lvl} · {d['transferencia']}] {d['id']}: {d['afirmacion']} ({conocimiento.cita_corta(f)})")
    elif not (a.marcar_revisado or a.revisar_fuentes):
        r = conocimiento.resumen(kb, hoy)
        plats = ", ".join(f"{k} {v}" for k, v in r["plataformas"].items())
        print(f"Base de conocimiento {kb['version']}: {len(kb['datos'])} datos de {len(kb['fuentes'])} fuentes ({plats}).")
        print("Confianza: " + " · ".join(f"{k} {r['niveles'][k]}" for k in reversed(conocimiento.NIVELES)) + ".")
    stale = conocimiento.por_revisar(kb, hoy, revisadas)
    print(f"Cambios por revisar: {len(cambios)}." + (" Léelos en output/conocimiento.md." if cambios else ""))
    print("Fuentes para leer de nuevo: " + (", ".join(f"{fid} ({d} días)" for fid, d in stale) or "ninguna") + ".")
    print(f"Todo, con fuentes y tensiones, en {out / 'conocimiento.md'}")


def cmd_platforms(a, cfg):
    from .platforms import REGISTRY
    for p in REGISTRY.values():
        print(f"- {p.name}: {p.status}. {p.notes}")


# ---------- parser ----------

# ---------- formats and series ----------

def _pool(a, cfg, now):
    """Videos for formatos/series. Explicit sources win; with none, your Studio imports and the RSS of
    sources.youtube_channels (the RSS only with internet)."""
    videos, fuentes = [], []
    explicit = bool(a.studio or a.rss or a.csv or a.channel)
    studio_files = [Path(x) for x in a.studio or []]
    if not explicit:
        studio_files = sorted((out_dir(cfg) / "studio").glob("investigacion-*.csv"))
    for f in studio_files:
        got = formatos.pool_studio(f)
        videos += got
        fuentes.append(f"Studio > Investigación: {file_ref(f)} ({len(got)} videos)")
    items = []
    for f in a.rss or []:
        items += outliers.load_rss(resolve_path(cfg, f) if not Path(f).exists() else f)
    channels = a.channel or ([] if explicit or a.offline else cfg.get("sources", {}).get("youtube_channels", []))
    if channels:
        print(f"Leyendo el RSS de {len(channels)} canales…")
        items += outliers.fetch_channels(channels)
    if items:
        scored = outliers.score(items, now=now)
        got = formatos.pool_rss(items, scored)
        videos += got
        for ref in sorted({i.get("source_ref") or "YouTube RSS" for i in items}):
            fuentes.append(f"{ref}, leído {(items[0].get('fetched_at') or '')[:10]}")
    for f in a.csv or []:
        got = formatos.pool_csv(f)
        videos += got
        fuentes.append(f"CSV: {file_ref(f)} ({len(got)} videos)")
    videos = formatos.dedupe(videos)
    if not videos:
        raise UserError("No hay videos: corre raxcs studio-import, agrega sources.youtube_channels o usa --studio, --rss o --csv")
    return videos, fuentes


def cmd_formatos(a, cfg):
    now = _hoy(a) or datetime.now(timezone.utc)
    s = formatos.settings(cfg)
    for k in ("min_canales", "min_videos", "max_comun"):
        if getattr(a, k) is not None:
            s[k] = getattr(a, k)
    videos, fuentes = _pool(a, cfg, now)
    con = _db(cfg)
    radar.ensure_schema(con)
    juez = None if a.sin_relevancia else _juez(cfg, con, now, _radar_terms(cfg))
    metodo = juez.metodo if juez else "apagada"
    todos = formatos.agrupar(videos, s, juez, now)
    vistos = audiencia.canales_que_ve(audiencia.leer(con))   # channels your audience watches (0.12)
    for f in todos:
        f["audiencia"] = sum(1 for c in f["nombres_canales"] if audiencia.norm(c) in vistos) if vistos else None
    tuyos, fuera = formatos.ordenar(todos, s)
    if a.probar:
        print(formatos.probar(a.probar, todos))
        return
    nuevos = _formatos_vistos(con, todos, now)
    out = out_dir(cfg)
    n_canales = len({v["channel"].lower() for v in videos})
    (out / "formatos.md").write_text(formatos.to_markdown(tuyos, fuera, len(videos), n_canales, fuentes, s, metodo, a.top),
                                    encoding="utf-8")
    formatos.to_csv([("tuyo", f) for f in tuyos] + [("adaptar", f) for f in fuera], out / "formatos.csv")
    print(f"{len(videos)} videos de {n_canales} canales. Formatos: {len(tuyos)} de tu nicho, {len(fuera)} de fuera para adaptar"
          f" ({nuevos} nuevos desde la última revisión).")
    for f in tuyos[:3]:
        print(f"  · {f['esqueleto']}: {f['canales']} canales, {f['videos']} videos")
    print(f"Tabla en {out / 'formatos.md'}")


def _radar_terms(cfg):
    r = cfg.get("radar", {})
    return list(dict.fromkeys([*r.get("temas", []), *r.get("temas_en", [])]))


def _formatos_vistos(con, todos, now) -> int:
    con.execute("CREATE TABLE IF NOT EXISTS formatos_vistos (esqueleto TEXT PRIMARY KEY, visto_desde TEXT, "
                "visto_hasta TEXT, canales INTEGER, videos INTEGER)")
    ts, nuevos = now.replace(microsecond=0).isoformat(), 0
    for f in todos:
        cur = con.execute("UPDATE formatos_vistos SET visto_hasta = ?, canales = ?, videos = ? WHERE esqueleto = ?",
                          (ts, f["canales"], f["videos"], f["esqueleto"]))
        if cur.rowcount == 0:
            con.execute("INSERT INTO formatos_vistos VALUES (?, ?, ?, ?, ?)", (f["esqueleto"], ts, ts, f["canales"], f["videos"]))
            nuevos += 1
    con.commit()
    return nuevos


def cmd_series(a, cfg):
    now = _hoy(a) or datetime.now(timezone.utc)
    s = formatos.settings(cfg)
    if a.min_episodios is not None:
        s["min_episodios"] = a.min_episodios
    playlists, fuentes_pl = {}, []
    for f in a.playlist_rss or []:
        name, vids = formatos.parse_playlist(Path(f).read_bytes(), Path(f).stem)
        playlists[name] = vids
        fuentes_pl.append(f"Lista de reproducción guardada: {file_ref(f)}")
    for pid in [] if a.offline else (a.playlist or []):
        try:
            name, vids = formatos.parse_playlist(ideas._get(f"https://www.youtube.com/feeds/videos.xml?playlist_id={pid}"), pid)
            playlists[name] = vids
            fuentes_pl.append(f"RSS de la lista {pid}, leído {now.date().isoformat()}")
        except Exception as exc:
            ideas.warn(f"[lista] {pid}: {exc}; sigo sin ella")
    try:
        videos, fuentes = _pool(a, cfg, now)
    except UserError:
        if not playlists:
            raise
        videos, fuentes = [], []
    ss = formatos.series(videos, s, now, playlists)
    out = out_dir(cfg)
    (out / "series.md").write_text(formatos.series_markdown(ss, s, fuentes + fuentes_pl), encoding="utf-8")
    print(f"{len(ss)} series con {s['min_episodios']} episodios o más.")
    for x in ss[:3]:
        print(f"  · {x['canal']}: {x['nombre']} ({len(x['episodios'])} episodios)")
    print(f"Tabla en {out / 'series.md'}")


# ---------- facts library ----------

def cmd_hechos(a, cfg):
    con = _db(cfg)
    hs = hechos.settings(cfg)
    carpeta = resolve_path(cfg, hs["carpeta"])
    if a.accion == "importar":
        st = hechos.importar(con, carpeta)
        print(f"Biblioteca: {st['total_fuentes']} fuentes, {st['total_pasajes']} pasajes "
              f"({st['nuevos']} nuevas, {st['cambiados']} cambiadas, {st['iguales']} sin cambios, {st['quitados']} quitadas).")
        for e in st["errores"]:
            print("  ⚠", e)
        sin_url = [x for x in hechos.lista(con) if not x["url"]]
        if sin_url:
            print(f"  ⚠ {len(sin_url)} sin dirección (no se puede citar): " + ", ".join(x["archivo"] for x in sin_url[:5])
                  + ". En notas, agrega arriba una línea: Fuente: https://...")
        if not hechos.ensure(con):
            print("  ⚠ Tu Python no trae FTS5 de SQLite: la búsqueda cuenta palabras, sin el orden BM25.")
        return
    if a.accion == "lista":
        rows = hechos.lista(con)
        if not rows:
            print(f"La biblioteca está vacía. Guarda páginas en {carpeta} y corre raxcs hechos importar.")
        for x in rows:
            lic = x["licencia"] or "licencia sin dato"
            nc = " (no comercial)" if hechos.no_comercial(x["licencia"]) else ""
            print(f"- {x['archivo']}: {x['titulo']} · {x['url'] or 'SIN DIRECCIÓN'} · {lic}{nc} · {x['pasajes']} pasajes · "
                  f"guardada {x['guardado']}")
        return
    if a.accion == "buscar":
        consulta = " ".join(a.palabras)
        res = hechos.buscar(con, consulta, a.n or hs["resultados"])
        path = out_dir(cfg) / "hechos.md"
        path.write_text(hechos.to_markdown(res, consulta), encoding="utf-8")
        if not res["resultados"]:
            n = con.execute("SELECT COUNT(*) FROM hechos_pasajes").fetchone()[0]
            print(f"Nada para «{consulta}»." + ("" if n else f" La biblioteca está vacía: guarda páginas en {carpeta} "
                                                          "y corre raxcs hechos importar."))
            return
        if res["modo"] == "alguna":
            print("Ningún pasaje tiene todas tus palabras; estos tienen alguna.")
        for r in res["resultados"]:
            print(f"[{r['id']}] {hechos.fuente_label(r)}" + (f" · {r['seccion']}" if r["seccion"] else ""))
            print("    " + hechos.marcar(hechos.recorte(r["texto"], res["palabras"])))
        print(f"Completo, con direcciones y licencias, en {path}. Para usar uno: "
              "raxcs hechos usar NÚMERO --proyecto projects/tu-video --texto \"tu frase\" --seccion \"sección\"")
        return
    if a.accion == "usar":
        if len(a.palabras) != 1 or not a.palabras[0].isdigit():
            raise UserError("Di el número del pasaje: raxcs hechos usar 12 --proyecto projects/tu-video --texto \"tu frase\"")
        if not a.proyecto:
            raise UserError("Falta --proyecto: la carpeta del video, como projects/reloj-redstone")
        r = hechos.pasaje(con, int(a.palabras[0]))
        if not a.texto:
            print(f"Pasaje {r['id']} de {hechos.fuente_label(r)}:")
            print("    " + hechos.marcar(r["texto"]))
            raise UserError("Escribe el hecho con tus palabras en --texto; raxcs no copia el texto de la página")
        out = hechos.usar(_project_path(cfg, a.proyecto), r, a.texto, a.seccion or "")
        print(f"Hecho agregado a {out['archivo']}" + (" con su fuente en [[sources]]" if out["nueva_fuente"] else "") + ".")
        for w in out["avisos"]:
            print("  ⚠", w)


# ---------- audience ----------

def cmd_audiencia(a, cfg):
    con = _db(cfg)
    if a.fecha:
        try:
            datetime.fromisoformat(a.fecha)
        except ValueError:
            raise UserError(f"--fecha debe ser una fecha AAAA-MM-DD, no '{a.fecha}'")
    bloques = [audiencia.load_export(f, a.fecha) for f in a.exportacion or []]
    if a.tarjetas:
        bloques += audiencia.load_tarjetas(a.tarjetas, a.fecha)
    if a.busquedas:
        bloques.append(audiencia.from_busquedas(research.load_audience(a.busquedas), a.fecha))
    if bloques:
        n = audiencia.guardar(con, bloques)
        print(f"Guardé {n} filas de {len(bloques)} campos: " + ", ".join(audiencia.NOMBRES.get(b["campo"], b["campo"]) for b in bloques))
    perfil = audiencia.leer(con)
    if not perfil:
        raise UserError("No hay datos de audiencia: exporta desde Studio > Analytics > Modo avanzado y usa --exportacion (capítulo 19)")
    supuestos = {k: str(v) for k, v in cfg.get("audiencia", {}).get("supuestos", {}).items()}
    for s_ in a.supuesto or []:
        if "=" not in s_:
            raise UserError(f"--supuesto va como campo=valor, por ejemplo edad=18-24, no '{s_}'")
        k, v = s_.split("=", 1)
        supuestos[k.strip()] = v.strip()
    contraste = audiencia.contrastar(supuestos, perfil)
    out = out_dir(cfg)
    (out / "audiencia.md").write_text(audiencia.to_markdown(perfil, contraste), encoding="utf-8")
    res = audiencia.resumen(perfil)
    print(res or "Sin campos medidos todavía; las tarjetas y búsquedas copiadas están en el reporte.")
    for c in contraste:
        print(f"  · supuesto {c['campo']} = {c['supuesto']}: {c['veredicto']}")
    print(f"Perfil en {out / 'audiencia.md'}")


# ---------- update ----------

def cmd_actualizar(a, cfg):
    """Brings this copy up to the newest version on GitHub: git pull, pip install, config check."""
    cands = [Path(a.carpeta)] if a.carpeta else [Path.cwd(), actualizar.installed_from(),
                                                 None if cfg.get("_example") else Path(cfg["_base"])]
    remota = actualizar.remote_version(a.remoto, a.rama)
    try:
        nueva = actualizar.es_mas_nueva(remota, __version__)
    except NotImplementedError as exc:
        raise UserError("Falta el ejercicio A: escribe es_mas_nueva() en raxcs/actualizar.py "
                        "(docs/diseno/0.11.0.md) y vuelve a correr raxcs actualizar") from exc
    print(f"Tu versión: {__version__} · en GitHub ({a.remoto}, {a.rama}): {remota}")
    if nueva:
        try:
            log = actualizar._get(actualizar.raw_url("CHANGELOG.md", a.remoto, a.rama))
            heads = actualizar.changelog_between(log, __version__, remota)
        except Exception:
            heads = []
        if heads:
            print("Lo nuevo (detalles en CHANGELOG.md):")
            for h in heads:
                print(f"  · {h}")
    else:
        print("Ya tienes la última versión.")
    root = None
    if nueva and not a.revisar:
        root = actualizar.find_clone(cands)
        print(f"Clon: {root}")
        actualizar.check_clone(root, a.remoto)
        print("git pull --ff-only …")
        out = actualizar.pull(root, a.rama)
        print(f"  {out.splitlines()[-1] if out else 'listo'}")
        if a.sin_pip:
            print("Sin pip (--sin-pip): usa python -m raxcs desde esta carpeta, o corre pip install . tú")
        else:
            target = actualizar.pip_target(actualizar.installed_extras())
            print(f"python -m pip install \"{target}\" …")
            r = subprocess.run([sys.executable, "-m", "pip", "install", target], cwd=root, capture_output=True, text=True)
            if r.returncode != 0:
                tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
                raise UserError("El código ya está al día en la carpeta, pero pip no pudo instalarlo: " + " / ".join(tail) +
                                ". En Windows suele ser raxcs.exe en uso: corre python -m raxcs actualizar desde la carpeta")
            print("  instalado")
        r = subprocess.run([sys.executable, "-m", "raxcs", "doctor"], cwd=root, capture_output=True, text=True)
        print("raxcs doctor:")
        print("\n".join("  " + ln for ln in (r.stdout or "").splitlines()[:3]))
        if r.returncode != 0:
            print("  doctor encontró problemas: corre raxcs doctor para verlos completos")
    _config_check(a, cfg, root)


def _config_check(a, cfg, root: Path | None) -> None:
    if cfg.get("_example"):
        print("Config: no tienes config.toml propio, no hay nada que comparar")
        return
    # after a pull, the new example is on disk in the clone; this process still runs the old code
    example_path = root / "raxcs" / "templates" / "config.example.toml" if root else None
    example_text = (example_path.read_text(encoding="utf-8") if example_path and example_path.is_file()
                    else template_text())
    user = {k: v for k, v in cfg.items() if not k.startswith("_")}
    falta = actualizar.missing_config(user, tomllib.loads(example_text))
    if not falta:
        print("Config: tu config.toml ya tiene todas las opciones del ejemplo")
        return
    secciones = [f for f in falta if "." not in f]
    claves = [f for f in falta if "." in f]
    print(f"Config: el ejemplo trae {len(falta)} opción(es) que tu config.toml no tiene (todas tienen un valor por defecto):")
    for f in falta:
        print(f"  · [{f}]" if "." not in f else f"  · {f}")
    if a.config_nuevo and secciones:
        path = Path(cfg["_path"])
        backup = actualizar.append_sections(path, example_text, secciones, Path(cfg["_base"]) / "privado",
                                            datetime.now().date().isoformat())
        print(f"Agregué {len(secciones)} sección(es) al final de {path.name}. Tu copia de antes: {backup}")
        if claves:
            print("Las opciones sueltas dentro de secciones que ya tienes no se agregan solas: cópialas del ejemplo si las quieres")
    elif secciones:
        print("Para agregar las secciones que faltan, con sus valores por defecto y una copia de tu archivo: raxcs actualizar --completar-config")


def _pool_args(s):
    s.add_argument("--studio", action="append", metavar="CSV", help="CSV de studio-import (por defecto, todos los de output/studio)")
    s.add_argument("--rss", action="append", metavar="ARCHIVO", help="RSS de un canal guardado")
    s.add_argument("--channel", action="append", help="canal (@handle o UC…) para leer su RSS")
    s.add_argument("--csv", action="append", metavar="ARCHIVO", help="tu CSV: title, channel y opcionales views, published, url, veces")
    s.add_argument("--offline", action="store_true", help="sin internet: no lee el RSS de sources.youtube_channels")
    s.add_argument("--hoy", help="calcula edades como si hoy fuera esta fecha (AAAA-MM-DD)")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="raxcs", description="Sistema de contenido local y gratis para creadores que programan")
    ap.add_argument("--config", help="ruta a config.toml (por defecto: ./config.toml)")
    ap.add_argument("--version", action="version", version=f"raxcs {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="comando")

    s = sub.add_parser("init", help="crea config.toml y un proyecto de ejemplo en una carpeta")
    s.add_argument("dir", nargs="?", default=".")
    s.add_argument("--force", action="store_true", help="reemplaza un config.toml existente")
    s.set_defaults(fn=cmd_init, needs_config=False)

    s = sub.add_parser("new", help="crea projects/<nombre>/project.toml desde el ejemplo")
    s.add_argument("name")
    s.add_argument("--title", help="título de trabajo del video")
    s.set_defaults(fn=cmd_new)

    s = sub.add_parser("doctor", help="revisa Python, config, base de datos y herramientas opcionales")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("ideas", help="junta y ordena ideas según la mezcla evergreen/tendencia")
    s.add_argument("--csv", nargs="*", help="CSV extra: title,url,engagement[,competition,kind,published,metric]")
    s.add_argument("--offline", action="store_true", help="solo CSV, sin internet")
    s.add_argument("--top", type=int, default=25)
    s.add_argument("--out", help="archivo de salida (por defecto output/ideas.md)")
    s.set_defaults(fn=cmd_ideas)

    s = sub.add_parser("topics", help="¿demanda estable o pico? series de Wikipedia por tema")
    s.add_argument("--series", help="JSON {tema: [vistas diarias]} para trabajar sin internet")
    s.add_argument("--offline", action="store_true", help="solo los temas de --series, sin consultar Wikipedia")
    s.add_argument("--sin-cache", action="store_true", help="descarga todo de nuevo en lugar de reusar la caché")
    s.set_defaults(fn=cmd_topics)

    def outlier_args(s):
        s.add_argument("--channel", nargs="*", help="@handles o ids UC... (por defecto sources.youtube_channels)")
        s.add_argument("--rss", nargs="*", help="feeds RSS guardados (videos.xml); el nombre del archivo es el canal")
        s.add_argument("--subs", help="CSV canal,suscriptores[,fecha] para la medida por suscriptores")
        s.add_argument("--min-x", type=float, default=3.0, help="veces desde las que un video cuenta como atípico")
        s.add_argument("--min-views", type=float, default=5000, help="vistas mínimas para contar como atípico")
        s.add_argument("--min-age", type=float, default=7, help="días mínimos para comparar con la mediana")
        s.add_argument("--evergreen-dias", type=float, default=90, help="desde cuántos días un video va a la tabla evergreen")
        s.add_argument("--biblioteca", type=int, default=200, help="videos por canal que lee la API (con la clave)")
        s.add_argument("--orden", choices=["mediana", "suscriptores"], default="mediana")
        s.add_argument("--top", type=int, default=20, help="filas por tabla")
        s.add_argument("--hoy", help="calcula edades como si hoy fuera esta fecha (AAAA-MM-DD)")
        s.add_argument("--offline", action="store_true", help="solo archivos, sin internet")

    s = sub.add_parser("outliers", help="videos muy por encima de lo normal de su canal: recientes y evergreen")
    outlier_args(s)
    s.set_defaults(fn=cmd_outliers)

    s = sub.add_parser("evergreen", help="criterios de evergreen, revisión de cada video y tu mezcla real")
    outlier_args(s)
    s.add_argument("--titulos", help="CSV con columna title: ideas sin datos, revisadas solo por el tipo")
    s.add_argument("--tema", nargs="*", help="temas para los criterios del tema (por defecto research.terms o [topics])")
    s.add_argument("--series", help="JSON {tema: [vistas diarias]} para el interés, sin Wikipedia")
    s.add_argument("--busqueda", help="JSON de oferta guardado por raxcs investigar")
    s.set_defaults(fn=cmd_evergreen, top=200, evergreen_dias=None)

    s = sub.add_parser("studio-import", help="guarda lo copiado de Studio > Investigación en un CSV local con fecha")
    s.add_argument("archivo", help="archivo .txt con lo que copiaste, o - para pegarlo por la entrada estándar")
    s.add_argument("--fecha", help="día en que copiaste la página (AAAA-MM-DD); por defecto hoy")
    s.add_argument("--top", type=int, default=10, help="filas por tabla en el resumen")
    s.set_defaults(fn=cmd_studio_import)

    s = sub.add_parser("investigar", help="página local tipo Investigación: atípicos, búsquedas, vacíos y tu audiencia")
    outlier_args(s)
    s.add_argument("--tema", nargs="*", help="términos a investigar (por defecto research.terms o [topics])")
    s.add_argument("--sugerencias", help="JSON {término: [sugerencias]} en lugar de leer el autocompletar")
    s.add_argument("--expandir", action="store_true", help="también «término a», «término b»… en el autocompletar")
    s.add_argument("--series", help="JSON {tema: [vistas diarias]} para el interés, sin Wikipedia")
    s.add_argument("--busqueda", help="JSON de oferta guardado, en lugar de la API")
    s.add_argument("--dias", type=float, default=90, help="ventana de los videos recientes en Vacíos")
    s.add_argument("--min-rompen", type=int, default=3, help="videos que rompen para marcar una señal")
    s.add_argument("--audiencia", help="CSV busqueda[,volumen,vacio,fecha] copiado de Studio")
    s.add_argument("--idiomas", nargs="+", choices=["es", "en"], help="es en = investiga en los dos idiomas y "
                   "compara los mercados (por defecto [idiomas] investigar o research.lang)")
    s.add_argument("--tema-en", nargs="*", help="términos en inglés, se traducen al español y se validan")
    s.add_argument("--sin-cache", action="store_true", help="descarga todo de nuevo en lugar de reusar la caché")
    s.set_defaults(fn=cmd_investigar)

    s = sub.add_parser("radar", help="radar de tendencias: qué empieza a moverse en tu nicho, en varias fuentes a la vez")
    s.add_argument("--fuentes", nargs="+", choices=list(radar.FAMILIAS), help="fuentes a leer (por defecto radar.fuentes)")
    s.add_argument("--tema", nargs="+", help="términos en español (por defecto radar.temas)")
    s.add_argument("--tema-en", nargs="*", help="términos en inglés (por defecto radar.temas_en o tus pares)")
    s.add_argument("--horas", type=float, help="ventana en horas (por defecto radar.ventana_horas, 48)")
    s.add_argument("--channel", nargs="+", help="canales a vigilar (por defecto sources.youtube_channels)")
    s.add_argument("--rss", nargs="+", help="feeds RSS de YouTube guardados (videos.xml)")
    s.add_argument("--guardado", nargs="+", help="elementos guardados (output/radar-items.json o un archivo de práctica)")
    s.add_argument("--series", help="JSON {tema: [vistas diarias]} para el pico de Wikipedia sin internet")
    s.add_argument("--offline", action="store_true", help="no lee internet: solo --guardado, --rss y --series")
    s.add_argument("--hoy", help="fecha y hora de la revisión, AAAA-MM-DD o AAAA-MM-DDTHH:MM (UTC), para practicar")
    s.add_argument("--top", type=int, default=5, help="cuántos elementos por lista en el resumen")
    s.add_argument("--sin-cache", action="store_true", help="descarga todo de nuevo")
    s.add_argument("--programar", action="store_true", help="muestra la línea para correrlo solo cada pocas horas (no programa nada)")
    s.add_argument("--cada", type=int, help="con --programar: cada cuántas horas (por defecto radar.cada_horas, 4)")
    s.add_argument("--sin-relevancia", action="store_true", help="cuenta todo, sin el puntaje de relevancia para tu nicho")
    s.add_argument("--marcar", nargs=2, action="append", metavar=("URL", "si|no"),
                   help="marca un elemento como de tu nicho (si) o no (no); el radar aprende de tus marcas")
    s.add_argument("--probar", nargs="+", help="muestra el puntaje de relevancia de uno o más títulos, sin revisar nada")
    s.add_argument("--umbral", type=float, help="otro umbral de relevancia para esta vez (por defecto radar.relevancia.umbral)")
    s.add_argument("--calibrar", type=int, nargs="?", const=7, metavar="DIAS",
                   help="cuántos elementos contarían con cada umbral, con lo leído en los últimos DIAS días (7)")
    s.set_defaults(fn=cmd_radar)

    s = sub.add_parser("pares", help="pares de términos inglés-español: lista, agrega, importa de tu audiencia o prueba")
    s.add_argument("--agregar", nargs=2, metavar=("INGLES", "ESPANOL"), help="guarda un par confirmado por ti")
    s.add_argument("--quitar", nargs=2, metavar=("INGLES", "ESPANOL"), help="borra un par guardado")
    s.add_argument("--importar", metavar="CSV", help="búsquedas de tu audiencia (columna busqueda) como pares")
    s.add_argument("--probar", metavar="TERMINO", help="traduce un término, dice cómo y lo valida en el autocompletar")
    s.add_argument("--de", choices=["es", "en"], default="en", help="idioma del término de --probar (por defecto en)")
    s.add_argument("--offline", action="store_true", help="sin internet: solo tus pares y la traducción automática")
    s.add_argument("--sin-cache", action="store_true", help="descarga todo de nuevo en lugar de reusar la caché")
    s.set_defaults(fn=cmd_pares)

    s = sub.add_parser("brief", help="brief y prompt de guion desde project.toml")
    s.add_argument("project", help="ruta al project.toml, su carpeta o el nombre en projects/")
    s.add_argument("--llm", choices=["none", "ollama"], default="none")
    s.add_argument("--model", default="llama3.1:8b")
    s.add_argument("--prompt-lang", choices=["en", "es"], default="en",
                   help="idioma de las instrucciones del prompt; la respuesta sale en el idioma del video")
    s.add_argument("--medir-prompts", action="store_true",
                   help="compara el prompt en español y en inglés: caracteres, y tokens si usas --llm ollama")
    s.set_defaults(fn=cmd_brief)

    s = sub.add_parser("transcribe", help="transcripción + .srt con faster-whisper")
    s.add_argument("media")
    s.add_argument("--model", default="small")
    s.add_argument("--lang", default="es", help="es, en, … o auto para que Whisper detecte el idioma")
    s.add_argument("--out", help="ruta base de salida, sin extensión")
    s.set_defaults(fn=cmd_transcribe)

    s = sub.add_parser("cut", help="detecta silencios y arma la lista de cortes")
    s.add_argument("media")
    s.add_argument("--noise", type=int, default=-35, help="dB bajo los que cuenta como silencio")
    s.add_argument("--min-silence", type=float, default=0.6)
    s.add_argument("--render", action="store_true", help="además genera el archivo cortado")
    s.set_defaults(fn=cmd_cut)

    s = sub.add_parser("chapters", help="capítulos y candidatos a Shorts desde la transcripción")
    s.add_argument("project")
    s.add_argument("segments")
    s.set_defaults(fn=cmd_chapters)

    s = sub.add_parser("shorts", help="subtítulos y render vertical 9:16 de los candidatos a Shorts")
    s.add_argument("project")
    s.add_argument("media", nargs="?", help="la grabación original (necesaria con --render)")
    s.add_argument("--n", type=int, nargs="*", help="números de los candidatos (por defecto todos)")
    s.add_argument("--segments", help="<grabación>.segments.json para el .srt de cada Short")
    s.add_argument("--render", action="store_true", help="renderiza cada Short a 1080x1920 con ffmpeg")
    s.add_argument("--quemar", action="store_true", help="con --render y --segments: también shortN.subs.mp4 con el texto en la imagen")
    s.add_argument("--tamano", type=int, help="tamaño de letra de los subtítulos quemados (por defecto 11 en vertical)")
    s.set_defaults(fn=cmd_shorts)

    s = sub.add_parser("volumen", help="deja el audio a un volumen parejo (loudnorm de ffmpeg, dos pasadas)")
    s.add_argument("media", nargs="+", help="uno o varios archivos de audio o video")
    s.add_argument("--lufs", type=float, default=-14.0, help="volumen integrado meta en LUFS (por defecto -14)")
    s.add_argument("--tp", type=float, default=-1.5, help="pico real máximo en dBTP (por defecto -1.5)")
    s.add_argument("--out", help="archivo de salida (solo con un archivo de entrada)")
    s.add_argument("--solo-medir", action="store_true", help="mide y no escribe nada")
    s.set_defaults(fn=cmd_volumen)

    s = sub.add_parser("quemar", help="dibuja un .srt dentro de la imagen del video con ffmpeg")
    s.add_argument("video")
    s.add_argument("srt")
    s.add_argument("--out", help="archivo de salida; por defecto <video>.subs.mp4")
    s.add_argument("--tamano", type=int, help="tamaño de letra (por defecto 16 horizontal, 11 vertical)")
    s.set_defaults(fn=cmd_quemar)

    s = sub.add_parser("resolve", help="EDL de cortes, marcadores y subtítulos para DaVinci Resolve")
    s.add_argument("project")
    s.add_argument("segments", help="<grabación>.segments.json de raxcs transcribe")
    s.add_argument("--cuts", help="<grabación>.cuts.json de raxcs cut")
    s.add_argument("--clip", help="nombre exacto del archivo de la grabación en el Media Pool")
    s.add_argument("--fps", type=int, default=30, choices=[24, 25, 30, 50, 60])
    s.set_defaults(fn=cmd_resolve)

    s = sub.add_parser("publish", help="paquete de subida revisado, con Shorts (no sube nada)")
    s.add_argument("project")
    s.add_argument("--strict", action="store_true", help="termina con error si hay algo por corregir")
    s.set_defaults(fn=cmd_publish)

    s = sub.add_parser("dashboard", help="panel HTML desde el CSV de YouTube Studio")
    s.add_argument("csv")
    s.add_argument("--experiments", help="CSV de pruebas A/B: video,variant,watch_time_share[,note]")
    s.add_argument("--period", help="rango de fechas de la exportación, p. ej. 2026-11-01..2026-11-30")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_dashboard)

    s = sub.add_parser("goal", help="cuántos videos evergreen y cuántos meses para la meta de vistas")
    s.add_argument("--target", type=float, help="vistas al mes (por defecto goal.monthly_views_target)")
    s.add_argument("--per-month", type=float, nargs="*", help="videos evergreen al mes")
    s.add_argument("--v", type=float, nargs="*", help="vistas al mes por video ya maduro")
    s.add_argument("--growth", type=float, default=0.0, help="%% al mes que sube cada video nuevo")
    s.add_argument("--csv", help="CSV de Studio para medir tu v real")
    s.add_argument("--period", help="rango de fechas de esa exportación, p. ej. 2026-11-01..2026-11-30")
    s.add_argument("--hours-week", type=float, help="horas a la semana (por defecto goal.hours_per_week)")
    s.add_argument("--escenarios", action="store_true", help="añade los escenarios hipotéticos del config")
    s.set_defaults(fn=cmd_goal)

    s = sub.add_parser("horas", help="registra horas reales por video; sin argumentos muestra el resumen")
    s.add_argument("project", nargs="?")
    s.add_argument("etapa", nargs="?", help=", ".join(STAGES))
    s.add_argument("horas", nargs="?", type=float)
    s.add_argument("--terminado", action="store_true", help="marca el video como terminado")
    s.set_defaults(fn=cmd_horas)

    s = sub.add_parser("conocimiento", help="lo que se sabe de cómo recomienda YouTube, con fuente, fecha y confianza")
    s.add_argument("--tema", help="busca un texto en los datos (sin importar tildes)")
    s.add_argument("--aplica", choices=list(conocimiento.USOS), help="solo los datos que usa ese comando")
    s.add_argument("--plataforma", help="youtube, tiktok, netflix…")
    s.add_argument("--tipo", choices=list(conocimiento.TIPOS), help="oficial, investigación de YouTube o estudio")
    s.add_argument("--revisar-fuentes", action="store_true",
                   help="compara las páginas oficiales y el blog con la copia anterior y marca lo nuevo para revisar")
    s.add_argument("--marcar-revisado", metavar="FUENTE", help="anota que leíste esa fuente hoy y cierra sus cambios")
    s.add_argument("--nota", help="con --marcar-revisado: qué cambiaste en la base, o por qué nada")
    s.add_argument("--guardadas", help="JSON {url: contenido} para revisar sin internet")
    s.add_argument("--offline", action="store_true", help="sin internet (necesita --guardadas para revisar fuentes)")
    s.add_argument("--sin-cache", action="store_true", help="descarga las fuentes de nuevo aunque se leyeran hoy")
    s.add_argument("--copiar", metavar="ARCHIVO", help="copia la base a un archivo tuyo para editarla")
    s.add_argument("--hoy", help="calcula edades como si hoy fuera esta fecha (AAAA-MM-DD)")
    s.set_defaults(fn=cmd_conocimiento)

    s = sub.add_parser("formatos", help="formatos de título que funcionan en varios canales, no en uno solo")
    _pool_args(s)
    s.add_argument("--min-canales", type=int, help="canales distintos para ser formato (por defecto 3)")
    s.add_argument("--min-videos", type=int, help="videos para ser formato (por defecto 3)")
    s.add_argument("--max-comun", type=float, help="parte de los títulos desde la que una frase es del tema, no un formato (por defecto 0.4)")
    s.add_argument("--probar", metavar="TÍTULO", help="muestra el esqueleto de un título y en qué formato cae")
    s.add_argument("--sin-relevancia", action="store_true", help="no mide el encaje con tu nicho")
    s.add_argument("--top", type=int, default=15, help="formatos por lista")
    s.set_defaults(fn=cmd_formatos)

    s = sub.add_parser("series", help="series de videos de un canal: títulos numerados o listas de reproducción")
    _pool_args(s)
    s.add_argument("--playlist", action="append", metavar="ID", help="id de una lista de reproducción (lee su RSS)")
    s.add_argument("--playlist-rss", action="append", metavar="ARCHIVO", help="RSS de una lista guardado, sin internet")
    s.add_argument("--min-episodios", type=int, help="episodios para ser serie (por defecto 3)")
    s.set_defaults(fn=cmd_series)

    s = sub.add_parser("audiencia", help="perfil de tu audiencia con lo que midió Studio, y tus supuestos contra los datos")
    s.add_argument("--exportacion", action="append", metavar="CSV", help="CSV de Studio > Analytics > Modo avanzado (país, edad, género, dispositivo…)")
    s.add_argument("--tarjetas", metavar="CSV", help="tarjetas de la pestaña Audiencia copiadas a mano: tarjeta, elemento[, valor, fecha]")
    s.add_argument("--busquedas", metavar="CSV", help="búsquedas de tus espectadores de Studio > Investigación (como en investigar --audiencia)")
    s.add_argument("--supuesto", action="append", metavar="CAMPO=VALOR", help="tu suposición, por ejemplo edad=18-24; se compara con lo medido")
    s.add_argument("--fecha", help="fecha de los datos (AAAA-MM-DD); por defecto, la del archivo")
    s.set_defaults(fn=cmd_audiencia)

    s = sub.add_parser("hechos", help="biblioteca de hechos: páginas que guardaste en tu PC, búsqueda y hechos para un video")
    s.add_argument("accion", choices=["importar", "buscar", "usar", "lista"],
                   help="importar la carpeta de fuentes; buscar palabras; usar un pasaje en un video; lista de fuentes")
    s.add_argument("palabras", nargs="*", help="para buscar: las palabras; para usar: el número del pasaje")
    s.add_argument("--proyecto", help="para usar: la carpeta del video (projects/...)")
    s.add_argument("--texto", help="para usar: el hecho con tus palabras")
    s.add_argument("--seccion", help="para usar: el título de la sección del guion donde va")
    s.add_argument("-n", type=int, help="pasajes que muestra buscar (por defecto hechos.resultados, 8)")
    s.set_defaults(fn=cmd_hechos)

    s = sub.add_parser("actualizar", help="trae la versión nueva de GitHub: git pull, pip install y revisa tu config")
    s.add_argument("--revisar", action="store_true", help="solo compara versiones y tu config; no cambia nada")
    s.add_argument("--completar-config", dest="config_nuevo", action="store_true",
                   help="agrega al final de tu config.toml las secciones nuevas del ejemplo, con una copia antes")
    s.add_argument("--remoto", default=actualizar.REPO, help=f"repositorio de GitHub (por defecto {actualizar.REPO})")
    s.add_argument("--rama", default=actualizar.BRANCH, help=f"rama (por defecto {actualizar.BRANCH})")
    s.add_argument("--carpeta", help="carpeta del clon (por defecto la busca: donde estás, donde corriste pip install . y la de tu config)")
    s.add_argument("--sin-pip", action="store_true", help="solo git pull; no reinstala el comando")
    s.set_defaults(fn=cmd_actualizar)

    s = sub.add_parser("platforms", help="plataformas disponibles y su estado")
    s.set_defaults(fn=cmd_platforms)
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    try:
        if a.cmd == "horas" and (a.project is None) != (a.horas is None):
            raise UserError("Uso: raxcs horas <video> <etapa> <horas> [--terminado], o raxcs horas solo para el resumen")
        if a.cmd == "shorts" and a.render and not a.media:
            raise UserError("--render necesita la grabación: raxcs shorts <proyecto> <grabación> --render")
        cfg = load_config(a.config) if getattr(a, "needs_config", True) else {}
        if cfg and a.cmd not in ("doctor", "actualizar"):
            problems = validate_config(cfg)
            if problems:
                raise UserError(f"Revisa {cfg['_path']}: " + "; ".join(problems))
        a.fn(a, cfg)
    except UserError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nCancelado.", file=sys.stderr)
        return 130
    finally:
        while _OPEN:
            _OPEN.pop().close()
    return 0


def entry() -> None:
    """Console script for `pip install`: exits with main()'s code."""
    sys.exit(main())


if __name__ == "__main__":
    entry()
