# Methodology: Difference-in-Differences for the Promo Pricing Test

## The question

Did the promotional pricing offer cause a real increase in RevPAR at the
properties that ran it, or would those properties have improved anyway
(seasonality, market trends, chance)?

A simple before/after comparison at the treated properties cannot answer
this: RevPAR rose at *every* property in Nov/Dec because of holiday-season
demand, treated or not. Attributing all of that rise to the promo would
overstate its effect. Difference-in-differences (DiD) isolates the
promo's contribution by subtracting out what would have happened anyway.

## Design

- **Treatment**: 12 of 24 properties ran the promo starting **2025-11-02**;
  the other 12 (control) did not. Assignment was randomized, stratified by
  market (3 treated / 3 control in each of 4 markets), so the two groups are
  comparable on observable market-level demand and rate differences going in.
- **Panel**: daily occupancy, ADR, and RevPAR per property, 90 days before and
  90 days after the promo date (2025-08-04 to 2026-01-30).
- **Estimator**: OLS regression
  `revpar ~ treated * post + market_FE + day_of_week_FE`,
  with standard errors clustered by property (RevPAR is serially correlated
  within a property over time, so property-clustered SEs are the right choice
  rather than assuming independent daily observations). The coefficient on
  `treated:post` is the DiD estimate — the incremental RevPAR attributable to
  the promo, holding market baseline and day-of-week seasonality fixed.

## Identifying assumption: parallel trends

DiD is only valid if, absent treatment, the treated and control groups would
have moved in parallel. We check this two ways:

1. **Pre-period trend test** — regress RevPAR on `treated x time` using only
   the 90 days *before* the promo launched. A significant interaction would
   mean the groups were already diverging, which would break the design.
   Result: coefficient +0.0034/day, **p = 0.44** — no evidence of pre-existing
   divergence.
2. **Visual check** — `dashboard/charts/daily_revpar_trend.png` shows both
   groups tracking closely together (including the same holiday-season lift)
   right up to the promo launch date, then diverging immediately after.

## Robustness: placebo test

To confirm the model isn't just finding noise, we re-ran the identical DiD
design entirely inside the true pre-period, using a fake "treatment" date
halfway through it (2025-09-17), where no real intervention occurred.
Result: estimate **+$0.08, p = 0.79** — a null result, as it should be. If
this placebo had come back significant, it would mean the design finds
"effects" even where none exist, undermining the main result.

## Simulation validation

Because the dataset is synthetic with a known, hard-coded treatment effect
(+8% RevPAR, applied only to treated properties from their treatment date
onward), we can check the model against ground truth rather than trusting
statistical significance alone. The DiD estimate (+$8.47) recovers **102.6%**
of the true simulated effect (+$8.26 on a $103.20 pre-period baseline) — the
model is not just statistically significant, it is recovering close to the
exact effect that was actually simulated into the data.

## Threats to validity (and why they're addressed or don't apply here)

- **SUTVA (no interference between units)**: assumed — treated and control
  properties are geographically separate hotels; one property's promo
  shouldn't shift demand at another property in this synthetic design.
- **Anticipation effects**: none simulated — the promo effect only turns on
  at the treatment date, not before.
- **Selection into treatment**: assignment was randomized (stratified by
  market), not based on which properties were already trending up, so there's
  no selection bias to correct for.
- **Serial correlation**: addressed via property-clustered standard errors
  rather than treating each property-day as an independent observation.

## Why market fixed effects, not property fixed effects

An earlier version of this model used a dummy for every property instead of
every market. On the full 180-day panel it produced the same estimate, but on
the 45-day placebo sub-window, 24 property dummies plus property-clustered SEs
became numerically unstable (a small-sample cluster-robust variance problem,
not a bug in the design). Market fixed effects (4 dummies) still control for
the baseline demand/rate differences the design needs to hold fixed, with a
far more favorable parameter-to-cluster ratio — and produce identical results
to property FE on the full window, so nothing was given up for the added
stability.
