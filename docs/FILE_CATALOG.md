# NBC 2026 Compliance Checker — Project File Catalog

> **AI Navigation Index:** Read this file first to locate modules, endpoints, tests, docs, and frontend assets without scanning the whole directory tree. Update this catalog whenever files are added, moved, or deleted.

---

## Repository Root (`nbc-checker/`)

| Path | Type | Purpose |
|---|---|---|
| [AGENTS.md](../AGENTS.md) | AI Rule | Workspace rule instructing AI agents to consult and maintain `docs/FILE_CATALOG.md` and follow project constraints. |
| [debug_sandbox.py](../debug_sandbox.py) | Standalone Tool | Single-command FastAPI + HTML sandbox (`127.0.0.1:8010`) to upload PDF/DWG/DXF and inspect raw PyMuPDF + ODA/`ezdxf` extraction output. |
| [folder_sandbox.py](../folder_sandbox.py) | Standalone Tool | Single-command FastAPI + HTML folder scanner (`127.0.0.1:8011`) walking a full tender folder and dumping per-file JSON, `manifest.json`, `catalog.json`, `all_text.jsonl`, and `full_dump.json`. |
| [scripts/extract_archicad_bim.py](../scripts/extract_archicad_bim.py) | Standalone BIM Script | Direct-from-BIM pipeline alternative to `folder_sandbox.py`: queries a live Archicad `.pla` model via the official `archicad` Python API and writes `data/outputs/master_project_data.json`. |
| [.agents/skills/daily-report/SKILL.md](../.agents/skills/daily-report/SKILL.md) | AI Skill | Instructs the Gemini agent to generate a brief dated 24h PDF work report into `daily_reports/`. |
| [Start.bat](../Start.bat) | Launcher | Windows 11 launcher: creates `.venv` on first run, installs `backend/requirements.txt`, starts Uvicorn on `127.0.0.1:8000`, opens browser. |
| [Stop.bat](../Stop.bat) | Launcher | Stops the local server listening on port `8000`. |
| [README.md](../README.md) | Docs | Quick-start guide for architects (non-programmers). |
| [pyproject.toml](../pyproject.toml) | Config | Pytest configuration (`pythonpath = ["backend"]`, `testpaths = ["backend/tests"]`). |
| [.gitignore](../.gitignore) | Git | Excludes `.venv`, `__pycache__`, SQLite runtime DBs, logs, uploads, reports, secrets, and `*.pdf`. |

---

## Backend (`backend/`)

