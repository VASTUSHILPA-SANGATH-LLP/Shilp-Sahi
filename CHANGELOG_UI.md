# UI Overhaul Changelog (`nbc-checker`)

## Phase 1 — Tokens & Global Styles
- **Resolved:** `A2` (token consolidation), `SH-04` (`100vh` shell + single `.main-area` scroll), `CMP-02` (`:focus-visible` outline), `CMP-10` (disabled/invalid/active states), `X-02` (4-step type scale: 11/12/13/15 px), `X-03` (neutral CAD palette + semantic tokens in `styles.css`), `X-05` (`prefers-color-scheme: dark` + `[data-theme="dark"|"light"]`), `X-06` (removed dead `.debug-*`, `.modal-*`, `.status-select*`, `.nav-tag` CSS rules).
- **Files changed:** `frontend/static/css/styles.css`.
- **Notes:** Added legacy CSS variable aliases (`--bg`, `--surface`, `--ink`, etc.) so JS inline styles continue working cleanly until stripped in Phase 4.

## Phase 2 & 3 — Base Components, Icons & Responsive CAD Shell
- **Resolved:** `CMP-01` (unified 28px/24px control heights), `CMP-03`/`CMP-04` (compact 2px-radius badges & chips), `CMP-05` (flat border-only cards), `CMP-06` (compact sticky-header tables), `CMP-08` (full-width palette toasts), `RS-02` (`.chip-btn.is-active` fixed), `RL-01` (`.grid-4` defined), `NV-02`/`NV-03`/`RS-07` (16px stroke-1.5 icons + distinct `formulas`, `notepad`, `reports`, `chevronUp/Down`, `plus`, `minus` glyphs), `SH-01` (40px icon rail `<=560px` via `@container` + `@media`), `SH-02` (stacked `.split-pane` `<=720px`, `minmax(220px, 35fr)`), `SH-03` (removed sticky/viewport nested heights), `SH-05` (compact 36px header, removed marketing subtitles), `SH-06` (removed dead `#header-actions` & `#health-status`), `SH-07` (24px `.status-bar` footer), `X-01` (utility classes), `X-04` (`@container` queries), `X-10` (`.seg` segmented control + unified `.is-active`).
- **Files changed:** `frontend/static/js/icons.js`, `frontend/index.html`, `frontend/static/js/app.js`, `frontend/static/css/styles.css`.
- **Skipped / Judgment call:** Kept all 9 tabs visible in the icon rail rather than hiding 5 behind a "More" dropdown (`NV-01`), because 9 × 28px icons easily fit inside a 40px rail without scrolling and keep 1-click access to Formulas and Notepad.

## Phase 4 — Screens & Inline Style Cleanup
- **Resolved:**
  - `RS-01` (compact `.kpi-strip` counter strip), `RS-03` (`<button>` finding rows + `.is-dim`), `RS-04` (`.seg` segmented control for `Findings | Rules` + compact Excel/Audit PDF actions), `RS-05` (compact 1-line Profile & Coverage banner), `RS-06` (2-line finding rows with status dots & truncation), `RS-07` (SVG chevron/plus/minus icons).
  - `NC-01` (removed 820px/1160px hero width caps & gradient), `NC-02` (shared `.form-grid` & `.kpi-strip`), `NC-03` (compact `.pack-option`), `NC-04` (`.p-bim`/`.p-text`/`.p-missing` + status dots replacing raw hex), `NC-05` (removed nested `max-height` scroll boxes), `NC-06` (shortened search placeholder + tooltip).
  - `RL-01`, `RL-02`, `RL-03` (`.kpi-strip` + `.list-card` rule stack + collapsible SP 7 tables + `.section-title`).
  - `FM-01`, `FM-02` (`.seg` tabs + `.list-card` + `.mono-block` stack replacing 4-column percentage tables).
  - `RP-01`, `CMP-07` (responsive `.list-card` run rows + inline `.inline-confirm` replacing `window.confirm`, removed stale `dwg_filename`).
  - `SV-01`, `SV-02` (removed dead `createDraftFromClause` & `isAdminFn`, tokenized PDF frame & zoom controls).
  - `ST-01` (removed dead ODA handlers & `isAdminFn`, single-column layout).
  - `HP-01`, `HP-02` (rewrote stale Help copy removing Draft/Approve, upload, and Checklist references; unified 12px legend swatches).
  - `NP-01` (`.notepad` class using tokens, zero inline styles).
- **Files changed:** `notepad.js`, `help.js`, `settings.js`, `reports.js`, `rule_library.js`, `formulas.js`, `source_viewer.js`, `results.js`, `new_check.js`, `app.js`, `index.html`.

## Phase 5 — Cleanup, Dead-Code Check & Verification
- **Dead-code check (Rule 4):** `backend/tests/test_master_plan_slice.py:114` still fetches `/static/js/parser_debug.js`, so `parser_debug.js` and `checklist.js` were **not deleted** (flagged under "Needs your decision").
- **Sentence case & tooltips (`CMP-09`, `X-07`):** Standardized sidebar labels, section titles, and buttons to sentence case; added `title` tooltips and `aria-label` on icon rail buttons and truncated rows.
- **Verification:** ESM syntax + import/export checks, full backend `pytest`, and headless Chromium multi-width (`320`, `400`, `450`, `720`, `1200` px) light & dark theme audit.
