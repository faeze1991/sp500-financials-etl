# S&P 500 Company Financials Pipeline (v2)

A data-engineering ETL pipeline extracting company & financial data for
S&P 500 constituents, with typed schemas (pydantic), robust retry logic,
and transparent data-quality handling.

This is v2 — a merged, optimized rebuild combining two independent
pipeline designs, keeping the strongest ideas from each:
- Ticker symbol normalization, KPI label fallback matching, empty-period
  detection, retry+backoff, rate limiting, GICS/Wikipedia fallback for
  missing industry, and outlier flagging.
- Pydantic-validated schemas, balance sheet coverage (Total Assets),
  granular per-field error handling, and a timestamped logger.

## Pipeline stages
1. **Extract** (`src/extract.py`) — raw fetch only: S&P 500 constituents
   (Wikipedia) + per-ticker income statement, balance sheet, and metadata
   (Yahoo Finance via `yfinance`). Saved untouched to `data/raw/`.
2. **Transform** (`src/transform.py`) — KPI selection, year filtering
   (skipping empty placeholder fiscal periods), missing-data fallbacks,
   outlier flagging, final schema.
3. **Load** (`src/load.py`) — writes `data/processed/company_financials.csv`
   and `.parquet`, prints a data-quality summary.

## Setup
```bash
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Run
```bash
cd src
python main.py
```
(Run from inside `src/` since imports are flat, e.g. `from extract import ...`.)

Or run stages individually:
```bash
python src/extract.py     # extract only
python src/transform.py   # transform only (needs raw data already extracted)
python src/load.py        # transform + load
```

## Project structure
```
config/       config.yaml -- all tunable settings
src/          models.py, logger.py, extract.py, transform.py, load.py, main.py
data/raw/     raw, unmodified extracted data (JSON + CSV)
data/processed/  final cleaned dataset (CSV + Parquet)
docs/         data dictionary
```
