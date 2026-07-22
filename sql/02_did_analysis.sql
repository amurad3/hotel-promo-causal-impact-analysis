-- ============================================================================
-- 02_did_analysis.sql
-- Difference-in-differences prep queries for the Hotel Promotional Pricing
-- A/B Test project.
--
-- These queries compute the same pre/post, treatment/control RevPAR averages
-- that python/did_analysis.py estimates via regression, so the SQL and Python
-- layers can be cross-checked against each other (same metric, two engines).
--
-- Run:    psql -d hotel_promo -f sql/02_did_analysis.sql
-- ============================================================================

-- ---------------------------------------------------------------------------
-- 1. Daily average RevPAR by group (treatment vs. control) -- feeds the
--    pre/post trend chart and the parallel-pre-trends visual check.
-- ---------------------------------------------------------------------------
WITH daily_by_group AS (
    SELECT
        dp.stay_date,
        ta.is_treatment,
        AVG(dp.occupancy_rate) AS avg_occupancy_rate,
        AVG(dp.adr)            AS avg_adr,
        AVG(dp.revpar)         AS avg_revpar
    FROM daily_performance dp
    JOIN treatment_assignment ta ON ta.property_id = dp.property_id
    GROUP BY dp.stay_date, ta.is_treatment
)
SELECT
    stay_date,
    is_treatment,
    ROUND(avg_occupancy_rate, 4) AS avg_occupancy_rate,
    ROUND(avg_adr, 2)            AS avg_adr,
    ROUND(avg_revpar, 2)         AS avg_revpar,
    -- 7-day rolling average smooths day-of-week noise for the trend chart
    ROUND(AVG(avg_revpar) OVER (
        PARTITION BY is_treatment
        ORDER BY stay_date
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 2) AS avg_revpar_7d
FROM daily_by_group
ORDER BY stay_date, is_treatment;

-- ---------------------------------------------------------------------------
-- 2. The classic 2x2 difference-in-differences table: average RevPAR by
--    group x period. The DiD estimate is
--        (treat_post - treat_pre) - (control_post - control_pre)
--    which should match the treatment:post interaction coefficient from the
--    OLS regression in python/did_analysis.py.
-- ---------------------------------------------------------------------------
WITH treatment_date AS (
    SELECT MIN(treatment_date) AS d FROM treatment_assignment WHERE is_treatment
),
labeled AS (
    SELECT
        dp.revpar,
        ta.is_treatment,
        (dp.stay_date >= (SELECT d FROM treatment_date)) AS is_post
    FROM daily_performance dp
    JOIN treatment_assignment ta ON ta.property_id = dp.property_id
)
SELECT
    is_treatment,
    is_post,
    ROUND(AVG(revpar), 2) AS avg_revpar,
    COUNT(*)              AS n_property_days
FROM labeled
GROUP BY is_treatment, is_post
ORDER BY is_treatment, is_post;

-- ---------------------------------------------------------------------------
-- 3. Property-level summary: pre/post RevPAR and % change, for the
--    dashboard's property table.
-- ---------------------------------------------------------------------------
WITH treatment_date AS (
    SELECT MIN(treatment_date) AS d FROM treatment_assignment WHERE is_treatment
),
property_period AS (
    SELECT
        dp.property_id,
        (dp.stay_date >= (SELECT d FROM treatment_date)) AS is_post,
        AVG(dp.revpar) AS avg_revpar
    FROM daily_performance dp
    GROUP BY dp.property_id, is_post
)
SELECT
    p.property_id,
    p.property_name,
    p.market,
    ta.is_treatment,
    ROUND(MAX(pp.avg_revpar) FILTER (WHERE NOT pp.is_post), 2) AS pre_avg_revpar,
    ROUND(MAX(pp.avg_revpar) FILTER (WHERE pp.is_post), 2)     AS post_avg_revpar,
    ROUND(
        100.0 * (MAX(pp.avg_revpar) FILTER (WHERE pp.is_post)
                 - MAX(pp.avg_revpar) FILTER (WHERE NOT pp.is_post))
        / NULLIF(MAX(pp.avg_revpar) FILTER (WHERE NOT pp.is_post), 0),
        1
    ) AS pct_change
FROM properties p
JOIN treatment_assignment ta ON ta.property_id = p.property_id
JOIN property_period pp ON pp.property_id = p.property_id
GROUP BY p.property_id, p.property_name, p.market, ta.is_treatment
ORDER BY ta.is_treatment DESC, pct_change DESC;
