"""Build the SQL analytics layer on SQLite and print every KPI view.

Standard library only (sqlite3 + csv), so it runs on any Python 3.10+.

    python sql/run_all.py                                  # uses data/sample/telco_churn_sample.csv
    python sql/run_all.py --csv path/to/WA_Fn-UseC_-Telco-Customer-Churn.csv   # full Kaggle file

Outputs
    data/output/customer360.db          SQLite database with staging, star schema and views
    data/output/gold/*.csv              Star-schema tables for Power BI / Tableau import
Exit code 1 if any 'error'-severity data-quality check fails.
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"
SCRIPTS = ["01_staging_clean.sql", "02_dimensional_model.sql", "03_segmentation_clv.sql",
           "04_kpi_views.sql", "05_data_quality_checks.sql"]
GOLD_TABLES = ["dim_customer", "dim_contract", "dim_payment_method", "dim_internet_service",
               "dim_tenure_band", "fact_customer_snapshot", "seg_customer"]
REPORT_VIEWS = ["vw_kpi_overview", "vw_churn_by_contract", "vw_retention_by_tenure",
                "vw_risk_segment_backtest", "vw_risk_value_matrix", "vw_churn_drivers"]


def load_raw(con: sqlite3.Connection, csv_path: Path) -> int:
    with csv_path.open(newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        rows = list(reader)
    con.execute("DROP TABLE IF EXISTS raw_telco_churn")
    cols = ", ".join(f'"{c}" TEXT' for c in header)          # bronze: everything lands as text
    con.execute(f"CREATE TABLE raw_telco_churn ({cols})")
    con.executemany(f"INSERT INTO raw_telco_churn VALUES ({', '.join('?' * len(header))})", rows)
    return len(rows)


def print_query(con: sqlite3.Connection, title: str, sql: str) -> list[tuple]:
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    rows = cur.fetchall()
    print(f"\n-- {title} ({len(rows)} rows)")
    widths = [max(len(str(n)), *(len(str(r[i])) for r in rows)) if rows else len(n) for i, n in enumerate(names)]
    print("  ".join(n.ljust(w) for n, w in zip(names, widths)))
    for r in rows:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=ROOT / "data" / "sample" / "telco_churn_sample.csv")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "output" / "customer360.db")
    args = ap.parse_args()

    args.db.parent.mkdir(parents=True, exist_ok=True)
    if args.db.exists():
        args.db.unlink()
    con = sqlite3.connect(args.db)
    n = load_raw(con, args.csv)
    print(f"loaded {n} raw rows from {args.csv.name} (SQLite {sqlite3.sqlite_version})")

    for script in SCRIPTS:
        con.executescript((SQL_DIR / script).read_text(encoding="utf-8"))
        print(f"ran {script}")
    con.commit()

    for v in REPORT_VIEWS:
        print_query(con, v, f"SELECT * FROM {v}")

    dq = print_query(con, "vw_dq_results", "SELECT * FROM vw_dq_results")
    failures = [r for r in dq if r[2] == "error" and r[1] > 0]

    gold = ROOT / "data" / "output" / "gold"
    gold.mkdir(parents=True, exist_ok=True)
    for t in GOLD_TABLES:
        cur = con.execute(f"SELECT * FROM {t}")
        with (gold / f"{t}.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow([d[0] for d in cur.description])
            w.writerows(cur.fetchall())
    print(f"\nexported {len(GOLD_TABLES)} gold tables -> {gold}")
    con.close()

    if failures:
        print(f"DATA QUALITY FAILED: {[f[0] for f in failures]}")
        return 1
    print("all error-severity data-quality checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
