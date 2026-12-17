"""Goal model: how many evergreen videos, and how many months, to reach a steady monthly view target.

Everything this module prints is a PROJECTION, not data. It is labeled as one, with every input.
The only measured inputs are the ones read from your own exports (`v_from_studio`, `capacity`);
anything else is a scenario you type in, and the output says so.

Assumptions (change them with flags, then replace them with your own data):
  - Each evergreen video settles at `v` views per month ("steady state").
  - It ramps up toward that level: views(age) = v * (1 - exp(-age / ramp_months)).
  - Optionally, each new video's steady level grows `growth`% per month as the channel gains
    subscribers and search authority (0 = no growth, the conservative case).
  - Trend videos add reach but are not counted toward the steady base (they fade in weeks).
Steady state needs N = target / v videos; the simulation adds the ramp-up time.
"""
from __future__ import annotations

import math
import re
import statistics
from datetime import datetime, timezone


def simulate(target: float, per_month: float, v: float, ramp_months: float = 2.0,
             growth_pct: float = 0.0, max_months: int = 240) -> dict:
    videos: list[tuple[int, float]] = []  # (month published, steady views)
    for month in range(1, max_months + 1):
        level = v * (1 + growth_pct / 100) ** (month - 1)
        # publish per_month videos (fractional cadence handled by accumulation)
        due = math.floor(per_month * month) - math.floor(per_month * (month - 1))
        videos += [(month, level)] * due
        monthly = sum(lv * (1 - math.exp(-(month - m + 0.5) / ramp_months)) for m, lv in videos)
        if monthly >= target:
            return {"months": month, "videos": len(videos), "monthly_views": round(monthly)}
    return {"months": None, "videos": len(videos), "monthly_views": round(monthly)}


def table(target: float, per_month_options: list[float], v_options: list[float], growth_pct: float = 0.0) -> str:
    head = "| Vistas por video al mes | Videos necesarios | " + " | ".join(f"{p:g} evergreen/mes" for p in per_month_options) + " |"
    sep = "|---" * (2 + len(per_month_options)) + "|"
    lines = [head, sep]
    for v in v_options:
        cells = []
        for p in per_month_options:
            r = simulate(target, p, v, growth_pct=growth_pct)
            cells.append(f"{r['months']} meses ({r['months'] / 12:.1f} años)" if r["months"] else "más de 20 años")
        lines.append(f"| {v:,.0f} | {math.ceil(target / v):,} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


_MONTHS = {"jan": 1, "ene": 1, "feb": 2, "mar": 3, "apr": 4, "abr": 4, "may": 5, "jun": 6, "jul": 7,
           "aug": 8, "ago": 8, "sep": 9, "set": 9, "oct": 10, "nov": 11, "dec": 12, "dic": 12}


def parse_date(text: str) -> datetime | None:
    """Studio publish dates: ISO ("2026-03-03"), English ("Mar 3, 2026") or Spanish ("3 mar 2026",
    "3 de mar. de 2026"). Anything else -> None: the video is left out, never given a guessed date."""
    t = str(text or "").strip()
    if not t:
        return None
    try:
        d = datetime.fromisoformat(t.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    words = re.findall(r"[a-záéíóú]+|\d+", t.lower())
    nums = [int(w) for w in words if w.isdigit()]
    month = next((_MONTHS[w[:3]] for w in words if not w.isdigit() and w[:3] in _MONTHS), None)
    year = next((n for n in nums if n > 1900), None)
    day = next((n for n in nums if 1 <= n <= 31), None)
    if not (month and year and day):
        return None
    try:
        return datetime(year, month, day, tzinfo=timezone.utc)
    except ValueError:
        return None


def parse_period(text: str) -> tuple[datetime, datetime] | None:
    """'2026-11-01..2026-11-30' -> (start, end), both days included. Anything else -> None."""
    parts = str(text or "").split("..")
    if len(parts) != 2:
        return None
    a, b = parse_date(parts[0]), parse_date(parts[1])
    if not a or not b or b < a:
        return None
    return a, b


def v_from_studio(rows: list[dict], min_age_days: int = 90, now: datetime | None = None,
                  period: tuple[datetime, datetime] | None = None) -> tuple[float | None, int, int]:
    """Median views per month of your videos older than `min_age_days`.
    Without `period` the export is read as lifetime totals: v = lifetime views / age.
    With `period` (the date range you chose in Studio) v = views in that range / its length, and a
    video counts only if it was already `min_age_days` old when the range started, so the launch
    bump stays out. Run it on an export of evergreen videos only, for the real `v`.
    Returns (v, videos used, videos left out because their date could not be read)."""
    now = now or datetime.now(timezone.utc)
    rates, unread = [], 0
    for r in rows:
        pub = parse_date(r.get("published", ""))
        if pub is None:
            unread += 1
            continue
        if not r.get("views"):
            continue
        if period:
            start, end = period
            if (start - pub).days >= min_age_days:
                rates.append(r["views"] / (((end - start).days + 1) / 30.4))
        else:
            age = (now - pub).days
            if age >= min_age_days:
                rates.append(r["views"] / (age / 30.4))
    return (statistics.median(rates) if rates else None), len(rates), unread


def capacity(hours_week: float, hours_per_video: list[float]) -> tuple[float | None, int]:
    """Long videos per month you can make, from the hours you logged per finished video (median).
    None until you have logged at least one finished video."""
    if not hours_per_video:
        return None, 0
    med = statistics.median(hours_per_video)
    return (hours_week * 52 / 12) / med, len(hours_per_video)
