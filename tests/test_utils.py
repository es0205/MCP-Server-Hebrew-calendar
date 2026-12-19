"""Unit tests for the pure helpers."""

from datetime import date

import pytest

import utils


@pytest.mark.parametrize("raw", ['ט"ו בשבט', "ט״ו בשבט", "טו בשבט", "  ט׳ו-בשבט "])
def test_normalize_spelling_variants(raw: str) -> None:
    assert utils.normalize(raw) == utils.normalize("טו בשבט")


def test_normalize_is_case_insensitive() -> None:
    assert utils.normalize("PESACH") == utils.normalize("pesach")


@pytest.mark.parametrize(("year", "leap"), [(5787, True), (5786, False), (5784, True), (5785, False)])
def test_is_leap_year(year: int, leap: bool) -> None:
    assert utils.is_leap_year(year) is leap


def test_parse_iso_none_uses_today(frozen_today: date) -> None:
    assert utils.parse_iso(None) == frozen_today


def test_parse_iso_strips_spaces() -> None:
    assert utils.parse_iso(" 2026-12-14 ") == date(2026, 12, 14)


def test_month_table_covers_both_adars() -> None:
    assert utils.MONTHS[utils.normalize("אדר א׳")] == 12
    assert utils.MONTHS[utils.normalize("Adar II")] == 13
