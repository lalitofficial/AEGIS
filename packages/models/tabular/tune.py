"""Optuna hyper-parameter search for the production (tabular + graph) model.

Tuning maximises PR-AUC on a *time-based validation* slice — never the test set —
then the best configuration is retrained on train+val and reported on the held-out
out-of-time test window, against the untuned default.

Run: python -m packages.models.tabular.tune --data data/generated/dev --trials 40
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import lightgbm as lgb
import optuna
import pandas as pd
from sklearn.metrics import average_precision_score

from packages.features.graph import GRAPH_FEATURES, build_graph_features
from packages.features.tabular import CATEGORICAL, FEATURES, build_features

FEATS = FEATURES + GRAPH_FEATURES


def _splits(df):
    q60, q80 = df["ts"].quantile(0.6), df["ts"].quantile(0.8)
    return df[df["ts"] <= q60], df[(df["ts"] > q60) & (df["ts"] <= q80)], df[df["ts"] > q80]


def _fit(train, params):
    pos_weight = float((train["is_fraud"] == 0).sum() / max((train["is_fraud"] == 1).sum(), 1))
    model = lgb.LGBMClassifier(
        objective="binary",
        scale_pos_weight=pos_weight,
        random_state=7,
        n_jobs=-1,
        verbose=-1,
        **params,
    )
    model.fit(train[FEATS], train["is_fraud"], categorical_feature=CATEGORICAL)
    return model


def _pr_auc(model, part):
    return float(average_precision_score(part["is_fraud"], model.predict_proba(part[FEATS])[:, 1]))


def run(data_dir: str, trials: int = 40, out_dir: str = "evaluation") -> dict:
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    data = Path(data_dir)
    df = build_features(
        pd.read_parquet(data / "transactions.parquet"),
        pd.read_parquet(data / "accounts.parquet"),
    ).merge(build_graph_features(pd.read_parquet(data / "transactions.parquet")), on="txn_id")
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)
    train, val, test = _splits(df)

    def objective(trial):
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 200, 800, step=100),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
            "num_leaves": trial.suggest_int("num_leaves", 16, 128),
            "min_child_samples": trial.suggest_int("min_child_samples", 10, 100),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
            "reg_alpha": trial.suggest_float("reg_alpha", 1e-3, 10.0, log=True),
            "reg_lambda": trial.suggest_float("reg_lambda", 1e-3, 10.0, log=True),
        }
        return _pr_auc(_fit(train, params), val)

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=7))
    study.optimize(objective, n_trials=trials, show_progress_bar=False)

    default_params = {
        "n_estimators": 400,
        "learning_rate": 0.05,
        "num_leaves": 48,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
    }
    trainval = pd.concat([train, val])
    default_test = _pr_auc(_fit(trainval, default_params), test)
    tuned_test = _pr_auc(_fit(trainval, study.best_params), test)

    metrics = {
        "trials": trials,
        "best_val_pr_auc": round(study.best_value, 4),
        "default_test_pr_auc": round(default_test, 4),
        "tuned_test_pr_auc": round(tuned_test, 4),
        "improvement": round(tuned_test - default_test, 4),
        "best_params": study.best_params,
    }
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / "tuning_metrics.json").write_text(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data/generated/dev")
    p.add_argument("--trials", type=int, default=40)
    p.add_argument("--out", default="evaluation")
    args = p.parse_args()
    m = run(args.data, args.trials, args.out)
    print(f"Optuna HPO ({m['trials']} trials) — production model (tabular + graph)")
    print(f"  default test PR-AUC  {m['default_test_pr_auc']:.4f}")
    print(f"  tuned   test PR-AUC  {m['tuned_test_pr_auc']:.4f}   ({m['improvement']:+.4f})")
