PY := .venv/bin/python
RUFF := .venv/bin/ruff

PKGS := data packages evaluation pipelines tests

.PHONY: help data baseline ablation rings gnn anomaly ssl fusion tune explain report lint fmt test
help:
	@echo "data baseline ablation rings gnn ssl anomaly fusion tune explain  run a stage"
	@echo "report    run every stage + aggregate to evaluation/benchmark_report.md (MLflow)"
	@echo "lint      ruff check + format --check"
	@echo "test      run the test suite"

data:
	$(PY) -m data.sim --preset dev --out data/generated/dev

baseline:
	$(PY) -m packages.models.tabular.baseline --data data/generated/dev

ablation:
	$(PY) -m evaluation.ablation --data data/generated/dev

rings:
	$(PY) -m packages.graphdb.analytics --data data/generated/dev

gnn:
	$(PY) -m packages.models.graph.train --data data/generated/dev

anomaly:
	$(PY) -m packages.models.anomaly.detectors --data data/generated/dev

ssl:
	$(PY) -m packages.models.graph.ssl --data data/generated/dev

fusion:
	$(PY) -m packages.models.fusion.fuse --data data/generated/dev

tune:
	$(PY) -m packages.models.tabular.tune --data data/generated/dev --trials 40

explain:
	$(PY) -m packages.explain.shap_reasons --data data/generated/dev

report:
	$(PY) -m pipelines.benchmark --data data/generated/dev

lint:
	$(RUFF) check $(PKGS)
	$(RUFF) format --check $(PKGS)

fmt:
	$(RUFF) check --fix $(PKGS)
	$(RUFF) format $(PKGS)

test:
	$(PY) -m pytest
