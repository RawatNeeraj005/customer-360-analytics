-- =============================================================================
-- 05_data_quality_checks.sql
-- Each check returns ONE row: check_name, failed_rows, severity.
-- sql/run_all.py fails the build if any 'error' check has failed_rows > 0.
-- =============================================================================

DROP VIEW IF EXISTS vw_dq_results;
CREATE VIEW vw_dq_results AS
SELECT 'raw_to_stg_row_count_match' AS check_name,
       ABS((SELECT COUNT(*) FROM raw_telco_churn) - (SELECT COUNT(*) FROM stg_customer)) AS failed_rows,
       'error' AS severity
UNION ALL
SELECT 'customer_id_unique',
       (SELECT COUNT(*) FROM (SELECT customer_id FROM stg_customer GROUP BY customer_id HAVING COUNT(*) > 1) d),
       'error'
UNION ALL
SELECT 'fact_grain_one_row_per_customer',
       (SELECT COUNT(*) FROM stg_customer) - (SELECT COUNT(*) FROM fact_customer_snapshot),
       'error'
UNION ALL
SELECT 'tenure_in_range_0_72',
       (SELECT COUNT(*) FROM stg_customer WHERE tenure_months NOT BETWEEN 0 AND 72),
       'error'
UNION ALL
SELECT 'monthly_charges_positive',
       (SELECT COUNT(*) FROM stg_customer WHERE monthly_charges <= 0 OR monthly_charges IS NULL),
       'error'
UNION ALL
SELECT 'contract_domain_valid',
       (SELECT COUNT(*) FROM stg_customer
         WHERE contract_type NOT IN ('Month-to-month', 'One year', 'Two year')),
       'error'
UNION ALL
-- TotalCharges should be roughly tenure * MonthlyCharges; >25% deviation is suspicious, not fatal
SELECT 'total_charges_plausible',
       (SELECT COUNT(*) FROM stg_customer
         WHERE tenure_months > 0
           AND ABS(total_charges - tenure_months * monthly_charges) > 0.25 * tenure_months * monthly_charges),
       'warning'
UNION ALL
SELECT 'total_charges_imputed_for_tenure_0',
       (SELECT COUNT(*) FROM stg_customer WHERE dq_total_charges_imputed = 1),
       'info'
UNION ALL
SELECT 'imputed_only_when_tenure_0',
       (SELECT COUNT(*) FROM stg_customer WHERE dq_total_charges_imputed = 1 AND tenure_months <> 0),
       'error';
