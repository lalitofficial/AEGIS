"""Aggregation helpers for the benchmark report (fast; no subprocess/MLflow)."""

from pipelines.benchmark import _flatten, _markdown, _safe


def test_flatten_keeps_only_numeric_leaves():
    f = _flatten({"a": {"b": 1.0, "c": "x"}, "d": 2, "e": True})
    assert f["a.b"] == 1.0 and f["d"] == 2.0
    assert "a.c" not in f and "e" not in f  # strings/bools dropped


def test_safe_metric_names():
    assert _safe("fusion(+emb+anomaly).pr_auc") == "fusion__emb_anomaly_.pr_auc"


def test_markdown_renders_known_metrics():
    md = _markdown({"baseline": {"pr_auc": 0.9123}})
    assert "AEGIS benchmark report" in md and "0.9123" in md
