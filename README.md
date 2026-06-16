# AEGIS — Financial Crime Intelligence Platform

<p align="center">
  <img src="assets/aegis-banner.svg" alt="AEGIS banner" width="100%" />
</p>

<p align="center">
  <strong>Detecting organized financial crime with graph, temporal, and self-supervised ML</strong>
</p>

<p align="center">
  <a href="https://github.com/lalitofficial/AEGIS/actions/workflows/ci.yml"><img src="https://github.com/lalitofficial/AEGIS/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="MIT License" /></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/PyTorch%20Geometric-3C2179?style=flat-square&logo=pytorch&logoColor=white" alt="PyG" />
  <img src="https://img.shields.io/badge/LightGBM-02569B?style=flat-square" alt="LightGBM" />
  <img src="https://img.shields.io/badge/scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white" alt="scikit-learn" />
  <img src="https://img.shields.io/badge/Optuna-0E1117?style=flat-square" alt="Optuna" />
  <img src="https://img.shields.io/badge/MLflow-0194E2?style=flat-square&logo=mlflow&logoColor=white" alt="MLflow" />
  <img src="https://img.shields.io/badge/SHAP-1A1A1A?style=flat-square" alt="SHAP" />
  <img src="https://img.shields.io/badge/Neo4j-4581C3?style=flat-square&logo=neo4j&logoColor=white" alt="Neo4j" />
</p>

AEGIS detects and investigates **organized** financial crime — card fraud, mule networks, synthetic
identities, money laundering, fraud rings, account takeover, and collusion. Its thesis: the costliest
crime is **relational and temporal** — it hides in the entity graph (shared devices, fan-in/fan-out
money flow) and in dynamics over time, not in single transactions. So AEGIS combines **tabular**,
**temporal**, and **graph** representation learning into a calibrated, expected-value decision pipeline.

