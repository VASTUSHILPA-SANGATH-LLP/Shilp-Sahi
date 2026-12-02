# Daily Work Report — 2026-12-01

**Project:** NBC 2026 Compliance Checker (`D:\Sangath Intenship\Project 1\nbc-checker`)  
**Intern / Author:** [Your Name]  
**Date:** 2026-12-01  
**Time Window:** 12:16 – 18:49 IST (24 commits: `a21b0de..a127d0f`)

---

## 1. Objective of the Day
- Build the end-to-end offline NBC 2026 Compliance Checker prototype from initial SP 7 2026 PDF analysis through interactive Source Viewer, rule engine, CAD/PDF drawing extraction, red-line PDF/Excel reports, architect panel review fixes, and Stage-2 AI Vision verification.

## 2. Work Completed
- **Phase 0 & 1 — Foundation & UI Shell (`a21b0de`, `b957491`, `9a127f8`):**
  - Probed `sp7_2026_nbc.pdf` (2,999 pages, 2,254 TOC bookmarks), defined architecture assumptions, and set up `Start.bat` / `Stop.bat`, FastAPI + SQLite WAL database, and Static Web UI shell.
- **Phase 2 — Full NBC Indexing & Source Viewer (`d80a893`, `cb4d3b2`, `f4f7ecf`, `aeea058`, `c0cbf1a`):**
  - Indexed all 2,999 pages and 8,351 clauses with full-text search, stripped repeating watermarks/headers/PII, separated table (`916`) and figure (`1,588`) bounding boxes instead of misparsing table cells, built border-only SVG overlays in Source Viewer, and added CLI export for `annotated_nbc_full.pdf`.
- **Phase 3, 4 & 5 — Rule Store, Parsers & Reports (`8cf6655`, `5959f69`, `a90d75a`, `d9ed65f`, `74bd0a5`):**
  - Added 23-item Checklist, multi-pack Rule Library (`National - NBC 2026`, `Gujarat - CGDCR`, `Maharashtra - UDCPR`, `Madhya Pradesh - BVR`, `Custom Firm Rules`), CAD/DXF/DWG/Excel/PDF parsers, thin-space & title-block handling, window-tag highlighting, styled Excel exports, and scaled red-line marked PDFs.
- **Parser Debug Vertical Slice (`7457f64`):**
  - Built interactive pan/zoom **Parser Debug** screen with font-relative text reconstruction (`<= 0.6x` height), 8 typed fact boxes, `Not recognised` dashed grey layer, 5 Master Plan checks, and red `F-01`..`F-14` marked PDF & Excel downloads.
- **Three-Architect Panel Review & Baseline Audit (`0e5e159`, `6eb2390`):**
  - Evaluated UI & outputs across `A1_1_Master_Plan.pdf` and `A2_1_Ground_Floor_Plan.pdf`, reverted all **16** pre-seeded `Default Baseline` approved rules back to `DRAFT`, restored the seniors' exact 23-item checklist + 9-parameter occupancy dependency matrix, added plain-wording statuses (`Meets rule`, `Does not meet rule`, `Check manually`, 5 missing-data reasons), SP 7 clause/page traceability links, Sheet-Type Gate (blocking road/parking/UGWT checks on floor plans), and **Admin / Senior mode** hiding technical screens.
- **Dynamic Parsing & Stage-2 Multimodal AI Verification (`2d2a0ab`, `0a72a65`, `a127d0f`):**
  - Replaced hardcoded floor strings with dynamic floor-phrase extraction (`Ground & First Floor`, `Third and Fourth Floor`, `4th to 7th Floor`), wired `missing_reason` + `clause_id` + `source_page` into **New Check** / **Results**, fixed 5-digit room dimensions (`11100 X 6600`), fixed column-based side-by-side schedules (`Door Shedule`), upgraded Stage-2 AI to send the rendered sheet image + text to Gemini/OpenAI/Anthropic/Ollama Vision, and added auto-enable in Settings + 1-click `Enable AI & Re-Verify Now`.

