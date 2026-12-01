# NBC 2026 Compliance Checker — User Guide

## 1. Starting and Stopping the Application
- **Start:** Double-click `Start.bat` in Windows File Explorer. The local server starts on `http://localhost:8000` and opens in your web browser. You never need to type commands in a terminal.
- **Stop:** Double-click `Stop.bat` when you are finished.
- Everything runs locally and offline on your computer. No NBC text is ever sent to any external server.

## 2. Workspace Screens
- **New Check (Default Screen):** Upload a drawing PDF and/or DWG/DXF, confirm the prefilled **Sheet Type** (`Master Plan`, `Floor Plan`, `Elevation`, `Section`, `Road Section`, `Schedule`) and **Building Details** (occupancy group, floors, height, sprinklers, occupants), and run sheet-appropriate checks.
- **Results:** View findings in plain wording (`Meets rule`, `Does not meet rule`, `Check manually`, and the 5 missing-data reasons: `Not drawn`, `Needs input`, `Could not read`, `Needs measuring`, and collapsed `Not expected on this sheet`), filter by missing-data reason, and click any SP 7 clause/page link to jump straight to **Source Viewer**.
- **Reports:** Download completed Excel issue workbooks (`.xlsx`) and red-box marked-up drawing PDFs (`.pdf`).
- **Source Viewer:** Search all 2,999 pages of NBC 2026 (SP 7) by clause number (e.g. `4.4.2.4.3`) or keywords (`travel distance`, `water closet`). Filter by **Part** or tick **Tables and figures only** to find clauses that reference tables or diagrams.
- **Settings:** Configure your **Reviewer Name** and default **Guideline Pack**.
- **Help:** In-app quick reference mirroring this guide.
- **Admin / Senior Mode (Sidebar Toggle):** Prompts for a reviewer name and reveals **Rule Library**, **Parser Debug**, **Checklist**, **Create Rule from Clause**, and technical CAD/ODA settings.

## 3. Reading Source Viewer Overlays
When you select a clause in the **Source Viewer**, the rendered PDF page on the right shows border-only outlines (so drawings and numbers underneath stay 100% readable):
- **Solid blue border:** Selected clause text region.
- **Dashed orange border (`Table` tag):** Detected table region. Table cells are intentionally not auto-parsed; read table numbers directly from the page image.
- **Dashed green border (`Figure` tag):** Detected drawing, diagram, or image region.

If a clause carries a `Table` or `Figure` badge, its text includes `[Table: see page image]` or `[Figure: see page image]` plus a reminder to read the values from the page image.

## 4. Drafting Rules Safely
- Clicking **Create Rule from Clause** saves an unapproved `DRAFT` rule linked to that clause and PDF page with its threshold left empty (`null`).
- No threshold is ever invented or pre-approved by software. In Phase 3, an architect enters and approves every threshold in the Rule Library after reading the source page image.

## 5. Compliance Status Definitions (Plain Wording)
- **Meets rule (`PASS`):** Checked value meets the approved rule threshold with high confidence.
- **Does not meet rule (`FAIL`):** Checked value violates the approved rule threshold with high confidence.
- **Check manually (`REVIEW_REQUIRED`):** Low-confidence extraction or a visual/table item requiring human sign-off.
- **Missing data (`INSUFFICIENT_DATA`):** Grouped into 5 specific reasons:
  - `Missing: not drawn here` (`NOT_DRAWN`)
  - `Missing: needs your input` (`NEEDS_INPUT`)
  - `Missing: could not read` (`COULD_NOT_READ`)
  - `Missing: needs measuring` (`NEEDS_MEASURING`)
  - `Not expected on this sheet` (`NOT_EXPECTED_ON_SHEET`, greyed and collapsed by default)
- **Not applicable (`NOT_APPLICABLE`):** Rule applicability conditions (e.g. building height or occupancy group) do not match the project.

## 6. Known Scope Gaps in SP 7 2026
Per the SP 7 2026 Foreword (p. 6), **FAR, ground coverage, setbacks, parking norms, landscape norms, and Part 3 habitable room sizes** are governed by state/municipal Development Control Rules (DCR / GDCR) and are not inside SP 7 2026. These are tagged `LOCAL_RULES` or `CONSULTANT_INPUT` in the Checklist.
