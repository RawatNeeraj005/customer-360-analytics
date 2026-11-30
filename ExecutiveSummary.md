# Executive Summary - Customer 360 Intelligence Platform

*Portfolio reference implementation on the public Kaggle Telco Customer Churn dataset. Figures quoted
here come from a 500-row synthetic sample and only demonstrate that the solution works; they are not
results for any real business.*

## The decision this supports
Where to spend a limited retention budget so that the most recurring revenue is protected.

## What was built
- **One set of KPI definitions** - churn, retention, ARPU, MRR, Customer Lifetime Value, Revenue at
  Risk - implemented identically in SQL, Power BI, Tableau and Python.
- **A SQL analytics layer** (bronze -> silver -> gold star schema) with a data-quality gate that stops
  a bad file from reaching dashboards.
- **Two risk views:** an explainable 7-factor rule score anyone can audit, and a logistic-regression
  model as challenger, both producing High / Medium / Low segments.
- **Dashboards:** a Power BI operational report (overview, targeting, revenue, customer drill-through)
  and a 7-point Tableau Story for leadership.

## What the sample run demonstrates (synthetic data)
| Check | Result on sample |
|---|---|
| Pipeline builds end to end, all error-level DQ checks pass | Yes (9 checks, 0 failures) |
| Rule score separates risk | High 45.8% vs Low 2.1% observed churn |
| Model ranks better than random | Hold-out ROC AUC 0.77, top-decile lift 2.7x |
| Revenue at Risk is measurable by segment | 68,070 annualized (rule-based) |

## Hypotheses to confirm on the full dataset
1. Contract commitment is the strongest churn separator.
2. Churn concentrates in the first 24 months.
3. Payment method and support add-ons add risk on top of contract.
4. Revenue at risk concentrates in high-value, high-risk accounts.

## Recommended next steps
1. Run the pipeline on the full Kaggle file and confirm or reject each hypothesis
   ([BusinessInsights.md](BusinessInsights.md)).
2. Replace the 100% margin assumption with real service margins.
3. Launch a controlled save pilot on High-risk customers with a holdout group; measure 90-day churn.
4. Set the call-list size from save-team capacity and offer cost, not a fixed probability threshold.

## Expected (target) outcomes - to be measured, not claimed
- Retention effort concentrated on the segment holding most revenue at risk.
- A measured save rate from the pilot, replacing the scenario slider assumption.
- One agreed churn number across Finance, Customer Success and Marketing.
