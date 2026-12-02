# Workspace AI Rules — NBC 2026 Compliance Checker

## 1. Read the File Catalog First
- **Always read `docs/FILE_CATALOG.md` first** at the start of a task or whenever locating files, modules, tests, or endpoints — instead of recursively listing or searching the entire repository.
- Only use recursive directory scans or broad grep if a symbol/file is missing from `docs/FILE_CATALOG.md`.
- **Keep `docs/FILE_CATALOG.md` up to date:** Whenever you add, rename, move, or delete a file in this repository, update `docs/FILE_CATALOG.md` in the same change.

## 2. Core Project Guardrails
- **Frontend:** Static HTML + modular ES6 JS + local CSS under `frontend/`, served directly by FastAPI with no build step or external CDN dependencies.
- **Deterministic Compliance:** The rule engine is strictly deterministic Python (`PASS`, `FAIL`, `REVIEW_REQUIRED`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE`). Never let an LLM decide pass/fail or invent thresholds.
- **IP & Secrets:** Never commit `*.pdf` (except `samples/*.pdf`), `.env`, `*.key`, or SQLite runtime databases. Never send full NBC PDF pages to cloud LLMs.
- **Test Discipline (`pytest`):** Do not run `pytest` after every edit or wait on the full suite routinely. Only run `pytest` when something breaks, when explicitly requested, or at spaced checkpoints (roughly hourly).