| Path | Purpose | Key Symbols / Endpoints |
|---|---|---|
| [backend/requirements.txt](../backend/requirements.txt) | Pinned Python 3.13 dependencies | `fastapi==0.136.1`, `uvicorn==0.47.0`, `pydantic==2.13.3`, `pymupdf==1.26.7`, `openpyxl==3.1.5`, `pandas==2.3.2`, `ezdxf==1.4.5`, `pyyaml==6.0.3`, `httpx==0.28.1`, `pytest==9.0.2`, `archicad` |
| [backend/app/__init__.py](../backend/app/__init__.py) | Package marker | — |
| [backend/app/config.py](../backend/app/config.py) | Path resolution & PDF auto-discovery | `ROOT_DIR`, `DB_PATH`, `TOC_PATH`, `LOG_PATH`, `FRONTEND_DIR`, `ensure_dirs()`, `find_default_pdf()` |
| [backend/app/logging_config.py](../backend/app/logging_config.py) | Structured JSON rotating file logger (`logs/app.log`) + console logger | `JsonFormatter`, `setup_logging()`, `logger` |
| [backend/app/main.py](../backend/app/main.py) | FastAPI entrypoint, static UI serving, global error handler | `app`, `lifespan`, `GET /api/health`, `GET /`, `GET /{full_path}` |
| [backend/app/db/database.py](../backend/app/db/database.py) | SQLite + FTS5 schema and WAL session helper | `SCHEMA_SQL`, `get_connection()`, `db_session()`, `init_db()` |
| [backend/app/api/__init__.py](../backend/app/api/__init__.py) | API router package | — |
| [backend/app/api/ingest.py](../backend/app/api/ingest.py) | PDF ingestion control & progress endpoints | `POST /api/ingest/start`, `GET /api/ingest/status` |
| [backend/app/api/source.py](../backend/app/api/source.py) | Source Viewer search, clause/bbox lookup, page regions, PNG render & draft rule creation | `GET /api/source/sections`, `GET /api/source/search`, `GET /api/source/clause/{clause_id}`, `GET /api/source/page/{page_num}`, `GET /api/source/page/{page_num}/image`, `POST /api/source/create-rule-draft` |
| [backend/app/api/checklist.py](../backend/app/api/checklist.py) | 23-item architectural pre-check checklist + persistent completion status | `CHECKLIST_ITEMS`, `GET /api/checklist`, `PUT /api/checklist/{item_id}/status` |
| [backend/app/api/rules.py](../backend/app/api/rules.py) | Multi-pack Rule Library CRUD, human approval, bulk-approve, revoke & YAML export | `GET /api/rules/packs`, `GET/POST /api/rules`, `POST /api/rules/{id}/approve`, `POST /api/rules/bulk-approve`, `POST /api/rules/{id}/revoke` |
| [backend/app/api/checks.py](../backend/app/api/checks.py) | Live Archicad BIM extraction (`extract-bim`), deterministic compliance check runner & finding sign-off | `POST /api/checks/extract-bim`, `POST /api/checks/run`, `GET /api/checks/runs/{run_id}`, `POST /api/checks/findings/{id}/signoff` |
| [backend/app/api/reports.py](../backend/app/api/reports.py) | Completed run history and paired `.xlsx` / annotated `.pdf` downloads | `GET /api/reports/runs`, `GET /api/reports/{id}/excel`, `GET /api/reports/{id}/pdf`, `GET /api/reports/{id}/page/{n}/image` |
| [backend/app/api/settings.py](../backend/app/api/settings.py) | Runtime settings (reviewer, confidence cutoff, ODA test, masked AI assistant) | `GET /api/settings`, `PUT /api/settings`, `POST /api/settings/test-oda` |
| [backend/app/api/debug.py](../backend/app/api/debug.py) | Parser Debug vertical slice endpoints (analyze, page PNG, marked PDF, Excel) | `POST /api/debug/analyze`, `GET /api/debug/{run_id}/page/{page_num}/image`, `GET /api/debug/{run_id}/pdf`, `GET /api/debug/{run_id}/excel` |
| [backend/app/ingest/__init__.py](../backend/app/ingest/__init__.py) | PDF ingestion & FTS5 indexing package | — |
| [backend/app/ingest/extractor.py](../backend/app/ingest/extractor.py) | Figure-first detection, 5-point table validation (no cell storage), PII/header stripping & prose unwrapping | `extract_page_chunk()`, `_is_valid_table()`, `sanitize_line()`, `build_toc_sections()`, `parse_clauses_and_regions()` |
| [backend/app/ingest/service.py](../backend/app/ingest/service.py) | Hash-cached SQLite FTS5 ingest, clause/bbox search, on-demand PNG rendering & job manager | `ingest_pdf()`, `search_clauses()`, `get_clause_detail()`, `render_page_image()`, `ingest_manager` |
| [backend/app/ingest/archicad_bim.py](../backend/app/ingest/archicad_bim.py) | Live Archicad BIM extractor (`ACConnection`) mapping 3D elements (`Zone`, `Door`, `Window`, `Stair`, `Object`, `Wall`, `Slab`, `Roof`) to `CANONICAL_PARAMETERS` and `bim_summary` | `extract_from_live_archicad()` |
| [backend/app/ingest/drawing_parser.py](../backend/app/ingest/drawing_parser.py) | Multi-sheet PDF+CAD package aggregator (`parse_drawing_package`) with 5-priority deterministic extraction (`wc_count`, `exit_count`, `stair_count`, `staircase_width_m`, `corridor_width_m`), `sheet_name` + `bbox` tracking, and optional Gemini Vision enrichment | `parse_drawing_package()`, `parse_drawing_upload()`, `reconstruct_pdf_lines()`, `detect_sheet_size()`, `CANONICAL_PARAMETERS` |
| [backend/app/ingest/master_plan_slice.py](../backend/app/ingest/master_plan_slice.py) | Font-relative text cleaning, master-plan fact extraction, not-recognised layer & 5 deterministic checks | `normalize_cad_text()`, `reconstruct_labels_relative()`, `extract_master_plan_slice()` |
| [backend/app/rules/__init__.py](../backend/app/rules/__init__.py) | Rule schema, drafting & YAML/SQLite store package | — |
| [backend/app/rules/models.py](../backend/app/rules/models.py) | Pydantic v2 models for deterministic rules, applicability, targets & human approval | `RuleModel`, `RuleSource`, `AppliesIfCondition`, `RuleTarget`, `RuleApproveRequest`, `RuleCreateRequest`, `RuleUpdateRequest` |
| [backend/app/rules/store.py](../backend/app/rules/store.py) | SQLite rule store, version audit log, strict approval validation & YAML import/export | `list_rules()`, `create_rule()`, `update_rule()`, `approve_rule()`, `disable_rule()`, `export_rules_yaml()`, `import_rules_yaml()` |
| [backend/app/rules/seeder.py](../backend/app/rules/seeder.py) | Idempotent seeder creating 39 unapproved `DRAFT` rules (`threshold=None`) linked to NBC & local checks | `DRAFT_RULE_SPECS`, `seed_draft_rules()` |
| [backend/app/rules/seed_rules.py](../backend/app/rules/seed_rules.py) | Multi-pack rule seeder (`wc_count`, `exit_count`, `staircase_width_m`, `corridor_width_m` pre-approved in National NBC 2026; remaining rules `DRAFT`) | `MULTI_PACK_DRAFT_RULES`, `PRIORITY_APPROVED_RULE_IDS`, `seed_guideline_packs_and_rules()` |
| [backend/app/rules/evaluator.py](../backend/app/rules/evaluator.py) | Phase 4 multi-pack drawing parameter evaluator with sequential `ISS-XXX` assignment | `evaluate_drawing_run()` |
| [backend/app/rules/drafter.py](../backend/app/rules/drafter.py) | Prose requirement cue extraction & safe DRAFT rule builder (no thresholds on table/figure clauses) | `PROSE_OPERATOR_PATTERNS`, `extract_prose_requirement_cue()`, `build_draft_rule_from_clause()` |
| [backend/app/parsers/__init__.py](../backend/app/parsers/__init__.py) | Excel, DXF/DWG, and vector PDF parsers package | — |
| [backend/app/parsers/models.py](../backend/app/parsers/models.py) | Normalized extracted project facts, findings, rule coverage & run output models | `FactValue`, `ProjectAttributes`, `ProjectFacts`, `Finding`, `RuleCoverageItem`, `CheckRunResult` |
| [backend/app/parsers/units.py](../backend/app/parsers/units.py) | Deterministic unit normalizer (`mm/cm/m/ft/in`, `sqm/sqft`, `L/kL/m3`, `min/hr`) & `ParserError` | `ParserError`, `convert_value()`, `parse_numeric_with_unit()`, `parse_bool_value()` |
| [backend/app/parsers/excel_parser.py](../backend/app/parsers/excel_parser.py) | Standardized `Input template.xlsx` generator, fuzzy inspector & multi-sheet parser | `generate_template_bytes()`, `inspect_excel()`, `parse_excel()` |
| [backend/app/parsers/dxf_parser.py](../backend/app/parsers/dxf_parser.py) | `ezdxf` layer/polyline/block parser & optional ODA File Converter `.dwg` bridge | `find_oda_converter()`, `convert_dwg_to_dxf()`, `inspect_dxf()`, `parse_dxf()` |
| [backend/app/parsers/pdf_parser.py](../backend/app/parsers/pdf_parser.py) | Beta vector-PDF extractor capping every fact at `confidence <= 0.5` | `PDF_MAX_CONFIDENCE`, `inspect_pdf_drawing()`, `parse_pdf_drawing()` |
| [backend/app/engine/__init__.py](../backend/app/engine/__init__.py) | Deterministic compliance rule evaluator package | — |
| [backend/app/engine/evaluator.py](../backend/app/engine/evaluator.py) | Deterministic rule engine (`PASS`/`FAIL`/`REVIEW_REQUIRED`/`INSUFFICIENT_DATA`/`NOT_APPLICABLE`) + rule coverage | `evaluate_project()` |
| [backend/app/reports/__init__.py](../backend/app/reports/__init__.py) | Dual Excel & annotated PDF report package | — |
| [backend/app/reports/exporter.py](../backend/app/reports/exporter.py) | Styled 2-sheet Excel workbook + red-box `ISS-XXX` & slice `F-XX` annotated PDF generator | `export_run_excel()`, `export_run_annotated_pdf()`, `export_slice_excel()`, `export_slice_annotated_pdf()` |
| [backend/app/report/__init__.py](../backend/app/report/__init__.py) | Legacy report package placeholder | — |
| [backend/app/llm/__init__.py](../backend/app/llm/__init__.py) | Optional LLM adapter package | — |
| [backend/app/llm/verifier.py](../backend/app/llm/verifier.py) | Fast Stage-2 AI verification for drawing metadata & extracted parameters (Gemini/OpenAI/Anthropic/Ollama) | `load_llm_config()`, `verify_extraction_with_ai()` |