> **Status:** a rigorous, reproducible **offline ML pipeline** — every stage runs from the command line
> and writes auditable metrics. It is a research/benchmark platform, not yet a deployed service (see
> [Roadmap](#roadmap)). Full design: [docs/DESIGN.md](docs/DESIGN.md) · status: [docs/ml-platform.md](docs/ml-platform.md).

## Why it's not generic fraud detection
| Generic project | AEGIS |
|---|---|
| One model on a flat CSV | Layered tabular + temporal + graph + self-supervised |
| Random train/test split | Leakage-free **out-of-time** backtest, point-in-time features |
| ROC-AUC headline | **PR-AUC, recall@fixed-FPR, $-cost/EV, calibration** |
| Row-level alerts | **Entity/ring-level cases** ranked by expected value |
| Labels assumed abundant | **Self-supervised** few-shot detection from a handful of known-bad |
| "Detects fraud" | Detects **mules, synthetic IDs, laundering, rings** as distinct typologies |

## Results (dev scale, ~145K txns; reproducible, seed-dependent)
| Stage | Metric | Result |
|---|---|---|
| Tabular baseline | PR-AUC (out-of-time) | 0.89 |
| **Tabular + graph features** | PR-AUC | **0.93** |
| Graph lift on laundering typologies | recall@1% FPR | layering 0.12→0.75, collusion 0.16→0.40 |
| Inductive GraphSAGE vs MLP control | PR-AUC | **0.60 vs 0.52** (message passing +0.06) |
| Self-supervised few-shot (10 seeds) | PR-AUC | **0.36 vs 0.18** raw features |
| Unsupervised anomaly (Isolation Forest) | PR-AUC | 0.47 vs 5.7% base rate |
| Optuna HPO | PR-AUC | 0.92 → 0.93 |
| Calibration (isotonic) | ECE | 0.0016 → 0.0006 |
| EV case prioritization | alert volume / top-20 precision | **−58% / 0.90** |

Regenerate everything with `make report` → [`evaluation/benchmark_report.md`](evaluation/benchmark_report.md) + MLflow.

## Quickstart
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-ml.txt

make data       # generate the labeled synthetic dataset
make report     # run every stage -> evaluation/benchmark_report.md + MLflow

# or run individual stages:
make baseline ablation rings gnn ssl anomaly fusion tune explain
make test       # 18 tests   |   make lint
```

## Architecture
```mermaid
flowchart LR
  Sim[Synthetic simulator] --> Data[(Labeled transactions + entities)]
  Data --> Tab[Tabular + temporal features]
  Data --> Graph[Entity graph: money-flow + identity]
  Graph --> GFeat[Point-in-time graph features]
  Graph --> GNN[GraphSAGE / self-supervised embeddings]
  Tab --> Score[Calibrated risk model]
  GFeat --> Score
  GNN --> Entity[Entity-level detection + few-shot]
  Score --> Cases[Expected-value case prioritization]
  Entity --> Cases
  Cases --> Explain[SHAP + counterfactual case narratives]
```
Two paths by design: a fast **per-transaction** scorer (tabular + point-in-time graph features) and a
heavier **entity-level** graph layer (GraphSAGE, SSL embeddings, anomaly) that runs in micro-batch.

## Modeling rigor (what makes the numbers trustworthy)
- **No leakage:** every feature is computed as-of the transaction timestamp; the authorization outcome is excluded.
- **Out-of-time evaluation:** temporal train/calibration/test split, scored like a strategy backtest.
- **Imbalance-aware:** PR-AUC headline, cost-sensitive weighting, recall at a fixed FPR.
- **Calibrated:** isotonic regression so `P(fraud)` is meaningful for expected-value decisions.
- **Honest ablations:** each layer's marginal lift is measured — including a documented negative result
  (static GNN embeddings don't help the per-transaction model; they add value at the entity level).

## Repo structure
```
data/sim/          synthetic multi-entity transaction simulator (8 fraud typologies)
packages/
  features/        point-in-time tabular + graph features
  models/          tabular (LightGBM) | graph (GraphSAGE, SSL) | anomaly | fusion
  graphdb/         networkx ring discovery + Neo4j/GDS export
  explain/         SHAP reason codes + counterfactual case narratives
evaluation/        leakage-free ablation, fusion, benchmark report
pipelines/         one-command benchmark + MLflow tracking
api/ , frontend/   legacy FastAPI + React case console (see below)
docs/              DESIGN.md (full design) + ml-platform.md (status)
```

## Tech stack
**ML:** LightGBM · scikit-learn · PyTorch Geometric (GraphSAGE) · networkx · Optuna · SHAP · Isolation
Forest / autoencoder · self-supervised link-prediction embeddings.
**Data / MLOps:** pandas · pyarrow (Parquet) · Neo4j + GDS (export) · MLflow · Make-driven pipeline · ruff · pytest · GitHub Actions CI.

## Roadmap
**Built:** simulator, leakage-free tabular baseline, point-in-time graph features + ablation, ring
discovery, inductive GraphSAGE, self-supervised few-shot, anomaly detectors, fusion + calibration + EV
case prioritization, Optuna HPO, SHAP explainability, one-command MLflow benchmark, ML CI.

**Designed / next:** GNNExplainer subgraph evidence · scheduled retraining + Evidently drift · real-time
serving (Kafka/Bytewax/Redis) wiring the production model into the case console · temporal GNN (TGN) for
point-in-time embeddings · large-scale runs (20M+ transactions).

## Legacy case console (`api/`, `frontend/`)
A FastAPI + React full-stack app (the project's origin) is retained as an analyst case console. It runs
independently via Docker Compose; see [api/README.md](api/README.md) and
[frontend/README.md](frontend/README.md). Wiring the new production model into it is on the roadmap.

## Contributing, security, and license
- Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
- Report vulnerabilities via [SECURITY.md](SECURITY.md) (no public issues for security reports).
- Licensed under the [MIT License](LICENSE).
