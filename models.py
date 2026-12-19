"""Pydantic models: input validation for every tool, error codes, and one result envelope.

The library (FastMCP) already checks basic types against the inputSchema.
These models add the *business* rules on top (ranges, date formats).
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, Field

# ---------- error codes ----------


class ErrorCode(StrEnum):
    VALIDATION_ERROR = "VALIDATION_ERROR"  # input failed Pydantic validation
    UNKNOWN_MONTH = "UNKNOWN_MONTH"  # month name not recognised
    AMBIGUOUS_MONTH = "AMBIGUOUS_MONTH"  # plain "Adar" in a leap year
    INVALID_DATE = "INVALID_DATE"  # e.g. 30 in a 29-day month
    UNKNOWN_TARGET = "UNKNOWN_TARGET"  # days_until: not a date, not a known holiday
    INTERNAL_ERROR = "INTERNAL_ERROR"  # unexpected bug (logged to stderr)


# ---------- result envelope (same shape for every tool) ----------


class ToolError(BaseModel):
    code: ErrorCode = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="What went wrong")
    hint: str | None = Field(None, description="How the caller can fix it")


class ToolResult(BaseModel):
    ok: bool
    data: dict[str, Any] | None = None
    error: ToolError | None = None

    @classmethod
    def success(cls, **data: Any) -> ToolResult:
        return cls(ok=True, data=data)

    @classmethod
    def fail(cls, code: ErrorCode, message: str, hint: str | None = None) -> ToolResult:
        return cls(ok=False, error=ToolError(code=code, message=message, hint=hint))


# ---------- reusable field type ----------


def _check_iso(value: str) -> str:
    value = value.strip()
    try:
        date.fromisoformat(value)
    except ValueError as e:
        raise ValueError(f"'{value}' is not a valid date in YYYY-MM-DD format") from e
    return value


IsoDate = Annotated[str, AfterValidator(_check_iso)]
"""A string that must be a valid YYYY-MM-DD date (validated once, reused everywhere)."""


# ---------- tool inputs ----------


class ToHebrewIn(BaseModel):
    gregorian_date: IsoDate
    israel: bool = True


class ToGregorianIn(BaseModel):
    hebrew_year: int = Field(..., ge=3762, le=6000, description="Hebrew year as a number, e.g. 5787")
    hebrew_month: str = Field(..., min_length=2, max_length=20, description="Month name in Hebrew or English")
    hebrew_day: int = Field(..., ge=1, le=30)
    israel: bool = True


class UpcomingHolidaysIn(BaseModel):
    start_date: IsoDate | None = None
    days_ahead: int = Field(60, ge=1, le=366)
    max_results: int = Field(10, ge=1, le=30)
    israel: bool = True


class ParashaIn(BaseModel):
    gregorian_date: IsoDate | None = None
    israel: bool = True


class DaysUntilIn(BaseModel):
    target: str = Field(..., min_length=2, max_length=40, description="Holiday name or YYYY-MM-DD date")
    from_date: IsoDate | None = None
    israel: bool = True
