"""SQLite store: ideas, view snapshots and every metric with its source.

Rule of the system: no number without a source. Each row in `metrics` says where the value came from
(`source`, `source_ref`), when it was read (`fetched_at`) and what kind of number it is:
  measured   = read from a real export or API, unchanged
  derived    = computed from measured numbers; `inputs` says how
  projection = a scenario; `inputs` lists every assumption
A value that is missing is stored as NULL and shown as "sin dato", never filled in.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS ideas (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT UNIQUE,
    published TEXT,
    engagement REAL DEFAULT 0,
    competition REAL,
    score REAL,
    status TEXT DEFAULT 'new',      -- new | picked | done | skipped
    first_seen TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY,
    platform TEXT NOT NULL,       -- youtube | wikipedia | hackernews | github | vidiq | ...
    entity TEXT NOT NULL,         -- video id, article, repo, channel
    entity_title TEXT,
    metric TEXT NOT NULL,         -- views, ctr, apv, pageviews_day, ...
    value REAL,                   -- NULL = sin dato
    unit TEXT,
    kind TEXT NOT NULL CHECK (kind IN ('measured','derived','projection')),
    source TEXT NOT NULL,         -- e.g. "YouTube Studio export", "Wikimedia Pageviews API"
    source_ref TEXT,              -- file name + sha256, or the API URL
    period TEXT,                  -- the date range the number covers, if known
    fetched_at TEXT NOT NULL,     -- when the system read it (UTC ISO)
    inputs TEXT                   -- JSON: formula or assumptions for derived/projection
);
CREATE TABLE IF NOT EXISTS snapshots (
    url TEXT NOT NULL,
    taken REAL NOT NULL,          -- julian day
    views REAL NOT NULL
);
"""


def connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def upsert_ideas(con: sqlite3.Connection, ideas: list[dict]) -> int:
    before = con.execute("SELECT COUNT(*) FROM ideas").fetchone()[0]
    for it in ideas:
        con.execute(
            "INSERT INTO ideas(source,title,url,published,engagement,competition,score) "
            "VALUES(?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET "
            "engagement=excluded.engagement, score=excluded.score",
            (it["source"], it["title"], it.get("url"), it.get("published"),
             it.get("engagement", 0), it.get("competition"), it.get("score")),
        )
    con.commit()
    return con.execute("SELECT COUNT(*) FROM ideas").fetchone()[0] - before


def snapshot(con: sqlite3.Connection, ideas: list[dict]) -> None:
    """Stores today's view count of each video, so later runs can compute velocity and acceleration."""
    con.executemany("INSERT INTO snapshots(url,taken,views) VALUES(?, julianday('now'), ?)",
                    [(i["url"], i["engagement"]) for i in ideas
                     if i["source"].startswith("youtube") and i.get("url") and i.get("engagement") is not None])
    con.commit()


def history(con: sqlite3.Connection, url: str) -> list[tuple[float, float]]:
    return [(r[0], r[1]) for r in con.execute(
        "SELECT taken, views FROM snapshots WHERE url=? ORDER BY taken", (url,))]


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def file_ref(path: str | Path) -> str:
    """Name + sha256 prefix + modified date: enough to tell later which export a number came from."""
    p = Path(path)
    h = hashlib.sha256(p.read_bytes()).hexdigest()[:12]
    mod = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).date().isoformat()
    return f"{p.name} (sha256 {h}, modificado {mod})"


def record(con: sqlite3.Connection, rows: list[dict]) -> int:
    """rows: dicts with platform, entity, metric, value, kind, source, fetched_at and optional fields."""
    for r in rows:
        if r.get("kind") not in ("measured", "derived", "projection"):
            raise ValueError(f"kind inválido: {r.get('kind')}")
        if not r.get("source") or not r.get("fetched_at"):
            raise ValueError(f"métrica sin fuente o sin fecha: {r}")
    con.executemany(
        "INSERT INTO metrics(platform,entity,entity_title,metric,value,unit,kind,source,source_ref,period,fetched_at,inputs) "
        "VALUES(:platform,:entity,:entity_title,:metric,:value,:unit,:kind,:source,:source_ref,:period,:fetched_at,:inputs)",
        [{"entity_title": None, "unit": None, "source_ref": None, "period": None,
          **r, "inputs": json.dumps(r["inputs"], ensure_ascii=False) if r.get("inputs") is not None else None}
         for r in rows])
    con.commit()
    return len(rows)
