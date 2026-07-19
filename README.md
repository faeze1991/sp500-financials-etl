# S&P 500 Company Financials Pipeline

An automated ETL pipeline that extracts, cleans, and structures 3 years of
financial data for all 500 S&P 500 companies -- built to handle the messy
realities of real-world financial data APIs: inconsistent field labels,
empty placeholder fiscal periods, missing metadata, and companies with
non-calendar fiscal years.

**What this demonstrates:** end-to-end pipeline design (extract -> transform
-> load), typed data validation with pydantic, resilient API handling
(retry logic, granular error handling, rate limiting), and transparent,
documented data-quality decisions rather than silent data cleaning.

## The problem this solves

Public financial data is inconsistent by nature: different companies use
different fiscal year-ends, different reporting field names, and Yahoo
Finance's unofficial API occasionally returns empty "placeholder" periods
for companies whose fiscal year just closed. This pipeline fetches raw
data untouched, then applies explicit, logged rules to clean it -- so every
transformation is traceable and every judgment call (like flagging an
extreme loss year rather than deleting it) is visible, not hidden.

## Pipeline stages

```mermaid
flowchart TD
    subgraph Extract["Extract (extract.py)"]
        A[Wikipedia] -->|get_sp500_constituents| B[S&P 500 ticker list]
        C[Yahoo Finance API] -->|fetch_raw_statements, retry+backoff| D[Company metadata]
        C --> E[Raw income statement]
        C --> F[Raw balance sheet]
    end
    subgraph Transform["Transform (transform.py)"]
        D --> G[build_records_for_company]
        E --> G
        F --> G
        G -->|_select_periods, skips empty periods| H[3 real fiscal years]
        H --> I[CompanyFinancialRecord]
        I --> J[apply_fallbacks: GICS Sector, Unknown country]
    end
    subgraph Load["Load (load.py)"]
        J --> K[pandas DataFrame]
        K --> L[company_financials.csv / .parquet]
    end
    subgraph Models["Models (models.py)"]
        M[CompanyMeta / CompanyFinancialRecord<br/>Pydantic models]
    end
    B --> C
    I -.->|validates| M
    style Extract fill:#dbeafe,stroke:#3b82f6,stroke-width:2px
    style Transform fill:#fef3c7,stroke:#f59e0b,stroke-width:2px
    style Load fill:#d1fae5,stroke:#10b981,stroke-width:2px
    style Models fill:#ede9fe,stroke:#8b5cf6,stroke-width:2px
```

1. **Extract** (`src/extract.py`) -- raw fetch only. Pulls the S&P 500
   constituent list from Wikipedia and per-company income statement,
   balance sheet, and metadata from Yahoo Finance (`yfinance`). Ticker
   symbols are normalized (`BRK.B` -> `BRK-B`) so they resolve correctly.
   Each API field (info / financials / balance sheet) is fetched with its
   own error handling and retried with backoff -- a single failed field
   doesn't waste a retry re-fetching fields that already succeeded.
2. **Transform** (`src/transform.py`) -- selects the 3 most recent *real*
   fiscal years per company, using multiple label variants to find each
   KPI (Yahoo's exact field names vary) and explicitly skipping empty
   placeholder periods rather than including a period with no data.
   Missing industry classification falls back to Wikipedia's GICS Sector;
   missing country is marked `"Unknown"` rather than left blank. Years
   where net income is deeply negative relative to revenue are flagged as
   outliers -- not deleted -- since these are often real one-off events
   (litigation charges, restructuring), not data errors.
3. **Load** (`src/load.py`) -- writes the final dataset to CSV and Parquet,
   and prints a data-quality summary (null counts, outlier counts, year
   range) as a sanity check before calling the output final.

## Dataset schema

| Column | Description |
|---|---|
| Company name, Ticker | Company identity |
| Country | Headquarters country (falls back to `"Unknown"` if unavailable) |
| Industry, Sector | Classification (Industry falls back to Wikipedia's GICS Sector if Yahoo's is missing) |
| Year | Fiscal year as reported by the company -- **not always a calendar year** (e.g. companies with fiscal years ending in Jan/Feb/May report differently) |
| Revenue, Revenue unit | Total revenue and its currency |
| Gross Profit, Operating Income, Net Income, EBITDA | Income statement KPIs -- some are legitimately null for Financial Services companies (banks/insurers don't report Gross Profit the way manufacturers do) |
| Total Assets | Balance sheet KPI |
| Outlier Flag | `True` when net income is deeply negative relative to revenue (see `docs/data_dictionary.md` for the exact rule and known cases) |

See `docs/data_dictionary.md` for full details on data-quality decisions,
known edge cases, and how to interpret each field.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python src/main.py
```

Run from the repo root (not from inside `src/`) -- `config/config.yaml`'s
path is relative to your working directory.

## Tests

```bash
pytest tests/
```

## Project structure
```
config/       config.yaml -- all tunable settings (company count, retry limits, etc.)
src/          models.py, logger.py, extract.py, transform.py, load.py, main.py
tests/        unit tests for the transform logic
data/raw/     raw, unmodified extracted data (JSON + CSV)
data/processed/  final cleaned dataset (CSV + Parquet)
docs/         data dictionary and known edge cases
```