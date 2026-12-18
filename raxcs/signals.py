"""The math behind "trend" and "relevance". Pure Python, no paid data.

1. Relevance to the niche: TF-IDF cosine similarity between an idea and your channel profile
   (niche keywords + your own video titles + a short description). Optional upgrade: multilingual
   sentence embeddings (sentence-transformers, Apache-2.0) if installed.
2. Outlier score: how far a video sits above its own channel's normal, as a robust z-score of
   log(views per day) using the median and the MAD (median absolute deviation), so one viral
   video does not distort the baseline the way a mean and standard deviation would.
3. Time-series features of public interest in a topic (Wikipedia daily pageviews: free, no key):
     level       mean daily views over the window
     cv_weekly   coefficient of variation of weekly totals (low = stable demand)
     slope       OLS slope of log(weekly views) over the last 12 weeks, as % per week
     accel       slope of the last 4 weeks minus slope of the 8 weeks before (is growth speeding up?);
                 None with fewer than 12 weeks
     spike_z     robust z of the last 7 days' mean against the previous 90 days; None with fewer than 28 days of base
   Rule: spike_z >= 3 or slope >= 10%/week -> trend; cv_weekly <= 0.35 with no spike -> evergreen.
4. Velocity and acceleration of a video's views from successive snapshots taken by `raxcs ideas`.
"""
from __future__ import annotations

import json
import math
import re
import statistics
import unicodedata
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, timedelta

from . import cache

STOP = set("""a al algo como con de del el en es esta este esto la las lo los mas me mi mis muy no o
para pero por que se sin sobre su sus te tu un una uno y ya the a an and are as at be by for from how
in is it of on or that this to with what why you your i my""".split())


# ---------- 1. relevance ----------

def tokens(text: str) -> list[str]:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    words = [w for w in re.findall(r"[a-z0-9#+.]+", t) if w not in STOP and len(w) > 1]
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]  # unigrams + bigrams


