# AEGIS benchmark report

## Detection (out-of-time PR-AUC)

| stage | metric | value |
|---|---|---|
| tabular baseline | PR-AUC | 0.8855 |
| tabular+graph | PR-AUC | 0.9317 |
| production (fusion) | PR-AUC | 0.9189 |
| GNN GraphSAGE | PR-AUC | 0.5992 |
| GNN MLP control | PR-AUC | 0.5216 |
| SSL few-shot | PR-AUC | 0.3615 |
| SSL raw-feature | PR-AUC | 0.1762 |
| anomaly (IsolationForest) | PR-AUC | 0.4672 |

## Decision quality

| metric | value |
|---|---|
| ECE raw -> calibrated | 0.0016 -> 0.0006 |
| alert-volume reduction | 0.585 |
| precision @ top-20 EV | 0.9 |
| collusion ring recovery | 0.571 |