### Tests (`backend/tests/`)

| Path | Purpose |
|---|---|
| [backend/tests/test_health.py](../backend/tests/test_health.py) | Verifies `/api/health`, `/` HTML shell, static CSS/JS serving & checklist status API. |
| [backend/tests/test_ingest_source.py](../backend/tests/test_ingest_source.py) | Tests table/figure exclusion, watermark/email/IP stripping, highlight bboxes, visual filter, and rule drafting. |
| [backend/tests/test_rules_engine.py](../backend/tests/test_rules_engine.py) | Tests 35+ seeded DRAFT rules, approval guards, version history, YAML round-trip, all operators/statuses & secret masking. |
| [backend/tests/test_parsers.py](../backend/tests/test_parsers.py) | Tests Excel/DXF compliant & violation runs (<10s / <60s), missing ODA `.dwg` handling, corrupt files & vector PDF confidence cap. |
| [backend/tests/test_phase4_workflow.py](../backend/tests/test_phase4_workflow.py) | End-to-end Phase 4/5 BIM workflow test: packs, manual rules, mocked Archicad BIM extraction, approval gating, and Excel exports. |
| [backend/tests/test_master_plan_slice.py](../backend/tests/test_master_plan_slice.py) | Verifies Parser Debug vertical slice on `samples/A1_1_Master_Plan.pdf`: fact counts, parking total, 5 checks, marked PDF annotations & Excel. |

