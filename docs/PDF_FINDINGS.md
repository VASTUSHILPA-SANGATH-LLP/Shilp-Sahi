# Phase 0 — NBC 2026 (SP 7) PDF Probe Findings

**Source PDF:** `sp7_2026_nbc.pdf` (`D:\Sangath Intenship\Project 1\sp7_2026_nbc.pdf`)  
**Title:** National Building Construction Standards 2026 (SP 7, Fifth Revision — renamed from NBC)  
**Size:** 125.5 MB (125,464,449 bytes) | **Pages:** 2,999 | **Bookmarks (TOC):** 2,254 entries  
**Security / Encryption:** Standard V1 R2 40-bit RC4 owner restrictions (`encrypted: False`, `needs_pass: 0` in PyMuPDF). Opens directly with `fitz.open()` without bypassing or stripping protection.

---

## 1. Text Extraction Quality & UTF-8 Fidelity

- **Extraction Library:** PyMuPDF (`fitz`) 1.26.7 on Python 3.13.5
- **Total Extracted Characters:** 7,340,245 (average ~2,447 chars/page)
- **Corrupted / Unmapped Glyphs:** `U+FFFD` replacement chars = `0`; `(cid:` markers = `0`
- **Low-Text / Blank Pages (<50 chars):** Only 2 pages out of 2,999 (`p47` = 0 chars, `p161` = 0 chars — divider/blank pages). The PDF is overwhelmingly native text-based, not scanned; OCR (Tesseract) is unnecessary for body text.
- **Unicode & Symbol Preservation (verified in UTF-8 output):**
  - En-dash (`–`, U+2013): `2,956` occurrences
  - Em-dash (`—`, U+2014): `9,867` occurrences
  - Smart quotes (`‘` `’` `“` `”`): `2,723` total occurrences
  - Degree symbol (`°`, U+00B0): `617` occurrences
  - Superscripts (`²`, `³`): `33` (`²`) + `15` (`³`) (plus inline `m2`, `m3` plain ASCII in tables)
  - Ligatures (`ﬁ`, `ﬂ`): `5` (`ﬁ`), `0` (`ﬂ`) — negligible; normalize `ﬁ`/`ﬂ` during FTS indexing for search recall while preserving original text for display.
- **Watermark Note:** Most pages contain a repeated BIS watermark line (`Free Standard provided by BIS via BSB Edge Private Limited ...`). Clause ingestion should strip/filter this recurring header/footer line so it does not pollute clause text or FTS search snippets.

---

## 2. Structural Map (Volumes, Parts, Sections)

Full bookmark hierarchy is saved in [`data/toc.json`](../data/toc.json).

### Volume 1 (Pages 1–1519)
| Part / Section | Page Range | Pages |
|---|---|---:|
| Front Matter (Title, Contents, Foreword, Committee) | 1–45 | 45 |
| **Part A** — Introduction | 46–54 | 9 |
| **Part B** — Building Materials | 55–154 | 100 |
| **Part C** — Structural Design, Sec 1: Loads and Load Effects | 155–382 | 228 |
| **Part C** — Structural Design, Sec 2: Soils and Foundations | 383–490 | 108 |
| **Part C** — Structural Design, Sec 3A: Timber | 491–606 | 116 |
| **Part C** — Structural Design, Sec 3B: Bamboo | 607–658 | 52 |
| **Part C** — Structural Design, Sec 4: Masonry | 659–794 | 136 |
| **Part C** — Structural Design, Sec 5: Structural Concrete | 795–850 | 56 |
| **Part C** — Structural Design, Sec 6A: Steel | 851–1068 | 218 |
| **Part C** — Structural Design, Sec 6B: Composite Construction | 1069–1176 | 108 |
| **Part C** — Structural Design, Sec 7: Prefabricated Concrete | 1177–1326 | 150 |
| **Part C** — Structural Design, Sec 8: Glass and Glazing | 1327–1494 | 168 |
| Index of Terms (Vol 1) | 1495–1519 | 25 |

