"""Videos far above normal ("outliers"), from public YouTube RSS feeds. Two measures:

    x_mediana      = views of the video / median views of the OTHER videos of its channel
    x_suscriptores = views of the video / subscribers of its channel

x_mediana says which topic broke that channel's usual level. Only videos at least `min_age` days old
are scored and used as peers, because views keep growing for weeks, and a channel needs `min_peers`
comparable videos. Young videos are compared with older peers, so they are under-rated, never
over-rated.

Two tables, for the 80/20 mix:
  reciente   younger than `evergreen_days`: compared with every peer of at least `min_age` days.
  evergreen  `evergreen_days` or older: compared only with peers that are also that old, so an old
             video is not flattered by young peers that have had less time. "Vistas por día ahora"
             comes from the snapshots of earlier runs: it says whether the video keeps adding views
             (sin dato until the second run).

The RSS feed lists only the latest ~15 videos of a channel, so it rarely has enough old videos for
the evergreen table. With a free YouTube Data API key in the environment variable YOUTUBE_API_KEY,
the channel's uploads playlist is read instead (up to `library` videos; about 1 quota unit per 50).

x_suscriptores says which topic reached people who don't follow the channel. The RSS feed has no
subscriber count: it comes from a CSV you fill in (--subs) or from the YouTube Data API when the
environment variable YOUTUBE_API_KEY holds a free key. The API rounds counts to 3 significant
figures, and channels that hide their count give "sin dato". Small channels inflate this ratio
(300 subscribers and 6,000 views is already 20x), so a video needs `min_views` to be flagged.

A value that cannot be computed is None with a reason ("sin dato ..."), never a guess.
"""
from __future__ import annotations

import csv
import json
import os
import statistics
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from .db import file_ref, now_iso
from .errors import UserError
from .ideas import ATOM, _get, age_days, parse_youtube_rss, resolve_channel_id, warn

API_KEY_ENV = "YOUTUBE_API_KEY"


# ---------- reading ----------

def parse_feed(xml_bytes: bytes, label: str) -> tuple[str | None, list[dict]]:
    """The channel id (UC...) from the feed header, and its videos."""
    root = ET.fromstring(xml_bytes)
    cid = root.findtext("yt:channelId", None, ATOM)
    if cid and not cid.startswith("UC"):
        cid = "UC" + cid
    items = parse_youtube_rss(xml_bytes, label)
    for it in items:
        it["channel"], it["channel_id"] = label, cid
    return cid, items