---

## Frontend (`frontend/` — Static Web UI)

| Path | Purpose | Key Exports / Responsibilities |
|---|---|---|
| [frontend/index.html](../frontend/index.html) | Single-page workspace shell | Sidebar navigation, status footer, main view root, toast container. |
| [frontend/static/css/styles.css](../frontend/static/css/styles.css) | Self-contained light architectural design system | Border-only overlay styles (`fill: none`), neutral grey `.prose-placeholder` chips, layout grid, cards, tables. |
| [frontend/static/js/icons.js](../frontend/static/js/icons.js) | Inline SVG icon set | `ICONS` (`building`, `newCheck`, `results`, `rules`, `source`, `reports`, `settings`, `checklist`, `help`). |
| [frontend/static/js/api.js](../frontend/static/js/api.js) | Fetch wrapper & toast notifications | `apiFetch()`, `showToast()`. |
| [frontend/static/js/labels.js](../frontend/static/js/labels.js) | Unified human-readable status/source labels & word-boundary truncation | `formatStatus()`, `formatSource()`, `statusBadgeClass()`, `sourceBadgeClass()`, `truncateWords()`. |
| [frontend/static/js/app.js](../frontend/static/js/app.js) | Navigation state, upcoming-module tags, health polling & cross-view routing | `NAV_ITEMS`, `state`, `render()`, `refreshHealth()`. |
| [frontend/static/js/source_viewer.js](../frontend/static/js/source_viewer.js) | Consolidated Source Viewer UI | Single-row quick jumps, word-boundary snippets, border-only SVG overlays, Fit-Width/Zoom controls. |
| [frontend/static/js/checklist.js](../frontend/static/js/checklist.js) | 23-item Checklist UI screen (13 internal, 10 external) | `createChecklistView()`, live completion progress bar, inline Pass/Fail/Review status controls, clause pills. |
| [frontend/static/js/new_check.js](../frontend/static/js/new_check.js) | Two-step New Check workflow UI (Live Archicad BIM) | `createNewCheckView()`, live Archicad BIM extraction (`POST /api/checks/extract-bim`), guideline pack selector, BIM summary card, and editable `master_parameters` table. |
| [frontend/static/js/results.js](../frontend/static/js/results.js) | Interactive Results & drawing preview UI | `createResultsView()`, 5 status summary cards, filterable findings, annotated PDF preview & sign-off. |
| [frontend/static/js/rule_library.js](../frontend/static/js/rule_library.js) | Multi-pack Rule Library UI | `createRuleLibraryView()`, pack tabs, manual rule modal, inline edit, approve/bulk-approve/revoke. |
| [frontend/static/js/reports.js](../frontend/static/js/reports.js) | Reports deliverables history UI | `createReportsView()`, completed check runs table with `.xlsx` and marked `.pdf` downloads. |
| [frontend/static/js/settings.js](../frontend/static/js/settings.js) | Settings & system configuration screen | `createSettingsView()`, reviewer config, AI assistant toggle, ODA test, expandable source path. |
| [frontend/static/js/help.js](../frontend/static/js/help.js) | Offline Help & User Guide UI screen | `createHelpView()`, synchronized border-only legend, status action table, SP 7 scope card. |
| [frontend/static/js/parser_debug.js](../frontend/static/js/parser_debug.js) | Parser Debug vertical slice screen | `createParserDebugView()`, pan/zoom canvas, color-coded fact boxes, dashed grey not-recognised layer, `F-XX` markers, PDF/Excel downloads. |

