# Data Model

Star schema shared by Power BI and Tableau. Built by `sql/02_dimensional_model.sql` and
`sql/03_segmentation_clv.sql`; exported to `data/output/gold/` by `sql/run_all.py`.

## Grain and scope

- **Fact grain:** one row per customer, as of the extract date (snapshot). The public dataset has no
  monthly history, so there is no date dimension. If monthly billing history becomes available, add
  `fact_customer_month` (customer x month) and a conformed `dim_date`; every measure below still works
  with a "latest month" filter.
- **Churned customers stay in the fact** (`is_active = 0`). Measures decide whether they count.

## Tables

| Table | Type | Key | Rows (sample) | Notes |
|---|---|---|---|---|
| `fact_customer_snapshot` | Fact | `customer_key` | 500 | tenure, monthly/total charges, service counts, churn flags |
| `dim_customer` | Dimension | `customer_key` | 500 | gender, age group, household type |
| `dim_contract` | Dimension | `contract_key` | 3 | contract type, commitment months (sort key) |
| `dim_payment_method` | Dimension | `payment_method_key` | 4 | method, autopay flag |
| `dim_internet_service` | Dimension | `internet_service_key` | 3 | DSL / Fiber optic / None |
| `dim_tenure_band` | Dimension (static) | `tenure_band_key` | 5 | 0-6, 7-12, 13-24, 25-48, 49-72 months |
| `seg_customer` | 1:1 extension | `customer_key` | 500 | risk score/segment, value tier, CLV |
| `churn_scores` (Python) | 1:1 extension | `customer_id` | 500 | model probability, decile, band, expected revenue at risk |
| `cfg_parameters` | Config | `param_name` | 4 | margin, CLV horizon, risk thresholds |

## Fact columns

| Column | Type | Meaning |
|---|---|---|
| `tenure_months` | int | Months as a customer |
| `monthly_charges` | decimal | Current monthly bill |
| `total_charges` | decimal | Billed to date (0 for tenure-0 customers, see DQ flag) |
| `core_service_count` | int | Phone + internet (0-2) |
| `addon_count` | int | Multiple lines + 6 add-ons (0-7) |
| `has_online_security`, `has_tech_support`, `is_paperless`, `is_senior` | 0/1 | Risk drivers kept on the fact for fast filtering |
| `is_churned` / `is_active` | 0/1 | Complementary flags; summing either gives a count without a filter |

## Relationships (Power BI)

| From (many) | To (one) | Cardinality | Filter direction |
|---|---|---|---|
| FactCustomer[customer_key] | DimCustomer[customer_key] | 1:1 | Single (Dim -> Fact) |
| FactCustomer[contract_key] | DimContract[contract_key] | *:1 | Single |
| FactCustomer[payment_method_key] | DimPaymentMethod[payment_method_key] | *:1 | Single |
| FactCustomer[internet_service_key] | DimInternetService[internet_service_key] | *:1 | Single |
| FactCustomer[tenure_band_key] | DimTenureBand[tenure_band_key] | *:1 | Single |

**Modelling decision - fold the 1:1 extensions in Power Query.** `seg_customer` and `churn_scores` are
merged into the model rather than related separately:

- Attributes used to slice (`risk_segment`, `value_tier`, `model_risk_band`, `risk_decile`) go onto
  **DimCustomer**.
- Numbers that are aggregated (`clv_historic`, `clv_predicted`, `churn_probability`,
  `expected_annual_revenue_at_risk`) go onto **FactCustomer**.

This keeps a clean star (no 1:1 chains, no bidirectional filters) and avoids ambiguous paths.
`churn_scores` joins on `customer_id` -> look up `customer_key` through DimCustomer during the merge.

Sort-by-column settings: DimContract[contract_type] by `commitment_months`; DimTenureBand[tenure_band]
by `tenure_band_key`; risk segment by a 1/2/3 sort column (add in Power Query).

## KPI logic (single source of truth)

| KPI | SQL (where) | DAX measure | Tableau field |
|---|---|---|---|
| Churn Rate | `vw_kpi_overview.churn_rate` | `[Churn Rate]` | `Churn Rate` |
| Retention Rate | `vw_kpi_overview.retention_rate` | `[Retention Rate]` | `Retention Rate` |
| ARPU | `vw_kpi_overview.arpu_active` | `[ARPU]` | `ARPU` |
| MRR | `vw_kpi_overview.mrr_active` | `[MRR Active]` | `MRR Active` |
| CLV (predicted, avg active) | `vw_kpi_overview.avg_clv_active` | `[Avg CLV Active]` | `Avg CLV Active` |
| Revenue at Risk (rule) | `vw_kpi_overview.revenue_at_risk_annual` | `[Revenue at Risk (Rule)]` | `Revenue at Risk (Rule)` |
| Revenue at Risk (expected) | `churn_scores.expected_annual_revenue_at_risk` | `[Revenue at Risk (Expected)]` | `Revenue at Risk (Expected)` |
| Risk Segment | `seg_customer.risk_segment` | DimCustomer[risk_segment] | `Risk Segment` (calc) |

### CLV method

```
monthly_hazard(contract)   = churned customers / SUM(tenure_months)         -- exposure method
expected_lifetime_months   = MIN(clv_horizon_months, 1 / monthly_hazard)    -- geometric lifetime, capped
clv_historic               = total_charges * gross_margin_pct
clv_predicted (active)     = clv_historic + monthly_charges * gross_margin_pct * expected_lifetime_months
clv_predicted (churned)    = clv_historic
```

Assumptions to revisit on real data: constant hazard within a contract type; no discounting; margin = 100%
(revenue CLV) until cost data is available.

## Power BI model notes

- Storage: Import for the CSV build; Direct Lake on Fabric when the gold tables live in a Lakehouse.
- Hide all key columns and the raw 0/1 flags from report view; expose measures in display folders
  (`Base`, `Retention`, `Revenue`, `Risk`, `Scenario`).
- Counting customers uses `COUNTROWS(FactCustomer)` (one row per customer by design). If a future
  grain change makes customers repeat, switch to `DISTINCTCOUNTNOBLANK(FactCustomer[customer_key])`
  - never plain `DISTINCTCOUNT`, which counts a blank key as a value.
- Row-level security (if regions or account owners are added): role on DimCustomer filtering by owner
  email with `USERPRINCIPALNAME()`.
- Measures: [powerbi/measures.dax](powerbi/measures.dax).
