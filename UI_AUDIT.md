# UI Audit — Shilp Sahi frontend (read-only, code-based)

Scope: `frontend/index.html` (49 lines), `frontend/static/css/styles.css` (648 lines), 13 JS view modules in `frontend/static/js/` (live: app, new_check, results, reports, rule_library, formulas, source_viewer, settings, help, notepad, labels, icons, api). No screenshots, no running app; every number below comes from scanning the source.

Headline facts:
- **199 inline `style=` attributes** in live JS (new_check 79, results 51, formulas 23, rule_library 17, help 11, reports 9, source_viewer 5, settings 3, notepad 1) vs. 648 lines of CSS. The CSS file is not the source of truth; the JS templates are.
- **40 distinct hex colors**, **14 distinct font sizes** (10 -> 24px in half-pixel steps), **7 distinct radii**, **33 distinct padding/gap/margin values**.
- **0** `:focus-visible`, **0** `prefers-color-scheme`, **0** `prefers-reduced-motion`, **1** media query (`max-width:1120px`).
- Fixed 244px sidebar + `minmax(420px, 35fr)` split pane: the layout cannot fit a 300-450px palette at all.
- ~90 lines of dead CSS (14%) and 763 lines of dead JS (`checklist.js`, `parser_debug.js` are no longer imported).

---

## A. Design-system snapshot

### A1. Tokens found vs. consolidated target

