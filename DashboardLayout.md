# Dashboard Layout

One Power BI report, one design system, KPIs defined once in [DataModel.md](DataModel.md). The report is the
operational tool for the retention team and the overview page doubles as the leadership view. Wireframes are ASCII because
the dashboards cannot be rendered in this repo; capture real screenshots per
[screenshots/README.md](screenshots/README.md).

## Design rules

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

## Performance and governance notes

- Power BI: measures only (no calculated columns for KPIs); integer keys; hide keys; star schema keeps
  every visual to a single fact scan.
- KPI definitions live in DataModel.md; changes go through the SQL layer first, then the DAX measures.
