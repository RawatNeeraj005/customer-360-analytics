# Dashboard Layout

Two tools, one design system, same KPIs. Power BI is the operational report (daily use by the
retention team); Tableau carries the analytical Story for leadership. Wireframes are ASCII because
the dashboards cannot be rendered in this repo; capture real screenshots per
[screenshots/README.md](screenshots/README.md).

## Design rules (both tools)

- 16:9 canvas, 1280 x 720. Top row = KPI cards, left-to-right in the order a reader asks questions:
  size -> health -> money -> risk.
- One accent colour for "risk / churn" (red family) and one neutral for everything else. Risk segment
  colours are fixed: High = dark red, Medium = amber, Low = grey. Never use red/green as the only cue;
  labels carry the value.
- Every KPI card shows the value plus one comparison (vs overall base or vs scenario).
- Slicers in a left rail on every page and synced: Contract, Internet Service, Payment Method, Tenure
  Band, Risk Segment, Value Tier.
- Titles state the message ("Month-to-month drives most churn"), not the chart type.

## Power BI pages

### Page 1 - Executive Overview

```
+--------------------------------------------------------------------------------+
| Customer 360 - Executive Overview                          [as of extract date] |
+---------+---------+---------+---------+---------+---------+--------------------+
|Customers| Churn % |Retention|  ARPU   |   MRR   |Avg CLV  | Revenue at Risk    |
|  card   | card    |  card   |  card   |  card   | card    | (Expected) card    |
+---------+---------+---------+---------+---------+---------+--------------------+
| Slicer  | Churn rate by contract     | Retention by tenure band (line)          |
| rail    | (clustered bar, sorted by  | + Share of churners (column, 2nd axis)   |
|         |  commitment months)        |                                          |
|         +----------------------------+------------------------------------------+
|         | MRR: active vs lost to     | Churn rate vs overall by driver          |
|         | churn (100% stacked bar    | (diverging bar: payment, internet,       |
|         |  by contract)              |  tech support)                           |
+---------+----------------------------+------------------------------------------+
```
Measures: `[Customers]`, `[Churn Rate]`, `[Retention Rate]`, `[ARPU]`, `[MRR Active]`,
`[Avg CLV Active]`, `[Revenue at Risk (Expected)]`, `[Share of Churners]`, `[Churn Rate vs Overall (pp)]`.

### Page 2 - Risk & Retention Targeting

```
+--------------------------------------------------------------------------------+
| High-risk active | Revenue at Risk | Revenue at Risk % | Avg churn probability  |
+------------------+-----------------+-------------------+------------------------+
| Risk x Value matrix (matrix visual: rows Risk Segment, cols Value Tier,        |
| values Active Customers + ARR; conditional formatting on ARR)                   |
+-------------------------------------------+------------------------------------+
| Customer call list (table, Top N = 25 by  | Segment back-test (bar):            |
| Revenue at Risk (Expected): customer_id,  | Observed Churn Rate in Segment for  |
| contract, tenure, MRR, probability, band) | High / Medium / Low                 |
+-------------------------------------------+------------------------------------+
```
Drill-through from the matrix to Page 4 (Customer Detail) on `DimCustomer[customer_id]`.

### Page 3 - Revenue & Lifetime Value

```
+---------------------------------------------------------------------------+
| ARR Active | MRR Lost to Churn | Revenue Churn Rate | Total CLV Active     |
+------------+-------------------+--------------------+---------------------+
| Avg CLV by value tier and contract   | ARPU by internet service x add-on    |
| (clustered column)                   | count (heatmap matrix)               |
+--------------------------------------+-------------------------------------+
| What-if: Save Rate slider -> Revenue Retained (Scenario) and Projected ARR  |
| After Churn (Scenario) cards + waterfall: ARR -> at risk -> retained -> ARR |
+---------------------------------------------------------------------------+
```

### Page 4 - Customer Detail (drill-through, hidden from navigation)

Card strip for one customer: tenure, contract, monthly charges, CLV historic/predicted, risk score,
model probability, top drivers that apply to this customer (from rule components).

### Tooltip page
Report-page tooltip on any contract/segment visual: customers, churn rate, ARPU, revenue at risk.

## Tableau dashboards

| Dashboard | Purpose | Main sheets |
|---|---|---|
| D1 Health | Base size, churn, retention, ARPU, MRR | KPI BANs, churn by contract bar, tenure retention line |
| D2 Drivers | Why customers leave | Driver diverging bar (Churn Rate vs Overall), contract x internet heatmap, add-on count vs churn |
| D3 Risk & Value | Who to save first | Risk x Value highlight table, Pareto of revenue at risk (table calc), Top N call list |
| D4 Scenario | What a save programme could be worth | `p.Save Rate` slider, Revenue Retained, Projected ARR |

Dashboard actions: filter action from D3 highlight table to the call list; highlight action on Risk
Segment across sheets; parameter action to set `p.High Risk Min` from a clicked bar.

The Story built from these dashboards is in [TableauStory.md](TableauStory.md).

## Performance and governance notes

- Power BI: measures only (no calculated columns for KPIs); integer keys; hide keys; star schema keeps
  every visual to a single fact scan.
- Tableau: extract with only the columns used; FIXED LODs are computed once per extract refresh when
  materialised; avoid row-level `IIF` on strings in large extracts by using the 0/1 flags from gold.
- Both: KPI definitions live in DataModel.md; changes go through the SQL layer first, then both tools.
