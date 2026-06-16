"""Per-transaction explanations for the production (tabular + graph) model.

For each high-risk transaction we produce an evidence bundle: SHAP reason codes
(the features that drove the score), a counterfactual (the single change that
would most reduce the risk), and a plain-language case narrative an investigator
can act on.

Run: python -m packages.explain.shap_reasons --data data/generated/dev
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import lightgbm as lgb
import pandas as pd
import shap

from packages.features.graph import GRAPH_FEATURES, build_graph_features
from packages.features.tabular import CATEGORICAL, FEATURES, build_features
from packages.models.tabular.trainer import temporal_split

FEATS = FEATURES + GRAPH_FEATURES
NUMERIC = [f for f in FEATS if f not in CATEGORICAL]


def _fit(train):
    pos_weight = float((train["is_fraud"] == 0).sum() / max((train["is_fraud"] == 1).sum(), 1))
    model = lgb.LGBMClassifier(
        objective="binary",
        n_estimators=400,
        learning_rate=0.05,
        num_leaves=48,
        scale_pos_weight=pos_weight,
        random_state=7,
        n_jobs=-1,
        verbose=-1,
    )
    model.fit(train[FEATS], train["is_fraud"], categorical_feature=CATEGORICAL)
    return model


def _counterfactual(model, row_df, top_feature, train_median):
    """Single-feature nudge (toward its benign median) and the resulting risk drop.
    Uses a 1-row DataFrame slice so categorical dtypes are preserved for LightGBM."""
    base_p = float(model.predict_proba(row_df[FEATS])[:, 1][0])
    cf = row_df[FEATS].copy()
    cf[top_feature] = train_median[top_feature]
    new_p = float(model.predict_proba(cf)[:, 1][0])
    return {
        "feature": top_feature,
        "from": round(float(row_df[top_feature].iloc[0]), 2),
        "to": round(float(train_median[top_feature]), 2),
        "risk_before": round(base_p, 3),
        "risk_after": round(new_p, 3),
    }


def explain(data_dir: str, n_cases: int = 5, out_dir: str = "evaluation") -> list[dict]:
    data = Path(data_dir)
    txns = pd.read_parquet(data / "transactions.parquet")
    feat = build_features(txns, pd.read_parquet(data / "accounts.parquet")).merge(
        build_graph_features(txns), on="txn_id"
    )
    # Ordinal-encode categoricals to integer codes: LightGBM still treats them as
    # categorical, and SHAP / counterfactual prediction get purely numeric input.
    for c in CATEGORICAL:
        feat[c] = feat[c].astype("category").cat.codes.astype("int64")
    train, test, _ = temporal_split(feat)
    model = _fit(train)
    train_median = train[NUMERIC].median()

    test = test.copy()
    test["_p"] = model.predict_proba(test[FEATS])[:, 1]
    top = test.sort_values("_p", ascending=False).head(n_cases)

    explainer = shap.TreeExplainer(model)
    sv = explainer.shap_values(top[FEATS])
    if isinstance(sv, list):  # [class0, class1]
        sv = sv[1]

    cases = []
    for i in range(len(top)):
        row_df = top.iloc[[i]]
        row = top.iloc[i]
        contrib = pd.Series(sv[i], index=FEATS)
        drivers = contrib[contrib > 0].sort_values(ascending=False).head(3)
        reasons = [
            {
                "feature": f,
                "value": round(float(row[f]), 2),
                "contribution": round(float(drivers[f]), 3),
            }
            for f in drivers.index
        ]
        top_numeric = next((f for f in drivers.index if f in NUMERIC), NUMERIC[0])
        cf = _counterfactual(model, row_df, top_numeric, train_median)
        cases.append(
            {
                "txn_id": row["txn_id"],
                "account_id": row["src_account_id"],
                "risk": round(float(row["_p"]), 3),
                "true_label": int(row["is_fraud"]),
                "typology": row["typology"],
                "reasons": reasons,
                "counterfactual": cf,
                "narrative": _narrative(row, reasons, cf),
            }
        )

    Path(out_dir).mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / "explanations.json").write_text(json.dumps(cases, indent=2, default=str))
    return cases


def _narrative(row, reasons, cf) -> str:
    drivers = ", ".join(f"{r['feature']}={r['value']}" for r in reasons)
    cf_txt = (
        f"had {cf['feature']} been ~{cf['to']} (vs {cf['from']}), risk would fall "
        f"{cf['risk_before']}->{cf['risk_after']}"
    )
    return (
        f"Account {row['src_account_id']} flagged at risk {row['_p']:.2f} on txn {row['txn_id']}. "
        f"Top drivers: {drivers}. Counterfactual: {cf_txt}."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data/generated/dev")
    p.add_argument("--n", type=int, default=5)
    p.add_argument("--out", default="evaluation")
    args = p.parse_args()
    for c in explain(args.data, args.n, args.out):
        flag = "FRAUD" if c["true_label"] else "legit"
        print(f"\n[{flag}] {c['narrative']}")
