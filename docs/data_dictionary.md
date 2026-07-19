# Data Dictionary

## Schema

| Column | Type | Description |
|---|---|---|
| Company name | string | Full company name |
| Ticker | string | Exchange ticker symbol (normalized for Yahoo Finance, e.g. `BRK-B`) |
| Country | string | Headquarters country. `"Unknown"` if not available from either Yahoo Finance or Wikipedia |
| Industry | string | Industry classification. Sourced from Yahoo Finance; falls back to Wikipedia's GICS Sector when missing |
| Sector | string | Broader sector classification from Yahoo Finance |
| Year | int | Fiscal year as reported by the company |
| Revenue | float | Total revenue |
| Revenue unit | string | Currency of the financial figures (e.g. `USD`) |
| Gross Profit | float or null | May be null for companies that don't report this line item (see below) |
| Operating Income | float or null | |
| Net Income | float or null | |
| EBITDA | float or null | |
| Total Assets | float or null | From the balance sheet; may be null if balance sheet data wasn't available for that period |
| Outlier Flag | bool | `True` when `net_income < -0.10 * revenue` and revenue is positive |

## Known data-quality decisions and edge cases

### Fiscal years are not always calendar years
`Year` reflects the fiscal year label the company itself reports, not a
strict Jan-Dec calendar year. Retailers and some other companies use
non-calendar fiscal years (e.g. NIKE and Paychex both have fiscal years
ending May 31). Comparing "2025 revenue" across companies means comparing
each company's own fiscal year, which may cover different actual months.

### Empty placeholder fiscal periods are excluded, not counted
Yahoo Finance sometimes includes an entirely empty column for a company's
most recently closed fiscal period, before the real filing data has
propagated through their data provider. This pipeline detects and skips
these (a period where every tracked KPI is null), so "3 years of data"
always means 3 years of *real* data, not 2 real years plus an empty one.
This was found and fixed after discovering it affected NIKE and Paychex
in initial testing (both have May fiscal year-ends).

### Financial Services companies often lack Gross Profit, Operating Income, EBITDA
Banks and insurers don't have a "cost of goods sold" the way manufacturers
or retailers do -- their core business (interest income minus interest
expense, underwriting) doesn't map to a standard income statement Gross
Profit line. Nulls in these columns for Financial Services companies are
a structural difference in financial reporting, not missing/bad data.

### Outlier Flag marks real events, not errors
A company can have a real, well-documented reason for an extreme loss year
(litigation settlements, restructuring charges, write-offs). Rather than
"fixing" or removing these values, they're flagged so downstream analysis
can filter them in or out deliberately, with the original reported numbers
left intact.

### Some companies share the same name under different tickers
A small number of companies have multiple share classes trading as
separate tickers (e.g. Alphabet's `GOOGL`/`GOOG`, News Corp's
`NWSA`/`NWS`). These appear as separate rows with the same `Company name`
but different `Ticker` values -- both are legitimate, distinct securities,
not duplicate/erroneous data.

### Country is "Unknown" for a small number of companies
A handful of companies don't have a `country` field populated in Yahoo
Finance's metadata, and Wikipedia's constituent table doesn't include a
usable country field either (only GICS Sector is used as a fallback,
which doesn't cover country). These are marked `"Unknown"` explicitly
rather than left as a blank/null value.