### Volume 2 (Pages 1520–2999)
| Part / Section | Page Range | Pages |
|---|---|---:|
| Volume 2 Divider / Front | 1520–1524 | 5 |
| **Part D** — Building Services, **Sec 1: Lighting and Natural Ventilation** | **1525–1640** | **116** |
| **Part D** — Building Services, Sec 2: Electrical and Allied Installations | 1641–1858 | 218 |
| **Part D** — Building Services, Sec 3: Air Conditioning, Heating & Mechanical Ventilation | 1859–2128 | 270 |
| **Part D** — Building Services, Sec 4: Acoustics, Sound Insulation & Noise Control | 2129–2202 | 74 |
| **Part D** — Building Services, Sec 5A: Lifts | 2203–2358 | 156 |
| **Part D** — Building Services, Sec 5B: Escalators and Moving Walks | 2359–2418 | 60 |
| **Part D** — Building Services, Sec 5C: Power-Driven Parking Systems | 2419–2458 | 40 |
| **Part D** — Building Services, Sec 6: Information & Communication Enabled Installations | 2459–2504 | 46 |
| **Part E** — Plumbing Services, **Sec 1: Water Supply** | **2505–2568** | **64** |
| **Part E** — Plumbing Services, **Sec 2: Drainage and Sanitation** | **2569–2682** | **114** |
| **Part E** — Plumbing Services, Sec 3: Solid Waste Management | 2683–2704 | 22 |
| **Part E** — Plumbing Services, Sec 4: Gas Supply | 2705–2730 | 26 |
| **Part F** — **Fire and Life Safety** | **2731–2974** | **244** |
| Index of Terms (Vol 2) | 2975–2999 | 25 |

---

## 3. Topic Location Audit (Present vs. NOT in this PDF)

