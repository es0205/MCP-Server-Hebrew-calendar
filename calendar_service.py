"""Calendar logic. Knows nothing about MCP: plain functions that return ToolResult.

Keeping the logic here (and the MCP wrapping in main.py) means you can test
everything with plain Python, without a Host or a model.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from pyluach import dates, parshios

from models import ErrorCode, ToolResult
from utils import HOLIDAY_ALIASES, MONTHS, PLAIN_ADAR, WEEKDAYS_HE, is_leap_year, normalize, parse_iso

log = logging.getLogger("hebrew-calendar")

HOLIDAY_SEARCH_DAYS = 390  # a bit more than a Hebrew leap year, so every holiday appears at least once


# ---------- internal helpers ----------


def _heb(g: date) -> dates.HebrewDate:
    return dates.GregorianDate.from_pydate(g).to_heb()


def _describe(g: date, israel: bool = True) -> dict:
    """Everything useful about one day, in one dict."""
    h = _heb(g)
    return {
        "gregorian": g.isoformat(),
        "weekday": WEEKDAYS_HE[h.weekday() - 1],
        "hebrew": h.hebrew_date_string(thousands=True),
        "hebrew_parts": {"year": h.year, "month": h.month_name(hebrew=True), "day": h.day},
        "holiday": h.holiday(israel=israel, hebrew=True, prefix_day=True),
        "is_shabbat": h.weekday() == 7,
    }


def _holiday_events(start: date, days: int, israel: bool) -> list[dict]:
    """Holidays in [start, start+days), multi-day holidays merged into one entry."""
    events: list[dict] = []
    h0 = _heb(start)
    for i in range(days):
        h = h0 + i
        name_en = h.holiday(israel=israel)
        if not name_en:
            continue
        g = h.to_pydate()
        last = events[-1] if events else None
        if last and last["name_en"] == name_en and (g - date.fromisoformat(last["end"])).days == 1:
            last["end"] = g.isoformat()
            last["days"] += 1
            continue
        events.append(
            {
                "name": h.holiday(israel=israel, hebrew=True),
                "name_en": name_en,
                "start": g.isoformat(),
                "end": g.isoformat(),
                "days": 1,
                "hebrew_date": h.hebrew_date_string(),
                "type": "fast" if h.fast_day() else "festival",
            }
        )
    return events


def _true_start(g: date, name_en: str, israel: bool) -> date:
    """Walk back while the previous day is the same holiday (e.g. 3rd day of Pesach -> 1st day)."""
    while _heb(g - timedelta(days=1)).holiday(israel=israel) == name_en:
        g -= timedelta(days=1)
    return g


def _match_holiday(query: str, name_en: str, name_he: str) -> bool:
    q = normalize(query)
    target = HOLIDAY_ALIASES.get(q)
    if target:
        return name_en == target
    return q in (normalize(name_en), normalize(name_he))


# ---------- public operations (one per tool) ----------


def to_hebrew(gregorian_date: str, israel: bool = True) -> ToolResult:
    return ToolResult.success(**_describe(parse_iso(gregorian_date), israel))


def to_gregorian(year: int, month: str, day: int, israel: bool = True) -> ToolResult:
    month_num = MONTHS.get(normalize(month))
    if month_num is None:
        return ToolResult.fail(
            ErrorCode.UNKNOWN_MONTH,
            f"Unknown Hebrew month '{month}'",
            "Use a month name such as תשרי, חשון, כסלו, טבת, שבט, אדר, אדר א׳, אדר ב׳, "
            "ניסן, אייר, סיון, תמוז, אב, אלול.",
        )
    leap = is_leap_year(year)
    if normalize(month) in PLAIN_ADAR and leap:
        return ToolResult.fail(
            ErrorCode.AMBIGUOUS_MONTH,
            f"{year} is a leap year with two Adars",
            "Ask the user whether they mean אדר א׳ or אדר ב׳ (Purim is in אדר ב׳).",
        )
    note = None
    if month_num == 13 and not leap:
        month_num = 12
        note = f"{year} is not a leap year, so 'Adar II' was treated as Adar."
    elif month_num == 12 and not leap and normalize(month) not in PLAIN_ADAR:
        note = f"{year} is not a leap year, so 'Adar I' was treated as Adar."
    try:
        h = dates.HebrewDate(year, month_num, day)
    except ValueError as e:
        return ToolResult.fail(
            ErrorCode.INVALID_DATE, str(e), "Check the day exists in that month (some months have 29 days)."
        )
    data = _describe(h.to_pydate(), israel)
    if note:
        data["note"] = note
    return ToolResult.success(**data)


def upcoming_holidays(start_date: str | None, days_ahead: int, max_results: int, israel: bool) -> ToolResult:
    start = parse_iso(start_date)
    events = _holiday_events(start, days_ahead, israel)
    for e in events:
        e["days_from_start"] = (date.fromisoformat(e["start"]) - start).days
    return ToolResult.success(
        start_date=start.isoformat(),
        days_ahead=days_ahead,
        israel=israel,
        holidays=events[:max_results],
        truncated=len(events) > max_results,
        note="Israeli national days (e.g. Yom HaAtzmaut) are not included.",
    )


def parasha(gregorian_date: str | None, israel: bool) -> ToolResult:
    g = parse_iso(gregorian_date)
    h = _heb(g)
    shabbat = h + (7 - h.weekday())  # same day if already Shabbat
    name = parshios.getparsha_string(shabbat, israel=israel, hebrew=True)
    skipped = []
    # On a holiday Shabbat there's no weekly parasha: move to the next one.
    while name is None and len(skipped) < 3:
        skipped.append({"date": shabbat.to_pydate().isoformat(), "reason": shabbat.holiday(israel=israel, hebrew=True)})
        shabbat = shabbat + 7
        name = parshios.getparsha_string(shabbat, israel=israel, hebrew=True)
    return ToolResult.success(
        for_date=g.isoformat(),
        parasha=name,
        shabbat=_describe(shabbat.to_pydate(), israel),
        skipped_holiday_shabbatot=skipped,
        israel=israel,
    )


def days_until(target: str, from_date: str | None, israel: bool) -> ToolResult:
    start = parse_iso(from_date)

    # 1) target is a date
    try:
        t = date.fromisoformat(target.strip())
    except ValueError:
        pass
    else:
        return ToolResult.success(from_date=start.isoformat(), target=_describe(t, israel), days=(t - start).days)

    # 2) target is a holiday name: search forward
    events = _holiday_events(start, HOLIDAY_SEARCH_DAYS, israel)
    matches = [e for e in events if _match_holiday(target, e["name_en"], e["name"])]
    if not matches:
        log.info("days_until: no match for %r", target)
        return ToolResult.fail(
            ErrorCode.UNKNOWN_TARGET,
            f"'{target}' is not a date or a known holiday",
            "Send a date as YYYY-MM-DD, or a holiday name like פורים, פסח, חנוכה, ראש השנה. "
            "Call get_upcoming_holidays to see valid names.",
        )

    first = matches[0]
    first_start = date.fromisoformat(first["start"])
    real_start = _true_start(first_start, first["name_en"], israel)

    # 2a) the holiday is happening today (first day or later)
    if real_start <= start <= date.fromisoformat(first["end"]):
        nxt = matches[1] if len(matches) > 1 else None
        return ToolResult.success(
            from_date=start.isoformat(),
            holiday=first["name"],
            ongoing=True,
            days=0,
            started=real_start.isoformat(),
            ends=first["end"],
            day_of_holiday=(start - real_start).days + 1,
            total_days=(date.fromisoformat(first["end"]) - real_start).days + 1,
            next_occurrence=(
                {"starts": nxt["start"], "days": (date.fromisoformat(nxt["start"]) - start).days} if nxt else None
            ),
            note=f"{first['name']} is happening now.",
        )

    # 2b) the holiday is ahead of us
    return ToolResult.success(
        from_date=start.isoformat(),
        holiday=first["name"],
        ongoing=False,
        starts=_describe(first_start, israel),
        lasts_days=first["days"],
        days=(first_start - start).days,
        note="Jewish holidays begin the evening before the date shown.",
    )
