"""
extract.py
----------
Extraction layer. Fetches RAW data only -- no KPI selection, no year
filtering, no cleaning. That all happens in transform.py.

Design notes:
- Ticker symbols are normalized ('.' -> '-') so BRK.B / BF.B etc. resolve
  correctly on Yahoo Finance.
- Each of info / financials / balance_sheet is fetched with its own
  try/except, so one field failing doesn't waste a whole retry attempt
  re-fetching fields that already succeeded.
- The whole ticker is only retried if ALL THREE fields failed in an
  attempt (a sign of a genuine transient/network issue), not if just one
  field is unavailable for that company (often normal -- e.g. banks
  lacking certain line items other companies have).
"""

from __future__ import annotations

import io
import json
import time
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import requests
import yaml
import yfinance as yf

from logger import get_logger
from models import CompanyMeta

logger = get_logger(__name__)


def load_config(config_path: str = "config/config.yaml") -> dict[str, Any]:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_sp500_constituents(config: dict[str, Any]) -> pd.DataFrame:
    url = config["source"]["sp500_wiki_url"]
    table_index = config["source"]["sp500_table_index"]

    logger.info("Fetching S&P 500 constituent list from %s", url)
    headers = {"User-Agent": "Mozilla/5.0 (data-engineering-coursework-bot)"}
    resp = requests.get(url, headers=headers, timeout=30)
    resp.raise_for_status()

    tables = pd.read_html(io.StringIO(resp.text))
    df = tables[table_index].copy()

    # Yahoo Finance uses '-' instead of '.' in tickers (e.g. BRK.B -> BRK-B).
    df["Symbol"] = df["Symbol"].astype(str).str.strip().str.replace(".", "-", regex=False)

    logger.info("Retrieved %d constituents", len(df))
    return df


def _df_to_json_safe(df: Optional[pd.DataFrame]) -> Optional[dict]:
    """Convert a yfinance statement DataFrame into a JSON-serializable dict."""
    if df is None or df.empty:
        return None
    result = {}
    for col in df.columns:
        period_key = str(pd.Timestamp(col).date())
        col_values = {}
        for label in df.index:
            value = df.loc[label, col]
            col_values[label] = None if pd.isna(value) else float(value)
        result[period_key] = col_values
    return result


def fetch_raw_statements(ticker: str, config: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Fetch metadata + raw income statement + raw balance sheet for one ticker."""
    max_retries = config["extraction"]["max_retries"]

    for attempt in range(1, max_retries + 1):
        tk = yf.Ticker(ticker)

        info = {}
        try:
            info = tk.info or {}
        except Exception as exc:
            logger.warning("Attempt %d/%d: metadata fetch failed for %s: %s", attempt, max_retries, ticker, exc)

        income_df = None
        try:
            income_df = tk.financials
        except Exception as exc:
            logger.warning("Attempt %d/%d: income statement fetch failed for %s: %s", attempt, max_retries, ticker, exc)

        balance_df = None
        try:
            balance_df = tk.balance_sheet
        except Exception as exc:
            logger.warning("Attempt %d/%d: balance sheet fetch failed for %s: %s", attempt, max_retries, ticker, exc)

        all_failed = (not info) and income_df is None and balance_df is None
        if all_failed and attempt < max_retries:
            time.sleep(1.0 * attempt)
            continue

        meta = CompanyMeta(
            ticker=ticker,
            name=info.get("longName") or info.get("shortName"),
            country=info.get("country"),
            sector=info.get("sector"),
            industry=info.get("industry"),
            currency=info.get("financialCurrency") or info.get("currency"),
        )

        return {
            "meta": meta.model_dump(),
            "income_statement": _df_to_json_safe(income_df),
            "balance_sheet": _df_to_json_safe(balance_df),
        }

    logger.error("Giving up on %s: all fields failed after %d attempts", ticker, max_retries)
    return None


def extract_all(config: dict[str, Any]) -> list[dict[str, Any]]:
    from tqdm import tqdm

    constituents = get_sp500_constituents(config)
    max_companies = config["extraction"]["max_companies"]
    delay = config["extraction"]["request_delay_seconds"]

    constituents = constituents.head(max_companies)

    raw_list_path = Path(config["paths"]["raw_company_list"])
    raw_list_path.parent.mkdir(parents=True, exist_ok=True)
    constituents.to_csv(raw_list_path, index=False)
    logger.info("Saved raw constituent list to %s", raw_list_path)

    tickers = constituents["Symbol"].tolist()
    records = []

    for ticker in tqdm(tickers, desc="Extracting"):
        data = fetch_raw_statements(ticker, config)
        if data is not None:
            data["ticker"] = ticker
            records.append(data)
        time.sleep(delay)

    raw_statements_path = Path(config["paths"]["raw_statements"])
    raw_statements_path.parent.mkdir(parents=True, exist_ok=True)
    with open(raw_statements_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
    logger.info("Saved %d raw company records to %s", len(records), raw_statements_path)

    return records


if __name__ == "__main__":
    cfg = load_config()
    extract_all(cfg)