| Topic | Present in PDF? | Exact Location & Page Numbers | Notes |
|---|---|---|---|
| **Natural lighting & ventilation ratios** | **Yes** (performance + design guidance) | **Part D / Sec 1** (p1525–1640): Clause 4.2 Daylighting (p1569–1574), Table 6 Illuminance (p1547–1568), Clause 5.4 Natural Ventilation (p1600–1607), Fig. 6 Fenestration Area % vs Wind Velocity (p1602), Annex B Sky Components (p1620–1633), Annex C Design Charts & Table 25 Free Areas (p1634–1638) | Emphasizes daylight factor, illuminance (lux), wind-action inlet ratios (30–50% of openings), and fenestration-to-floor-area charts rather than a single municipal 1/10th rule. |
| **Staircases (widths, risers, treads, handrails, headroom)** | **Yes** | **Part F** (p2731–2974): Clause 4.4.2.4.3 Staircases (p2777–2779) — General 4.4.2.4.3.1 (p2777: treads 250/300 mm, risers 175/150 mm, max 15 risers/flight), Internal staircases 4.4.2.4.3.2 (p2778–2779: min widths 0.75/1.00/1.25/1.50/2.00 m, handrails, headroom 2.2 m, fire doors 120 min), Curved 4.4.2.4.3.3 & External 4.4.2.4.3.4 (p2779), Table 5 Pressurization (p2783) | Full prescriptive + capacity-factor provisions in Part F. |
| **Corridors** | **Yes** | **Part F**: Clause 4.4.1 Exit Access (p2771), Clause 4.4.2.2 Dead-end corridor max 6 m & Fig. 9 (p2772–2773), Clause 4.4.2.4.2 Corridors and passageways of means of egress (p2777), Clause 4.2.11 clear ceiling height 2.4 m (p2767) | Covered under Means of Egress in Part F. |
| **Doors and exits** | **Yes** | **Part F**: Clause 4.2 General Exit Requirements (p2766–2769: panic bars, swing direction, 2.0 m min door height, fire rating 120 min), Clause 4.4.2.4.1 Doorways & Fig. 12 (p2774–2775, p2777: min width 1000 mm, 2000 mm for assembly, revolving & access-controlled doors) | Detailed dimensional and hardware rules in Part F. |
| **Travel distance** | **Yes** | **Part F**: Clause 4.4.2.2 Arrangement of fire exits (p2772) and **Table 4** Travel Distance Based on Occupancy and Construction Type (p2775–2776: 22.5 m to 90.0 m; common path 50%) | Tabulated by occupancy group and sprinkler status. |
| **Number of exits** | **Yes** | **Part F**: Clause 4.3 & **Table 2** Occupant Load (p2769–2771), Clause 4.4.2.1 Number of fire exits (p2771), **Table 3** Capacity Factors (p2774), Clause 4.4.2.4.3.1 min 2 staircases for high-rises/special buildings (p2777), Clause 4.2.19.2 min 2 basement exits (p2768), Fig. 19 (p2844) | Computed from occupant load and capacity factors. |
| **Ramps** | **Yes** | **Part F**: Clause 4.4.2.4.3.5 Ramps (p2779: max slope 1 in 12 / 8%, min landing 1.5 m × 1.5 m or 1250 mm straight run, handrails both sides), Clause 4.2.12 >300 mm elevation changes (p2767), Clause 4.2.18 walking surface slope 1 in 20 (p2768); car parking transitional ramps in Part D/Sec 5C (p2449) | Detailed egress ramp geometry in Part F. |
| **Toilets / sanitary provisions** | **Yes** | **Part E / Sec 2** (p2569–2682): Clause 4.2 Drainage and Sanitation Requirements (p2589–2607) including residential minimum fitments (4.2.4, p2590) and **Tables 1–17** (p2591–2607) covering Offices, Factories, Warehouses, Cinemas, Libraries, Hospitals, Hotels, Restaurants, Schools, Hostels, Markets, Transit, Malls | Comprehensive fixture-per-occupant tables in Part E Sec 2. |
| **Accessibility** | **Partial** | **Part D / Sec 5A** Clause 3.4 & Clause 9.4 Lifts Accessible for Persons with Disabilities (p2222, p2319); **Part F** step-free exit access to refuge/fireman's lift (p2771), ramp slope 1 in 12 & landings (p2779); **Part E / Sec 2** Clause 4.2.5.1 notes accessible toilet facilities defer to external good practice `[E-2(2)]` (p2590) | Accessible lift & egress ramp rules are present; standalone general building accessibility standards (tactile, toilet clearances) are cross-referenced to external good practices (`[E-2(2)]`, `[F(31)]`) rather than a dedicated Part 3 chapter. |
| **Room / habitable space minimum areas & heights** | **NOT in this PDF** (except special spaces) | Foreword (p6) explains NBC 2016 prescriptive development/space utilization rules were removed in the 2026 NBCS restructuring. Only **exit/corridor clear ceiling height** (>=2.4 m, Part F 4.2.11 p2767), **basement clear height** (>=3.4 m, Part F 4.2.19.5 p2769), **staircase headroom** (>=2.2 m, Part F 4.4.2.4.3.2 p2778), and **lift machine room heights** (Part D/Sec 5A Table 17 p2251) exist. | Traditional NBC 2016 Part 3 habitable room minimums (e.g., 9.5 m², 2.75 m ceiling height) are **not present** in SP 7 2026 NBCS. |
| **FAR / Ground Coverage / Setbacks** | **NOT in this PDF** | Explicitly excluded per **Foreword (p6)**: *"leaving the administrative provisions, land use requirements, like floor area ratio (FAR), development control rules (DCRs) and parking norms, which falls under the domain of local and state government, from the ambit of this NBCS. Open spaces, ground coverage, space utilization and land use related matters are primarily the state subject, and as such, these items have also not been included in this NBCS."* | Only a footnote in Part F 4.4.2.4.3.1 (p2777) recommends fire exit staircases be free of FAR, and FAR appears in the Index of Terms pointing to Part F. No numeric FAR/coverage/setback limits exist in the PDF. |

