# Tableau Story - "Where our recurring revenue is leaking, and what to do first"

Audience: leadership and the Customer Success lead. Length: 7 story points, about 5 minutes.
Each point = one caption (the message) + one dashboard or sheet + what the presenter says + the
action it should trigger. Sheet and field names refer to [DashboardLayout.md](DashboardLayout.md) and
[tableau/calculated_fields.md](tableau/calculated_fields.md).

Numbers in square brackets are placeholders to be filled from the **full Kaggle dataset**. The
synthetic-sample value is shown only so a builder can check the calculation wiring.

---

### Point 1 - "One in [X] customers has left"
- **Visual:** D1 Health - KPI BANs (Customers, Churn Rate, Retention Rate, ARPU, MRR Active).
- **Say:** This is the size of the problem in one line: churn rate and the monthly revenue already lost.
- **Check (sample):** Churn Rate 21.8%, MRR Lost to Churn 7,368.23.
- **Leads to:** "Is churn spread evenly?" -> Point 2.

### Point 2 - "Month-to-month customers churn far more than contract customers"
- **Visual:** Churn rate by contract bar, reference line = `Overall Churn Rate` (FIXED LOD).
- **Say:** Contract commitment is the clearest separator. Show the gap in percentage points with
  `Churn Rate vs Overall (pp)`.
- **Check (sample):** 35.3% / 7.8% / 4.3% for month-to-month / one year / two year.
- **Action it supports:** contract-upgrade offer test.

### Point 3 - "Churn is concentrated early in the lifecycle"
- **Visual:** Tenure retention line + `Share of Churners` (EXCLUDE LOD) columns.
- **Say:** Most churners leave in their first two years; onboarding and the first renewal moment
  matter more than late-life loyalty campaigns.
- **Check (sample):** 0-24 month bands hold about 90% of churners.
- **Action:** early-tenure onboarding journey.

### Point 4 - "Billing and service mix add risk on top of contract"
- **Visual:** D2 Drivers diverging bar (payment method, internet service, tech support) vs overall.
- **Say:** Electronic-check payers and fiber customers without support/security add-ons churn above
  average. These are hypotheses, not causes - see BusinessInsights.md for how to test them.
- **Action:** autopay migration and support-bundle offers as A/B tests.

### Point 5 - "We can name the customers most likely to leave"
- **Visual:** Segment back-test bar (observed churn by Risk Segment) next to model decile lift.
- **Say:** A simple, explainable score already separates High from Low risk; the logistic model is the
  challenger. Show that High-risk observed churn is several times Low-risk churn.
- **Check (sample):** High 45.8%, Medium 18.6%, Low 2.1% observed churn.
- **Action:** adopt the rule score now, review the model on full data.

### Point 6 - "Revenue at risk is concentrated in a few cells"
- **Visual:** D3 Risk x Value highlight table + Pareto table calc (cumulative % of revenue at risk).
- **Say:** High-risk Gold/Platinum customers carry a disproportionate share of revenue at risk. This is
  where save-team time goes first. Filter action drives the Top N call list.
- **Action:** weekly call list = Top `p.Top N` by expected revenue at risk.

### Point 7 - "What a save programme could be worth"
- **Visual:** D4 Scenario - `p.Save Rate` slider, Revenue Retained (Scenario), Projected ARR.
- **Say:** If the programme saves [p] of at-risk revenue, this is the ARR protected. The slider is an
  assumption, not a forecast; the real save rate comes from the pilot.
- **Ask:** approve a controlled pilot on High-risk customers with a holdout group, success metric =
  churn rate difference treated vs control after 90 days.

---

## Story formatting
- Caption style: message headline, max 12 words. Navigator: numbered buttons.
- Keep filters consistent: use a single context filter (if any) applied to all worksheets.
- Annotate one data point per point at most; remove gridlines; label values directly.
