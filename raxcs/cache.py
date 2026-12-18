"""Local cache of what the system downloads, so the same question is not asked twice.

Every public source the research uses (YouTube autocomplete, the YouTube Data API, Wikipedia) is
fetched through `fetch()`. The answer is kept in the same SQLite file as the rest of your data
(`data/raxcs.db`, table `cache`) with the date it was really downloaded. A later run within the
time limit of that source reuses it and reports the original date, never today's.

What it saves is counted, not assumed: `stats` holds how many requests were reused and how many
YouTube Data API quota units those reused requests would have cost (search.list = 100 units,
videos.list and channels.list = 1 unit each, per Google's quota table).

The API key is never part of the stored key or body: requests are keyed by their URL with the
`key` parameter removed, and API answers do not contain the key.
"""
from __future__ import annotations

import sqlite3
import urllib.parse
from datetime import datetime, timedelta, timezone

from .db import now_iso

# Days an answer stays fresh, per kind of source.
TTL_DAYS = {"autocompletar": 7, "youtube_api": 3, "wikipedia": 1, "wikipedia_enlaces": 30, "fuentes": 1}
QUOTA = {"search": 100, "videos": 1, "channels": 1}

_con: sqlite3.Connection | None = None
_fresh = False
stats = {"requests": 0, "reused": 0, "quota_saved": 0}
last_fetched_at: str | None = None  # real download date of the last answer fetch() returned

SCHEMA = """CREATE TABLE IF NOT EXISTS cache (
    key TEXT PRIMARY KEY, kind TEXT NOT NULL, body BLOB NOT NULL, fetched_at TEXT NOT NULL)"""


def enable(con: sqlite3.Connection, fresh: bool = False) -> None:
    """Turns the cache on for this run. fresh=True downloads everything again (and stores it)."""
    global _con, _fresh
    con.execute(SCHEMA)
    _con, _fresh = con, fresh
    reset_stats()


def disable() -> None:
    global _con
    _con = None


def reset_stats() -> None:
    stats.update(requests=0, reused=0, quota_saved=0)


def strip_key(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if k != "key"]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(q)))


def _quota(url: str) -> int:
    path = urllib.parse.urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1]
    return QUOTA.get(path, 0) if "googleapis.com/youtube" in url else 0


def fetch(url: str, kind: str, getter, now: datetime | None = None) -> tuple[bytes, str]:
    """Returns (body, fetched_at). `getter(url)` does the real download."""
    global last_fetched_at
    stats["requests"] += 1
    key = strip_key(url)
    now = now or datetime.now(timezone.utc)
    if _con is not None and not _fresh:
        row = _con.execute("SELECT body, fetched_at FROM cache WHERE key=?", (key,)).fetchone()
        if row:
            age = now - datetime.fromisoformat(row[1])
            if age <= timedelta(days=TTL_DAYS.get(kind, 1)):
                stats["reused"] += 1
                stats["quota_saved"] += _quota(url)
                last_fetched_at = row[1]
                return bytes(row[0]), row[1]
    body = getter(url)
    fetched = now_iso()
    if _con is not None:
        _con.execute("INSERT OR REPLACE INTO cache(key, kind, body, fetched_at) VALUES(?,?,?,?)",
                     (key, kind, body, fetched))
        _con.commit()
    last_fetched_at = fetched
    return body, fetched


def summary() -> str | None:
    if not stats["requests"]:
        return None
    s = f"Caché: {stats['reused']} de {stats['requests']} consultas reusadas"
    if stats["quota_saved"]:
        s += f" ({stats['quota_saved']:,} unidades de cuota de la API de YouTube no gastadas)"
    return s + ". Para descargar todo de nuevo: --sin-cache"