---

## 4. Table & Image Audit in Target Sections

Measured across every single page of the primary architectural compliance sections:

| Target Range | Pages | Pages w/ Tables | Total Tables (`find_tables`) | Pages w/ Images | Potential Image-Only Table Pages* |
|---|---:|---:|---:|---:|---:|
| Part A — Introduction (p46–54) | 9 | 0 | 0 | 1 | 1 (`p47`, divider graphic) |
| Part D / Sec 1 — Lighting & Nat. Ventilation (p1525–1640) | 116 | 61 | 69 | 57 | 4 (`p1525`, `p1530`, `p1531`, `p1538`) |
| Part E / Sec 1–2 — Water Supply & Sanitation (p2505–2682) | 178 | 69 | 82 | 7 | 1 (`p2512` Fig. 1) |
| Part F — Fire and Life Safety (p2731–2974) | 244 | 133 | 169 | 89 | 1 (`p2731` cover/divider) |
| **Total Target Sections** | **547** | **263** | **320** | **154** | **7** |

*\*Pages containing embedded raster images where `find_tables()` found 0 vector tables and page text was under 1,500 chars.*

---

## 5. Timing Benchmarks & Ingestion Strategy

### Measured Phase 0 Timings (Single-Threaded, Python 3.13.5, i7-13700HX)
- Open PDF (`fitz.open`): **0.319 s**
- Full text extraction across all 2,999 pages: **19.109 s** (~157 pages/sec)
- Vector table detection (`page.find_tables()`) across 547 target pages (single-threaded): **230.917 s** (~0.42 s/page)

### Chosen Ingestion Strategy (Phase 2 — Region Flagging Only, No Table Cell Parsing)
1. **Intentional Decision — Table Cell Parsing Disabled:** PyMuPDF `find_tables()` cell extraction is intentionally disabled for storage (no cell rows/contents are stored in SQLite; `pdf_tables` was dropped). Complex multi-row, merged-header, and footnote-heavy BIS tables (e.g., Part E-2 sanitary fixtures, Part F Table 4) risk cell misalignment, and table values must always be verified visually by the human reviewer on the rendered page image before approving any rule threshold.
2. **Hash-Cached One-Time SQLite Ingestion:** Compute SHA-256 of the source PDF (stored in `ingest_meta`) and skip re-ingestion automatically when unchanged.
3. **Figure-First Detection & 5-Point Table Validation (`ProcessPoolExecutor`, up to 12 workers across all 2,999 pages):**
   - Detect **figure** regions first (image blocks + non-frame vector drawing clusters + `FIG.` captions) so parallel stair-tread or drawing lines are claimed as figures.
   - Run `page.find_tables()` only outside figure regions (with a horizontal-line/text-column fallback for BIS horizontal-rule tables like p. 2765), validating in memory that each table has `<= 50%` overlap with any figure, `>= 2` rows & `>= 2` populated columns, `>= 50%` populated cells, `>= 6` words, and consistent column x-alignment. Store only `(page_num, bbox, region_type, caption, clause_no, clause_id)` in `page_regions`.
   - Strip repeating BIS licence headers, emails, IPs, running headers/footers, and bare page numbers from all stored text; unwrap prose into clean paragraphs; record `bbox_json`, `parse_notes`, and `has_table` / `has_figure` flags with `[Table: see page image]` / `[Figure: see page image]` placeholders.
4. **Measured Full-PDF Parallel Ingest:** **85.38 s** across all 2,999 pages (`8,351` clauses, `916` validated table regions down from `1,180`, `1,588` figure regions, `648` clauses flagged with tables/figures, `0` licence/email/IP leaks).
5. **On-Demand Page Rendering:** Render single pages on demand via PyMuPDF at 150 DPI, cache PNGs in `data/cache/pages/`, and render border-only SVG overlays in the Source Viewer.
