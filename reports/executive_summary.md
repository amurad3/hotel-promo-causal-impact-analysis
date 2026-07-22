# Executive Summary: Promotional Pricing Test — Causal Impact

## The ask

The portfolio ran a limited-time promotional pricing offer at 12 of 24
properties. Did it actually work — or did those properties just ride the same
holiday-season demand wave every property saw?

## The finding

The promo caused a **statistically significant RevPAR increase of ~$8.47 per
available room per night** at the properties that ran it (95% CI: $7.31–
$9.64, p < 0.001), after controlling for market-level baseline differences
and day-of-week seasonality. That is separate from — and in addition to —
the Nov/Dec seasonal lift every property in the portfolio experienced.

A naive before/after comparison at treated properties alone would have
credited the promo with the *entire* ~12% RevPAR jump, most of which was
actually the shared holiday season. Difference-in-differences isolates the
piece attributable to the promo itself.

## Why this number can be trusted

- **Parallel pre-trends**: treated and control properties tracked each other
  closely for the full 90 days before the promo launched (no pre-existing
  divergence, p = 0.44) — the core assumption behind the design holds.
- **Placebo test**: running the identical method on a fake "treatment" date
  inside the pre-period, where nothing actually happened, correctly returns a
  null result ($0.08, p = 0.79) — the method doesn't manufacture effects out
  of noise.
- **Simulation check**: because this dataset has a known, simulated
  ground-truth effect built in for validation purposes, we confirmed the
  model recovers 102.6% of it — the estimate lines up with the true effect,
  not just a statistically significant coefficient.

Full methodology, assumptions, and robustness checks: [`docs/methodology.md`](../docs/methodology.md).

## Recommendation

Roll the promo out portfolio-wide for the next comparable demand period,
with a held-out control group of 3–4 properties to keep measuring the causal
effect rather than assuming it persists. At the observed lift, a full,
24-property rollout would be expected to add roughly **$8.47 x available
room-nights** in incremental RevPAR over the offer period, before accounting
for any incremental cost of the discount itself.