---

## Documentation (`docs/`)

| Path | Purpose |
|---|---|
| [docs/FILE_CATALOG.md](FILE_CATALOG.md) | This master file-system catalog for rapid navigation. |
| [docs/PDF_FINDINGS.md](PDF_FINDINGS.md) | Phase 0 & Phase 2 PDF probe report (UTF-8 checks, page ranges, topic audit, region counts, timings, ingestion strategy). |
| [docs/CLAUSE_DIFF.md](CLAUSE_DIFF.md) | Clause count diff (`9,194 -> 8,351`) by category with 20 concrete examples and restored-clause checks. |
| [docs/CHECKLIST_CLAUSE_MAP.md](CHECKLIST_CLAUSE_MAP.md) | 23-item architectural checklist (13 internal, 10 external) mapped to verified SP 7 clauses/pages and local rules. |
| [docs/PLAN_CHANGES.md](PLAN_CHANGES.md) | Log of architectural plan updates (SP 7 scope, region-only tables, Static Web UI, DWG priority). |
| [docs/USER_GUIDE.md](USER_GUIDE.md) | Plain-language architect quick-start and UI guide. |
| [docs/ASSUMPTIONS.md](ASSUMPTIONS.md) | Logged architectural decisions (directory placement, NBC 2026 scope, Python 3.13 wheels, Static Web UI, DWG/PDF degradation). |
| [docs/ARCHITECT_REVIEW.md](ARCHITECT_REVIEW.md) | Three-architect panel review (Principal, Project, Junior) of the running app on `A1_1_Master_Plan.pdf` and `A2.1 Ground Floor Plan.pdf`. |
| [docs/OCCUPANCY_MATRIX.md](OCCUPANCY_MATRIX.md) | Seniors' 23-item checklist dependency matrix (9 building/site parameters) with verified SP 7 2026 page references. |
| [docs/CHECKLIST.md](CHECKLIST.md) | Restored senior architects' 23-item pre-check checklist (13 internal, 10 external) plus separated Suggested additions. |
| [docs/RULE_AUDIT.md](RULE_AUDIT.md) | Audit of pre-seeded approved rules reverting 16 `Default Baseline` rules to `DRAFT`. |
| [docs/REVIEW_CORRECTIONS.md](REVIEW_CORRECTIONS.md) | Corrections to earlier review claims against actual labels on `A2_1_Ground_Floor_Plan.pdf`. |
| [docs/DAILY_REPORT_TEMPLATE.md](DAILY_REPORT_TEMPLATE.md) | Reusable daily internship/project work report template. |
| [docs/DAILY_REPORT_2026-12-01.md](DAILY_REPORT_2026-12-01.md) | Complete daily work report for 2026-12-01 (`24` commits, `a21b0de..a127d0f`). |

