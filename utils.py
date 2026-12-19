"""Small, pure helpers: input normalisation, date parsing, name tables.

Nothing here knows about MCP or about tool results.
"""

from __future__ import annotations

import re
from datetime import date

from pyluach.utils import MONTH_NAMES, MONTH_NAMES_HEBREW

WEEKDAYS_HE = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]


def today() -> date:
    """The server's notion of 'today'. Tests replace this with monkeypatch."""
    return date.today()  # noqa: DTZ011 - a calendar date in the user's local time is intended


def parse_iso(value: str | None) -> date:
    """Parse YYYY-MM-DD; None means today."""
    if value is None:
        return today()
    return date.fromisoformat(value.strip())


def normalize(text: str) -> str:
    """Lowercase and drop geresh/gershayim/quotes/dashes/spaces.

    So 'ט"ו בשבט', 'ט״ו בשבט' and 'טו בשבט' all become the same key.
    """
    return re.sub(r"[\s'\"׳״\-_.]", "", text.strip().lower())


def is_leap_year(hebrew_year: int) -> bool:
    """Hebrew leap year (13 months, two Adars): years 3, 6, 8, 11, 14, 17, 19 of the 19-year cycle."""
    return ((7 * hebrew_year) + 1) % 19 < 7


# Common spellings the model or user might send -> pyluach's English holiday name
HOLIDAY_ALIASES: dict[str, str] = {
    normalize(k): v
    for k, v in {
        "Rosh Hashanah": "Rosh Hashana",
        "Yom Kippur": "Yom Kippur",
        "Kippur": "Yom Kippur",
        "כיפור": "Yom Kippur",
        "יום כיפורים": "Yom Kippur",
        "Sukkot": "Succos",
        "Sukkos": "Succos",
        "Succot": "Succos",
        "Simchat Torah": "Shmini Atzeres",
        "שמחת תורה": "Shmini Atzeres",
        "Shemini Atzeret": "Shmini Atzeres",
        "Hanukkah": "Chanuka",
        "Chanukah": "Chanuka",
        "Hanukah": "Chanuka",
        "Tu Bishvat": "Tu B'shvat",
        "Tu Bshvat": "Tu B'shvat",
        "Tu Bshevat": "Tu B'shvat",
        "Passover": "Pesach",
        "Shavuot": "Shavuos",
        "Lag Baomer": "Lag Ba'omer",
        "Tisha Bav": "9 of Av",
        "Tisha Beav": "9 of Av",
        "תשעה באב": "9 of Av",
        "Tzom Gedaliah": "Tzom Gedalia",
        "Taanit Esther": "Taanis Esther",
        "Tu Bav": "Tu B'av",
    }.items()
}

PLAIN_ADAR = {normalize("אדר"), normalize("Adar")}

# Month name -> pyluach month number (1=Nissan ... 7=Tishrei ... 12=Adar / Adar I, 13=Adar II)
MONTHS: dict[str, int] = {}
for _i, (_en, _he) in enumerate(zip(MONTH_NAMES, MONTH_NAMES_HEBREW, strict=True), start=1):
    _num = 12 if _en == "Adar 1" else 13 if _en == "Adar 2" else _i
    MONTHS[normalize(_en)] = _num
    MONTHS[normalize(_he)] = _num
MONTHS.update(
    {
        normalize(k): v
        for k, v in {
            "Nisan": 1,
            "Tamuz": 4,
            "Tevet": 10,
            "Shvat": 11,
            "Shevat": 11,
            "Heshvan": 8,
            "Marcheshvan": 8,
            "מרחשון": 8,
            "חשוון": 8,
            "סיוון": 3,
            "Adar I": 12,
            "Adar II": 13,
            "אדר ראשון": 12,
            "אדר שני": 13,
        }.items()
    }
)
