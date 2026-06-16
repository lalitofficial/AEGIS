"""One-command benchmark: run every modelling stage, aggregate the metrics into a
single report, and log them to MLflow.

Each stage runs as its own subprocess — torch and LightGBM each bundle an OpenMP
runtime and crash if loaded together — so this orchestrator itself stays light
(mlflow + json only).

Run: python -m pipelines.benchmark --data data/generated/dev
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import mlflow


def _safe(key: str) -> str:
    # MLflow metric names allow only [alnum _ - . space : /].
    return re.sub(r"[^A-Za-z0-9_./:-]", "_", key)


STEPS = [
    ("baseline", "packages.models.tabular.baseline", "baseline_metrics.json"),
    ("ablation", "evaluation.ablation", "ablation_metrics.json"),
    ("rings", "packages.graphdb.analytics", "ring_discovery_metrics.json"),
    ("gnn", "packages.models.graph.train", "gnn_metrics.json"),
    ("ssl", "packages.models.graph.ssl", "ssl_metrics.json"),
    ("anomaly", "packages.models.anomaly.detectors", "anomaly_metrics.json"),
    ("fusion", "packages.models.fusion.fuse", "fusion_metrics.json"),
]


def _flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, f"{key}."))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[key] = float(v)
    return out


def _markdown(results: dict) -> str:
    g = lambda *ks, d=results: _dig(d, ks)  # noqa: E731
    lines = ["# AEGIS benchmark report", ""]
    lines += [
        "## Detection (out-of-time PR-AUC)",
        "",
        "| stage | metric | value |",
        "|---|---|---|",
    ]
    rows = [
        ("tabular baseline", "PR-AUC", g("baseline", "pr_auc")),
        ("tabular+graph", "PR-AUC", g("ablation", "configs", "tabular+graph", "pr_auc")),
        ("production (fusion)", "PR-AUC", g("fusion", "ablation", "tabular+graph", "pr_auc")),
        ("GNN GraphSAGE", "PR-AUC", g("gnn", "graphsage", "pr_auc")),
        ("GNN MLP control", "PR-AUC", g("gnn", "mlp", "pr_auc")),
        ("SSL few-shot", "PR-AUC", g("ssl", "fewshot_pr_auc_ssl_embeddings")),
        ("SSL raw-feature", "PR-AUC", g("ssl", "fewshot_pr_auc_raw_features")),
        ("anomaly (IsolationForest)", "PR-AUC", g("anomaly", "iforest", "pr_auc")),
    ]
    lines += [f"| {n} | {m} | {v} |" for n, m, v in rows]

    ece0 = g("fusion", "calibration", "ece_raw")
    ece1 = g("fusion", "calibration", "ece_calibrated")
    lines += ["", "## Decision quality", "", "| metric | value |", "|---|---|"]
    dec = [
        ("ECE raw -> calibrated", f"{ece0} -> {ece1}"),
        ("alert-volume reduction", g("fusion", "case_management", "alert_volume_reduction")),
        ("precision @ top-20 EV", g("fusion", "case_management", "precision_at_top20_ev")),
        (
            "collusion ring recovery",
            _dig(results, ("rings", "by_typology", "collusion", "mean_coverage")),
        ),
    ]
    lines += [f"| {n} | {v} |" for n, v in dec]
    return "\n".join(lines) + "\n"


def _dig(d, ks):
    for k in ks:
        if isinstance(d, dict) and k in d:
            d = d[k]
        else:
            return "n/a"
    return d


def run(data_dir: str, out_dir: str = "evaluation") -> dict:
    results = {}
    for name, module, jname in STEPS:
        print(f"  running {name} ...", flush=True)
        subprocess.run(
            [sys.executable, "-m", module, "--data", data_dir, "--out", out_dir],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        results[name] = json.loads((Path(out_dir) / jname).read_text())

    report = _markdown(results)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    report_path = Path(out_dir) / "benchmark_report.md"
    report_path.write_text(report)

    mlflow.set_experiment("aegis-fincrime")
    with mlflow.start_run():
        for k, v in _flatten(results).items():
            mlflow.log_metric(_safe(k), v)
        mlflow.log_dict(results, "all_metrics.json")
        mlflow.log_artifact(str(report_path))
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data/generated/dev")
    p.add_argument("--out", default="evaluation")
    args = p.parse_args()
    run(args.data, args.out)
    print((Path(args.out) / "benchmark_report.md").read_text())
