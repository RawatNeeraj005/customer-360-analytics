-- =============================================================================
-- 04_kpi_views.sql
-- Semantic / reporting views. BI tools may read these directly (Tableau extract,
-- Power BI import) or re-implement the same logic as measures (see DataModel.md).
--
-- KPI definitions (single source of truth, mirrored in README + DAX + Tableau calcs):
--   Churn Rate          = churned customers / all customers in scope
--   Retention Rate      = 1 - Churn Rate                     (snapshot retention)
--   ARPU                = AVG(monthly_charges) of ACTIVE customers
--   CLV (predicted)     = see 03_segmentation_clv.sql
--   Revenue at Risk     = SUM(monthly_charges) * 12 of ACTIVE customers in the High risk segment
--   MRR                 = SUM(monthly_charges) of ACTIVE customers
-- =============================================================================

-- ---------- Headline KPI tile row ---------------------------------------------------
DROP VIEW IF EXISTS vw_kpi_overview;
CREATE VIEW vw_kpi_overview AS
SELECT
    COUNT(*)                                                         AS customers_total,
    SUM(f.is_active)                                                 AS customers_active,
    SUM(f.is_churned)                                                AS customers_churned,
    ROUND(1.0 * SUM(f.is_churned) / COUNT(*), 4)                     AS churn_rate,
    ROUND(1.0 - 1.0 * SUM(f.is_churned) / COUNT(*), 4)               AS retention_rate,
    ROUND(SUM(f.monthly_charges * f.is_active), 2)                   AS mrr_active,
    ROUND(SUM(f.monthly_charges * f.is_active) / NULLIF(SUM(f.is_active), 0), 2) AS arpu_active,
    ROUND(SUM(f.monthly_charges * f.is_churned), 2)                  AS mrr_lost_to_churn,
    ROUND(AVG(CASE WHEN f.is_active = 1 THEN s.clv_predicted END), 2) AS avg_clv_active,
    ROUND(SUM(CASE WHEN f.is_active = 1 AND s.risk_segment = 'High'
                   THEN f.monthly_charges * 12 ELSE 0 END), 2)       AS revenue_at_risk_annual
FROM fact_customer_snapshot f
JOIN seg_customer s ON s.customer_key = f.customer_key;

-- ---------- Churn by contract (the single strongest driver in the public dataset) ----
DROP VIEW IF EXISTS vw_churn_by_contract;
CREATE VIEW vw_churn_by_contract AS
SELECT
    dc.contract_type,
    COUNT(*)                                         AS customers,
    SUM(f.is_churned)                                AS churned,
    ROUND(1.0 * SUM(f.is_churned) / COUNT(*), 4)     AS churn_rate,
    ROUND(AVG(f.monthly_charges), 2)                 AS avg_monthly_charges,
    ROUND(AVG(f.tenure_months), 1)                   AS avg_tenure_months
FROM fact_customer_snapshot f
JOIN dim_contract dc ON dc.contract_key = f.contract_key
GROUP BY dc.contract_type, dc.commitment_months
ORDER BY dc.commitment_months;

-- ---------- Retention curve by tenure band ---------------------------------------
DROP VIEW IF EXISTS vw_retention_by_tenure;
CREATE VIEW vw_retention_by_tenure AS
SELECT
    tb.tenure_band_key,
    tb.tenure_band,
    COUNT(*)                                             AS customers,
    ROUND(1.0 - 1.0 * SUM(f.is_churned) / COUNT(*), 4)   AS retention_rate,
    -- share of all churners that sit in this band (where retention effort should go)
    ROUND(1.0 * SUM(f.is_churned) / SUM(SUM(f.is_churned)) OVER (), 4) AS share_of_churners
FROM fact_customer_snapshot f
JOIN dim_tenure_band tb ON tb.tenure_band_key = f.tenure_band_key
GROUP BY tb.tenure_band_key, tb.tenure_band
ORDER BY tb.tenure_band_key;

-- ---------- Risk segment x value tier matrix (retention targeting grid) ------------
DROP VIEW IF EXISTS vw_risk_value_matrix;
CREATE VIEW vw_risk_value_matrix AS
SELECT
    s.risk_segment,
    s.value_tier,
    COUNT(*)                                                     AS active_customers,
    ROUND(SUM(f.monthly_charges), 2)                             AS mrr,
    ROUND(SUM(f.monthly_charges) * 12, 2)                        AS annual_revenue,
    ROUND(AVG(s.clv_predicted), 2)                               AS avg_clv_predicted
FROM fact_customer_snapshot f
JOIN seg_customer s ON s.customer_key = f.customer_key
WHERE f.is_active = 1
GROUP BY s.risk_segment, s.value_tier;

-- ---------- Back-test of the rule score: does High actually churn more? ------------
DROP VIEW IF EXISTS vw_risk_segment_backtest;
CREATE VIEW vw_risk_segment_backtest AS
SELECT
    s.risk_segment,
    COUNT(*)                                         AS customers,
    SUM(f.is_churned)                                AS churned,
    ROUND(1.0 * SUM(f.is_churned) / COUNT(*), 4)     AS observed_churn_rate,
    ROUND(1.0 * SUM(f.is_churned) / SUM(SUM(f.is_churned)) OVER (), 4) AS share_of_churners
FROM fact_customer_snapshot f
JOIN seg_customer s ON s.customer_key = f.customer_key
GROUP BY s.risk_segment;

-- ---------- Driver table for Tableau / Power BI "what drives churn" visuals ---------
DROP VIEW IF EXISTS vw_churn_drivers;
CREATE VIEW vw_churn_drivers AS
SELECT 'Payment method' AS driver, dp.payment_method AS driver_value,
       COUNT(*) AS customers, ROUND(1.0 * SUM(f.is_churned) / COUNT(*), 4) AS churn_rate
FROM fact_customer_snapshot f JOIN dim_payment_method dp ON dp.payment_method_key = f.payment_method_key
GROUP BY dp.payment_method
UNION ALL
SELECT 'Internet service', di.internet_service,
       COUNT(*), ROUND(1.0 * SUM(f.is_churned) / COUNT(*), 4)
FROM fact_customer_snapshot f JOIN dim_internet_service di ON di.internet_service_key = f.internet_service_key
GROUP BY di.internet_service
UNION ALL
SELECT 'Tech support', CASE WHEN f.has_tech_support = 1 THEN 'Yes' ELSE 'No / no internet' END,
       COUNT(*), ROUND(1.0 * SUM(f.is_churned) / COUNT(*), 4)
FROM fact_customer_snapshot f
GROUP BY f.has_tech_support;
