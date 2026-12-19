"""Unit tests for the calendar logic (no MCP, no model)."""

from datetime import date

import pytest
from pydantic import ValidationError

import calendar_service as cal
from models import ErrorCode, ToHebrewIn, UpcomingHolidaysIn

# ---------- convert_to_hebrew ----------


def test_to_hebrew_basic() -> None:
    r = cal.to_hebrew("2026-12-14")
    assert r.ok
    assert r.data["hebrew_parts"] == {"year": 5787, "month": "טבת", "day": 4}
    assert r.data["weekday"] == "שני"
    assert r.data["is_shabbat"] is False


def test_to_hebrew_detects_holiday() -> None:
    assert cal.to_hebrew("2027-03-23").data["holiday"] == "פורים"


def test_to_hebrew_rejects_non_iso_format() -> None:
    with pytest.raises(ValidationError):
        ToHebrewIn(gregorian_date="14/12/2026")


def test_to_hebrew_rejects_impossible_date() -> None:
    with pytest.raises(ValidationError):
        ToHebrewIn(gregorian_date="2026-02-30")


# ---------- convert_to_gregorian ----------


def test_to_gregorian_hebrew_month_name() -> None:
    r = cal.to_gregorian(5787, "אדר ב׳", 14)
    assert r.ok and r.data["gregorian"] == "2027-03-23"


def test_to_gregorian_english_month_name() -> None:
    r = cal.to_gregorian(5787, "Tishrei", 1)
    assert r.ok and r.data["gregorian"] == "2026-09-12"


def test_plain_adar_in_leap_year_is_ambiguous() -> None:
    r = cal.to_gregorian(5787, "אדר", 14)  # 5787 is a leap year
    assert not r.ok and r.error.code == ErrorCode.AMBIGUOUS_MONTH


def test_plain_adar_in_regular_year_works() -> None:
    r = cal.to_gregorian(5786, "אדר", 14)  # 5786 is not a leap year
    assert r.ok and r.data["holiday"] == "פורים"
    assert "note" not in r.data


def test_adar_ii_in_regular_year_is_adar_with_note() -> None:
    r = cal.to_gregorian(5786, "אדר ב׳", 14)
    assert r.ok and r.data["holiday"] == "פורים"
    assert "not a leap year" in r.data["note"]


def test_unknown_month() -> None:
    r = cal.to_gregorian(5787, "בננה", 1)
    assert not r.ok and r.error.code == ErrorCode.UNKNOWN_MONTH
    assert r.error.hint


def test_day_30_in_29_day_month_is_invalid() -> None:
    r = cal.to_gregorian(5787, "טבת", 30)  # Tevet always has 29 days
    assert not r.ok and r.error.code == ErrorCode.INVALID_DATE


# ---------- get_upcoming_holidays ----------


def test_upcoming_holidays_respects_max_results() -> None:
    r = cal.upcoming_holidays("2026-09-01", 366, 3, True)
    assert len(r.data["holidays"]) == 3
    assert r.data["truncated"] is True


def test_multi_day_holiday_is_one_entry() -> None:
    r = cal.upcoming_holidays("2027-04-01", 40, 30, True)
    pesach = [h for h in r.data["holidays"] if h["name_en"] == "Pesach"]
    assert len(pesach) == 1
    assert pesach[0]["start"] == "2027-04-22" and pesach[0]["days"] == 7


def test_abroad_pesach_is_longer() -> None:
    r = cal.upcoming_holidays("2027-04-01", 40, 30, False)
    pesach = [h for h in r.data["holidays"] if h["name_en"] == "Pesach"]
    assert pesach[0]["days"] == 8


def test_upcoming_holidays_defaults_to_today(frozen_today: date) -> None:
    r = cal.upcoming_holidays(None, 30, 10, True)
    assert r.data["start_date"] == frozen_today.isoformat()
    assert r.data["holidays"][0]["name"] == "י׳ בטבת"
    assert r.data["holidays"][0]["days_from_start"] == 6


@pytest.mark.parametrize("bad", [{"days_ahead": 999}, {"days_ahead": 0}, {"max_results": 31}])
def test_range_limits(bad: dict) -> None:
    with pytest.raises(ValidationError):
        UpcomingHolidaysIn(**bad)


# ---------- get_parasha ----------


def test_parasha_from_weekday() -> None:
    r = cal.parasha("2026-12-14", True)
    assert r.data["parasha"] == "ויגש"
    assert r.data["shabbat"]["gregorian"] == "2026-12-19"


def test_parasha_on_shabbat_itself() -> None:
    assert cal.parasha("2026-12-19", True).data["shabbat"]["gregorian"] == "2026-12-19"


def test_parasha_skips_holiday_shabbat() -> None:
    r = cal.parasha("2027-04-20", True)  # Shabbat 2027-04-24 is Pesach
    assert r.data["skipped_holiday_shabbatot"][0]["date"] == "2027-04-24"
    assert r.data["parasha"]


def test_parasha_defaults_to_today(frozen_today: date) -> None:
    r = cal.parasha(None, True)
    assert r.data["for_date"] == frozen_today.isoformat()
    assert r.data["parasha"] == "ויגש"


# ---------- days_until ----------


@pytest.mark.parametrize("name", ["פורים", "Purim"])
def test_days_until_holiday_hebrew_and_english(name: str) -> None:
    r = cal.days_until(name, "2026-12-14", True)
    assert r.ok and r.data["days"] == 99 and r.data["ongoing"] is False


@pytest.mark.parametrize("name", ['ט"ו בשבט', "ט״ו בשבט", "טו בשבט", "Tu Bishvat"])
def test_days_until_spelling_variants(name: str) -> None:
    r = cal.days_until(name, "2026-12-14", True)
    assert r.ok and r.data["starts"]["gregorian"] == "2027-01-23"


def test_days_until_alias() -> None:
    r = cal.days_until("Passover", "2026-12-14", True)
    assert r.ok and r.data["lasts_days"] == 7


def test_days_until_during_holiday_is_ongoing() -> None:
    r = cal.days_until("פסח", "2027-04-24", True)  # 3rd day of Pesach
    assert r.ok and r.data["ongoing"] is True and r.data["days"] == 0
    assert r.data["started"] == "2027-04-22"
    assert r.data["day_of_holiday"] == 3 and r.data["total_days"] == 7
    assert r.data["next_occurrence"]["starts"].startswith("2028-")


def test_days_until_on_first_day_is_ongoing() -> None:
    r = cal.days_until("פורים", "2027-03-23", True)
    assert r.data["ongoing"] is True and r.data["day_of_holiday"] == 1


def test_days_until_date() -> None:
    assert cal.days_until("2026-12-24", "2026-12-14", True).data["days"] == 10


def test_days_until_past_date_is_negative() -> None:
    assert cal.days_until("2026-12-04", "2026-12-14", True).data["days"] == -10


def test_days_until_defaults_to_today(frozen_today: date) -> None:
    r = cal.days_until("פורים", None, True)
    assert r.data["from_date"] == frozen_today.isoformat() and r.data["days"] == 99


def test_days_until_unknown() -> None:
    r = cal.days_until("יום הולדת", "2026-12-14", True)
    assert not r.ok and r.error.code == ErrorCode.UNKNOWN_TARGET