| Category | Found today (count / where) | Problem | Consolidate to |
| :-- | :-- | :-- | :-- |
| Colors | 40 hex values. Tokens in `styles.css:2-28` (27 vars) plus 14 stray literals: `#f8fbff` (172), `#fff7ed #c2410c #fed7aa #047857` (328-329), `#fef08a` (430), `#f0f0f0 #333` (448-449), `#e2e8f0` (476), `#fafcff` (562), `#e5e7eb` (601), `#d97706 #059669` (521-522, 551-552), `#166534 #b48200 #991b1b` (new_check.js:393-396), `#fff`/`#f8fafc` inline (new_check.js:350,352,651,658,660; results.js:392; notepad.js:16) | Near-duplicate greys; `--neutral-bg`=`--surface-muted` (#f1f5f9), `--neutral-border`=`--border-strong` (#cbd5e1), `--neutral-ink`=`--ink-muted` (#475569); `--border` is `#E3E7ED` (the only non-slate grey, uppercase hex); `#fff` and `#ffffff` both used; two blues (accent vs `--info-*`) | 12 color tokens (below) |
| Font family | `"Inter","Segoe UI",system-ui,...` (49); Inter is never loaded (no `@font-face`, no `<link>`); monospace stack (593); `inherit` (notepad.js:16) | Falls back unpredictably; Inter metrics differ from the host OS UI | `system-ui,-apple-system,"Segoe UI",sans-serif` + one mono stack |
| Font sizes | 10, 10.5, 11, 11.5, 12, 12.5, 13, 13.5, 14, 15, 16, 18, 22, 24 px. Heaviest: 12px x25, 13px x20, 12.5px x14, 11px x12, 11.5px x12, 10px x6 (inline) | 8 sizes inside a 3px range; half-pixel steps; 10px text below readable floor | 4 sizes: 11 / 12 / 13 / 15 |
| Font weights | 600 x24, 500 x8, 700 x7, 400 x2 | 3 bold-ish weights | 400 and 600 only |
| Line heights | 1.5 (51), 1.25, 1.3, 1.35, 1.4, 1.55 | 6 values | 1.4 body, 1.25 headings |
| Spacing | 33 distinct values incl. 1,2,3,5,6,7,9,10,12,14,16,18,20,24px, plus `--space-page:32px`, `--space-card:20px`, `--space-gap:20px` (33-37) | 20px/32px are web-page gutters; odd values (7, 9, 5, 3) break any 4/8 grid | 4 / 8 / 12 / 16 |
| Radius | 8px x15, 999px x6, 6px x5, 2px x2, 4px, 7px, `--radius:10px` (1 use), `--radius-sm:6px` (**0 uses**) | 7 values; card = 10px, buttons/inputs/nav = 8px, chips = 999px | 2px and 4px; pills only for status dots |
| Shadows | `--shadow-sm` on every `.card` (166) and `.pdf-stage` (537); `--shadow-md` on toast/modal/tooltip (247, 623, 638) | Soft shadow on every container is the "SaaS card" look | Border only; one popover shadow |
| Control heights | 36px (261, 282, 300), 34px (77), 32px (275), 28px (294, 506, 565) | 4 heights for one control family | 24px (compact), 28px (default) |
| Z-index | 50 modal (240, unused), 60 toast (637), 80 tooltip (614, dead code) | OK but undeclared | 3 named vars |
| Gradients | 1: `.card-highlight` (172) | Website-ism | none |
| Transitions | 0.12s x3, 0.25s x1 | Fine; no reduced-motion guard | keep 0.12s, add guard |

### A2. Proposed token set (drop-in, replaces `styles.css:1-38`)

```css
:root {
  /* surfaces + lines (neutral grey, not slate-blue: matches CAD host chrome) */
  --c-bg:        #f2f2f2;
  --c-surface:   #ffffff;
  --c-sunken:    #ebebeb;
  --c-line:      #d4d4d4;
  --c-line-2:    #b8b8b8;
  /* text */
  --c-text:      #1f1f1f;
  --c-text-2:    #555555;
  --c-text-3:    #767676;   /* 4.5:1 on #fff - the floor for small text */
  /* one accent + three statuses (info/neutral families deleted) */
  --c-accent:    #0b6bcb;   --c-accent-soft: #e6f0fb;
  --c-ok:        #1a7f37;   --c-ok-soft:     #e8f5ec;
  --c-fail:      #c62828;   --c-fail-soft:   #fdeaea;
  --c-warn:      #9a6700;   --c-warn-soft:   #fff4d6;

  /* type */
  --font:  system-ui, -apple-system, "Segoe UI", sans-serif;
  --mono:  ui-monospace, Consolas, "SF Mono", monospace;
  --fs-xs: 11px; --fs-sm: 12px; --fs-md: 13px; --fs-lg: 15px;
  --fw: 400;     --fw-b: 600;   --lh: 1.4;

  /* space (4px grid) */
  --sp-1: 4px; --sp-2: 8px; --sp-3: 12px; --sp-4: 16px;

  /* shape */
  --r-1: 2px; --r-2: 4px;
  --h-sm: 24px; --h-md: 28px;          /* control heights */
  --shadow-pop: 0 2px 8px rgba(0,0,0,.22);   /* popovers + toasts only */
  --z-sticky: 10; --z-modal: 50; --z-toast: 60; --z-tip: 80;
}
@media (prefers-color-scheme: dark) {
  :root {
    --c-bg:#2b2b2b; --c-surface:#333333; --c-sunken:#262626;
    --c-line:#464646; --c-line-2:#5a5a5a;
    --c-text:#e8e8e8; --c-text-2:#b4b4b4; --c-text-3:#8e8e8e;
    --c-accent:#4da3ff; --c-accent-soft:#1d3550;
    --c-ok:#56d364; --c-ok-soft:#1c3324;
    --c-fail:#ff7b72; --c-fail-soft:#3d1f1f;
    --c-warn:#e3b341; --c-warn-soft:#3a2f12;
  }
}
@media (prefers-reduced-motion: reduce) { *{transition:none!important;animation:none!important} }
```

Mapping of old to new: `--bg`->`--c-bg`, `--surface`->`--c-surface`, `--surface-muted/--neutral-bg`->`--c-sunken`, `--border`->`--c-line`, `--border-strong/--neutral-border`->`--c-line-2`, `--ink`->`--c-text`, `--ink-muted/--neutral-ink`->`--c-text-2`, `--ink-subtle`->`--c-text-3`, `--accent*`->`--c-accent/-soft`, `--ok-*/--fail-*/--warn-*`->`-soft` (bg) / base (ink + border), `--info-*`->`--c-accent` family.

---

## B. Findings

Severity: High = blocks the add-on fit or breaks usability; Med = clearly inconsistent/cluttered; Low = polish.

### B1. App shell and layout (index.html, styles.css, app.js)

**SH-01 — High**
- Where: `styles.css:57-64` (`.sidebar{width:244px}`), `styles.css:646`, `index.html:11-32`
- Problem: a 244px permanent text sidebar eats 55-80% of a 300-450px palette. The only responsive rule (646) shrinks it to 210px, which is still wrong.
- Fix (what): icon rail (40px) in narrow panels, full labels only when the panel is wide.
- Fix (how): add `.app-shell{container-type:inline-size}` and `@container (max-width:560px){.sidebar{width:40px}.nav-label,.brand-title,.brand-subtitle,.sidebar-footer{display:none}.nav-btn{padding:0;height:var(--h-md);justify-content:center}}`; give each `.nav-btn` a `title` from `item.label` in `app.js:renderNav`.

**SH-02 — High**
- Where: `styles.css:376-381` (`.split-pane{grid-template-columns:minmax(420px,35fr) 65fr}`); used by results.js and source_viewer.js
- Problem: the left column alone demands 420px, so the split cannot exist in a panel under ~720px. Only breakpoint is 1120px (641-643).
- Fix (what): two-pane only when wide, stacked list-then-detail when narrow.
- Fix (how): `.split-pane{grid-template-columns:minmax(220px,35fr) 65fr}` and `@container (max-width:720px){.split-pane{grid-template-columns:1fr}}`; in narrow mode show detail as a slide-over replacing the list (back button) instead of a second scroll area.

**SH-03 — High**
- Where: `styles.css:383-393` (`.pane-left,.pane-right{position:sticky;top:16px;max-height:calc(100vh - 32px);min-height:460px}`)
- Problem: sticky + viewport-height math + 460px minimum produces nested scrollbars and wasted height inside a dockable panel whose height is set by the host, not the browser window.
- Fix (what): one scroll container per screen.
- Fix (how): delete `position:sticky; top; max-height; min-height`; give `.pane-left,.pane-right{overflow:auto;min-height:0}` and make the parent `.split-pane{height:100%}`.

**SH-04 — High**
- Where: `styles.css:42` (`html{scrollbar-gutter:stable}`), `55` (`.app-shell{min-height:100vh}`), `142` (`.main-area{padding:24px 32px}`), `143` (`max-width:1680px`)
- Problem: whole-page scrolling with web-page gutters (32px) and a 1680px centered container. A palette should never scroll the document; it scrolls an inner region under a fixed toolbar.
- Fix (what): fixed-height shell, scrolling content area, 8-12px padding.
- Fix (how): `.app-shell{height:100vh;overflow:hidden}` `.main-area{overflow:auto;padding:var(--sp-2) var(--sp-3)}` delete `.main-container{max-width}` and `html{scrollbar-gutter}`.

**SH-05 — Med**
- Where: `styles.css:145-154` (`.page-header`, `.page-title 22px`, `.page-subtitle`), `index.html:36-44`, `app.js:14-70` (9 subtitles)
- Problem: a 22px title plus a one-sentence subtitle on every screen costs ~80px of vertical space; subtitles read like marketing copy and several are stale: `app.js:17` ("Upload drawing PDF and/or CAD DWG, confirm sheet type"), `app.js:31` ("red-box marked-up drawing PDFs"), `app.js:50` ("one-click copy/paste").
- Fix (what): 32px toolbar with a 13px/600 title, no subtitle.
- Fix (how): `.page-title{font-size:var(--fs-md);font-weight:var(--fw-b);letter-spacing:0}`; remove `#page-subtitle` and the `subtitle:` fields; set the old subtitle as `title=` on the nav button.

**SH-06 — Low**
- Where: `index.html:43` (`<div class="header-actions">` always empty), `app.js` `renderHealth` reads `#health-status` which no longer exists in `index.html`.
- Problem: dead DOM and dead lookups.
- Fix (how): delete the div and the `statusEl` branches in `renderHealth`.

**SH-07 — Low**
- Where: `index.html:22-31` (sidebar footer "NBC Index —", "Active Rules —")
- Problem: status text with em-dash placeholders until health loads; it is the only live status in the shell and it is hidden by SH-01 anyway.
- Fix (how): move into a 20px status bar under the content: `NBC index: 8,351 clauses | 86 rules`.

### B2. Navigation (app.js, icons.js)

**NV-01 — Med**
- Where: `app.js:16-69` (9 nav items), `styles.css:92-114`
- Problem: 9 equal-weight top-level destinations. "Formulas", "Rule Library", "Source Viewer", "Help" are reference screens; "Notepad" is a dev scratch tool. Rail becomes a wall of nearly identical icons.
- Fix (what): 4 primary tabs + a "More" overflow.
- Fix (how): primary = New Check, Results, Reports, Rules; overflow = Formulas, Source, Notepad, Settings, Help rendered as a 20px dropdown at the rail bottom (`.nav-more`).

**NV-02 — Med**
- Where: `icons.js:5` vs `icons.js:9`; `app.js:45` (Formulas uses `ICONS.checklist`), `app.js:51` (Notepad uses `ICONS.debug`, a circuit-board glyph)
- Problem: New Check and Reports share almost the same document silhouette; Formulas and Notepad borrow icons with unrelated meaning. In an icon-only rail they cannot be told apart.
- Fix (what): one distinct glyph per destination.
- Fix (how): add `formulas` (sigma/function), `notepad` (pencil), change `reports` to a download-tray glyph; keep the Lucide path style already in `icons.js`.

**NV-03 — Low**
- Where: `styles.css:112-113` (`svg 17px; opacity .78`), `icons.js:1` (`stroke-width="2"`)
- Problem: stroke 2 at 17px is heavy next to 12px text; building mark is 20px (`icons.js:4`) and the brand tile is a 34px filled blue square (`styles.css:75-85`).
- Fix (how): `stroke-width="1.5"`, nav icon 16px, drop the filled brand tile in the rail (`.brand{display:none}` under 560px).

### B3. New Check (new_check.js, 79 inline styles)

**NC-01 — High**
- Where: `new_check.js:265` (`max-width:820px;margin:0 auto`), `new_check.js:551` (`max-width:1160px;margin:0 auto`), `styles.css:172` (`.card-highlight` gradient)
- Problem: centered, width-capped hero card with an 18px title (`new_check.js:267`) and a gradient: classic landing-page form. In a palette it leaves dead margins or overflows.
- Fix (what): full-width compact form.
- Fix (how): remove both `max-width/margin:0 auto`, drop `.card-highlight` and the `font-size:18px` on the title; use `.card-title` (13px/600).

**NC-02 — High**
- Where: `new_check.js:239` (`minmax(240px,1fr)`), `323` (`minmax(130px,1fr)`), `574` (`minmax(190px,1fr)`)
- Problem: three different `auto-fit` minimums chosen ad hoc; 240px minimum forces single-column below ~500px but leaves orphan cells above.
- Fix (what): one shared form grid.
- Fix (how): replace all three with `class="form-grid"` redefined as `display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:var(--sp-2)`.

**NC-03 — Med**
- Where: `new_check.js:219-259` (`renderPackCheckboxes`), `styles.css:219-230` (`.pack-option`)
- Problem: each rule book is a bordered 8px-radius card with 10x12 padding and two text lines: bulky for 3-5 checkboxes.
- Fix (how): `.pack-option{padding:var(--sp-1) var(--sp-2);border:0;border-bottom:1px solid var(--c-line);border-radius:0;min-height:var(--h-md)}`; one line: `Name — N rules`.

**NC-04 — Med**
- Where: `new_check.js:393-396` (param name colors `#991b1b` / `#b48200` / `#166534`), `new_check.js:369` (`font-size:10px;padding:1px 5px;margin-left:4px;`)
- Problem: three raw hex colors encode status by text color alone (red/amber/green names), outside the token set; 10px badge below the readable floor.
- Fix (how): replace with `color:var(--c-fail|--c-warn|--c-ok)` through classes `.p-missing/.p-text/.p-bim` and add a 6px status dot so color is not the only signal; badge becomes `.badge` (11px).

**NC-05 — Med**
- Where: `new_check.js:352`, `new_check.js:660` (scroll boxes `max-height:240px/220px;overflow-y:auto;border;border-radius:6px;background:#fff`), `new_check.js:518` (`width:120px` value input), `new_check.js:360,413` (`width:90px/110px` columns)
- Problem: nested scrollers with fixed pixel columns, again inside an already-scrolling page; the page, the box and the table all scroll.
- Fix (how): remove `max-height` and let the main area scroll; make the parameter row a 2-line stacked row below 560px (label above, input full width).

**NC-06 — Low**
- Where: `new_check.js:640` ("Use **+ Add Manual Parameter**..."), `new_check.js:657` (long search placeholder listing 9 examples)
- Problem: instructional prose and a 140-character placeholder inside the control.
- Fix (how): placeholder `Search parameters`; move help to a `title` tooltip.

### B4. Results (results.js, 51 inline styles)

**RS-01 — High**
- Where: `styles.css:198-203` (`.grid-5`), `styles.css:645` (collapses to 1 column), `results.js:260-266` (five KPI cards), `styles.css:177-184`
- Problem: 5 KPI cards with 24px/700 numbers, uppercase 11.5px labels and 3px colored left border. Below 1120px they stack into 5 tall cards pushing findings off screen.
- Fix (what): one horizontal strip of 5 compact counters.
- Fix (how): `.grid-5{display:flex;flex-wrap:wrap;gap:var(--sp-1)}` `.kpi-card{flex:1 1 72px;padding:var(--sp-1) var(--sp-2)}` `.stat-value{font-size:var(--fs-lg);font-weight:var(--fw-b)}` `.stat-label{font-size:var(--fs-xs);text-transform:none;letter-spacing:0}`.

**RS-02 — High**
- Where: `styles.css:249-254` (`.chip-btn.is-active-chip`), `results.js:280-284` and `results.js:518-520` (emit `chip-btn ... "is-active"`)
- Problem: class mismatch. JS adds `is-active`, CSS only styles `is-active-chip` (unused). The selected missing-data filter and the Pass/Fail diagnostic filter have **no visible active state**.
- Fix (how): rename the selector to `.chip-btn.is-active{background:var(--c-accent-soft);color:var(--c-accent);border-color:var(--c-accent);font-weight:var(--fw-b)}`.

**RS-03 — High**
- Where: `results.js:392` (`<div class="clause-item" style="opacity:0.6;background:#f8fafc">`), `source_viewer.js:372` is a `<button>`
- Problem: the findings list rows are `<div>` with a click handler: not focusable, no Enter/Space, no arrow navigation. Also `opacity:0.6` on whole rows drops text to ~2.5:1 contrast (estimate), making "not expected" rows unreadable.
- Fix (how): render rows as `<button type="button" class="clause-item">` (same markup as source_viewer.js:372) and handle `ArrowUp/ArrowDown`; replace opacity with `color:var(--c-text-3)` on `.clause-item.is-dim`.

**RS-04 — Med**
- Where: `results.js:233-263` (top bar: run select + 4 buttons incl. "Detailed Findings", "Rules for this building (86)", "Download Excel (.xlsx)", "Download Audit PDF (.pdf)")
- Problem: 5 controls in one row, two of them toggle-style and two of them download links styled as buttons, all `btn-sm` 32px; wraps to 3 lines in a narrow panel.
- Fix (how): segmented control for `Findings | Rules`, and a single `Export` menu (Excel/PDF); run selector on its own 28px row.

**RS-05 — Med**
- Where: `results.js:295-314` (Building Profile banner, `font-size:12.5px`, inline flex)
- Problem: a second banner card below the KPI strip repeating occupancy/height/storeys, plus a "Coverage" sentence; heavy chrome for 2 lines of text.
- Fix (how): merge into the KPI strip's right side as a 12px `muted` line; remove the card padding (`compact-banner`).

**RS-06 — Med**
- Where: `results.js:408-409` (`Measured: ... · Required: ...` using `&middot;`), `results.js:392-409` (3 lines per row: badges, title, measured, location)
- Problem: each finding row is 4 lines tall (about 90px); 40+ findings means 3600px of scrolling.
- Fix (how): 2-line row: line 1 = status dot + title; line 2 (11px `--c-text-3`) = `0.75 m vs >= 1.0 m · D0 GROUND FLOOR`; move clause chip and severity to the detail pane.

**RS-07 — Low**
- Where: `results.js:510` ("Collapse ▴ / Expand ▾" text glyphs), zoom buttons `-` `+` (`results.js:607,611`)
- Problem: Unicode characters used as icons next to an SVG icon set.
- Fix (how): add `chevron`, `minus`, `plus` SVGs to `icons.js` (16px, stroke 1.5).

### B5. Rule Library (rule_library.js)

**RL-01 — High**
- Where: `rule_library.js:73` (`class="grid-4"`)
- Problem: `.grid-4` does not exist in `styles.css` (only `.grid-2/.grid-3/.grid-5`), so the 4 stat cards render as stacked blocks. Silent layout bug.
- Fix (how): replace with the shared KPI strip class (RS-01) or add `.grid-4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:var(--sp-1)}`.

**RL-02 — Med**
- Where: `rule_library.js:97-131` (rules table), `rule_library.js:105` (inline `height:32px` search input), `rule_library.js:131` (`white-space:nowrap` clause cell)
- Problem: 6-column table with nowrap cells scrolls horizontally in narrow panels; search input overrides the shared 36px height with a one-off 32px.
- Fix (how): drop the inline height; above 560px keep the table, below 560px render each rule as a 2-line row (clause + title / threshold + status).

**RL-03 — Low**
- Where: `rule_library.js:81` (`<h3 class="card-title" style="margin-bottom:8px">`)
- Problem: h3 styled as h2 plus inline margin; heading levels inconsistent across screens.
- Fix (how): one `.section-title` class (12px/600, `--c-text-2`, uppercase off), used for every card heading.

### B6. Formulas (formulas.js, 23 inline styles)

**FM-01 — High**
- Where: `formulas.js:119-122` and `167-170` (percentage column widths 19/12/27/42 and 11/24/27/38), `formulas.js:115`, `163` (`.table-scroll-full`)
- Problem: 4-column tables with percentage widths and `<code>` blocks (`formulas.js:142`, `180`, `font-size:11.5px;white-space:normal`) need ~800px; in a 400px panel they become unreadable horizontal-scroll tables, and this is the screen the user needs to explain results to a senior.
- Fix (what): one card per parameter/rule.
- Fix (how): replace the table with a stack: title (13/600), `Latest value` chip, `Formula` in a `.mono` block (12px, `--c-sunken` bg), plain-English paragraph (12px). Remove all `<th style="width:%">`.

**FM-02 — Med**
- Where: `formulas.js:96` (`.toggle-chip` "Auto-extracted BIM formulas only"), `formulas.js:100` (`select style="max-width:220px"`), top banner `compact-banner` with tab buttons using `btn-primary` as the active state
- Problem: active tab is expressed as a filled primary button, a different active-state language from nav (soft accent), chips (broken, see RS-02) and zoom buttons (`.zoom-btn.is-active`).
- Fix (how): one `.seg` (segmented control) component with `.is-active` = `--c-accent-soft` + accent text; reuse for Findings|Rules, BIM|Rules tabs.

### B7. Reports (reports.js)

**RP-01 — Med**
- Where: `reports.js:80-81` (`th width:190px / 270px`), `reports.js:96` (`r.dwg_filename`), `reports.js:42` (`window.confirm`)
- Problem: 460px of fixed-width columns inside a table that must fit 300-450px; references `dwg_filename` (feature removed); native browser `confirm()` dialog looks like a web page in a desktop tool.
- Fix (how): row layout = name + date on line 1, `Pass 9 · Fail 3 · Missing 28` on line 2, Excel/PDF icon buttons on the right; replace `confirm` with an inline `Delete all? [Delete] [Cancel]` row.

### B8. Source Viewer (source_viewer.js)

**SV-01 — Med**
- Where: `source_viewer.js:315` (`.toggle-chip`), `source_viewer.js:333` (`<h2 class="card-title">Search Results & Page Clauses`), `source_viewer.js:206` (`Re-index PDF`), `source_viewer.js:407`
- Problem: duplicate re-index actions and wording ("Re-index PDF" here, "Re-index Reference PDF" in `settings.js:138`, toast copy at `source_viewer.js:79` and `settings.js:72` differs); headings use the large card title.
- Fix (how): keep re-index only in Settings; Source Viewer shows a status line `Indexed: 8,351 clauses` and a link to Settings if not indexed.

**SV-02 — Med**
- Where: `styles.css:468-477` (`.pdf-frame{background:#e2e8f0}`), `styles.css:524-540` (`.pdf-stage` white page with `--shadow-sm`), `styles.css:493-515` (`.zoom-controls`, `.zoom-btn` 28px, radius 7px)
- Problem: page viewer uses a third grey (`#e2e8f0`), a radius (7px) that exists nowhere else, and custom button anatomy separate from `.btn`.
- Fix (how): `.pdf-frame{background:var(--c-sunken)}`; `.zoom-controls{border-radius:var(--r-2)}`; `.zoom-btn{height:var(--h-sm)}`.

### B9. Settings (settings.js)

**ST-01 — Med**
- Where: `settings.js:18` (`isAdminFn` still a parameter), `settings.js:51-58, 88, 199, 206-207` (ODA test handlers + `odaDetected`), `settings.js:92` (`grid-2` of two cards)
- Problem: dead code for a card that no longer renders; remaining screen is two cards (Reviewer, System Status) laid out as a 2-column grid that collapses unevenly.
- Fix (how): delete dead handlers/params; render as one single-column list of `.kv-row` rows with inline inputs.

### B10. Help (help.js)

**HP-01 — High**
- Where: `help.js:22` ("Create Rule from Clause creates a Draft rule"), `help.js:53, 58` ("approved requirement"), `help.js:68` ("uploaded input"), `help.js:85` ("In the Checklist...")
- Problem: documents features that were removed (Draft/Approve, upload, Checklist tab). Help contradicting the UI is worse than no help.
- Fix (how): rewrite those four passages; delete the Draft paragraph.

**HP-02 — Low**
- Where: `help.js:33-35` (`style="width:16px;height:16px"` on `.swatch`, CSS says 12px at `styles.css:519`), `help.js:5` (`.grid-3` of cards)
- Problem: legend swatch size differs between help and the actual viewer; 3-column grid collapses to 1.
- Fix (how): use the 12px CSS size only; single column list.

### B11. Notepad (notepad.js)

**NP-01 — Low**
- Where: `notepad.js:16` (inline `height:calc(100vh - 150px);min-height:460px;padding:18px;font-size:14px;background:#ffffff`)
- Problem: another 14px size and `#ffffff` literal; fixed `100vh - 150px` assumes the web page header height removed by SH-05.
- Fix (how): `.notepad{height:100%;width:100%;border:0;padding:var(--sp-3);font:var(--fs-md)/var(--lh) var(--mono);background:var(--c-surface);color:var(--c-text)}`.

### B12. Components (styles.css)

**CMP-01 — High**
- Where: `styles.css:261` (`.btn` 36px), `275` (`.btn-sm` 32px), `282` (`.input` 36px), `300` (`.toggle-chip` 36px), `294`/`506`/`565` (28px: page input, zoom btn, status-select)
- Problem: four control heights mean toolbars never align; 36px controls are web-sized (a CAD palette row is 22-28px).
- Fix (how): `.btn,.input,.toggle-chip,.zoom-btn,.chip-btn{height:var(--h-md);font-size:var(--fs-sm)}` and `.btn-sm{height:var(--h-sm)}`; padding `0 var(--sp-2)`.

**CMP-02 — High**
- Where: `styles.css:291` (`.input:focus{outline:2px solid var(--accent-soft)}`), no `:focus-visible` anywhere, `.btn`, `.chip-btn`, `.zoom-btn`, `.nav-btn`, `.clause-item` have no focus style
- Problem: the only focus ring is `#eff6ff` on white (about 1.1:1) and only on inputs. Keyboard use is invisible; an add-on must be keyboard friendly.
- Fix (how): `:focus-visible{outline:2px solid var(--c-accent);outline-offset:1px}`; delete line 291's outline.

**CMP-03 — Med**
- Where: `styles.css:313-329` (`.badge` 999px pill, 11px, 1px border; plus `.badge-table`/`.badge-figure` with raw hex)
- Problem: five tinted pills per row, plus two extra variants outside the token set; rows read as a Christmas-light strip.
- Fix (how): `.badge{border-radius:var(--r-1);font-size:var(--fs-xs);padding:0 var(--sp-1);border:0}` and show status as a 6px dot + text for list rows; map `.badge-table`->warn, `.badge-figure`->ok.

**CMP-04 — Med**
- Where: `styles.css:138` (`.status-pill`), `296-310` (`.toggle-chip`), `313` (`.badge`), `361-372` (`.chip-btn`), `115-123` (`.nav-tag`, unused)
- Problem: five near-identical pill/chip components, 999px vs 8px radius mixed.
- Fix (how): keep `.badge` (read-only) and `.chip-btn` (clickable); delete `.status-pill`, `.nav-tag`, and fold `.toggle-chip` into `.chip-btn` with a checkbox.

**CMP-05 — Med**
- Where: `styles.css:162-169` (`.card` border + radius 10 + `--shadow-sm` + padding 20), `styles.css:171` (`.compact-banner` 12x20), `styles.css:172` (gradient)
- Problem: every block is a floating card; nested cards occur (results.js diag card inside pane card; new_check scroll boxes inside cards).
- Fix (how): `.card{border:1px solid var(--c-line);border-radius:var(--r-2);box-shadow:none;padding:var(--sp-3)}`; use `border-top` separators for sections instead of nested cards.

**CMP-06 — Med**
- Where: `styles.css:556-562` (`.data-table`), `styles.css:558` (`padding:9px 10px`, `font-size:13px`)
- Problem: 9-10px cell padding is web-table density; no sticky header; row hover only.
- Fix (how): `.data-table td,.data-table th{padding:var(--sp-1) var(--sp-2);font-size:var(--fs-sm)}` `.data-table th{position:sticky;top:0}`.

**CMP-07 — Med**
- Where: `styles.css:232-248` (`.modal-*`, unused), `reports.js:42` (`window.confirm`), `app.js` (previously `window.prompt`, removed)
- Problem: no real modal exists; destructive confirmation uses the browser dialog.
- Fix (how): delete `.modal-*` or implement one `.dialog` (used for delete-all); both fine, but not neither.

**CMP-08 — Low**
- Where: `api.js:27-37` (toast), `styles.css:637-639` (`bottom:20px;right:20px;max-width:380px`, `toast-error` hex `#991b1b`)
- Problem: 380px toast wider than a 300-450px palette; error color is raw hex.
- Fix (how): `.toast-container{left:var(--sp-2);right:var(--sp-2);bottom:var(--sp-2)}` `.toast{max-width:none}` `.toast-error{background:var(--c-fail)}`.

**CMP-09 — Low**
- Where: all JS: only 2 `title="` attributes in the whole UI (grep `title="`); icon-only controls planned in SH-01 have none
- Problem: no tooltips anywhere; truncated text (`clause-item-snippet`, long rule titles) cannot be read in full.
- Fix (how): add `title=` to every icon button and every element with `text-overflow:ellipsis`; add `.truncate{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}`.

**CMP-10 — Low**
- Where: no `.input:disabled`, no `.input.is-invalid`, no `:active` (only `.debug-viewport:active`), `.btn:disabled` only (279)
- Problem: missing disabled/error/pressed states across inputs, chips, zoom buttons.
- Fix (how): add `.input:disabled{background:var(--c-sunken);color:var(--c-text-3)}`, `.input.is-invalid{border-color:var(--c-fail)}`, `.btn:active{background:var(--c-line)}`.

---

## C. Cross-cutting issues (one fix each)

| ID | Issue | Evidence | One fix |
| :-- | :-- | :-- | :-- |
| X-01 | 199 inline `style=` attributes override the design system | new_check.js 79, results.js 51, formulas.js 23, rule_library.js 17, help.js 11, reports.js 9 | Create 12 utility classes in `styles.css`: `.row`, `.col`, `.gap-1/2/3`, `.grow`, `.muted`, `.t-xs/.t-sm`, `.b`, `.nowrap`, `.truncate`, `.mono`; then strip `style=` from JS templates (the top 4 repeated strings, `font-weight:600;` x9, `font-size:12px;` x7, `width:100%;` x7, `margin:0;` x7, account for 30 of the 199 inline `style=` attributes) |
| X-02 | Font-size chaos (14 sizes, 11 more inline) | see A1 | Delete every `font-size:` in JS and CSS except the 4 tokens; add `.t-xs/.t-sm/.t-md/.t-lg` |
| X-03 | Color chaos (40 hex, 14 outside tokens) | see A1/K list | Replace every literal with the 12-token set from A2; add a lint script `rg -n "#[0-9a-fA-F]{3,6}" frontend/static` that must only match `:root` |
| X-04 | No narrow-panel behavior (1 media query, fixed 244px sidebar, 420px pane, fixed-width table columns) | SH-01, SH-02, FM-01, RP-01 | Container queries at 560px and 720px on `.app-shell`; stack lists/tables into 2-line rows below 560px |
| X-05 | No dark/light theming | 0 `prefers-color-scheme`; raw hex in JS | Token block from A2 plus `[data-theme="dark|light"]` override so the add-on host can set the theme explicitly |
| X-06 | Dead code (CSS ~90 lines, JS 763 lines) | `checklist.js`, `parser_debug.js` not imported; CSS `.debug-viewport/.debug-stage/.debug-tooltip/.dbg-group*` (595-635), `.modal-*` (232-248), `.nav-tag/.is-upcoming` (111-123), `.status-select*` (564-577), `.is-checked/.is-unchecked` (561-562), `.is-active-chip` (249-254); stale `isAdminFn` in settings.js:18 and source_viewer.js:23, `createDraftFromClause` source_viewer.js:133, `DRAFT/APPROVED` labels.js:10-11, `dwg_filename` reports.js:96, ODA code settings.js:51-58 | Delete in one commit; removes ~14% of CSS (~90 of 648 lines) and ~19% of JS (763 of ~4,050 lines) plus the stale-copy sources |
| X-07 | Copy inconsistency | KPI "Missing data" (results.js:263) vs status "Missing: needs your input" (labels.js:8); "Rule Books" (new_check.js:233) vs "Guideline Pack" (settings.js:94) vs "pack" (code); Title Case "Download Excel (.xlsx)" vs sentence case "Show More (46 Not Applicable)"; "Re-index PDF" vs "Re-index Reference PDF" | Create `copy.js` with one label table; rule: sentence case everywhere, one noun (**Rule book**), one status vocabulary (Pass / Fail / Check / Missing / N/A) |
| X-08 | Keyboard and tooltips | 2 `title=`, results rows are `<div>`, no focus ring | CMP-02, RS-03, CMP-09 together; add `tabindex`/`role="tablist"` to `.seg` |
| X-09 | Whole-page scroll and nested scrollers | SH-03, SH-04, NC-05, results diag `max-height:260px` (results.js:516) | One scroll container (`.main-area`), delete every `max-height:...;overflow-y:auto` inline box |
| X-10 | Active/selected state language is inconsistent (filled primary button, soft-accent chip, soft-accent nav, broken chip class) | formulas.js tab buttons, styles.css:110, 249, 515, 425 | One `.is-active` rule: `background:var(--c-accent-soft);color:var(--c-accent);border-color:var(--c-accent)` applied via a shared selector list |

---

## D. Prioritized implementation plan

**Phase 1 — Tokens and global styles** (nothing visible breaks; everything downstream depends on it)
1. Replace `styles.css:1-38` with the A2 token block; add the legacy-alias shim (`--ink: var(--c-text)` etc.) so existing rules keep working during migration.
2. Set base font: 12px/1.4 system stack (T-02 in A1), 4-size scale (X-02).
3. Shell: fixed-height `.app-shell`, scrolling `.main-area`, remove `scrollbar-gutter`, 8-12px padding, delete `.main-container` max-width.
4. Global `:focus-visible`, disabled/invalid/pressed states, reduced-motion guard.
5. Delete dead CSS and dead JS (X-06).
- Resolves: SH-04, SH-06, CMP-02, CMP-10, X-02, X-03 (partly), X-05, X-06, NP-01

**Phase 2 — Base components** (one definition each, reused everywhere)
1. Control heights/sizes (CMP-01), `.badge`/`.chip-btn` merge (CMP-03, CMP-04), `.seg` segmented control, one `.is-active` (RS-02, X-10, FM-02), `.card` flat (CMP-05, NC-01 gradient), `.data-table` compact (CMP-06), toast/dialog (CMP-07, CMP-08).
2. Utility classes (X-01) and tooltip/truncate rules (CMP-09).
3. Icons: stroke 1.5 / 16px, add formulas/notepad/chevron/plus/minus glyphs (NV-02, NV-03, RS-07).
- Resolves: CMP-01, CMP-03, CMP-04, CMP-05, CMP-06, CMP-07, CMP-08, CMP-09, RS-02, RS-07, FM-02, NV-02, NV-03, X-01, X-10

**Phase 3 — Screens** (apply the container-query layout and strip inline styles)
1. Shell + nav: icon rail, container queries, primary/overflow tabs, remove page header subtitle (SH-01, SH-02, SH-03, SH-05, SH-07, NV-01).
2. Results (highest traffic): KPI strip, 2-line rows, button rows, a11y rows, merged banner (RS-01, RS-03, RS-04, RS-05, RS-06).
3. New Check: remove width caps, shared form grid, token colors for parameter status (NC-01..NC-06).
4. Rule Library, Formulas, Reports, Source Viewer, Settings, Help, Notepad (RL-01..RL-03, FM-01, RP-01, SV-01, SV-02, ST-01, HP-01, HP-02, NP-01).
5. Copy pass: `copy.js` + sentence case + one vocabulary (X-07).
- Resolves: SH-01, SH-02, SH-03, SH-05, SH-07, NV-01, RS-01, RS-03, RS-04, RS-05, RS-06, NC-01..NC-06, RL-01..RL-03, FM-01, RP-01, SV-01, SV-02, ST-01, HP-01, HP-02, X-04, X-07, X-08, X-09

**Phase 4 — Polish**
1. Stack tables into rows below 560px (X-04 remainder), sticky table headers, status bar footer.
2. Dark theme visual pass against A2 dark values; contrast check of `--c-text-3` at 11px.
3. Lint guard: fail the build if `#hex` appears outside `:root`, or `style="` count increases.
- Resolves: remainder of X-03, X-04, X-05, CMP-06

### Highest-value first 10 (if only time for ten)
1. RS-02 (broken active chip) — one-line fix, real bug
2. RL-01 (`.grid-4` undefined) — real bug
3. SH-04 + SH-03 (single scroll container)
4. SH-01 + SH-02 (palette-width layout)
5. CMP-02 (focus ring) 
6. CMP-01 (control heights)
7. X-01 + X-02 (inline styles / font sizes)
8. RS-01 + RS-06 (compact results)
9. HP-01 + X-06 (stale help copy and dead code)
10. A2 tokens + X-03 (one color system, dark-mode ready)
