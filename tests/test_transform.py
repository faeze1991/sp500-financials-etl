"""
Unit tests for transform.py.

These specifically test the edge cases discovered during development:
- empty placeholder fiscal periods being skipped (the NIKE/Paychex bug)
- outlier flagging logic
- missing-data fallback behavior
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pandas as pd
import pytest

from transform import _select_periods, build_records_for_company, apply_fallbacks


def test_select_periods_skips_empty_placeholder():
    """The exact NIKE/Paychex bug: an empty period should not count toward n_years."""
    statement = {
        "2026-05-31": {},  # empty placeholder -- should be skipped
        "2025-05-31": {"Total Revenue": 46309000000.0},
        "2024-05-31": {"Total Revenue": 51362000000.0},
        "2023-05-31": {"Total Revenue": 51217000000.0},
    }
    periods = _select_periods(statement, n_years=3)
    assert len(periods) == 3
    assert "2026-05-31" not in periods
    assert periods == ["2025-05-31", "2024-05-31", "2023-05-31"]


def test_select_periods_returns_empty_list_when_no_statement():
    assert _select_periods(None, n_years=3) == []
    assert _select_periods({}, n_years=3) == []


def test_select_periods_stops_at_n_years():
    statement = {
        "2025-12-31": {"Total Revenue": 100.0},
        "2024-12-31": {"Total Revenue": 90.0},
        "2023-12-31": {"Total Revenue": 80.0},
        "2022-12-31": {"Total Revenue": 70.0},
        "2021-12-31": {"Total Revenue": 60.0},
    }
    periods = _select_periods(statement, n_years=3)
    assert len(periods) == 3
    assert periods == ["2025-12-31", "2024-12-31", "2023-12-31"]


def test_outlier_flag_true_for_extreme_loss():
    """Recreates 3M's 2023 litigation-loss year."""
    raw = {
        "ticker": "MMM",
        "meta": {"name": "3M Company", "country": "United States",
                  "sector": "Industrials", "industry": "Conglomerates", "currency": "USD"},
        "income_statement": {
            "2023-12-31": {"Total Revenue": 24610000000.0, "Net Income": -6995000000.0},
        },
        "balance_sheet": None,
    }
    records = build_records_for_company(raw, n_years=1)
    assert len(records) == 1
    assert records[0].is_outlier_year is True


def test_outlier_flag_false_for_normal_year():
    raw = {
        "ticker": "AAPL",
        "meta": {"name": "Apple Inc.", "country": "United States",
                  "sector": "Technology", "industry": "Consumer Electronics", "currency": "USD"},
        "income_statement": {
            "2025-09-30": {"Total Revenue": 390000000000.0, "Net Income": 95000000000.0},
        },
        "balance_sheet": None,
    }
    records = build_records_for_company(raw, n_years=1)
    assert records[0].is_outlier_year is False


def test_apply_fallbacks_backfills_industry_and_country():
    df = pd.DataFrame([{
        "ticker": "TESTCO", "company_name": "Test Co", "country": None,
        "sector": None, "industry": None, "year": 2025, "revenue": 100.0,
        "revenue_unit": "USD", "gross_profit": None, "operating_income": None,
        "net_income": 10.0, "ebitda": None, "total_assets": None, "is_outlier_year": False,
    }])
    constituents = pd.DataFrame({
        "Symbol": ["TESTCO"],
        "GICS Sector": ["Technology"],
    })
    result = apply_fallbacks(df, constituents)
    assert result.loc[0, "industry"] == "Technology"
    assert result.loc[0, "country"] == "Unknown"
