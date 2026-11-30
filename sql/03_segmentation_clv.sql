-- =============================================================================
-- 03_segmentation_clv.sql
-- Business logic layer: rule-based risk segments, value tiers and Customer Lifetime Value.
--
-- Why a rule-based score in SQL when Python also trains a model?
--   * It is transparent, explainable to a retention team and runs inside the warehouse.
--   * The Python model (python/churn_model.py) is the challenger; its probabilities are
--     loaded back as model_churn_score and compared against these bands.
--
-- All tunable numbers live in cfg_parameters so analysts change them in one place.
-- =============================================================================

DROP TABLE IF EXISTS cfg_parameters;
CREATE TABLE cfg_parameters (
    param_name  TEXT PRIMARY KEY,
    param_value REAL NOT NULL,
    note        TEXT
);
INSERT INTO cfg_parameters VALUES
    ('gross_margin_pct',      1.00, 'ASSUMPTION: 1.00 = revenue-based CLV. Set to the real contribution margin when known.'),
    ('clv_horizon_months',   60.00, 'Cap on expected remaining lifetime so CLV is not inflated by tiny hazards.'),
    ('risk_high_min_score',   6.00, 'Rule score >= this -> High risk'),
    ('risk_medium_min_score', 3.00, 'Rule score >= this -> Medium risk');

-- ---------- Monthly churn hazard per contract type ------------------------------
-- The extract is a snapshot, so monthly churn is estimated with an exposure method:
--   hazard = churned customers / total customer-months of tenure observed.
-- Expected lifetime (months) = 1 / hazard  (geometric-lifetime assumption).
DROP TABLE IF EXISTS seg_contract_hazard;
CREATE TABLE seg_contract_hazard AS
SELECT
    f.contract_key,
    SUM(f.is_churned)                                   AS churned_customers,
    SUM(f.tenure_months)                                AS exposure_months,
    1.0 * SUM(f.is_churned) / NULLIF(SUM(f.tenure_months), 0) AS monthly_hazard
FROM fact_customer_snapshot f
GROUP BY f.contract_key;

-- ---------- Customer-level segmentation -----------------------------------------
DROP TABLE IF EXISTS seg_customer;
CREATE TABLE seg_customer AS
WITH scored AS (
    SELECT
        f.customer_key,
        f.monthly_charges,
        f.total_charges,
        f.tenure_months,
        f.is_churned,
        f.is_active,
          CASE WHEN dc.contract_type = 'Month-to-month' THEN 3 ELSE 0 END
        + CASE WHEN f.tenure_months <= 12               THEN 2 ELSE 0 END
        + CASE WHEN di.internet_service = 'Fiber optic' THEN 1 ELSE 0 END
        + CASE WHEN dp.payment_method = 'Electronic check' THEN 1 ELSE 0 END
        + CASE WHEN di.internet_service <> 'None' AND f.has_tech_support = 0   THEN 1 ELSE 0 END
        + CASE WHEN di.internet_service <> 'None' AND f.has_online_security = 0 THEN 1 ELSE 0 END
        + CASE WHEN f.is_senior = 1 THEN 1 ELSE 0 END                      AS risk_score,
        h.monthly_hazard
    FROM fact_customer_snapshot f
    JOIN dim_contract         dc ON dc.contract_key         = f.contract_key
    JOIN dim_internet_service di ON di.internet_service_key = f.internet_service_key
    JOIN dim_payment_method   dp ON dp.payment_method_key   = f.payment_method_key
    JOIN seg_contract_hazard  h  ON h.contract_key          = f.contract_key
),
params AS (
    SELECT
        MAX(CASE WHEN param_name = 'gross_margin_pct'      THEN param_value END) AS margin,
        MAX(CASE WHEN param_name = 'clv_horizon_months'    THEN param_value END) AS horizon,
        MAX(CASE WHEN param_name = 'risk_high_min_score'   THEN param_value END) AS high_min,
        MAX(CASE WHEN param_name = 'risk_medium_min_score' THEN param_value END) AS med_min
    FROM cfg_parameters
)
SELECT
    s.customer_key,
    s.risk_score,
    CASE WHEN s.risk_score >= p.high_min THEN 'High'
         WHEN s.risk_score >= p.med_min  THEN 'Medium'
         ELSE 'Low' END                                             AS risk_segment,
    -- Value tier on monthly charges, quartiles across the whole base
    CASE NTILE(4) OVER (ORDER BY s.monthly_charges)
         WHEN 4 THEN 'Platinum' WHEN 3 THEN 'Gold'
         WHEN 2 THEN 'Silver'   ELSE 'Bronze' END                   AS value_tier,
    -- Expected remaining lifetime, capped by the horizon parameter
    MIN(p.horizon, COALESCE(1.0 / NULLIF(s.monthly_hazard, 0), p.horizon))               AS expected_lifetime_months,
    -- Historic (realised) CLV = what the customer has paid to date
    s.total_charges * p.margin                                       AS clv_historic,
    -- Predictive CLV for active customers = realised + expected future value
    s.total_charges * p.margin
      + CASE WHEN s.is_active = 1
             THEN s.monthly_charges * p.margin * MIN(p.horizon, COALESCE(1.0 / NULLIF(s.monthly_hazard, 0), p.horizon))
             ELSE 0 END                                              AS clv_predicted
FROM scored s
CROSS JOIN params p;
-- T-SQL note: replace scalar MIN(a, b) with IIF(a < b, a, b) or LEAST(a, b) (SQL Server 2022 / Fabric).
