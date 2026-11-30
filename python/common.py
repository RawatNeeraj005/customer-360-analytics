"""Shared loading / cleaning so EDA, the model and the SQL layer apply identical rules."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "data" / "sample" / "telco_churn_sample.csv"
OUTPUT_DIR = ROOT / "data" / "output"

CATEGORICAL = ["gender", "Partner", "Dependents", "PhoneService", "MultipleLines",
               "InternetService", "OnlineSecurity", "OnlineBackup", "DeviceProtection",
               "TechSupport", "StreamingTV", "StreamingMovies", "Contract",
               "PaperlessBilling", "PaymentMethod"]
NUMERIC = ["SeniorCitizen", "tenure", "MonthlyCharges", "TotalCharges"]
TARGET = "Churn"


def load_clean(csv_path: Path | str = DEFAULT_CSV) -> pd.DataFrame:
    """Load the Telco extract and apply the same cleaning as sql/01_staging_clean.sql."""
    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    df = df.apply(lambda s: s.str.strip())
    df["SeniorCitizen"] = df["SeniorCitizen"].astype(int)
    df["tenure"] = df["tenure"].astype(int)
    df["MonthlyCharges"] = df["MonthlyCharges"].astype(float)
    # Blank TotalCharges only occurs for tenure 0 (not yet billed) -> 0, not NULL
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"].replace("", "0"), errors="raise")
    df["churn_flag"] = (df[TARGET] == "Yes").astype(int)
    return df
