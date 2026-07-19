"""
load.py
-------
Load layer. Writes the final tidy DataFrame to CSV + Parquet and prints a
data-quality summary.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from logger import get_logger

logger = get_logger(__name__)


def save_dataset(df: pd.DataFrame, config: dict[str, Any]) -> None:
    csv_path = Path(config["paths"]["processed_dataset"])
    parquet_path = Path(config["paths"]["processed_dataset_parquet"])
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(csv_path, index=False)
    logger.info("Saved processed dataset (CSV) to %s", csv_path)

    df.to_parquet(parquet_path, index=False)
    logger.info("Saved processed dataset (Parquet) to %s", parquet_path)


def print_summary(df: pd.DataFrame) -> None:
    print("=" * 60)
    print("FINAL DATASET SUMMARY")
    print("=" * 60)
    print(f"Total rows (company-years): {len(df)}")
    print(f"Unique companies:           {df['Company name'].nunique()}")
    print(f"Unique tickers:             {df['Ticker'].nunique()}")
    print(f"Year range:                 {df['Year'].min()}-{df['Year'].max()}")
    print(f"Unique countries:           {df['Country'].nunique()}")
    print(f"Rows with Country='Unknown':{(df['Country'] == 'Unknown').sum()}")
    print(f"Rows flagged as outliers:   {df['Outlier Flag'].sum()}")
    print()
    print("Null counts per column:")
    print(df.isna().sum().to_string())
    print("=" * 60)


def load_all(df: pd.DataFrame, config: dict[str, Any]) -> None:
    save_dataset(df, config)
    print_summary(df)


if __name__ == "__main__":
    from extract import load_config
    from transform import transform_all

    cfg = load_config()
    final_df = transform_all(cfg)
    load_all(final_df, cfg)
