# Contributing to AEGIS

Thanks for your interest in improving AEGIS. This document explains how to set up a development environment and what we expect from contributions.

## Development setup

### ML platform (primary)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-ml.txt
make data          # generate the dev dataset
make report        # run every stage + aggregate benchmark
```

### Legacy case console — Backend (FastAPI)
```bash
cd api
cp .env.example .env
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

### Legacy case console — Frontend (React/Vite)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

## Before opening a pull request

Run the relevant check suite locally — CI runs the same commands:

```bash
# ML platform (from repo root)
make lint          # ruff check + format --check on data/packages/evaluation/pipelines/tests
make test          # pytest

# Legacy backend (from api/)
ruff check . && ruff format --check . && pytest

# Legacy frontend (from frontend/)
npm run lint && npm test && npm run build
```

## Conventions

- **Branches**: create feature branches from `main` (`feat/...`, `fix/...`, `docs/...`).
- **Commits**: use [Conventional Commits](https://www.conventionalcommits.org/) — `feat(ml): ...`, `fix(api): ...`, `docs: ...`, `test: ...`, `chore: ...`.
- **Python**: formatted and linted with Ruff. ML platform config in `pyproject.toml` (root); legacy API config in `api/pyproject.toml`. Target Python 3.11+, 100-character lines.
- **JavaScript**: linted with ESLint (config in `frontend/eslint.config.js`).
- **Modeling**: keep features point-in-time (no leakage), evaluate out-of-time, and report PR-AUC — see [docs/DESIGN.md](docs/DESIGN.md) §10.
- **Tests**: new behavior should come with tests. ML tests live in `tests/`, backend in `api/tests/`, frontend in `frontend/src/test/`.

## Pull request checklist

- [ ] Lint and tests pass locally
- [ ] New behavior is covered by tests
- [ ] Documentation updated if behavior or configuration changed
- [ ] No secrets, credentials, or local artifacts committed
