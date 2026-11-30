"""Transparent churn-risk model: scaled, one-hot logistic regression (scikit-learn).

Why logistic regression rather than a boosted ensemble?
  * Coefficients convert to odds ratios a retention manager can read.
  * On the public Telco data, simple linear models are widely reported to be
    competitive with tree ensembles; validate that claim on the full file.

    python python/churn_model.py                  # synthetic sample, seed 42
    python python/churn_model.py --csv <file>     # full Kaggle file

Outputs (data/output/):
    churn_scores.csv     customer_id, churn_probability, risk_decile, model_risk_band,
                         expected_annual_revenue_at_risk  (BI tools join on customer_id)
    model_metrics.json   hold-out + cross-validated metrics, odds ratios, run metadata

All metrics printed on the synthetic sample are SAMPLE metrics. The sample's churn was
generated from a known logistic process, so high scores here say the pipeline works,
not that the model will score the same on real customers.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from common import CATEGORICAL, DEFAULT_CSV, OUTPUT_DIR, load_clean

SEED = 42
NUMERIC_FEATURES = ["SeniorCitizen", "tenure", "MonthlyCharges"]
# TotalCharges is ~tenure x MonthlyCharges -> excluded to avoid collinearity that makes
# coefficients unreadable. Kept in the data model for CLV.


def build_pipeline() -> Pipeline:
    pre = ColumnTransformer([
        ("num", StandardScaler(), NUMERIC_FEATURES),
        ("cat", OneHotEncoder(drop="first", handle_unknown="ignore"), CATEGORICAL),
    ])
    clf = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000, random_state=SEED)
    return Pipeline([("prep", pre), ("clf", clf)])


def top_decile_lift(y_true: np.ndarray, proba: np.ndarray) -> float:
    k = max(1, int(round(len(proba) * 0.10)))
    idx = np.argsort(-proba)[:k]
    return float(y_true[idx].mean() / y_true.mean())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    ap.add_argument("--threshold", type=float, default=0.5)
    args = ap.parse_args()

    df = load_clean(args.csv)
    X = df[NUMERIC_FEATURES + CATEGORICAL]
    y = df["churn_flag"].to_numpy()

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, stratify=y, random_state=SEED)
    pipe = build_pipeline()

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    cv_auc = cross_val_score(pipe, X_tr, y_tr, cv=cv, scoring="roc_auc")

    pipe.fit(X_tr, y_tr)
    proba_te = pipe.predict_proba(X_te)[:, 1]
    pred_te = (proba_te >= args.threshold).astype(int)

    baseline = DummyClassifier(strategy="prior").fit(X_tr, y_tr)
    tn, fp, fn, tp = confusion_matrix(y_te, pred_te).ravel()

    metrics = {
        "data_source": args.csv.name,
        "data_is_synthetic_sample": args.csv.resolve() == DEFAULT_CSV.resolve(),
        "rows": int(len(df)), "train_rows": int(len(y_tr)), "test_rows": int(len(y_te)),
        "churn_rate": round(float(y.mean()), 4),
        "seed": SEED, "threshold": args.threshold,
        "cv5_roc_auc_mean": round(float(cv_auc.mean()), 4),
        "cv5_roc_auc_std": round(float(cv_auc.std()), 4),
        "test_roc_auc": round(float(roc_auc_score(y_te, proba_te)), 4),
        "test_pr_auc": round(float(average_precision_score(y_te, proba_te)), 4),
        "test_precision": round(float(precision_score(y_te, pred_te, zero_division=0)), 4),
        "test_recall": round(float(recall_score(y_te, pred_te)), 4),
        "test_brier": round(float(brier_score_loss(y_te, proba_te)), 4),
        "baseline_brier_prior": round(float(brier_score_loss(y_te, baseline.predict_proba(X_te)[:, 1])), 4),
        "test_top_decile_lift": round(top_decile_lift(y_te, proba_te), 2),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }

    # Odds ratios per standardised / one-hot feature (exp(coef))
    names = pipe.named_steps["prep"].get_feature_names_out()
    coefs = pipe.named_steps["clf"].coef_[0]
    odds = (pd.DataFrame({"feature": names, "coef": coefs, "odds_ratio": np.exp(coefs)})
              .assign(abs_coef=lambda d: d["coef"].abs())
              .sort_values("abs_coef", ascending=False).drop(columns="abs_coef"))
    metrics["top_odds_ratios"] = odds.head(10).round(3).to_dict(orient="records")

    # NOTE: class_weight='balanced' shifts probabilities upward. Scores are used to RANK
    # customers (deciles, bands). For Revenue-at-Risk in currency, refit without
    # class weighting or calibrate (CalibratedClassifierCV) on the full dataset.
    pipe_unweighted = build_pipeline().set_params(clf__class_weight=None).fit(X_tr, y_tr)

    # Score every customer with the model refit on all rows (production pattern)
    full_rank = build_pipeline().fit(X, y)
    full_prob = build_pipeline().set_params(clf__class_weight=None).fit(X, y)
    scores = pd.DataFrame({
        "customer_id": df["customerID"],
        "churn_probability": full_prob.predict_proba(X)[:, 1].round(4),
        "rank_score": full_rank.predict_proba(X)[:, 1].round(4),
        "is_active": 1 - df["churn_flag"],
        "monthly_charges": df["MonthlyCharges"],
    })
    scores["risk_decile"] = pd.qcut(scores["rank_score"].rank(method="first"), 10, labels=range(1, 11)).astype(int)
    scores["model_risk_band"] = pd.cut(scores["risk_decile"], [0, 6, 8, 10], labels=["Low", "Medium", "High"])
    scores["expected_annual_revenue_at_risk"] = (
        scores["churn_probability"] * scores["monthly_charges"] * 12 * scores["is_active"]).round(2)
    metrics["unweighted_test_brier"] = round(float(brier_score_loss(
        y_te, pipe_unweighted.predict_proba(X_te)[:, 1])), 4)
    metrics["expected_annual_revenue_at_risk_active"] = round(
        float(scores["expected_annual_revenue_at_risk"].sum()), 2)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scores.drop(columns=["monthly_charges"]).to_csv(OUTPUT_DIR / "churn_scores.csv", index=False)
    (OUTPUT_DIR / "model_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    label = "SYNTHETIC SAMPLE" if metrics["data_is_synthetic_sample"] else args.csv.name
    print(f"=== churn model metrics on {label} (seed {SEED}) ===")
    for k, v in metrics.items():
        if k not in ("top_odds_ratios",):
            print(f"{k:40s} {v}")
    print("\ntop drivers (odds ratio > 1 raises churn odds):")
    print(odds.head(10).round(3).to_string(index=False))
    print(f"\nwrote {OUTPUT_DIR / 'churn_scores.csv'} and model_metrics.json")


if __name__ == "__main__":
    main()
