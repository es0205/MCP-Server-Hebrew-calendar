"""Shared fixtures."""

from datetime import date

import pytest

import utils

FROZEN_TODAY = date(2026, 12, 14)  # Monday, 4 Tevet 5787


@pytest.fixture
def frozen_today(monkeypatch: pytest.MonkeyPatch) -> date:
    """Replace utils.today() so 'default = today' behaviour is deterministic."""
    monkeypatch.setattr(utils, "today", lambda: FROZEN_TODAY)
    return FROZEN_TODAY
