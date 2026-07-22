# Hotel Promotional Pricing A/B Test & Causal Impact Analysis

An end-to-end causal inference project that measures whether a promotional
pricing offer **actually caused** a RevPAR increase at a 24-property hotel
portfolio, or whether the properties that ran it would have improved anyway.

It builds a relational **PostgreSQL** database, generates a synthetic-but-
realistic daily performance panel in **Python**, estimates the causal effect
with a **difference-in-differences** regression (**SQL** and **Python** cross-
checked against each other), validates the result with a parallel-pre-trends
check and a placebo test, and presents the findings as an interactive
dashboard.

> **Stack:** SQL · PostgreSQL · Python (pandas / NumPy / statsmodels / matplotlib) · Tableau / Power BI

---

## Why this project

Hotel portfolios run promotions constantly, but a simple before/after
comparison at the properties that ran the offer usually overstates its
effect — RevPAR rises at *every* property during a strong demand season,
promo or not. This project answers the sharper question a revenue/analytics
team actually needs answered: **how much of the increase is the promo, and
how much is just the season?**

The headline result: the promo caused a real, statistically significant
**+$8.47 RevPAR lift** (95% CI $7.31–$9.64, p < 0.001) — separate from the
shared holiday-season demand both treated and control properties saw. A naive
before/after comparison at treated properties alone would have overstated the
promo's impact by crediting it with the full ~12% jump, most of which was
seasonal.

## Architecture

```
 synthetic property &            PostgreSQL load              SQL analysis
 daily-performance panel   ──▶    (properties,           ──▶   (difference-in-
 (python/generate_data.py)        treatment_assignment,        differences prep,
                                   daily_performance)           2x2 DiD table)
                                          │
                                          ▼
                              Python causal analysis
                              (DiD regression, parallel
                               pre-trends check, placebo
                               test -- statsmodels)
                                          │
                              ┌───────────┼───────────┐
                              ▼                       ▼
                   dashboard extracts +      reports/ (executive summary,
                   static chart renders       did_results.json, methodology)
                   (Tableau / Power BI)
```

The SQL layer and Python layer read the same panel and report the same DiD
estimate, so they cross-check each other exactly like the other two projects
in this portfolio.

## Repository layout

| Path | Contents |
| --- | --- |
| [`python/`](python) | `generate_data.py` (synthetic panel with a known ground-truth effect), `load_to_postgres.py`, `did_analysis.py` (DiD regression, pre-trends check, placebo test), `make_charts.py` |
| [`sql/`](sql) | `01_schema.sql`, `02_did_analysis.sql` (SQL-side DiD prep + cross-check queries) |
| [`data/raw/`](data/raw) | Synthetic source CSVs (properties, treatment assignment, daily performance) |
| [`dashboard/`](dashboard) | BI extracts, chart renders, and the dashboard build guide |
| [`reports/`](reports) | Executive summary, machine-readable DiD results |
| [`docs/`](docs) | Data dictionary and full causal-inference methodology (design, assumptions, robustness checks) |

## The data model

Three related tables: `properties` (24 hotels across 4 markets), `treatment_assignment`
(which 12 properties ran the promo and when), and `daily_performance` (occupancy,
ADR, RevPAR — 4,320 property-days: 90 days pre-treatment, 90 post). Full schema in
[`sql/01_schema.sql`](sql/01_schema.sql); column-level docs in
[`docs/data_dictionary.md`](docs/data_dictionary.md).

## Method

Difference-in-differences: `revpar ~ treated * post + market_FE + day_of_week_FE`,
OLS with property-clustered standard errors. Validated three ways before
trusting the result:

1. **Parallel pre-trends check** — no evidence the two groups were already
   diverging before the promo launched (p = 0.44).
2. **Placebo test** — re-running the identical design on a fake treatment
   date inside the true pre-period correctly returns a null effect (p = 0.79).
3. **Simulation check** — the dataset has a known, simulated ground-truth
   effect (+8%) built in for validation; the model recovers **102.6%** of it.

Full design, assumptions, and robustness checks: [`docs/methodology.md`](docs/methodology.md).

## Selected results

*(computed by `python/did_analysis.py`; see [`reports/did_results.json`](reports/did_results.json))*

| Metric | Value |
| --- | --- |
| DiD estimate (causal RevPAR lift) | **+$8.47** / room-night |
| 95% confidence interval | $7.31 – $9.64 |
| p-value | < 0.001 |
| Parallel pre-trends check | p = 0.44 (holds) |
| Placebo test | +$0.08, p = 0.79 (null, as expected) |
| True simulated effect recovered | 102.6% |

![RevPAR trend, treatment vs. control](dashboard/charts/daily_revpar_trend.png)

**Recommendation:** roll the promo out portfolio-wide for the next comparable
demand period, holding out 3–4 properties as a control group to keep
measuring the causal effect rather than assuming it persists. Full reasoning
in [`reports/executive_summary.md`](reports/executive_summary.md).

## How to run

### 1. Python pipeline (no database required)
```bash
pip install -r requirements.txt
python python/generate_data.py         # writes data/raw/
python python/did_analysis.py          # DiD regression, pre-trends check, placebo test, extracts
python python/make_charts.py           # writes dashboard/charts/
```

### 2. PostgreSQL (load + cross-check)
```bash
python python/load_to_postgres.py                       # creates hotel_promo DB, applies schema, loads CSVs
psql -d hotel_promo -f sql/02_did_analysis.sql           # SQL-side DiD table
python python/did_analysis.py --source postgres          # Python re-run against the DB -- same estimate
```

> **Verified on PostgreSQL 18.1:** the schema, loader, and analysis run
> cleanly end-to-end; the Python DiD estimate is identical (+$8.47) whether
> it reads from the raw CSVs or from the loaded PostgreSQL database.

### 3. Dashboard
Open the extracts in `dashboard/extracts/` with Tableau or Power BI following
[`dashboard/DASHBOARD_GUIDE.md`](dashboard/DASHBOARD_GUIDE.md). Static renders
are in `dashboard/charts/`.

## Notes on the data

The data is **synthetic**, generated with a fixed random seed so the whole
pipeline is reproducible. Unlike a typical synthetic dataset, this one bakes
in a *known* ground-truth treatment effect specifically so the causal model
can be validated against it rather than trusted on statistical significance
alone — the same kind of simulation check a methodologist runs before
applying a causal inference pipeline to real, unlabeled data.
