# NYC Government Workforce Demographics & Pay Equity Analytics

An end-to-end analytics pipeline that measures **representation, occupational segregation, adverse impact
and pay gaps** across New York City government agencies, using the City's official
**Local Law 18 Pay and Demographics Report** published on NYC Open Data.

It answers the questions an EEO / DEI office asks about its workforce:

- **Who works here, and how is that changing?** Workforce share by race/ethnicity and gender, by year.
- **Who reaches leadership and high pay?** Each group's share of the workforce compared with its share of
  *Officials & Administrators* and of roles paying $100k or more.
- **Does any group fall below the four-fifths (80%) rule?** An adverse-impact screen based on the EEOC Uniform
  Guidelines, citywide and agency by agency.
- **How large is each pay gap, and where does it come from?** A decomposition that separates
  *job sorting* (groups working in different agencies and job categories) from the *within-job* gap
  (different pay in the same agency and EEO-4 category), plus a weighted regression with confidence intervals.
- **How segregated are jobs inside each agency?** The Duncan index of dissimilarity across EEO-4 categories.
- **Can we trust the numbers?** About three quarters of published rows are suppressed as `"<5"` for privacy.
  Every headline metric is re-run under low / mid / high imputations to show how much that matters.

## Data

| | |
|---|---|
| Dataset | [Local Law 18 Pay and Demographics Report - Agency Report Table](https://data.cityofnewyork.us/d/423i-ukqr) (`423i-ukqr`) |
| Publisher | NYC Office of Technology and Innovation / MODA, data collected by DCAS |
| Grain | One row per group of employees sharing agency, EEO-4 job category, pay band, employment status, race, ethnicity and gender |
| Years | Annual snapshots (Dec 31), currently 2018-2022 |
| Pay | Full-time: $5,000 annual bands; part-time/seasonal: $0.50 hourly bands |
| Privacy | Groups with fewer than five employees are published as `"<5"` |

The pipeline pulls the full table live from the Socrata API (paged, with retries) and caches it in `data/raw/`.

## Outputs

Running the pipeline writes to `outputs/`:

| File | What it is |
|---|---|
| `dashboard.html` | Interactive dashboard: KPI tiles, trend lines, leadership pipeline, four-fifths screen, pay-gap decomposition, regression with 95% CIs, sortable agency scorecard. Self-contained; opens offline. |
| `workforce_equity_<year>.xlsx` | 17-tab Excel workbook: formatted tables, conditional formatting on flags, a native Excel trend chart, and a `Pivot_Data` table ready for PivotTables. |
| `FINDINGS.md` | Auto-generated memo with the headline numbers, flags and limitations. |
| `charts/*.png` | Static charts for slides and this README. |
| `*.csv` | Tidy result tables for Power BI / Tableau. |

## Quick start

```bash
git clone https://github.com/thasan26/NYC-workforce-demographics-pay-equity-analytics.git
cd NYC-workforce-demographics-pay-equity-analytics
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run_pipeline.py                 # download latest data, analyze the latest year
python run_pipeline.py --year 2021     # analyze a specific year
python run_pipeline.py --refresh       # force a fresh download
python run_pipeline.py --input my_export.csv   # use a CSV exported from the Open Data portal
pytest -q                              # run the test suite
```

Optional: set `NYC_OPEN_DATA_APP_TOKEN` to raise the API rate limit.

## Project structure

```
src/workforce_equity/
  config.py     data source, schema, category maps, thresholds
  ingest.py     Socrata API download with paging, retries and a metadata sidecar
  clean.py      schema validation, suppression scenarios, race/ethnicity coding, pay midpoints
  metrics.py    representation, leadership pipeline, four-fifths screen, dissimilarity, agency scorecard
  paygap.py     pay summaries, gap decomposition, weighted regression (statsmodels)
  analysis.py   runs everything + suppression sensitivity analysis
  report.py     Excel workbook, HTML dashboard, findings memo, PNG charts
  cli.py        command-line interface
tests/          17 unit and end-to-end tests (pytest), run in GitHub Actions
docs/methodology.md
```

## Methods in brief

- **Race/ethnicity** follows the federal EEO convention: Hispanic or Latino of any race, then non-Hispanic race groups.
- **Pay** is the midpoint of each band, for full-time employees only (annual pay is not comparable with hourly).
- **Four-fifths rule:** rate = share of a group's full-time employees reaching the outcome; impact ratio = rate / highest group's rate; ratios under 0.80 are flagged. Groups under 30 employees are excluded.
- **Gap decomposition:** gap = sum over job cells of (share difference x reference pay) + (comparison share x pay difference). Cells are agency x EEO-4 category.
- **Regression:** WLS on log pay, weighted by head count, agency-clustered standard errors. Model A has demographics only; model B adds agency and job-category fixed effects.

See [`docs/methodology.md`](docs/methodology.md) for formulas, assumptions and limitations.

## Limitations

This is aggregated, banded, self-reported data. A flag or gap here is a signal for closer review, not
evidence of discrimination: civil service title, tenure, overtime and exact salary are not in this table.

## Author

**Tasfia Hasan** - Computer Science, The City College of New York  
[LinkedIn](https://linkedin.com/in/thasan263000) · [GitHub](https://github.com/thasan26)
