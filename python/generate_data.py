"""
generate_data.py
----------------
Generates a synthetic but realistic hotel-portfolio dataset for the Hotel
Promotional Pricing A/B Test & Causal Impact Analysis project.

Scenario: a 24-property hotel portfolio runs a limited-time promotional
pricing offer at 12 randomly assigned properties ("treatment") starting on
TREATMENT_DATE, while the other 12 ("control") continue business as usual.
Random assignment is stratified by market so each market has an equal split
of treated/control properties.

The data-generating process bakes in a KNOWN ground-truth treatment effect
(TRUE_REVPAR_LIFT_PCT) applied only to treated properties, only after their
treatment date. This lets the analysis validate that the difference-in-
differences model actually recovers the true simulated effect -- the same
kind of simulation check a methodologist runs to sanity-check a causal
inference pipeline before trusting it on real data.

Both groups share identical seasonality (day-of-week effect + a portfolio-
wide holiday-season lift in Nov/Dec) so that, absent the treatment, the two
groups would trend in parallel -- the assumption difference-in-differences
depends on.

Output: data/raw/*.csv
Reproducible: fixed random seed.
"""

from __future__ import annotations

import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW_DIR = os.path.join(ROOT, "data", "raw")

PRE_DAYS = 90
POST_DAYS = 90
TREATMENT_DATE = date(2025, 11, 2)
START_DATE = TREATMENT_DATE - timedelta(days=PRE_DAYS)
END_DATE = TREATMENT_DATE + timedelta(days=POST_DAYS - 1)

TRUE_REVPAR_LIFT_PCT = 0.08  # ground-truth causal effect baked into treated properties post-treatment

MARKETS = ["Atlanta", "Denver", "Orlando", "Phoenix"]
PROPERTIES_PER_MARKET = 6  # 3 treated + 3 control per market -> 24 properties, 12/12 split

# Each market has its own baseline demand profile (occupancy) and rate level (ADR)
MARKET_PROFILES = {
    "Atlanta":  {"base_occ": 0.68, "base_adr": 142},
    "Denver":   {"base_occ": 0.63, "base_adr": 158},
    "Orlando":  {"base_occ": 0.74, "base_adr": 168},
    "Phoenix":  {"base_occ": 0.60, "base_adr": 149},
}


def build_properties() -> pd.DataFrame:
    """24 properties across 4 markets, stratified 3 treated / 3 control per market."""
    rows = []
    property_id = 1
    for market in MARKETS:
        assignments = ["treatment"] * (PROPERTIES_PER_MARKET // 2) + ["control"] * (PROPERTIES_PER_MARKET // 2)
        rng.shuffle(assignments)
        for i, group in enumerate(assignments):
            room_count = int(rng.integers(120, 261))
            rows.append(
                {
                    "property_id": property_id,
                    "property_name": f"{market} Portfolio Hotel {i + 1}",
                    "market": market,
                    "room_count": room_count,
                    "is_treatment": group == "treatment",
                }
            )
            property_id += 1
    return pd.DataFrame(rows)


def build_treatment_assignment(properties: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, prop in properties.iterrows():
        rows.append(
            {
                "property_id": prop["property_id"],
                "is_treatment": prop["is_treatment"],
                "treatment_date": TREATMENT_DATE if prop["is_treatment"] else None,
                "promo_description": (
                    "20%-off flash promotional rate, booked Nov-Jan stay dates"
                    if prop["is_treatment"]
                    else None
                ),
            }
        )
    return pd.DataFrame(rows)


def _day_of_week_multiplier(d: date) -> float:
    """Weekend (Fri/Sat) occupancy boost, midweek dip -- same shape for every property."""
    weekday = d.weekday()  # Mon=0 ... Sun=6
    return {0: 0.96, 1: 0.94, 2: 0.95, 3: 0.98, 4: 1.10, 5: 1.14, 6: 1.02}[weekday]


def _holiday_season_multiplier(d: date) -> float:
    """Portfolio-wide Nov/Dec holiday demand lift, applied identically to both
    groups so it does not contaminate the treatment estimate."""
    if d.month in (11, 12):
        return 1.06
    return 1.0


def build_daily_performance(properties: pd.DataFrame) -> pd.DataFrame:
    dates = pd.date_range(START_DATE, END_DATE, freq="D").date
    rows = []

    for _, prop in properties.iterrows():
        profile = MARKET_PROFILES[prop["market"]]
        # Each property carries its own small, fixed quality effect (noise around the market mean)
        property_occ_effect = rng.normal(0, 0.02)
        property_adr_effect = rng.normal(0, 6)

        for d in dates:
            dow_mult = _day_of_week_multiplier(d)
            season_mult = _holiday_season_multiplier(d)

            occ = (profile["base_occ"] + property_occ_effect) * dow_mult * season_mult
            adr = (profile["base_adr"] + property_adr_effect) * (1 + 0.03 * (dow_mult - 1))

            occ += rng.normal(0, 0.015)
            occ = float(np.clip(occ, 0.20, 0.98))
            adr = float(max(adr + rng.normal(0, 4), 60))

            revpar = adr * occ

            # Ground-truth causal effect: applied directly to RevPAR, only for
            # treated properties from their treatment date onward, so the
            # simulated effect size is exactly TRUE_REVPAR_LIFT_PCT -- no
            # channel-mix drift to muddy what the DiD model should recover.
            is_post_treatment = prop["is_treatment"] and d >= TREATMENT_DATE
            if is_post_treatment:
                revpar *= 1 + TRUE_REVPAR_LIFT_PCT

            revpar = round(revpar, 2)
            rooms_sold = int(round(occ * prop["room_count"]))

            rows.append(
                {
                    "property_id": prop["property_id"],
                    "stay_date": d,
                    "rooms_sold": rooms_sold,
                    "occupancy_rate": round(occ, 4),
                    "adr": round(adr, 2),
                    "revpar": revpar,
                }
            )

    return pd.DataFrame(rows)


def main() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)

    properties = build_properties()
    treatment_assignment = build_treatment_assignment(properties)
    daily_performance = build_daily_performance(properties)

    properties.drop(columns=["is_treatment"]).to_csv(os.path.join(RAW_DIR, "properties.csv"), index=False)
    treatment_assignment.to_csv(os.path.join(RAW_DIR, "treatment_assignment.csv"), index=False)
    daily_performance.to_csv(os.path.join(RAW_DIR, "daily_performance.csv"), index=False)

    print(f"Properties: {len(properties)} ({properties['is_treatment'].sum()} treatment / "
          f"{(~properties['is_treatment']).sum()} control)")
    print(f"Date range: {START_DATE} to {END_DATE} ({PRE_DAYS} pre / {POST_DAYS} post)")
    print(f"Treatment date: {TREATMENT_DATE}")
    print(f"Daily performance rows: {len(daily_performance)}")
    print(f"True simulated RevPAR lift (ground truth): {TRUE_REVPAR_LIFT_PCT:.1%}")


if __name__ == "__main__":
    main()
