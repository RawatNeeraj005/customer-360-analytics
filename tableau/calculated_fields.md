# Tableau calculated fields

Data source: a single extract built from `fact_customer_snapshot` joined to its dimensions,
`seg_customer` and `churn_scores` (relationships in Tableau's logical layer, all 1:1 or many:1 on
the keys in [DataModel.md](../DataModel.md)). Field names below use the friendly names given in the data
source (rename on connect). Alternative: connect straight to the raw Telco CSV - the "Raw CSV" variants
are noted where they differ.

Definitions match `sql/04_kpi_views.sql`. These were written for Tableau Desktop 2023.x+ and are not
executed in this repo (no Tableau engine); the numbers they should return on the sample are listed at
the end so you can check your build.

## 1. Base flags and counts

```
// Churn Flag  (Raw CSV: from the text column)
IIF([Churn] = "Yes", 1, 0)

// Active Flag
1 - [Churn Flag]

// Customers
COUNTD([Customer ID])

// Churned Customers
SUM([Churn Flag])

// Active Customers
SUM([Active Flag])
```

## 2. Retention and churn

```
// Churn Rate
SUM([Churn Flag]) / COUNTD([Customer ID])

// Retention Rate
1 - [Churn Rate]

// Overall Churn Rate (FIXED, ignores every dimension filter; respects context filters)
{ FIXED : SUM([Churn Flag]) / COUNTD([Customer ID]) }

// Churn Rate vs Overall (pp)
[Churn Rate] - ATTR([Overall Churn Rate])

// Contract Churn Rate (FIXED per contract - used to colour customers by their contract's risk)
{ FIXED [Contract] : AVG([Churn Flag]) }

// Share of Churners (EXCLUDE: band's share of all churners in the view)
SUM([Churn Flag]) / ATTR({ EXCLUDE [Tenure Band] : SUM([Churn Flag]) })
```

## 3. Revenue, ARPU, CLV

```
// MRR Active
SUM(IIF([Active Flag] = 1, [Monthly Charges], 0))

// ARPU
[MRR Active] / [Active Customers]

// MRR Lost to Churn
SUM(IIF([Churn Flag] = 1, [Monthly Charges], 0))

// Avg CLV Active   (CLV Predicted comes from seg_customer)
AVG(IIF([Active Flag] = 1, [CLV Predicted], NULL))

// Customer Lifetime Months (FIXED at customer level - safe to drop on any viz)
{ FIXED [Customer ID] : MAX([Tenure Months]) }

// Avg Add-ons per Customer (INCLUDE: compute per customer, then average at view level)
AVG({ INCLUDE [Customer ID] : MAX([Addon Count]) })
```

## 4. Risk

```
// Tenure Band  (Raw CSV only; the star schema already has it)
IF [Tenure] <= 6 THEN "0-6 months"
ELSEIF [Tenure] <= 12 THEN "7-12 months"
ELSEIF [Tenure] <= 24 THEN "13-24 months"
ELSEIF [Tenure] <= 48 THEN "25-48 months"
ELSE "49-72 months" END

// Risk Score  (Raw CSV only; mirrors sql/03_segmentation_clv.sql)
IIF([Contract] = "Month-to-month", 3, 0)
+ IIF([Tenure] <= 12, 2, 0)
+ IIF([Internet Service] = "Fiber optic", 1, 0)
+ IIF([Payment Method] = "Electronic check", 1, 0)
+ IIF([Internet Service] <> "No" AND [Tech Support] = "No", 1, 0)
+ IIF([Internet Service] <> "No" AND [Online Security] = "No", 1, 0)
+ IIF([Senior Citizen] = 1, 1, 0)

// Risk Segment (parameterised thresholds: p.High Risk Min = 6, p.Medium Risk Min = 3)
IF [Risk Score] >= [p.High Risk Min] THEN "High"
ELSEIF [Risk Score] >= [p.Medium Risk Min] THEN "Medium"
ELSE "Low" END

// Revenue at Risk (Rule)
SUM(IIF([Active Flag] = 1 AND [Risk Segment] = "High", [Monthly Charges] * 12, 0))

// Revenue at Risk (Expected)  (probability from churn_scores)
SUM(IIF([Active Flag] = 1, [Churn Probability] * [Monthly Charges] * 12, 0))

// Revenue at Risk %
[Revenue at Risk (Expected)] / ([MRR Active] * 12)
```

## 5. Parameters and scenario

| Parameter | Type | Range | Default | Used by |
|---|---|---|---|---|
| `p.High Risk Min` | Integer | 3-10 | 6 | Risk Segment |
| `p.Medium Risk Min` | Integer | 1-6 | 3 | Risk Segment |
| `p.Save Rate` | Float | 0.00-0.50 step 0.05 | 0.20 | Revenue Retained (Scenario) |
| `p.Top N` | Integer | 10-100 | 25 | Customer call list (Top N filter on Revenue at Risk) |

```
// Revenue Retained (Scenario)
[Revenue at Risk (Expected)] * [p.Save Rate]

// Projected ARR After Churn (Scenario)
[MRR Active] * 12 - [Revenue at Risk (Expected)] + [Revenue Retained (Scenario)]

// Risk Segment Sort
CASE [Risk Segment] WHEN "High" THEN 1 WHEN "Medium" THEN 2 ELSE 3 END
```

## 6. Table calculations

```
// Cumulative share of revenue at risk (Pareto on the call list; compute using Customer ID)
RUNNING_SUM(SUM([Expected Annual Revenue at Risk])) / TOTAL(SUM([Expected Annual Revenue at Risk]))

// Customer rank by risk value
RANK_DENSE(SUM([Expected Annual Revenue at Risk]), 'desc')
```

## 7. Expected values on the synthetic sample (from `python sql/run_all.py`)

Use these to check a build against the sample. They are synthetic-sample values, not business results.

| Field | Expected |
|---|---|
| Customers | 500 |
| Churn Rate | 21.8% |
| ARPU | 60.65 |
| MRR Active | 23,712.39 |
| Revenue at Risk (Rule) | 68,070.12 |
| Churn Rate, Month-to-month | 35.3% |
