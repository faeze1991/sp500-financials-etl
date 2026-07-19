"""
transform.py
------------
Transform layer. Reads the raw JSON produced by extract.py and turns it
into a clean, tidy list of CompanyFinancialRecord (one per company-year),
then a final pandas DataFrame matching the assignment's required schema.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from logger import get_logger
from models import CompanyFinancialRecord

logger = get_logger(__name__)


_KPI_LABEL_CANDIDATES = {
    "revenue": ["Total Revenue", "TotalRevenue"],
    "gross_profit": ["Gross Profit", "GrossProfit"],
    "operating_income": ["Operating Income", "OperatingIncome"],
    "net_income": ["Net Income", "NetIncome", "Net Income Common Stockholders"],
    "ebitda": ["EBITDA", "Normalized EBITDA"],
}
_BALANCE_SHEET_LABEL_CANDIDATES = {
    "total_assets": ["Total Assets"],
}


def load_raw_statements(config: dict[str, Any]) -> list[dict[str, Any]]:
    path = Path(config["paths"]["raw_statements"])
    with open(path, "r", encoding="utf-8") as f:
        records = json.load(f)
    logger.info("Loaded %d raw company records from %s", len(records), path)
    return records


def load_raw_constituents(config: dict[str, Any]) -> pd.DataFrame:
    path = Path(config["paths"]["raw_company_list"])
    df = pd.read_csv(path)
    logger.info("Loaded %d raw constituents from %s", len(df), path)
    return df


def _lookup_value(period_data: dict[str, Any], label_candidates: list[str]) -> Optional[float]:
    for label in label_candidates:
        if label in period_data:
            return period_data[label]
    return None


def _select_periods(statement: Optional[dict[str, dict]], n_years: int) -> list[str]:
    """
    Return up to n_years period keys (most recent first), skipping any
    period where every tracked KPI value is None -- fixes the "empty
    placeholder fiscal period" issue (companies whose fiscal year just
    closed, e.g. NIKE/Paychex with May year-ends).
    """
    if not statement:
        return []

    all_labels = list(_KPI_LABEL_CANDIDATES.values())
    flat_labels = [label for group in all_labels for label in group]

    selected = []
    for period_key in sorted(statement.keys(), reverse=True):
        period_data = statement[period_key]
        has_any_value = any(period_data.get(label) is not None for label in flat_labels)
        if not has_any_value:
            logger.info("Skipping empty placeholder period %s", period_key)
            continue
        selected.append(period_key)
        if len(selected) == n_years:
            break
    return selected


def build_records_for_company(raw: dict[str, Any], n_years: int) -> list[CompanyFinancialRecord]:
    meta = raw["meta"]
    income_statement = raw.get("income_statement")
    balance_sheet = raw.get("balance_sheet") or {}

    periods = _select_periods(income_statement, n_years)
    records = []

    for period_key in periods:
        income_period = income_statement[period_key]
        year = int(period_key[:4])

        revenue = _lookup_value(income_period, _KPI_LABEL_CANDIDATES["revenue"])
        gross_profit = _lookup_value(income_period, _KPI_LABEL_CANDIDATES["gross_profit"])
        operating_income = _lookup_value(income_period, _KPI_LABEL_CANDIDATES["operating_income"])
        net_income = _lookup_value(income_period, _KPI_LABEL_CANDIDATES["net_income"])
        ebitda = _lookup_value(income_period, _KPI_LABEL_CANDIDATES["ebitda"])

        total_assets = None
        if period_key in balance_sheet:
            total_assets = _lookup_value(balance_sheet[period_key], _BALANCE_SHEET_LABEL_CANDIDATES["total_assets"])

        is_outlier = revenue is not None and revenue > 0 and net_income is not None and net_income < (-0.10 * revenue)

        record = CompanyFinancialRecord(
            ticker=raw["ticker"],
            company_name=meta.get("name"),
            country=meta.get("country"),
            sector=meta.get("sector"),
            industry=meta.get("industry"),
            year=year,
            revenue=revenue,
            revenue_unit=meta.get("currency"),
            gross_profit=gross_profit,
            operating_income=operating_income,
            net_income=net_income,
            ebitda=ebitda,
            total_assets=total_assets,
            is_outlier_year=is_outlier,
        )
        records.append(record)

    return records


def apply_fallbacks(df: pd.DataFrame, constituents: pd.DataFrame) -> pd.DataFrame:
    """Backfill missing industry from Wikipedia's GICS Sector; mark missing country as 'Unknown'."""
    df = df.copy()
    gics_lookup = constituents.set_index("Symbol")["GICS Sector"].to_dict()

    missing_industry = df["industry"].isna()
    if missing_industry.sum():
        df.loc[missing_industry, "industry"] = df.loc[missing_industry, "ticker"].map(gics_lookup)
        logger.info("Backfilled %d missing 'industry' values from GICS Sector", missing_industry.sum())

    missing_country = df["country"].isna().sum()
    if missing_country:
        df["country"] = df["country"].fillna("Unknown")
        logger.info("Set %d missing 'country' values to 'Unknown'", missing_country)

    return df


def finalize_schema(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns={
        "company_name": "Company name",
        "country": "Country",
        "industry": "Industry",
        "sector": "Sector",
        "year": "Year",
        "revenue": "Revenue",
        "revenue_unit": "Revenue unit",
        "gross_profit": "Gross Profit",
        "operating_income": "Operating Income",
        "net_income": "Net Income",
        "ebitda": "EBITDA",
        "total_assets": "Total Assets",
        "is_outlier_year": "Outlier Flag",
        "ticker": "Ticker",
    })
    column_order = [
        "Company name", "Ticker", "Country", "Industry", "Sector", "Year",
        "Revenue", "Revenue unit", "Gross Profit", "Operating Income",
        "Net Income", "EBITDA", "Total Assets", "Outlier Flag",
    ]
    df = df[[c for c in column_order if c in df.columns]]
    df = df.sort_values(["Company name", "Year"], ascending=[True, False]).reset_index(drop=True)
    return df


def transform_all(config: dict[str, Any]) -> pd.DataFrame:
    raw_records = load_raw_statements(config)
    constituents = load_raw_constituents(config)
    n_years = config["extraction"]["n_years"]

    all_records: list[CompanyFinancialRecord] = []
    for raw in raw_records:
        all_records.extend(build_records_for_company(raw, n_years))

    df = pd.DataFrame([r.model_dump() for r in all_records])
    logger.info("Flattened %d company records into %d company-year rows", len(raw_records), len(df))

    df = apply_fallbacks(df, constituents)
    df = finalize_schema(df)

    logger.info("Transform complete: %d rows, %d unique companies", len(df), df["Company name"].nunique())
    return df


if __name__ == "__main__":
    from extract import load_config

    cfg = load_config()
    result_df = transform_all(cfg)
    print(result_df.head(10))
