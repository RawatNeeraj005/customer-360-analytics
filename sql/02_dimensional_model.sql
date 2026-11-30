-- =============================================================================
-- 02_dimensional_model.sql
-- Silver -> Gold: star schema for BI (Power BI / Tableau read these tables).
--
--   dim_customer ─┐
--   dim_contract ─┤
--   dim_payment  ─┼──< fact_customer_snapshot   (grain: one row per customer, as of extract date)
--   dim_internet ─┤
--   dim_tenure_band┘
--
-- Surrogate keys are generated with ROW_NUMBER() over a stable business key so a
-- rebuild on the same data yields the same keys. In Fabric Warehouse use IDENTITY
-- or a hash key instead if the dimension is loaded incrementally.
-- =============================================================================

-- ---------- dim_contract ------------------------------------------------------
DROP TABLE IF EXISTS dim_contract;
CREATE TABLE dim_contract AS
SELECT
    ROW_NUMBER() OVER (ORDER BY commitment_months) AS contract_key,
    contract_type,
    commitment_months
FROM (
    SELECT DISTINCT
        contract_type,
        CASE contract_type WHEN 'Month-to-month' THEN 1
                           WHEN 'One year'       THEN 12
                           WHEN 'Two year'       THEN 24 END AS commitment_months
    FROM stg_customer
) d;

-- ---------- dim_payment_method ------------------------------------------------
DROP TABLE IF EXISTS dim_payment_method;
CREATE TABLE dim_payment_method AS
SELECT
    ROW_NUMBER() OVER (ORDER BY payment_method) AS payment_method_key,
    payment_method,
    is_autopay
FROM (SELECT DISTINCT payment_method, is_autopay FROM stg_customer) d;

-- ---------- dim_internet_service ----------------------------------------------
DROP TABLE IF EXISTS dim_internet_service;
CREATE TABLE dim_internet_service AS
SELECT
    ROW_NUMBER() OVER (ORDER BY internet_service) AS internet_service_key,
    internet_service
FROM (SELECT DISTINCT internet_service FROM stg_customer) d;

-- ---------- dim_tenure_band (static, conformed) --------------------------------
DROP TABLE IF EXISTS dim_tenure_band;
CREATE TABLE dim_tenure_band (
    tenure_band_key INTEGER PRIMARY KEY,
    tenure_band     TEXT NOT NULL,
    min_months      INTEGER NOT NULL,
    max_months      INTEGER NOT NULL
);
INSERT INTO dim_tenure_band VALUES
    (1, '0-6 months',   0,  6),
    (2, '7-12 months',  7, 12),
    (3, '13-24 months', 13, 24),
    (4, '25-48 months', 25, 48),
    (5, '49-72 months', 49, 72);

-- ---------- dim_customer -------------------------------------------------------
DROP TABLE IF EXISTS dim_customer;
CREATE TABLE dim_customer AS
SELECT
    ROW_NUMBER() OVER (ORDER BY customer_id) AS customer_key,
    customer_id,
    gender,
    CASE WHEN is_senior = 1 THEN 'Senior' ELSE 'Non-senior' END AS age_group,
    CASE WHEN has_partner = 1 AND has_dependents = 1 THEN 'Family'
         WHEN has_partner = 1                         THEN 'Couple'
         WHEN has_dependents = 1                      THEN 'Single parent'
         ELSE 'Single' END                                       AS household_type
FROM stg_customer;

-- ---------- fact_customer_snapshot ---------------------------------------------
DROP TABLE IF EXISTS fact_customer_snapshot;
CREATE TABLE fact_customer_snapshot AS
SELECT
    c.customer_key,
    dc.contract_key,
    dp.payment_method_key,
    di.internet_service_key,
    tb.tenure_band_key,
    s.tenure_months,
    s.monthly_charges,
    s.total_charges,
    s.has_phone + CASE WHEN s.internet_service <> 'None' THEN 1 ELSE 0 END      AS core_service_count,
    s.has_multiple_lines + s.has_online_security + s.has_online_backup
      + s.has_device_protection + s.has_tech_support + s.has_streaming_tv
      + s.has_streaming_movies                                                 AS addon_count,
    s.has_online_security,
    s.has_tech_support,
    s.is_paperless,
    s.is_senior,
    s.is_churned,
    1 - s.is_churned                                                           AS is_active
FROM stg_customer s
JOIN dim_customer         c  ON c.customer_id       = s.customer_id
JOIN dim_contract         dc ON dc.contract_type    = s.contract_type
JOIN dim_payment_method   dp ON dp.payment_method   = s.payment_method
JOIN dim_internet_service di ON di.internet_service = s.internet_service
JOIN dim_tenure_band      tb ON s.tenure_months BETWEEN tb.min_months AND tb.max_months;
