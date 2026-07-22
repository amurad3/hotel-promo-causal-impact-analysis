"""
did_analysis.py
----------------
Difference-in-differences (DiD) estimate of the causal effect of the
promotional pricing offer on RevPAR, plus the two checks that make a DiD
result defensible rather than just a regression coefficient:

  1. Parallel pre-trends check: within the pre-treatment window only, is
     there a treatment x time trend? If the two groups were already
     diverging before the promo, DiD is not identified.
  2. Placebo test: re-run the same DiD design with a fake treatment date
     inside the true pre-period (using only pre-period data). A well-
     specified design should find a null effect here.

Because the underlying data is synthetic with a known ground-truth effect
(TRUE_REVPAR_LIFT_PCT in generate_data.py), the script also reports how close
the DiD estimate comes to that true value -- the same validation a
methodologist runs before trusting a causal inference pipeline on real data.

Reads from data/raw/*.csv by default (no DB dependency required to run this
analysis); pass --source postgres to read from the hotel_promo database
loaded by load_to_postgres.py instead, to cross-check against sql/02_did_analysis.sql.

Usage:
    python python/did_analysis.py
    python python/did_analysis.py --source postgres
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import timedelta

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW_DIR = os.path.join(ROOT, "data", "raw")
REPORTS_DIR = os.path.join(ROOT, "reports")
EXTRACTS_DIR = os.path.join(ROOT, "dashboard", "extracts")

TRUE_REVPAR_LIFT_PCT = 0.08  # must match generate_data.py


def load_from_csv() -> tuple[pd.DataFrame, pd.DataFrame]:
    properties = pd.read_csv(os.path.join(RAW_DIR, "properties.csv"))
    treatment_assignment = pd.read_csv(os.path.join(RAW_DIR, "treatment_assignment.csv"))
    daily = pd.read_csv(os.path.join(RAW_DIR, "daily_performance.csv"), parse_dates=["stay_date"])
    treatment_assignment["treatment_date"] = pd.to_datetime(treatment_assignment["treatment_date"])
    panel = daily.merge(treatment_assignment, on="property_id").merge(
        properties[["property_id", "property_name", "market"]], on="property_id"
    )
    return panel, treatment_assignment


def load_from_postgres() -> tuple[pd.DataFrame, pd.DataFrame]:
    from sqlalchemy import create_engine

    pg_user = os.environ.get("PGUSER", "postgres")
    pg_password = os.environ.get("PGPASSWORD", "postgres")
    pg_host = os.environ.get("PGHOST", "localhost")
    pg_port = os.environ.get("PGPORT", "5432")
    engine = create_engine(f"postgresql+psycopg2://{pg_user}:{pg_password}@{pg_host}:{pg_port}/hotel_promo")

    daily = pd.read_sql("SELECT * FROM daily_performance", engine, parse_dates=["stay_date"])
    properties = pd.read_sql("SELECT * FROM properties", engine)
    treatment_assignment = pd.read_sql(
        "SELECT * FROM treatment_assignment", engine, parse_dates=["treatment_date"]
    )
    panel = daily.merge(treatment_assignment, on="property_id").merge(
        properties[["property_id", "property_name", "market"]], on="property_id"
    )
    return panel, treatment_assignment


def run_did(panel: pd.DataFrame, treatment_date, label: str) -> dict:
    """Fit RevPAR ~ treatment*post + market FE + day-of-week FE via OLS with
    property-clustered standard errors. Returns the treatment:post estimate.

    Uses market fixed effects rather than a dummy per property: with only 24
    properties, per-property dummies plus property-clustered SEs get numerically
    unstable on shorter sub-windows (see the placebo test below). Market FE
    still absorbs the baseline demand/rate differences the design is meant to
    control for, with far fewer parameters relative to the cluster count.
    """
    df = panel.copy()
    df["post"] = (df["stay_date"] >= treatment_date).astype(int)
    df["treated"] = df["is_treatment"].astype(int)
    df["dow"] = pd.Categorical(df["stay_date"].dt.day_name())
    df["property_id"] = pd.Categorical(df["property_id"])

    model = smf.ols(
        "revpar ~ treated * post + C(market) + C(dow)",
        data=df,
    ).fit(cov_type="cluster", cov_kwds={"groups": df["property_id"]})

    coef = model.params["treated:post"]
    se = model.bse["treated:post"]
    pval = model.pvalues["treated:post"]
    ci_low, ci_high = model.conf_int().loc["treated:post"]

    print(f"\n[{label}] DiD estimate (treated:post coefficient):")
    print(f"  Effect on RevPAR : {coef:+.2f}  (SE {se:.2f}, 95% CI [{ci_low:.2f}, {ci_high:.2f}], p={pval:.4f})")

    return {
        "label": label,
        "estimate": round(float(coef), 2),
        "std_error": round(float(se), 2),
        "ci_low": round(float(ci_low), 2),
        "ci_high": round(float(ci_high), 2),
        "p_value": round(float(pval), 4),
        "n_obs": int(model.nobs),
    }


def parallel_pre_trends_check(panel: pd.DataFrame, treatment_date) -> dict:
    """Within the pre-period only, test whether treated properties were
    already trending differently from control before the promo launched."""
    pre = panel[panel["stay_date"] < treatment_date].copy()
    pre["t"] = (pre["stay_date"] - pre["stay_date"].min()).dt.days
    pre["treated"] = pre["is_treatment"].astype(int)
    pre["property_id"] = pd.Categorical(pre["property_id"])

    model = smf.ols("revpar ~ treated * t + C(market)", data=pre).fit(
        cov_type="cluster", cov_kwds={"groups": pre["property_id"]}
    )
    coef = model.params["treated:t"]
    pval = model.pvalues["treated:t"]

    print("\n[Parallel pre-trends check] treated x time-trend interaction (pre-period only):")
    print(f"  Coefficient: {coef:+.4f}/day, p={pval:.4f}  "
          f"({'no evidence of pre-trend divergence -- OK' if pval > 0.05 else 'WARNING: pre-trend divergence detected'})")

    return {"pre_trend_coef": round(float(coef), 4), "p_value": round(float(pval), 4)}


def placebo_test(panel: pd.DataFrame, true_treatment_date) -> dict:
    """Re-run the DiD design entirely within the pre-period, using a fake
    treatment date halfway through it. A well-specified design should find
    no effect, since no real treatment happened yet."""
    pre_only = panel[panel["stay_date"] < true_treatment_date].copy()
    placebo_date = pre_only["stay_date"].min() + (
        pre_only["stay_date"].max() - pre_only["stay_date"].min()
    ) / 2

    result = run_did(pre_only, placebo_date, label=f"Placebo (fake treatment date {placebo_date.date()})")
    result["placebo_date"] = str(placebo_date.date())
    return result


def build_extracts(panel: pd.DataFrame, treatment_date) -> None:
    os.makedirs(EXTRACTS_DIR, exist_ok=True)

    daily_by_group = (
        panel.groupby(["stay_date", "is_treatment"])
        .agg(avg_occupancy_rate=("occupancy_rate", "mean"), avg_adr=("adr", "mean"), avg_revpar=("revpar", "mean"))
        .reset_index()
        .sort_values(["is_treatment", "stay_date"])
    )
    daily_by_group["avg_revpar_7d"] = daily_by_group.groupby("is_treatment")["avg_revpar"].transform(
        lambda s: s.rolling(7, min_periods=1).mean()
    )
    daily_by_group["group"] = daily_by_group["is_treatment"].map({True: "Treatment", False: "Control"})
    numeric_cols = ["avg_occupancy_rate", "avg_adr", "avg_revpar", "avg_revpar_7d"]
    daily_by_group[numeric_cols] = daily_by_group[numeric_cols].round(4)
    daily_by_group.to_csv(os.path.join(EXTRACTS_DIR, "daily_performance_by_group.csv"), index=False)

    panel["is_post"] = panel["stay_date"] >= treatment_date
    property_summary = (
        panel.groupby(["property_id", "property_name", "market", "is_treatment", "is_post"])["revpar"]
        .mean()
        .unstack("is_post")
        .rename(columns={False: "pre_avg_revpar", True: "post_avg_revpar"})
        .reset_index()
    )
    property_summary["pct_change"] = (
        100 * (property_summary["post_avg_revpar"] - property_summary["pre_avg_revpar"])
        / property_summary["pre_avg_revpar"]
    ).round(1)
    property_summary["group"] = property_summary["is_treatment"].map({True: "Treatment", False: "Control"})
    property_summary.round(2).to_csv(os.path.join(EXTRACTS_DIR, "property_summary.csv"), index=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["csv", "postgres"], default="csv")
    args = parser.parse_args()

    panel, treatment_assignment = load_from_csv() if args.source == "csv" else load_from_postgres()
    treatment_date = treatment_assignment.loc[treatment_assignment["is_treatment"], "treatment_date"].min()

    print(f"Data source: {args.source}")
    print(f"Panel: {panel['property_id'].nunique()} properties, {panel['stay_date'].nunique()} days")
    print(f"Treatment date: {treatment_date.date()}")

    main_result = run_did(panel, treatment_date, label="Main DiD")
    pre_trends_result = parallel_pre_trends_check(panel, treatment_date)
    placebo_result = placebo_test(panel, treatment_date)

    recovery_pct = None
    baseline_pre_revpar = panel.loc[panel["stay_date"] < treatment_date, "revpar"].mean()
    if baseline_pre_revpar:
        true_effect_dollars = TRUE_REVPAR_LIFT_PCT * baseline_pre_revpar
        recovery_pct = round(100 * main_result["estimate"] / true_effect_dollars, 1)
        print(f"\n[Simulation check] True simulated lift ~ ${true_effect_dollars:.2f} "
              f"({TRUE_REVPAR_LIFT_PCT:.1%} of pre-period baseline RevPAR ${baseline_pre_revpar:.2f})")
        print(f"  DiD estimate recovers {recovery_pct:.1f}% of the true simulated effect.")

    build_extracts(panel, treatment_date)

    os.makedirs(REPORTS_DIR, exist_ok=True)
    results = {
        "main_did": main_result,
        "parallel_pre_trends_check": pre_trends_result,
        "placebo_test": placebo_result,
        "true_simulated_lift_pct": TRUE_REVPAR_LIFT_PCT,
        "baseline_pre_period_revpar": round(float(baseline_pre_revpar), 2),
        "pct_of_true_effect_recovered": recovery_pct,
        "data_source": args.source,
    }
    with open(os.path.join(REPORTS_DIR, "did_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    did_results_rows = [
        {"metric": "Main DiD estimate ($ RevPAR)", "value": main_result["estimate"],
         "p_value": main_result["p_value"], "ci_low": main_result["ci_low"], "ci_high": main_result["ci_high"]},
        {"metric": "Parallel pre-trends check (coef/day)", "value": pre_trends_result["pre_trend_coef"],
         "p_value": pre_trends_result["p_value"], "ci_low": "", "ci_high": ""},
        {"metric": "Placebo test estimate ($ RevPAR)", "value": placebo_result["estimate"],
         "p_value": placebo_result["p_value"], "ci_low": placebo_result["ci_low"], "ci_high": placebo_result["ci_high"]},
        {"metric": "True simulated lift (%)", "value": TRUE_REVPAR_LIFT_PCT * 100, "p_value": "", "ci_low": "", "ci_high": ""},
        {"metric": "Pct of true effect recovered", "value": recovery_pct, "p_value": "", "ci_low": "", "ci_high": ""},
    ]
    pd.DataFrame(did_results_rows).to_csv(os.path.join(EXTRACTS_DIR, "did_results.csv"), index=False)

    print(f"\nResults written to reports/did_results.json and dashboard/extracts/")


if __name__ == "__main__":
    main()
