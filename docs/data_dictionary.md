# Data Dictionary

## `properties` (24 rows)

| Column | Type | Description |
| --- | --- | --- |
| `property_id` | INTEGER (PK) | Unique property identifier |
| `property_name` | TEXT | Property name |
| `market` | TEXT | One of Atlanta, Denver, Orlando, Phoenix |
| `room_count` | INTEGER | Total rooms at the property |

## `treatment_assignment` (24 rows, one per property)

| Column | Type | Description |
| --- | --- | --- |
| `property_id` | INTEGER (PK, FK) | References `properties` |
| `is_treatment` | BOOLEAN | True if the property ran the promo |
| `treatment_date` | DATE | Promo start date; NULL for control properties |
| `promo_description` | TEXT | Free-text description of the offer; NULL for control |

## `daily_performance` (4,320 rows = 24 properties x 180 days)

| Column | Type | Description |
| --- | --- | --- |
| `property_id` | INTEGER (FK) | References `properties` |
| `stay_date` | DATE | Night of stay |
| `rooms_sold` | INTEGER | Rooms sold that night |
| `occupancy_rate` | NUMERIC(6,4) | `rooms_sold / room_count` |
| `adr` | NUMERIC(8,2) | Average Daily Rate ($ per occupied room) |
| `revpar` | NUMERIC(8,2) | Revenue per Available Room = `adr * occupancy_rate` |

**Panel window**: 2025-08-04 to 2026-01-30 (90 days pre-treatment, 90 days
post-treatment). **Treatment date**: 2025-11-02.

## Derived / analysis outputs

| File | Grain | Used for |
| --- | --- | --- |
| `dashboard/extracts/daily_performance_by_group.csv` | date x group | Trend line chart, parallel-pre-trends visual |
| `dashboard/extracts/property_summary.csv` | one row per property | Property-level pre/post RevPAR table |
| `dashboard/extracts/did_results.csv` | one row per metric | KPI tiles: DiD estimate, pre-trend check, placebo test |
| `reports/did_results.json` | single record | Machine-readable version of the above, incl. confidence intervals |

## Data generation notes

The dataset is synthetic (see `python/generate_data.py`), built with a fixed
random seed for reproducibility. It bakes in:

- **Shared seasonality**: a day-of-week effect (weekend demand boost) and a
  Nov/Dec holiday-season demand lift, applied identically to treatment and
  control properties, so any true divergence between groups is attributable
  to the treatment, not to differing baseline seasonality.
- **A known ground-truth treatment effect** (+8% RevPAR, treated properties
  only, treatment date onward) — used to validate that the DiD model in
  `python/did_analysis.py` recovers the correct effect size (see
  `docs/methodology.md`).
