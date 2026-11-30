"""Exploratory data analysis for the Customer 360 dataset.

    python python/eda.py                 # synthetic sample
    python python/eda.py --csv <file>    # full Kaggle file after download

Prints profile + churn-rate tables and writes PNG charts to data/output/figures/.
Numbers produced on the synthetic sample describe the SAMPLE only.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from common import CATEGORICAL, DEFAULT_CSV, NUMERIC, OUTPUT_DIR, load_clean  # noqa: E402


def churn_table(df: pd.DataFrame, col: str) -> pd.DataFrame:
    t = df.groupby(col).agg(customers=("churn_flag", "size"), churn_rate=("churn_flag", "mean"))
    return t.sort_values("churn_rate", ascending=False).round(3)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    args = ap.parse_args()
    df = load_clean(args.csv)
    fig_dir = OUTPUT_DIR / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    print(f"rows={len(df)}  columns={df.shape[1] - 1}  source={args.csv.name}")
    print(f"null cells after cleaning: {int(df.isna().sum().sum())}")
    print(f"overall churn rate: {df['churn_flag'].mean():.3f}")
    print("\nnumeric profile:\n", df[NUMERIC].describe().round(2).T)

    print("\nmean of numeric features by churn status:")
    print(df.groupby("Churn")[["tenure", "MonthlyCharges", "TotalCharges"]].mean().round(2))

    for col in ["Contract", "InternetService", "PaymentMethod", "TechSupport", "OnlineSecurity"]:
        print(f"\nchurn by {col}:\n{churn_table(df, col)}")

    # Charts: one message per chart, saved for the README / BusinessInsights.md
    ct = churn_table(df, "Contract").reindex(["Month-to-month", "One year", "Two year"])
    ax = ct["churn_rate"].plot(kind="bar", color="#4C6EF5", rot=0)
    ax.set(title="Churn rate by contract (synthetic sample)", ylabel="Churn rate", xlabel="")
    plt.tight_layout(); plt.savefig(fig_dir / "churn_by_contract.png", dpi=120); plt.close()

    bins = [-1, 6, 12, 24, 48, 72]
    labels = ["0-6", "7-12", "13-24", "25-48", "49-72"]
    tb = df.assign(band=pd.cut(df["tenure"], bins=bins, labels=labels)) \
           .groupby("band", observed=True)["churn_flag"].mean()
    ax = tb.plot(kind="line", marker="o", color="#4C6EF5")
    ax.set(title="Churn rate by tenure band, months (synthetic sample)", ylabel="Churn rate", xlabel="")
    plt.tight_layout(); plt.savefig(fig_dir / "churn_by_tenure.png", dpi=120); plt.close()

    ax = df.boxplot(column="MonthlyCharges", by="Churn", grid=False)
    ax.set(title="Monthly charges by churn status (synthetic sample)", xlabel="Churn", ylabel="USD / month")
    plt.suptitle(""); plt.tight_layout(); plt.savefig(fig_dir / "charges_by_churn.png", dpi=120); plt.close()

    assert set(CATEGORICAL) <= set(df.columns), "schema drift: categorical column missing"
    print(f"\nwrote 3 charts -> {fig_dir}")


if __name__ == "__main__":
    main()
