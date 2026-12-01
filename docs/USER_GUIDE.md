# NBC 2026 Compliance Checker — User Guide

## 1. Starting and Stopping the Application
- **Start:** Double-click `Start.bat` in Windows File Explorer. The local server starts on `http://localhost:8000` and opens in your web browser. You never need to type commands in a terminal.
- **Stop:** Double-click `Stop.bat` when you are finished.
- Everything runs locally and offline on your computer. No NBC text is ever sent to any external server.

## 2. Workspace Screens
- **Source Viewer:** Search all 2,999 pages of NBC 2026 (SP 7) by clause number (e.g. `4.4.2.4.3`) or keywords (`travel distance`, `water closet`). Filter by **Part** or tick **Tables and figures only** to find clauses that reference tables or diagrams.
- **Checklist:** View the firm's **23-item architectural checklist** (13 internal building checks + 10 external site checks), see which items map to `NBC_2026` vs. `LOCAL_RULES` / `CONSULTANT_INPUT`, and click any clause pill to jump straight to that page in the Source Viewer.
- **Parser Debug:** Upload a drawing PDF (such as `A1_1_Master_Plan.pdf`) to immediately see every extracted fact drawn in color-coded boxes (`ROOM`, `ROAD`, `PASSAGE`, `STAIR`, `LIFT`, `PARKING`, `LEVEL`, `TITLE_BLOCK`), dashed grey boxes for text left **not recognised**, and red numbered markers (`F-01`, `F-02`...) for findings. Click any item in the grouped side list to center the pan/zoom canvas on it, hover for details, toggle overlay layers, and click **Download marked PDF** or **Download Excel**.
- **New Check / Results / Rule Library / Reports / Settings:** Upload drawings, manage rule packs & approvals, inspect findings, and download historical reports.
- **Help:** In-app quick reference mirroring this guide.

## 3. Reading Source Viewer Overlays
When you select a clause in the **Source Viewer**, the rendered PDF page on the right shows border-only outlines (so drawings and numbers underneath stay 100% readable):
- **Solid blue border:** Selected clause text region.
- **Dashed orange border (`Table` tag):** Detected table region. Table cells are intentionally not auto-parsed; read table numbers directly from the page image.
- **Dashed green border (`Figure` tag):** Detected drawing, diagram, or image region.

If a clause carries a `Table` or `Figure` badge, its text includes `[Table: see page image]` or `[Figure: see page image]` plus a reminder to read the values from the page image.

## 4. Drafting Rules Safely
- Clicking **Create Rule from Clause** saves an unapproved `DRAFT` rule linked to that clause and PDF page with its threshold left empty (`null`).
- No threshold is ever invented or pre-approved by software. In Phase 3, an architect enters and approves every threshold in the Rule Library after reading the source page image.

## 5. Compliance Status Definitions (Used in Checking)
- **PASS:** Checked value meets the approved rule threshold with high confidence.
- **FAIL:** Checked value violates the approved rule threshold with high confidence.
- **REVIEW_REQUIRED:** Low-confidence extraction (e.g. vector PDF beta, ambiguous CAD layer) or a visual/table item requiring human sign-off.
- **INSUFFICIENT_DATA:** Required measurement or attribute is missing from the uploaded file.
- **NOT_APPLICABLE:** Rule applicability conditions (e.g. building height or occupancy group) do not match the project.

## 6. Known Scope Gaps in SP 7 2026
Per the SP 7 2026 Foreword (p. 6), **FAR, ground coverage, setbacks, parking norms, landscape norms, and Part 3 habitable room sizes** are governed by state/municipal Development Control Rules (DCR / GDCR) and are not inside SP 7 2026. These are tagged `LOCAL_RULES` or `CONSULTANT_INPUT` in the Checklist.