---

## Data, Logs, Samples & External Inputs

| Path | Purpose |
|---|---|
| [data/toc.json](../data/toc.json) | Extracted 2,254-entry bookmark hierarchy and page ranges from `sp7_2026_nbc.pdf`. |
| `data/nbc_checker.db` *(runtime)* | SQLite database (pages, sections, clauses, `clauses_fts`, `page_regions`, `rules`, `check_runs`, `findings`, `app_settings`). |
| `data/cache/pages/` *(runtime)* | On-demand rendered PNG cache of NBC PDF pages for Source Viewer. |
| `data/uploads/` *(runtime)* | Uploaded project Excel / DXF / PDF files. |
| `data/reports/` *(runtime)* | Generated Excel compliance reports (`.xlsx`). |
| `data/outputs/` *(runtime)* | Generated full annotated PDF (`annotated_nbc_full.pdf`). |
| `logs/app.log` *(runtime)* | Structured JSON rotating application logs. |
| `samples/` | Synthetic fixtures (`sample_compliant.xlsx`, `sample_violations.xlsx`, `sample_compliant.dxf`, `sample_violations.dxf`, `sample_vector_beta.pdf`, `A1_1_Master_Plan.pdf`, `A2_1_Ground_Floor_Plan.pdf`). |
| [scripts/generate_samples.py](../scripts/generate_samples.py) | Reproducible generator creating synthetic Excel, DXF, and vector PDF compliance test fixtures in `samples/`. |
| [scripts/audit_master_plan.py](../scripts/audit_master_plan.py) | End-to-end audit script running `A1.1 Master Plan.pdf` + `.dwg` through parsing, evaluation, and Excel/PDF export. |
| [scripts/export_annotated_pdf.py](../scripts/export_annotated_pdf.py) | Standalone CLI script drawing dashed table/figure overlays onto `data/outputs/annotated_nbc_full.pdf`. |
| `daily_reports/` *(runtime PDFs)* | Folder storing generated dated PDF work reports (`Daily_Report_YYYY-MM-DD.pdf`). |
| `../sp7_2026_nbc.pdf` *(external, not in git)* | Source BIS NBC 2026 (SP 7, Vol 1 & 2, 2,999 pages, 125.5 MB). |