## 3. Drawings / Samples Tested
| File | Sheet Type | Key Output / Observation |
|---|---|---|
| `samples/A1_1_Master_Plan.pdf` | Master Plan | Extracted 166 facts (`103` rooms, `28` levels, `10` title block, `9` roads, `7` parking lines = `241` cars, `5` passages, `3` lifts, `1` stair) and `14` findings (`F-01`..`F-14`) in ~0.55–2.2 s; original PDF untouched. |
| `samples/A2_1_Ground_Floor_Plan.pdf` | Floor Plan (`06 - Kitchen & Dining`) | Prefilled `Floor Plan`, `06 - Kitchen and Dining`, `Ground Floor`, `106` PAX; extracted `12` rooms and `6` floor-plan findings with **zero** site/road/parking/UGWT findings; documented `ARCHITECT_REVIEW.md` label corrections. |
| `10 - GYM BUILDING & YOGA HALL/A2.1 Ground Floor Plan.pdf` | Floor Plan (`TA-GY-A2.1`) | Caught & fixed 5-digit room miss (`GYM 11100 X 6600 = 73.26 sqm`) and side-by-side `"Door Shedule"` miss (`SD1 = 0.90 m`); added Gemini Vision inspection for symbol counts (WCs/basins/exits) and sheet compliance review. |

## 4. Documents Updated
- `docs/PDF_FINDINGS.md`, `docs/ASSUMPTIONS.md`, `docs/CLAUSE_DIFF.md`, `docs/PLAN_CHANGES.md`, `docs/CHECKLIST_CLAUSE_MAP.md`, `docs/FILE_CATALOG.md`, `docs/USER_GUIDE.md`
- `docs/ARCHITECT_REVIEW.md`, `docs/OCCUPANCY_MATRIX.md`, `docs/CHECKLIST.md`, `docs/RULE_AUDIT.md`, `docs/REVIEW_CORRECTIONS.md`

## 5. Issues Faced & Fixes Applied
- **Issue:** Table cell extraction misread stair drawings -> **Fix:** Disabled cell extraction; detect table/figure regions only (`[Table: see page image]`).
- **Issue:** Master Plan checks ran falsely on floor plans -> **Fix:** Added Sheet-Type & Building Gate before checking.
- **Issue:** `"Approved 0 rule(s), skipped 40"` & all-zero Results -> **Fix:** Documented pending-threshold drafts, added `missing_reason` to Results, and merged AI Vision Review findings.
- **Issue:** Gemini key saved with `llm_enabled = false` & `"Door Shedule"` missed -> **Fix:** Auto-tick AI enable in Settings, add 1-click enable banner, fix side-by-side schedule bounding boxes + 5-digit regex.

## 6. Verification & Git Status
- **Tests Run:** `.venv\Scripts\python.exe -m pytest -v` -> **`21 passed in 20.30s`** (on final commit `a127d0f`).
- **Commits:** `a21b0de..a127d0f` (`24` commits total on `2026-12-01`).

## 7. Blockers / Questions for Senior Architects
1. Confirm occupancy grouping for edge-case tender packages (`04 Hostel`, `05 Guest House`, `06 Kitchen & Dining`, `09 Indoor Games`, `10 Gym/Yoga`, `12 Gate & Waiting`).
2. Confirm exact Anuppur, MP local code authority (MP Bhumi Vikas Niyam 2012 vs township standard) for roads, parking, setbacks, and 2-wheeler ratios.
3. Confirm who may approve numeric rule thresholds in **Rule Library** and validate whether AI Vision findings on `TA-GY-A2.1` align with internal QA expectations.

## 8. Plan for Next Day (2026-12-02)
1. Live-test `New Check` with Gemini Vision enabled across `TA-GY-A2.1`, `TA-HB-A2.1`, and `A1.1 Master Plan` and verify Marked PDF / Excel quality.
2. Pair Floor Plans (`A2.x`) with Elevations (`A3.x`) & Sections (`A4.x`) per building package so heights and floor plans evaluate together instead of single-sheet gaps.
3. Review the **Suggested additions** checklist items and MP local rules with Senior Architects.
