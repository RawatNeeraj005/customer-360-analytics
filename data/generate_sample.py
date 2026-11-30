"""Generate a SYNTHETIC Telco-churn-style sample that mirrors the Kaggle schema.

This is NOT the Kaggle data. It is a seeded, statistically plausible stand-in so every
SQL / Python file in the repo can be run end to end without a Kaggle login.

Schema (21 columns) follows the widely used IBM Telco Customer Churn layout that the
Kaggle dataset `danishmubashar/telco-customer-churn-80-accuracy` is described as using.
Schema assumed - verify after download.

Deliberate data-quality quirks reproduced from the public dataset so the cleaning layer
has something real to do:
  * TotalCharges is a text column and is blank (" ") for customers with tenure = 0
  * "No internet service" / "No phone service" appear as a third category in add-on columns

Usage:  python data/generate_sample.py            (writes data/sample/telco_churn_sample.csv)
        python data/generate_sample.py --rows 500 --seed 42
"""
from __future__ import annotations

import argparse
import csv
import math
import random
from pathlib import Path

COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents", "tenure",
    "PhoneService", "MultipleLines", "InternetService", "OnlineSecurity", "OnlineBackup",
    "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies", "Contract",
    "PaperlessBilling", "PaymentMethod", "MonthlyCharges", "TotalCharges", "Churn",
]

ADDONS = ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
          "StreamingTV", "StreamingMovies"]
ADDON_PRICE = {"OnlineSecurity": 5.0, "OnlineBackup": 5.0, "DeviceProtection": 5.0,
               "TechSupport": 5.0, "StreamingTV": 10.0, "StreamingMovies": 10.0}


def _yes(rng: random.Random, p: float) -> str:
    return "Yes" if rng.random() < p else "No"


def make_row(rng: random.Random, idx: int) -> dict:
    contract = rng.choices(["Month-to-month", "One year", "Two year"], [0.55, 0.21, 0.24])[0]
    tenure_cap = {"Month-to-month": 40, "One year": 60, "Two year": 72}[contract]
    # ~1.5% brand-new customers with tenure 0 (reproduces the blank TotalCharges quirk)
    tenure = 0 if rng.random() < 0.015 else max(1, min(72, int(rng.triangular(1, tenure_cap, tenure_cap * 0.35))))

    senior = 1 if rng.random() < 0.16 else 0
    partner = _yes(rng, 0.48)
    dependents = _yes(rng, 0.45 if partner == "Yes" else 0.12)

    phone = _yes(rng, 0.90)
    multiple = ("No phone service" if phone == "No" else _yes(rng, 0.47))
    internet = rng.choices(["DSL", "Fiber optic", "No"], [0.34, 0.44, 0.22])[0]

    row = {
        "customerID": f"SYN-{idx:05d}",
        "gender": rng.choice(["Female", "Male"]),
        "SeniorCitizen": senior,
        "Partner": partner,
        "Dependents": dependents,
        "tenure": tenure,
        "PhoneService": phone,
        "MultipleLines": multiple,
        "InternetService": internet,
        "Contract": contract,
        "PaperlessBilling": _yes(rng, 0.59),
        "PaymentMethod": rng.choices(
            ["Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"],
            [0.34, 0.23, 0.22, 0.21])[0],
    }

    monthly = 0.0
    if phone == "Yes":
        monthly += 20.0 + (5.0 if multiple == "Yes" else 0.0)
    if internet == "DSL":
        monthly += 25.0
    elif internet == "Fiber optic":
        monthly += 50.0
    for a in ADDONS:
        if internet == "No":
            row[a] = "No internet service"
        else:
            row[a] = _yes(rng, 0.40)
            if row[a] == "Yes":
                monthly += ADDON_PRICE[a]
    monthly = max(18.25, monthly + rng.uniform(-2.5, 2.5))
    row["MonthlyCharges"] = round(monthly, 2)

    # TotalCharges ~ tenure * monthly with price drift; blank text for tenure 0 (source quirk)
    row["TotalCharges"] = " " if tenure == 0 else f"{tenure * monthly * rng.uniform(0.93, 1.05):.2f}"

    # Churn generated from a known logistic process so the model has signal to find
    z = -1.6
    z += {"Month-to-month": 1.3, "One year": -0.4, "Two year": -1.6}[contract]
    z += -0.045 * tenure
    z += 0.7 if internet == "Fiber optic" else 0.0
    z += 0.55 if row["PaymentMethod"] == "Electronic check" else 0.0
    z += -0.5 if row.get("TechSupport") == "Yes" else 0.0
    z += -0.4 if row.get("OnlineSecurity") == "Yes" else 0.0
    z += 0.35 if senior else 0.0
    z += 0.25 if row["PaperlessBilling"] == "Yes" else 0.0
    p = 1.0 / (1.0 + math.exp(-z))
    row["Churn"] = "Yes" if rng.random() < p else "No"
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=500)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path,
                    default=Path(__file__).resolve().parent / "sample" / "telco_churn_sample.csv")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        for i in range(1, args.rows + 1):
            w.writerow(make_row(rng, i))
    print(f"wrote {args.rows} synthetic rows -> {args.out}")


if __name__ == "__main__":
    main()