class TfidfRelevance:
    """cosine(tfidf(idea), tfidf(profile)). idf is learned from the profile + all candidates of
    the run, so words every candidate shares (\"video\", \"2026\") weigh little."""

    def __init__(self, profile_docs: list[str], candidate_docs: list[str]):
        docs = [tokens(d) for d in profile_docs + candidate_docs]
        n = len(docs)
        df = Counter(w for d in docs for w in set(d))
        self.idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}
        prof = Counter(w for d in docs[: len(profile_docs)] for w in d)
        self.profile = self._vec(prof)

    def _vec(self, counts: Counter) -> dict[str, float]:
        v = {w: (1 + math.log(c)) * self.idf.get(w, 1.0) for w, c in counts.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {w: x / norm for w, x in v.items()}

    def score(self, text: str) -> float:
        v = self._vec(Counter(tokens(text)))
        return sum(x * self.profile.get(w, 0.0) for w, x in v.items())


def embedding_relevance(profile_docs: list[str], texts: list[str]) -> list[float] | None:
    """Optional: multilingual embeddings. Returns None if sentence-transformers is not installed."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        return None
    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    prof = model.encode([" ".join(profile_docs)], normalize_embeddings=True)[0]
    embs = model.encode(texts, normalize_embeddings=True)
    return [float(sum(a * b for a, b in zip(e, prof))) for e in embs]


# ---------- 2. robust outliers ----------

def robust_z(values: list[float]) -> list[float]:
    if len(values) < 3:
        return [0.0] * len(values)
    med = statistics.median(values)
    mad = statistics.median(abs(x - med) for x in values) * 1.4826
    if mad == 0:
        mad = statistics.pstdev(values) or 1.0
    return [(x - med) / mad for x in values]


def channel_outliers(items: list[dict], age_fn) -> None:
    """Adds `outlier_z` to YouTube items, against the other videos of the same channel feed."""
    groups: dict[str, list[dict]] = {}
    for it in items:
        if it["source"].startswith("youtube"):
            groups.setdefault(it["source"], []).append(it)
    for vids in groups.values():
        x = [math.log1p(v["engagement"] / max(age_fn(v.get("published")), 0.5)) for v in vids]
        for v, z in zip(vids, robust_z(x)):
            v["outlier_z"] = round(z, 2)


# ---------- 3. time series of interest ----------

def ols_slope(y: list[float]) -> float:
    n = len(y)
    if n < 2:
        return 0.0
    xm, ym = (n - 1) / 2, sum(y) / n
    num = sum((i - xm) * (v - ym) for i, v in enumerate(y))
    den = sum((i - xm) ** 2 for i in range(n))
    return num / den if den else 0.0


def ts_features(daily: list[float]) -> dict:
    """daily: oldest first, ideally 120+ days."""
    weeks = [sum(daily[i:i + 7]) for i in range(len(daily) % 7, len(daily), 7)]
    logw = [math.log1p(w) for w in weeks]
    mean_w = statistics.mean(weeks) if weeks else 0
    cv = (statistics.pstdev(weeks) / mean_w) if mean_w else 0.0
    slope = ols_slope(logw[-12:])
    # None = not enough history to measure it (shown as "sin dato", never as 0)
    accel = ols_slope(logw[-4:]) - ols_slope(logw[-12:-4]) if len(logw) >= 12 else None
    base, last = daily[-97:-7], daily[-7:]
    spike = None
    if len(base) >= 28:
        med = statistics.median(base)
        mad = statistics.median(abs(x - med) for x in base) * 1.4826 or (statistics.pstdev(base) or 1.0)
        spike = (statistics.mean(last) - med) / mad
    return {"level": round(statistics.mean(daily), 1) if daily else 0, "cv_weekly": round(cv, 3),
            "slope_pct_week": round((math.exp(slope) - 1) * 100, 1),
            "accel": None if accel is None else round(accel, 4),
            "spike_z": None if spike is None else round(spike, 2)}


def classify_series(f: dict, spike_z: float = 3.0, slope_pct: float = 10.0, max_cv: float = 0.35) -> str:
    if (f["spike_z"] is not None and f["spike_z"] >= spike_z) or f["slope_pct_week"] >= slope_pct:
        return "trend"
    if f["cv_weekly"] <= max_cv:
        return "evergreen"
    return "mixed"


def fetch_wikipedia_daily(article: str, lang: str = "es", days: int = 365) -> list[float]:
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=days - 1)
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
           f"{lang}.wikipedia/all-access/user/{urllib.parse.quote(article.replace(' ', '_'), safe='')}/daily/"
           f"{start:%Y%m%d}/{end:%Y%m%d}")
    raw, _ = cache.fetch(url, "wikipedia", _wiki_get)
    data = json.loads(raw)
    return [float(it["views"]) for it in data.get("items", [])]


def _wiki_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "raxcs-content-system/0.1 (personal research tool)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def fetch_langlink(title: str, from_lang: str, to_lang: str) -> str | None:
    """The title of the same Wikipedia article in another language, from Wikipedia's own
    interlanguage links (a human-made link, not a machine translation). None if there is none."""
    url = (f"https://{from_lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "titles": title, "prop": "langlinks", "lllang": to_lang, "redirects": 1,
         "format": "json", "formatversion": 2}))
    raw, _ = cache.fetch(url, "wikipedia_enlaces", _wiki_get)
    pages = json.loads(raw).get("query", {}).get("pages", [])
    for pg in pages:
        for ll in pg.get("langlinks", []) or []:
            if ll.get("lang") == to_lang and ll.get("title"):
                return ll["title"]
    return None


# ---------- 4. velocity from snapshots ----------

def velocity_accel(snaps: list[tuple[float, float]]) -> tuple[float | None, float | None]:
    """snaps: (day_number, views) oldest first. Velocity = views/day over the last interval;
    acceleration = change in velocity per day between the last two intervals."""
    if len(snaps) < 2:
        return None, None
    (t1, v1), (t2, v2) = snaps[-2], snaps[-1]
    vel = (v2 - v1) / max(t2 - t1, 1e-9)
    if len(snaps) < 3:
        return vel, None
    t0, v0 = snaps[-3]
    prev = (v1 - v0) / max(t1 - t0, 1e-9)
    return vel, (vel - prev) / max((t2 - t0) / 2, 1e-9)
