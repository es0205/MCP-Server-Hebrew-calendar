"""hebrew-calendar-mcp: an MCP server for the Hebrew calendar.

Runs over stdio. NEVER print() here: stdout is the protocol channel.
All logs go to stderr.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field, ValidationError

import calendar_service as cal
from models import (
    DaysUntilIn,
    ErrorCode,
    ParashaIn,
    ToGregorianIn,
    ToHebrewIn,
    ToolResult,
    UpcomingHolidaysIn,
)

logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("hebrew-calendar")

mcp = FastMCP("hebrew-calendar-mcp")

# Shared parameter types (the description goes into each tool's inputSchema)
OptionalDate = Annotated[str | None, Field(description="YYYY-MM-DD; omit for today")]
Israel = Annotated[bool, Field(description="Israeli schedule (true, default) or abroad (false)")]


def _run(tool: str, model_cls: type[BaseModel], fn: Callable[[Any], ToolResult], **kwargs: Any) -> dict:
    """Validate with Pydantic, call the service, and never let a raw exception escape."""
    try:
        args = model_cls(**kwargs)
    except ValidationError as e:
        first = e.errors()[0]
        field = ".".join(str(p) for p in first["loc"]) or "input"
        log.info("%s: validation failed on %s", tool, field)
        return ToolResult.fail(
            ErrorCode.VALIDATION_ERROR, f"{field}: {first['msg']}", "Fix this parameter and call the tool again."
        ).model_dump(mode="json")
    try:
        return fn(args).model_dump(mode="json")
    except Exception as e:  # last line of defence
        log.exception("Unexpected error in tool %s", tool)
        return ToolResult.fail(
            ErrorCode.INTERNAL_ERROR, str(e), "This is a server bug; try different input."
        ).model_dump(mode="json")


@mcp.tool(
    description="""
Convert a Gregorian (civil) date to its Hebrew date.
Use when: the user gives a regular date (e.g. "14.12.2026", "my birthday is March 3 2001")
and wants the Hebrew date, the weekday, or whether it is a holiday.
Do NOT use for the reverse direction (use convert_to_gregorian).

Params:
- gregorian_date: YYYY-MM-DD. Convert formats like 14/12/2026 yourself (day first, Israeli style).
- israel: default true; affects only which holiday is reported (e.g. 2nd day of a festival abroad).

Returns: {ok, data: {gregorian, weekday, hebrew (e.g. "כ״ג כסלו ה׳תשפ״ז"),
hebrew_parts {year, month, day}, holiday (or null), is_shabbat}}.
On error: {ok:false, error:{code:"VALIDATION_ERROR", message, hint}}.
"""
)
async def convert_to_hebrew(
    gregorian_date: Annotated[str, Field(description="Date as YYYY-MM-DD")],
    israel: Israel = True,
) -> dict:
    return _run(
        "convert_to_hebrew",
        ToHebrewIn,
        lambda a: cal.to_hebrew(a.gregorian_date, a.israel),
        gregorian_date=gregorian_date,
        israel=israel,
    )


@mcp.tool(
    description="""
Convert a Hebrew date to the Gregorian (civil) date.
Use when: the user gives a Hebrew date (e.g. "ט״ו בשבט תשפ״ז", "my Hebrew birthday is 3 Tishrei")
and wants the civil date or weekday.

