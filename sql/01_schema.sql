-- ============================================================================
-- 01_schema.sql
-- Relational schema for the Hotel Promotional Pricing A/B Test & Causal
-- Impact Analysis project.
--
-- Design notes
--   * Three related tables: properties (reference), treatment_assignment
--     (which properties received the promo and when), and daily_performance
--     (the daily occupancy/ADR/RevPAR panel used for the DiD analysis).
--   * treatment_date is NULL for control properties by design -- the SQL and
--     Python layers both branch on "is treatment AND stay_date >= treatment_date"
--     to define the post-treatment window.
--   * RevPAR is stored (not derived) so the SQL and Python layers read the
--     exact same number instead of re-deriving it from occupancy * ADR twice.
--
-- Target: PostgreSQL 13+
-- Run:    psql -d hotel_promo -f sql/01_schema.sql
-- ============================================================================

DROP TABLE IF EXISTS daily_performance    CASCADE;
DROP TABLE IF EXISTS treatment_assignment CASCADE;
DROP TABLE IF EXISTS properties           CASCADE;

CREATE TABLE properties (
    property_id    INTEGER     PRIMARY KEY,
    property_name  TEXT        NOT NULL,
    market         TEXT        NOT NULL,
    room_count     INTEGER     NOT NULL CHECK (room_count > 0)
);

CREATE TABLE treatment_assignment (
    property_id         INTEGER PRIMARY KEY REFERENCES properties(property_id),
    is_treatment         BOOLEAN NOT NULL,
    treatment_date       DATE,           -- NULL for control properties
    promo_description    TEXT,
    CHECK (
        (is_treatment AND treatment_date IS NOT NULL) OR
        (NOT is_treatment AND treatment_date IS NULL)
    )
);

CREATE TABLE daily_performance (
    property_id     INTEGER      NOT NULL REFERENCES properties(property_id),
    stay_date       DATE         NOT NULL,
    rooms_sold      INTEGER      NOT NULL CHECK (rooms_sold >= 0),
    occupancy_rate  NUMERIC(6,4) NOT NULL CHECK (occupancy_rate BETWEEN 0 AND 1),
    adr             NUMERIC(8,2) NOT NULL CHECK (adr > 0),
    revpar          NUMERIC(8,2) NOT NULL CHECK (revpar >= 0),
    PRIMARY KEY (property_id, stay_date)
);

CREATE INDEX idx_daily_performance_date ON daily_performance(stay_date);
