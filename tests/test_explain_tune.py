"""Explainability evidence bundles and Optuna HPO run end-to-end."""

from data.sim import SimConfig, Simulator
from packages.explain.shap_reasons import explain


def test_shap_evidence_bundles(tmp_path):
    Simulator(SimConfig(n_customers=1000, days=50)).generate().write(tmp_path / "d")
    cases = explain(str(tmp_path / "d"), n_cases=3, out_dir=str(tmp_path / "eval"))
    assert len(cases) == 3
    for c in cases:
        assert c["reasons"] and "feature" in c["reasons"][0]
        assert {"feature", "risk_before", "risk_after"} <= set(c["counterfactual"])
        assert 0.0 <= c["risk"] <= 1.0 and isinstance(c["narrative"], str)


def test_optuna_tune_runs(tmp_path):
    from packages.models.tabular.tune import run

    Simulator(SimConfig(n_customers=1000, days=50)).generate().write(tmp_path / "d")
    m = run(str(tmp_path / "d"), trials=3, out_dir=str(tmp_path / "eval"))
    assert "best_params" in m
    assert 0.0 <= m["tuned_test_pr_auc"] <= 1.0