Params:
- hebrew_year: a NUMBER, e.g. 5787. Convert letters yourself: תשפ״ז = 5787, תשפ״ח = 5788.
  If the user gave no year, use the current Hebrew year (call convert_to_hebrew on today's date if unsure).
- hebrew_month: month name in Hebrew or English (תשרי, Cheshvan, אדר ב׳, Nissan...).
- hebrew_day: 1-30. Convert letters yourself: ט״ו = 15.
- israel: default true.

Returns: same shape as convert_to_hebrew. In a regular (non-leap) year, "אדר א׳"/"אדר ב׳"
are treated as Adar and data.note says so.
Errors: UNKNOWN_MONTH; AMBIGUOUS_MONTH (leap year and plain "אדר" given: ask the user
whether they mean אדר א׳ or אדר ב׳); INVALID_DATE (e.g. day 30 in a 29-day month).
"""
)
async def convert_to_gregorian(
    hebrew_year: Annotated[int, Field(description="Hebrew year as a number, e.g. 5787")],
    hebrew_month: Annotated[str, Field(description="Month name, Hebrew or English, e.g. תשרי / אדר ב׳ / Nissan")],
    hebrew_day: Annotated[int, Field(description="Day of month, 1-30")],
    israel: Israel = True,
) -> dict:
    return _run(
        "convert_to_gregorian",
        ToGregorianIn,
        lambda a: cal.to_gregorian(a.hebrew_year, a.hebrew_month, a.hebrew_day, a.israel),
        hebrew_year=hebrew_year,
        hebrew_month=hebrew_month,
        hebrew_day=hebrew_day,
        israel=israel,
    )


@mcp.tool(
    description="""
List Jewish holidays and fast days in a date range, starting from a given day.
Use when: the user asks "what holidays are coming up", "is there a holiday next month",
"when are the fast days this year". To count days to ONE specific holiday, prefer days_until.

Params:
- start_date: YYYY-MM-DD, default today.
- days_ahead: 1-366, default 60.
- max_results: 1-30, default 10. Keeps the answer small; if truncated=true, there are more.
- israel: default true (Israeli schedule: one-day festivals). Set false only if the user is abroad.

Returns: {ok, data:{holidays:[{name, name_en, start, end, days, hebrew_date, type: festival|fast,
days_from_start}], truncated}}. Multi-day holidays (e.g. Pesach, Chanuka) are one entry with start/end.
Israeli national days (Yom HaAtzmaut, Yom HaZikaron) are not included.
"""
)
async def get_upcoming_holidays(
    start_date: OptionalDate = None,
    days_ahead: Annotated[int, Field(description="How many days to look ahead, 1-366")] = 60,
    max_results: Annotated[int, Field(description="Max holidays to return, 1-30")] = 10,
    israel: Israel = True,
) -> dict:
    return _run(
        "get_upcoming_holidays",
        UpcomingHolidaysIn,
        lambda a: cal.upcoming_holidays(a.start_date, a.days_ahead, a.max_results, a.israel),
        start_date=start_date,
        days_ahead=days_ahead,
        max_results=max_results,
        israel=israel,
    )


@mcp.tool(
    description="""
Get the weekly Torah portion (פרשת השבוע) read on the Shabbat on or after a given date.
Use when: the user asks "what's this week's parasha", "which parasha is on my bar mitzvah date".

Params:
- gregorian_date: YYYY-MM-DD, default today. Any weekday works: the tool finds the next Shabbat.
- israel: default true. Israel and abroad sometimes read different portions.

Returns: {ok, data:{parasha (e.g. "ויגש" or "תזריע, מצורע" for a double portion),
shabbat:{gregorian, hebrew, ...}, skipped_holiday_shabbatot:[...]}}.
If that Shabbat is a holiday with no weekly portion, the next regular Shabbat is returned
and the skipped one is listed in skipped_holiday_shabbatot.
"""
)
async def get_parasha(gregorian_date: OptionalDate = None, israel: Israel = True) -> dict:
    return _run(
        "get_parasha",
        ParashaIn,
        lambda a: cal.parasha(a.gregorian_date, a.israel),
        gregorian_date=gregorian_date,
        israel=israel,
    )


@mcp.tool(
    description="""
Count the days from a start date (default today) until a holiday or a specific date.
Use when: "how many days until Pesach?", "כמה זמן נשאר לפורים?", "how long until 2027-06-01?".

Params:
- target: a holiday name in Hebrew or English (פורים, Pesach, חנוכה, ראש השנה, ט״ו בשבט, Tisha B'Av...)
  OR a date as YYYY-MM-DD. For holidays, the next occurrence within ~13 months is used.
- from_date: YYYY-MM-DD, default today.
- israel: default true.

Returns, holiday ahead: {ok, data:{ongoing:false, days, holiday, starts:{gregorian, hebrew, weekday}, lasts_days}}.
Returns, holiday happening now: {ok, data:{ongoing:true, days:0, started, ends, day_of_holiday,
total_days, next_occurrence:{starts, days}}}. Tell the user it is happening now.
For a date target: {ok, data:{days, target}}; days is negative if the date is in the past.
Holidays begin the evening before the start date.
Errors: UNKNOWN_TARGET (name not recognised): call get_upcoming_holidays to see valid names.
"""
)
async def days_until(
    target: Annotated[str, Field(description="Holiday name (Hebrew/English) or a date YYYY-MM-DD")],
    from_date: OptionalDate = None,
    israel: Israel = True,
) -> dict:
    return _run(
        "days_until",
        DaysUntilIn,
        lambda a: cal.days_until(a.target, a.from_date, a.israel),
        target=target,
        from_date=from_date,
        israel=israel,
    )


def main() -> None:
    log.info("hebrew-calendar-mcp starting (stdio)")
    mcp.run()  # stdio by default


if __name__ == "__main__":
    main()
