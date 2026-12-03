# Shilp Sahi — NBC 2026 & Archicad BIM Compliance Checker

Built for **Sangath** during an architectural technology internship as the first application in a modular BIM & compliance toolset.

---

## Who This Is For

Designed for **architects, BIM coordinators, and senior reviewers at Sangath** who need fast, repeatable, and auditable building-code checks directly from live **Archicad** models (`.pla` / `.pln`) without manually measuring sheets or re-entering schedules.

---

## What the Application Does

On the `main` branch, the application connects directly to a **live, open Archicad instance** and runs deterministic code-compliance checks against approved regulatory rule books:

1. **Live Archicad BIM Extraction (`POST /api/checks/extract-bim`):**
   - Connects to the running Archicad 29 session via the official `archicad` Python API (`ACConnection.find_first_port()`).
   - Queries 3D structural and architectural elements:
     - **Stories:** Extracts `ProjectMap` story levels (`GetNavigatorItemTree` / `GetStoryNavigatorItems`) to compute `floor_to_floor_height_m` (with structural `Slab` fallback).
     - **Building Height:** Computes `building_height_m` from 3D bounding boxes of `Wall`, `Slab`, and `Roof` elements (`max_z - max(0.0, min_z)`).
     - **Parapet Height:** Scans upper-level `Wall` and `Railing` segments (`0.65 m` to `1.65 m`) on upper slabs or tagged `parapet` to determine `parapet_height_m`.
     - **Ground-Floor Exits:** Identifies exterior ground-floor doors (`>= 0.9 m`) using Archicad `Position`, IDs/layers, and a 2D open-side ray check against full-height building walls.
     - **Openings & Stairs:** Extracts `stair_count`, `staircase_width_m`, `door_min_width_m`, and `window_min_width_m`.
     - **Plumbing Fixtures:** Counts `wc_count`, `wash_basin_count`, and `urinal_count` from `Object` library part names.
     - **Zones (when placed):** Extracts `habitable_room_area_sqm` and `corridor_width_m` from Archicad `Zone` elements.
2. **Review & Override (Step 2 UI):**
   - Displays a **BIM Element Summary** (Stories, Zones, Stairs, Doors, Windows, WCs, Wash Basins, Urinals) and an editable **Compliance Parameters** table showing each value, unit, source, and exact BIM element location.
   - Allows architects to fill in site-level or unmodeled parameters (e.g., `corridor_width_m`, `max_travel_distance_m`, `access_road_width_m`) before running the check.
3. **Deterministic Rule-Book Evaluation (`POST /api/checks/run`):**
   - Evaluates extracted parameters against **APPROVED** rules in selected guideline packs:
     - **National - NBC 2026 (SP 7)**
     - **Gujarat - CGDCR**
     - **Madhya Pradesh - Bhumi Vikas Rules**
     - **Maharashtra - UDCPR**
     - **Custom Firm Rules**
   - Produces structured findings (`PASS`, `FAIL`, `REVIEW_REQUIRED`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE`) with issue codes (`ISS-001`, ...), required thresholds, and remediation notes.
4. **Deliverables & Sign-Off:**
   - Interactive **Results** view with filtering, reviewer sign-off notes/overrides, and **Excel (`.xlsx`)** report export (`Summary` + `Issues & Findings` sheets).

---

## Vibe & Design Philosophy

- **Deterministic, Not Black-Box:** Every compliance result comes from explicit rule thresholds and measurable BIM geometry—no Vision AI guessing or hallucinated numbers.
- **Architectural Clarity:** Clean two-step workflow (*Extract from Live Archicad Model* -> *Review & Run Compliance Check*), showing exact BIM provenance for every number.
- **Human-in-the-Loop:** Architects remain in control—parameters can be verified or overridden before evaluation, and findings support reviewer sign-off.

---

## Tech Stack

- **Backend:** Python 3.13, FastAPI, Uvicorn, SQLite (`backend/app/db/database.py`), OpenPyXL (`backend/app/reports/exporter.py`)
- **BIM Integration:** Official Graphisoft `archicad` Python package (`backend/app/ingest/archicad_bim.py`)
- **Frontend:** Vanilla HTML5, CSS3, and ES-module JavaScript (`frontend/index.html`, `frontend/static/js/new_check.js`, `results.js`, `reports.js`, `rule_library.js`)

---

## Branch Structure

- **`main` (current):** Live Archicad BIM compliance pipeline (replaces PDF/DWG upload and Vision AI extraction in **New Check**).
- **`pdf-dwg-path`:** Preserves the earlier PDF/DWG/DXF + Vision AI drawing extraction pipeline.

---

## How to Run Locally

1. Open your `.pla` or `.pln` project in **Archicad** (with the Python API enabled).
2. Start the backend server from `D:\Sangath Intenship\Project 1\nbc-checker`:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
   ```
3. Open `http://127.0.0.1:8000` in your browser, go to **New Check**, select your guideline packs, and click **Extract from Live Archicad Model**.
