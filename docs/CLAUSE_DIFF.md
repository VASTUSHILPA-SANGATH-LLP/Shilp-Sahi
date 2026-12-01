# Clause Count Investigation (`9,194` → `8,351`)

## Summary of Clause Count Changes

| Stage | Clause Count | Notes |
|---|---:|---|
| **Initial Phase 2 (`d80a893`)** | **9,194** | Extracted raw `page.get_text("text")` including table cell lines, diagram labels, and numeric measurements inside tables. |
| **First Region-Aware Pass (`cb4d3b2`)** | **8,193** | Excluded table/figure regions, but over-filtered ~158 genuine clauses due to: (a) IPv4 regex matching `2.1.53.x`/`2.1.120.x`/`10.x.x.x` clauses, (b) prose starting with `"Figure 1 gives..."` matching `FIG_CAPTION_RE`, and (c) Part C-3B decorative page borders acting as full-page figure/table frames. |
| **Current Verified Pass** | **8,351** | Restored genuine clauses (`+158` vs `8,193`) while preserving strict removal of table cells, figure captions/labels, and false measurement numbers. |

---

## Breakdown of `843` Fewer Entries (`9,194` → `8,351`)

Comparing `(clause_no, page_num)` keys between the `9,194` run and the `8,351` run yields **836** removed unique entries (plus **7** duplicate/merged same-page occurrences):

| Category | Count | Explanation |
|---|---:|---|
| **Wrong numbers / measurements removed** | **415** | Decimal coefficients and structural ratios inside tables/equations (e.g., `0.75 H`, `1.00 H`, `0.293 L`, `15.70 to 18.05 m3`, `1.0 Ag`) that previously matched `^\d+\.\d+` as fake clause numbers. |
| **Table or figure cell content removed** | **392** | Lines inside detected `table` or `figure` bounding boxes (e.g., imposed-load table rows `1.5 per metre run...`, `4.0 for each metre...`, wind-speed table pairs `23.1 (83.2)`, figure labels and captions `FIG. 7...`). |
| **Headers / footers / TOC** | **0** *(at clause level)* | Running headers, BIS licence lines, emails, IPs, and bare page numbers were stripped in both passes before clause parsing (now additionally scrubbed by margin coordinates and PII regexes across `pages` and `clauses`). |
| **Other / merged or table-adjacent items** | **29** | Blast/structural table equations (e.g., `0.52 Rm`, `29.2 Mopsb`), inline notes inside table cells, plus a small number of bordered sub-clauses (`4.1.1–4.1.4` on p. 617) where a full-page decorative border frame overlaps prose. |

*(Cross-page continuations merged cleanly into their parent clause are recorded in `clauses.parse_notes`, e.g., `"Continuation merged from page 2767"`.)*

---

## 20 Examples of Removed False Clauses (Page & First 12 Words)

| # | Old `clause_no` | Page | Category | First 12 Words |
|---:|---|---:|---|---|
| 1 | `1.5` | 166 | Table content | `per metre run concentrated at the outer edge b) Dwelling units planned` |
| 2 | `4.0` | 171 | Table content | `for each metre of storage height 9.0 r) Boiler rooms and plant` |
| 3 | `23.1` | 193 | Table content | `(83.2)` |
| 4 | `2.6` | 193 | Table content | `(9.2) 39` |
| 5 | `24.7` | 193 | Table content | `(88.8)` |
| 6 | `3.0` | 253 | Table content | `to 2.0 iii) Beyond 1 m 2.0 The relieving pressure of soil` |
| 7 | `0.57` | 265 | Table content | `to 0.765 × 10-2 m2 Glass fibre, min 10` |
| 8 | `1.345` | 265 | Table content | `× 10-2 m2 Slag wool 2.65 m3 Cork 2.35 m3 Wood fibre` |
| 9 | `15.70` | 265 | Table content | `to 18.35 m3 Perfectly wet –` |
| 10 | `18.85` | 265 | Table content | `to 21.95 m3 Shingles, 3 to 38 mm – 14.35 m3 Broken` |
| 11 | `0.10` | 274 | Table content | `to 0.2 m2 NOTE – This weight is ‘as laid’ but excludes` |
| 12 | `15.70` | 277 | Wrong measurement | `to18.05 m3 xliii) Pipes Asbestos cement pipes [see IS 1626 (Part 1)]` |
| 13 | `4.90` | 297 | Wrong measurement | `to7.85 – Bags 7.05 – Bulk 9.40 – Seeds: Heaps` |
| 14 | `0.39` | 361 | Wrong measurement | `Rm + 0.11 Pt Plastic ‒ 0.66 8Mp/L ‒` |
| 15 | `0.293` | 434 | Wrong measurement | `L` |
| 16 | `0.75` | 678 | Wrong measurement | `H ii) Lateral as well as rotational restraint (that is, full restraint)` |
| 17 | `0.8` | 681 | Wrong measurement | `L ii) Where a wall is supported by a cross wall at` |
| 18 | `1.0` | 838 | Wrong measurement | `Ag 0.35Ig` |
| 19 | `29.2` | 365 | Table equation | `Mopsb 810 EI/a2 0.10Pt + 0.15R1 0.10Pt + 0.15R1 1.0 0.9 0.68` |
| 20 | `2.0` | 1574 | Table content | `Ht 0.50 0.60 0.68 NOTE — Ht = Height of the building.` |

---

## Verified Critical Architectural Clauses Retained
- `3.5.10.3` (p. 2765, `has_table=1`, `has_figure=0`)
- `3.5.10.4` (p. 2765, `has_table=0`, `has_figure=0`)
- `4.2.11` (p. 2767, `has_table=0`, `has_figure=0`)
- `4.2.12` (p. 2767, `has_table=0`, `has_figure=1` — stair landing clearance figure only; false stair-tread tables eliminated)
- `4.2.19.1` (p. 2768, `has_table=0`, `has_figure=0`)
