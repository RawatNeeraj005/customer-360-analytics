# Business Insights - hypotheses and validation plan

**Read this first.** Everything in the "Observed on the synthetic sample" column comes from running
`python sql/run_all.py` and `python python/churn_model.py` (seed 42, 500 synthetic rows). The sample's
churn was *generated* from a logistic process that the author designed to resemble patterns commonly
reported for the public Telco dataset. So the sample can confirm that the pipeline measures these
patterns correctly - it cannot confirm that the patterns are true. Each item is a **hypothesis to
validate on the full Kaggle file**, and, beyond that, a causal question for an experiment.

## Hypotheses

| # | Hypothesis | Observed on the synthetic sample | How to validate on full data | Decision it informs |
|---|---|---|---|---|
| H1 | Month-to-month customers churn several times more than contract customers | 35.3% vs 7.8% (1-yr) vs 4.3% (2-yr) | `vw_churn_by_contract`; chi-square test on contract x churn | Contract-upgrade offer |
| H2 | Churn is concentrated in the first 24 months | 0-24 month bands hold 89.9% of churners; retention 59.8% at 7-12 months vs 93.5% at 25-48 | `vw_retention_by_tenure`; if dates exist, a Kaplan-Meier curve | Onboarding / first-renewal journey |
| H3 | Electronic-check payers churn more than autopay customers | 27.3% vs 20.8% (bank transfer) and 14.9% (credit card) | `vw_churn_drivers`; logistic coefficient controlling for contract | Autopay migration incentive |
| H4 | Fiber customers churn more than DSL, despite paying more | 30.0% vs 15.3% | Driver view + model odds ratio (sample: 2.55) | Fiber price/quality review |
| H5 | Tech support / online security add-ons are associated with lower churn | Tech support 18.1% vs 26.8% without (internet customers) | Model odds ratio (sample: 0.54 for tech support) + matched comparison | Support bundle test |
| H6 | A 7-factor rule score separates risk well enough to act on now | Observed churn High 45.8% / Medium 18.6% / Low 2.1% | `vw_risk_segment_backtest` on full data; compare AUC of rule score vs model | Ship the rule score as v1 |
| H7 | A transparent logistic model adds lift over random targeting | Hold-out ROC AUC 0.77, CV5 AUC 0.76 +/- 0.06, top-decile lift 2.7x | Same script with `--csv`; add calibration curve and time-based split if dates exist | Use model deciles for call list |
| H8 | Revenue at risk is concentrated in high-value, high-risk accounts | High-risk Gold + Platinum = 80% of rule-based Revenue at Risk (54,537.84 of 68,070.12) | `vw_risk_value_matrix` | Prioritise save-team capacity |

Notes on the sample numbers:
- H5: in the generator, add-ons are assigned independently of contract and tenure, so the sample has no
  confounding by design. Real customers who buy support are likely to differ in other ways (tenure,
  contract), so on full data read the model coefficient (which controls for contract and tenure) as an
  association only; neither number is causal.
- H7: precision at the 0.5 threshold was 0.39 with recall 0.74 (class-weighted model). The threshold
  should be set from save-team capacity and offer cost, not left at 0.5.
- H8: part of this is mechanical - fiber raises both monthly charges and the risk score - so value tier
  and risk are not independent. Report it as concentration, not as a separate driver.

## What would change the plan

- If H1 holds but H3 does not (payment method is not significant once contract is controlled), drop the
  autopay incentive and put budget into contract upgrades.
- If the rule score's AUC on full data is within ~0.02 of the model's, keep the rule score in production:
  it is cheaper to run and easier to explain.
- If Revenue at Risk is not concentrated (H8 fails), switch from a targeted call list to a broad
  lifecycle programme.

## Experiment design (for the save pilot proposed in ExecutiveSummary.md)

- Population: active High-risk customers.
- Randomise into treatment (save offer) and holdout (no contact), stratified by contract and value tier.
- Primary metric: 90-day churn rate difference. Secondary: ARPU change (discount cost), CLV.
- Minimum detectable effect and sample size to be computed from the full-data base churn rate.

## Open questions (need business input)

1. Real gross margin per service, to replace `gross_margin_pct = 1.00` in CLV.
2. Is churn voluntary only, or does the flag include non-payment disconnects? Changes the save strategy.
3. Cost of each retention offer, needed to turn Revenue Retained into net value.
4. Extract date and whether a monthly history exists (would allow true monthly churn and survival curves).
