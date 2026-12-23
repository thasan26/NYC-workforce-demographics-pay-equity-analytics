<div align="center">

# NYC Government Workforce Demographics & Pay Equity Analytics

**An end-to-end, tested analytics pipeline that audits representation, adverse impact, occupational segregation and pay gaps across New York City government agencies — built on the City's official Local Law 18 Pay & Demographics data.**

[![tests](https://github.com/thasan26/NYC-workforce-demographics-pay-equity-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/thasan26/NYC-workforce-demographics-pay-equity-analytics/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-2.x-150458?logo=pandas&logoColor=white)
![statsmodels](https://img.shields.io/badge/statsmodels-WLS%20%2B%20clustered%20SEs-4B8BBE)
![Plotly](https://img.shields.io/badge/Plotly-interactive%20dashboard-3F4F75?logo=plotly&logoColor=white)
![Excel](https://img.shields.io/badge/Excel-17--tab%20workbook-217346?logo=microsoftexcel&logoColor=white)
![Data](https://img.shields.io/badge/data-NYC%20Open%20Data%20423i--ukqr-0e3d7e)
![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)

[Problem](#the-problem) · [What it answers](#what-it-answers) · [Architecture](#architecture) · [Methods](#methods) · [Results](#results) · [Quick start](#quick-start) · [Engineering](#engineering-decisions) · [Limitations](#limitations)

</div>

---

## The problem

Under **Local Law 18 of 2019**, New York City publishes yearly pay and demographic data for its municipal
workforce so that pay disparities by race, ethnicity and gender can be identified and addressed. The data is
public, but it is hard to use as published:

- It comes as **96,000+ grouped rows**, not individual records: one row per combination of agency, EEO-4 job
  category, pay band, employment status, race, ethnicity and gender.
- **About 78% of rows are privacy-suppressed** and show `"<5"` instead of a head count.
- **Pay is published in $5,000 bands**, not as exact salaries.
- A raw pay gap mixes two very different things: groups **working in different jobs** and groups **being paid
  differently in the same job**.

This project turns that table into the analysis an **EEO / DEI office** needs: reproducible, statistically
careful, honest about uncertainty, and delivered in formats that analysts and managers already use.

## What it answers

| Question an EEO office asks | How this project answers it |
|---|---|
| Who works here, and how is that changing? | Workforce composition by race/ethnicity and gender, every year 2018 → latest |
| Who reaches leadership and high pay? | Each group's share of the workforce vs. its share of *Officials & Administrators* and of $100k+ roles (representation ratios) |
| Does any group fail the **four-fifths (80%) rule**? | EEOC Uniform Guidelines adverse-impact screen, citywide and agency-by-agency, with flags |
| How large is each pay gap — and **why**? | Gap decomposition into **job sorting** vs. **within-job** pay difference, for gender and each race/ethnicity group |
| Does the gap survive controls? | Weighted regression on log pay with agency and job-category fixed effects, agency-clustered 95% CIs |
| Are jobs segregated inside agencies? | Duncan dissimilarity index across EEO-4 categories, per agency |
| Can we trust numbers built on suppressed data? | Every headline metric re-run under 3 imputation scenarios (sensitivity analysis) |

## Architecture

```mermaid
flowchart LR
    A[(NYC Open Data<br/>Socrata API<br/>423i-ukqr)] -->|paged requests,<br/>retries, cache| B[ingest.py]
    B --> C[clean.py<br/>schema validation<br/>suppression scenarios<br/>race/ethnicity coding<br/>pay midpoints]
    C --> D[metrics.py<br/>representation · pipeline<br/>four-fifths · dissimilarity<br/>agency scorecard]
    C --> E[paygap.py<br/>gap decomposition<br/>WLS regression]
    D --> F[analysis.py<br/>orchestration +<br/>sensitivity analysis]
    E --> F
    F --> G[report.py]
    G --> H[[dashboard.html<br/>interactive, offline]]
    G --> I[[17-tab Excel workbook<br/>+ PivotTable-ready data]]
    G --> J[[FINDINGS.md<br/>auto-written memo]]
    G --> K[[CSV + PNG<br/>for Power BI / slides]]
```

```
src/workforce_equity/
├── config.py     # data source, schema, category maps, thresholds (single source of truth)
├── ingest.py     # Socrata API client: pagination, exponential-backoff retries, metadata sidecar
├── clean.py      # schema validation, "<5" scenarios, EEO race/ethnicity coding, pay midpoints
├── metrics.py    # representation, leadership pipeline, four-fifths, dissimilarity, scorecard
├── paygap.py     # pay summaries, sorting/within-job decomposition, WLS regression
├── analysis.py   # runs every analysis + suppression sensitivity
├── report.py     # Excel (xlsxwriter), Plotly dashboard, findings memo, matplotlib charts
└── cli.py        # command-line interface
tests/            # 17 unit + end-to-end tests (pytest), run on every push via GitHub Actions
docs/methodology.md
```

## Data

| | |
|---|---|
| **Dataset** | [Local Law 18 Pay and Demographics Report — Agency Report Table](https://data.cityofnewyork.us/d/423i-ukqr) (`423i-ukqr`) |
| **Publisher** | NYC Office of Technology & Innovation / MODA; collected by DCAS |
| **Snapshot** | December 31 each year (seasonal staff as of June 30) |
| **Grain** | One row per agency × EEO-4 category × pay band × status × race × ethnicity × gender |
| **Pay** | Full-time: $5,000 annual bands · Part-time / seasonal: $0.50 hourly bands |
| **Privacy** | Groups under five employees published as `"<5"` |
| **Docs** | [MODA Local Law 18 methodology](https://modaprojects.cityofnewyork.us/local-law-18/) |

## Methods

<details open>
<summary><b>1. Race/ethnicity coding</b></summary>

Federal EEO convention: **Hispanic or Latino of any race** first, then non-Hispanic race groups
(White, Black, Asian, Two or More Races, American Indian / Alaska Native, Native Hawaiian / Pacific Islander),
and *Unknown*.
</details>

<details open>
<summary><b>2. Four-fifths (80%) adverse-impact screen</b></summary>

For each group $g$ among full-time employees, with outcome = pay ≥ $100k or a leadership role:

$$\text{rate}_g = \frac{\text{employees in } g \text{ reaching the outcome}}{\text{employees in } g}, \qquad
\text{impact ratio}_g = \frac{\text{rate}_g}{\max_h \text{rate}_h}$$

Ratios below **0.80** are flagged (EEOC Uniform Guidelines, 29 CFR 1607.4(D)). *Unknown* and groups under 30
employees are excluded to avoid noise.
The benchmark (highest rate) comes only from groups with at least 2% of the pool, so a very small group cannot set it.
</details>

<details open>
<summary><b>3. Pay-gap decomposition: job sorting vs. within-job</b></summary>

With $p_g(c)$ the share of group $g$ in job cell $c$ (agency × EEO-4 category) and $m_g(c)$ its mean pay:

$$\underbrace{\bar{y}_{ref} - \bar{y}_{cmp}}_{\text{gap}} =
\underbrace{\sum_c \big[p_{ref}(c) - p_{cmp}(c)\big]\, m_{ref}(c)}_{\text{job sorting}} \; + \;
\underbrace{\sum_c p_{cmp}(c)\, \big[m_{ref}(c) - m_{cmp}(c)\big]}_{\text{within the same job cell}}$$

Computed on common-support cells (both groups present); the share of each group outside common support is reported.
This tells a policy team whether to focus on **hiring and promotion pipelines** (sorting) or **pay-setting** (within-job).
</details>

<details open>
<summary><b>4. Adjusted pay differences (regression)</b></summary>

Weighted least squares on log pay, weighted by head count, standard errors clustered by agency:

$$\log(\text{pay}_i) = \alpha + \beta\,\text{Female}_i + \sum_k \gamma_k\,\text{Race/Eth}_{ik} + \text{Agency FE} + \text{EEO-4 FE} + \varepsilon_i$$

Reported as % differences, $e^{\beta} - 1$, with 95% confidence intervals. Model A (demographics only) vs.
Model B (+ agency and job-category fixed effects) shows how much of each gap is explained by where people work.
</details>

<details open>
<summary><b>5. Occupational segregation</b></summary>

Duncan index of dissimilarity across EEO-4 categories within each agency:

$$D = \tfrac{1}{2}\sum_c \left|\frac{a_c}{A} - \frac{b_c}{B}\right|$$

0 = both groups spread identically across job categories; 1 = completely separated.
</details>

<details open>
<summary><b>6. Sensitivity to suppressed counts</b></summary>

Every `"<5"` row is imputed three ways (**1**, **2.5**, **4** employees) and every headline metric is recomputed.
A conclusion that holds across all three does not depend on the unknown true counts.
</details>

Full formulas, assumptions and edge cases: [`docs/methodology.md`](docs/methodology.md).

## Results

Results are generated directly from the live City data by `python run_pipeline.py`:

- 📄 **[`outputs/FINDINGS.md`](outputs/FINDINGS.md)** — auto-written memo: headline numbers, pay-gap table,
  leadership pipeline, four-fifths flags, sensitivity table and limitations.
- 📊 **`outputs/dashboard.html`** — interactive dashboard (download and open in a browser).

| Leadership & high-pay pipeline | Gender pay gap decomposition |
|---|---|
| ![Pipeline](outputs/charts/pipeline_race.png) | ![Gap decomposition](outputs/charts/gender_gap_decomposition.png) |

![Four-fifths screen](outputs/charts/four_fifths.png)

### Deliverables

| Output | Audience | Contents |
|---|---|---|
| `dashboard.html` | Managers, leadership | KPI tiles, trend lines, pipeline chart, four-fifths screen, gap decomposition over time, regression with CIs, searchable/sortable agency scorecard. Self-contained; works offline. |
| `workforce_equity_<year>.xlsx` | Analysts | 17 tabs: About, Data Quality, Trend (native Excel chart), Pipelines, Four-Fifths (citywide + by agency, flags highlighted), Pay-Gap Decomposition + Trend, Regression, Pay by Group, Agency Scorecard (color scales), Segregation Index, EEO-4 mixes, Sensitivity, and a `Pivot_Data` Excel Table ready for PivotTables. |
| `FINDINGS.md` | Anyone | Plain-language memo with every headline number and its caveats. |
| `*.csv`, `charts/*.png` | BI tools, slides | Tidy result tables for Power BI / Tableau; static charts. |

## Quick start

```bash
git clone https://github.com/thasan26/NYC-workforce-demographics-pay-equity-analytics.git
cd NYC-workforce-demographics-pay-equity-analytics
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run_pipeline.py                 # download latest data, analyze the most recent year
pytest -q                              # 17 tests
```

| Command | What it does |
|---|---|
| `python run_pipeline.py` | Uses cached data if present, otherwise downloads; analyzes the latest year |
| `--year 2021` | Analyze a specific data year |
| `--refresh` | Force a fresh download from the API |
| `--input export.csv` | Use a CSV exported from the Open Data portal (display-name headers are auto-mapped) |
| `--out reports/` | Write outputs to another folder |
| `-v` | Verbose logging |

Optional: set `NYC_OPEN_DATA_APP_TOKEN` to raise the Socrata API rate limit.

## Engineering decisions

| Decision | Why |
|---|---|
| **Suppression as scenarios, not a single guess** | 78% of rows are `"<5"`. Picking one value silently would hide uncertainty; three scenarios make it visible and testable. |
| **Schema validation that fails loudly** | Accepts API field names *or* portal display names, and raises `SchemaError` if a required column disappears, so a changed upstream dataset cannot silently produce wrong numbers. |
| **Full-time only for pay metrics** | Full-time pay is annual and part-time pay is hourly; mixing them would be meaningless. Part-time staff still count in representation metrics. |
| **Decomposition + regression, not just a raw gap** | A raw gap alone cannot tell a policymaker *what to fix*. Separating sorting from within-job pay points to pipeline vs. pay-setting interventions. |
| **Clustered standard errors** | Rows within an agency share pay scales and policies; clustering by agency avoids overstating precision. |
| **Minimum group sizes** | Ratios on tiny groups are noise; groups under 30 and agencies under 250 employees are excluded from comparisons. |
| **Config in one module** | Thresholds ($100k, 0.80, minimum sizes) live in `config.py`, so a policy change is a one-line edit. |
| **Tested math** | Unit tests check the metrics against hand-computed cases: D = 1 for full segregation and 0 for none; a decomposition that is 100% sorting or 100% within-job; four-fifths ratios. An end-to-end test builds every output. CI runs on each push. |
| **Offline dashboard** | Plotly is embedded, so the HTML works without internet access, which matters in locked-down government networks. |

## Limitations

- **Banded pay:** means and gaps are estimates (each band is $5,000 wide).
- **Coarse "same job":** agency × EEO-4 category does not capture civil service title, tenure, overtime or location,
  so the within-job gap is an upper-bound **screen**, not a causal estimate.
- **Self-reported demographics:** agencies with high *Unknown* shares support weaker comparisons.
- **Four-fifths rule on workforce outcomes** is a screening convention; a flag means *look closer*, not *discrimination found*.

## Roadmap

- [ ] Join **Citywide Payroll Data** (`k397-673e`) to add title-level and overtime context
- [ ] Benchmark agency composition against the NYC labor force (Census ACS)
- [ ] Agency drill-down page in the dashboard
- [ ] Scheduled GitHub Action to refresh results when the City publishes a new year

## Author

**Tasfia Hasan** — B.S. Computer Science, The City College of New York · Colin Powell International Human Rights Fellow · Break Through Tech AI Fellow
[LinkedIn](https://linkedin.com/in/thasan263000) · [GitHub](https://github.com/thasan26)

<sub>Data: City of New York, NYC Open Data. This project is independent and not affiliated with or endorsed by the City of New York.</sub>