def load_rss(path: str | Path) -> list[dict]:
    """A saved RSS feed (videos.xml). The channel label is the file name without extension."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo RSS {p}")
    try:
        _, items = parse_feed(p.read_bytes(), p.stem)
    except ET.ParseError as exc:
        raise UserError(f"{p.name} no es un RSS de YouTube ({exc})") from exc
    fetched = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
    ref = file_ref(p)
    for it in items:
        it["fetched_at"], it["source_ref"] = fetched, ref
    return items


def fetch_channels(channels: list[str]) -> list[dict]:
    items = []
    for ch in channels:
        try:
            cid = resolve_channel_id(ch)
            if not cid:
                warn(f"[youtube] no pude resolver el canal {ch}; revisa que exista")
                continue
            _, got = parse_feed(_get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"), ch)
            items += got
        except Exception as exc:  # network errors should not stop the run
            warn(f"[youtube] {ch}: {exc}; sigo sin este canal")
    return items


def load_subs(path: str | Path) -> dict[str, dict]:
    """CSV canal,suscriptores[,fecha]. `canal` is the label you use (@handle or file name) or the UC id.
    Without fecha, the date is the file's modified date."""
    p = Path(path)
    if not p.is_file():
        raise UserError(f"No existe el archivo de suscriptores {p}")
    mtime = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
    ref = file_ref(p)
    out = {}
    with open(p, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or not {"canal", "suscriptores"} <= {f.strip() for f in reader.fieldnames}:
            raise UserError(f"{p.name} necesita las columnas canal,suscriptores (y opcional fecha)")
        for n, row in enumerate(reader, start=2):
            row = {k.strip(): (v or "").strip() for k, v in row.items() if k}
            raw = row["suscriptores"].replace(",", "").replace(" ", "")
            if not raw:
                continue
            try:
                subs = float(raw)
            except ValueError:
                raise UserError(f"{p.name}, línea {n}: '{row['suscriptores']}' no es un número de suscriptores")
            out[row["canal"]] = {"subs": subs, "source": f"manual: {ref}", "fetched_at": row.get("fecha") or mtime}
    return out


def fetch_subs_api(channel_ids: list[str], key: str) -> dict[str, dict]:
    """YouTube Data API channels.list (1 quota unit per call of up to 50 channels)."""
    out = {}
    ids = sorted({c for c in channel_ids if c})
    for i in range(0, len(ids), 50):
        url = "https://www.googleapis.com/youtube/v3/channels?" + urllib.parse.urlencode(
            {"part": "statistics", "id": ",".join(ids[i:i + 50]), "key": key})
        try:
            data = json.loads(_get(url))
        except Exception as exc:
            warn(f"[youtube api] {exc.__class__.__name__}; sigo sin suscriptores de la API")
            continue
        for ch in data.get("items", []):
            st = ch.get("statistics", {})
            if st.get("hiddenSubscriberCount") or st.get("subscriberCount") is None:
                continue
            out[ch["id"]] = {"subs": float(st["subscriberCount"]), "fetched_at": now_iso(),
                             "source": "YouTube Data API channels.list (redondeado a 3 cifras)"}
    return out


def fetch_library(channel: str, key: str, limit: int = 200) -> tuple[list[dict], dict | None]:
    """A channel's uploads (newest first, up to `limit`) with views, plus its subscriber count.
    Quota: channels.list 1 + playlistItems.list 1 per 50 + videos.list 1 per 50."""
    cid = resolve_channel_id(channel)
    if not cid:
        raise UserError(f"No pude resolver el canal {channel}")
    api = "https://www.googleapis.com/youtube/v3/"

    def call(endpoint, **params):
        return json.loads(_get(api + endpoint + "?" + urllib.parse.urlencode({**params, "key": key})))

    ch = (call("channels", part="contentDetails,statistics", id=cid).get("items") or [None])[0]
    if not ch:
        raise UserError(f"La API no encontró el canal {channel}")
    read_at = now_iso()
    st = ch.get("statistics", {})
    sub = None if st.get("hiddenSubscriberCount") or st.get("subscriberCount") is None else {
        "subs": float(st["subscriberCount"]), "fetched_at": read_at,
        "source": "YouTube Data API channels.list (redondeado a 3 cifras)"}
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while len(ids) < limit:
        page = call("playlistItems", part="contentDetails", playlistId=uploads, maxResults=50,
                    **({"pageToken": token} if token else {}))
        ids += [it["contentDetails"]["videoId"] for it in page.get("items", [])]
        token = page.get("nextPageToken")
        if not token:
            break
    items = []
    for i in range(0, len(ids[:limit]), 50):
        for v in call("videos", part="snippet,statistics", id=",".join(ids[i:i + 50])).get("items", []):
            views = v.get("statistics", {}).get("viewCount")
            items.append({"source": f"youtube:{channel}", "channel": channel, "channel_id": cid,
                          "title": v["snippet"]["title"], "url": f"https://www.youtube.com/watch?v={v['id']}",
                          "published": v["snippet"].get("publishedAt"),
                          "engagement": float(views) if views is not None else None, "metric": "vistas",
                          "fetched_at": read_at, "source_ref": "YouTube Data API videos.list"})
    return items, sub


# ---------- math ----------

def score(items: list[dict], subs: dict[str, dict] | None = None, now: datetime | None = None,
          min_age: float = 7, min_peers: int = 5, evergreen_days: float = 90,
          velocity: dict[str, float] | None = None) -> list[dict]:
    """One row per video with x_median and x_subs (None plus a reason when not computable)."""
    now = now or datetime.now(timezone.utc)
    subs, velocity = subs or {}, velocity or {}
    by_channel: dict[str, list[dict]] = {}
    for it in items:
        by_channel.setdefault(it.get("channel") or it["source"].split(":", 1)[-1], []).append(it)
    rows = []
    for channel, vids in by_channel.items():
        ages = {id(v): age_days(v.get("published"), now) for v in vids}
        sub = subs.get(channel) or subs.get(vids[0].get("channel_id") or "")
        for v in vids:
            views, age = v.get("engagement"), ages[id(v)]
            kind = None if age is None else ("evergreen" if age >= evergreen_days else "reciente")
            floor = evergreen_days if kind == "evergreen" else min_age
            peers = [p["engagement"] for p in vids if p is not v and p.get("engagement") is not None
                     and (ages[id(p)] or 0) >= floor]
            row = {"channel": channel, "title": v["title"], "url": v.get("url"), "published": v.get("published"),
                   "kind": kind, "views": views, "peers": len(peers), "median": None, "x_median": None,
                   "why_median": None, "subs": sub["subs"] if sub else None,
                   "subs_source": sub["source"] if sub else None, "subs_at": sub["fetched_at"] if sub else None,
                   "x_subs": None, "why_subs": None, "per_day_now": velocity.get(v.get("url") or ""),
                   "source_ref": v.get("source_ref"), "fetched_at": v.get("fetched_at")}
            if views is None:
                row["why_median"] = row["why_subs"] = "sin dato (el RSS no trae sus vistas)"
            else:
                if age is None:
                    row["why_median"] = "sin dato (el RSS no trae su fecha)"
                elif age < min_age:
                    row["why_median"] = f"sin dato (tiene {age:.0f} días; hacen falta {min_age:g})"
                elif len(peers) < min_peers:
                    what = f"de {evergreen_days:g} días o más " if kind == "evergreen" else ""
                    row["why_median"] = f"sin dato ({len(peers)} videos {what}para comparar; hacen falta {min_peers})"
                else:
                    row["median"] = statistics.median(peers)
                    if row["median"] > 0:
                        row["x_median"] = round(views / row["median"], 1)
                    else:
                        row["why_median"] = "sin dato (la mediana del canal es 0)"
                if not sub:
                    row["why_subs"] = "sin dato (faltan los suscriptores)"
                elif sub["subs"] <= 0:
                    row["why_subs"] = "sin dato (el canal tiene 0 suscriptores)"
                else:
                    row["x_subs"] = round(views / sub["subs"], 1)
            rows.append(row)
    return rows


def per_day_now(snaps: list[tuple[float, float]], min_gap: float = 1.0) -> float | None:
    """Views per day between the latest snapshot and the latest one at least `min_gap` days before it.
    snaps: (julian day, views), oldest first. None with no such pair (first run, or same-day runs)."""
    if len(snaps) < 2:
        return None
    t2, v2 = snaps[-1]
    for t1, v1 in reversed(snaps[:-1]):
        if t2 - t1 >= min_gap:
            return max(0.0, (v2 - v1) / (t2 - t1))
    return None


def flagged(row: dict, min_x: float, min_views: float) -> bool:
    return (row["views"] or 0) >= min_views and any(
        x is not None and x >= min_x for x in (row["x_median"], row["x_subs"]))


def sort_rows(rows: list[dict], by: str) -> list[dict]:
    key = "x_subs" if by == "suscriptores" else "x_median"
    other = "x_median" if key == "x_subs" else "x_subs"
    return sorted(rows, key=lambda r: (r[key] is not None, r[key] or 0, r[other] or 0), reverse=True)


# ---------- output ----------

def _x(value, why, hot):
    if value is None:
        return why
    return f"**{value:g}x**" if hot else f"{value:g}x"


def _n(v):
    return f"{v:,.0f}" if v is not None else "sin dato"


TITLES = {"reciente": "Atípicos recientes", "evergreen": "Atípicos evergreen"}


def _table(rows: list[dict], kind: str, min_x: float, min_views: float, top: int) -> list[str]:
    head = "| Veces la mediana | Veces los suscriptores | Video | Canal | Vistas | Mediana del canal | Suscriptores | Publicado |"
    if kind == "evergreen":
        head += " Vistas por día ahora |"
    lines = [head, "|" + "---|" * (head.count("|") - 1)]
    for r in rows[:top]:
        hot = (r["views"] or 0) >= min_views
        line = (f"| {_x(r['x_median'], r['why_median'], hot and (r['x_median'] or 0) >= min_x)} "
                f"| {_x(r['x_subs'], r['why_subs'], hot and (r['x_subs'] or 0) >= min_x)} "
                f"| {r['title'].replace('|', '/')} | {r['channel']} | {_n(r['views'])} | {_n(r['median'])} "
                f"| {_n(r['subs'])} | {(r['published'] or '')[:10] or 'sin dato'} |")
        if kind == "evergreen":
            line += (f" {r['per_day_now']:,.0f} |" if r["per_day_now"] is not None
                     else " sin dato (hace falta una revisión anterior) |")
        lines.append(line)
    if len(rows) > top:
        lines.append(f"\n{len(rows) - top} videos más no se muestran (usa --top).")
    return lines


def to_markdown(rows: list[dict], min_x: float, min_views: float, top: int, by: str,
                evergreen_days: float = 90) -> str:
    n_flag = sum(1 for r in rows if flagged(r, min_x, min_views))
    lines = [
        "# Videos atípicos",
        "",
        "Veces la mediana = vistas ÷ mediana de los otros videos de su canal. Veces los suscriptores = vistas ÷ "
        "suscriptores del canal. Son cálculos sobre datos públicos, no mediciones de YouTube.",
        "",
        f"En negrita: {min_x:g} veces o más, con al menos {min_views:,.0f} vistas. {n_flag} de {len(rows)} videos. "
        f"Ordenado por veces {'los suscriptores' if by == 'suscriptores' else 'la mediana'}.",
    ]
    for kind, note in (("reciente", f"Menos de {evergreen_days:g} días: candidatos para el 20 % de tendencia."),
                       ("evergreen", f"{evergreen_days:g} días o más, comparados solo con videos igual de viejos: "
                                     "candidatos para el 80 % evergreen.")):
        part = sort_rows([r for r in rows if r["kind"] == kind], by)
        lines += ["", f"## {TITLES[kind]}", "", note, ""]
        lines += _table(part, kind, min_x, min_views, top) if part else ["Ningún video en este grupo."]
    undated = [r for r in rows if r["kind"] is None]
    if undated:
        lines += ["", f"{len(undated)} videos sin fecha en la fuente: no entran en ninguna tabla."]
    vids_src = sorted({f"{r['source_ref']}, {r['fetched_at'][:10]}" for r in rows if r["source_ref"]})
    subs_src = sorted({f"{r['subs_source']}, {r['subs_at'][:10]}" for r in rows if r["subs_source"]})
    lines += ["", "Fuentes:"] + [f"- Vistas: {s}" for s in vids_src] + [f"- Suscriptores: {s}" for s in subs_src]
    return "\n".join(lines) + "\n"


def write_ideas_csv(rows: list[dict], min_x: float, min_views: float, path: Path) -> int:
    """Flagged videos as an ideas CSV for `raxcs ideas --csv`. kind: evergreen or trend (reciente)."""
    keep = [r for r in rows if flagged(r, min_x, min_views) and r["kind"]]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["title", "url", "engagement", "competition", "kind", "published", "metric"])
        for r in keep:
            parts = ["vistas"]
            if r["x_median"] is not None:
                parts.append(f"{r['x_median']:g}x la mediana de {r['channel']}")
            if r["x_subs"] is not None:
                parts.append(f"{r['x_subs']:g}x sus suscriptores")
            w.writerow([r["title"], r["url"] or "", f"{r['views']:.0f}", "",
                        "evergreen" if r["kind"] == "evergreen" else "trend", r["published"] or "", "; ".join(parts)])
    return len(keep)


def to_metrics(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        base = {"platform": "youtube", "entity": r["url"] or r["title"], "entity_title": r["title"],
                "unit": "veces", "kind": "derived"}
        if r["x_median"] is not None and r["source_ref"]:
            out.append({**base, "metric": "veces_mediana_canal", "value": r["x_median"],
                        "source": r["source_ref"], "fetched_at": r["fetched_at"],
                        "inputs": {"vistas": r["views"], "mediana_canal": r["median"], "videos_comparados": r["peers"]}})
        if r["x_subs"] is not None and r["source_ref"]:
            out.append({**base, "metric": "veces_suscriptores", "value": r["x_subs"],
                        "source": f"{r['source_ref']} + {r['subs_source']}", "fetched_at": r["fetched_at"],
                        "inputs": {"vistas": r["views"], "suscriptores": r["subs"], "suscriptores_fecha": r["subs_at"]}})
    return out
