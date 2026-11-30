-- =============================================================================
-- 01_staging_clean.sql
-- Bronze -> Silver: type-cast, clean and standardise the raw Telco churn extract.
--
-- Input : raw_telco_churn      (CSV loaded as-is, every column TEXT)
-- Output: stg_customer         (one typed, cleaned row per customer)
--
-- Dialect: written in portable ANSI SQL and validated on SQLite 3 (sql/run_all.py).
-- T-SQL / Fabric Warehouse notes are inline where syntax differs.
-- =============================================================================

DROP TABLE IF EXISTS stg_customer;

CREATE TABLE stg_customer AS
SELECT
    TRIM(customerID)                                         AS customer_id,
    TRIM(gender)                                             AS gender,
    CAST(SeniorCitizen AS INTEGER)                           AS is_senior,        -- 0/1 in source
    CASE WHEN TRIM(Partner)    = 'Yes' THEN 1 ELSE 0 END     AS has_partner,
    CASE WHEN TRIM(Dependents) = 'Yes' THEN 1 ELSE 0 END     AS has_dependents,
    CAST(tenure AS INTEGER)                                  AS tenure_months,

    -- Services: collapse "No internet service" / "No phone service" to 0 and keep
    -- the "has the base service at all" signal in its own column.
    CASE WHEN TRIM(PhoneService) = 'Yes' THEN 1 ELSE 0 END   AS has_phone,
    CASE WHEN TRIM(MultipleLines) = 'Yes' THEN 1 ELSE 0 END  AS has_multiple_lines,
    CASE WHEN TRIM(InternetService) = 'No' THEN 'None'
         ELSE TRIM(InternetService) END                      AS internet_service,  -- DSL | Fiber optic | None
    CASE WHEN TRIM(OnlineSecurity)   = 'Yes' THEN 1 ELSE 0 END AS has_online_security,
    CASE WHEN TRIM(OnlineBackup)     = 'Yes' THEN 1 ELSE 0 END AS has_online_backup,
    CASE WHEN TRIM(DeviceProtection) = 'Yes' THEN 1 ELSE 0 END AS has_device_protection,
    CASE WHEN TRIM(TechSupport)      = 'Yes' THEN 1 ELSE 0 END AS has_tech_support,
    CASE WHEN TRIM(StreamingTV)      = 'Yes' THEN 1 ELSE 0 END AS has_streaming_tv,
    CASE WHEN TRIM(StreamingMovies)  = 'Yes' THEN 1 ELSE 0 END AS has_streaming_movies,

    TRIM(Contract)                                           AS contract_type,
    CASE WHEN TRIM(PaperlessBilling) = 'Yes' THEN 1 ELSE 0 END AS is_paperless,
    TRIM(PaymentMethod)                                      AS payment_method,
    CASE WHEN TRIM(PaymentMethod) LIKE '%(automatic)' THEN 1 ELSE 0 END AS is_autopay,

    CAST(MonthlyCharges AS REAL)                             AS monthly_charges,
    -- Source quirk: TotalCharges is text and blank for tenure = 0 customers.
    -- They have not been billed yet, so 0 is the correct business value (not NULL).
    -- T-SQL: COALESCE(TRY_CAST(NULLIF(TRIM(TotalCharges), '') AS DECIMAL(12,2)), 0)
    COALESCE(CAST(NULLIF(TRIM(TotalCharges), '') AS REAL), 0.0) AS total_charges,
    CASE WHEN NULLIF(TRIM(TotalCharges), '') IS NULL THEN 1 ELSE 0 END AS dq_total_charges_imputed,

    CASE WHEN TRIM(Churn) = 'Yes' THEN 1 ELSE 0 END          AS is_churned
FROM raw_telco_churn
WHERE NULLIF(TRIM(customerID), '') IS NOT NULL;
