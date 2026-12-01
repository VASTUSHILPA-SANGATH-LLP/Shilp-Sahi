# Architect Panel Review — NBC 2026 Compliance Checker

**Project Context:** 2x800 MW USCTPP Township, Anuppur, Madhya Pradesh (16 Tender Packages)
**Firm:** Vastu Shilpa Sangath
**Drawings Tested:** `A1_1_Master_Plan.pdf` (Package 01) and `A2.1 Ground Floor Plan.pdf` (`TA-DK-A2.1`, Package 06 — Kitchen & Dining)
**Panel:**
- **Principal Architect** (30 years' experience): Focuses on professional liability, defensibility, and not wasting senior time.
- **Project Architect**: Coordinates 16 building packages and MEP/landscape consultants; focuses on speed and clean submission packs.
- **Junior Architect**: Drafts sheets in ArchiCAD and fixes red-lines; focuses on unambiguous instructions and readable markups.

---

## PART 1 — A Day in the Life

### The First 5 Minutes (First-Time User)
- **What they do:** Double-click `Start.bat` expecting a project workspace where they can drop a tender folder or select a building type.
- **What the app actually shows:** It opens directly on **Source Viewer** (a 2,999-page NBC PDF search screen). The sidebar shows 9 screens: Source Viewer, Checklist, New Check, Results, Rule Library, Reports, Settings, Parser Debug, Help. The bottom footer says `56 rules / 16 approved`.
- **Where they get stuck:** None of the three architects knows whether to start in **Checklist**, **New Check**, **Rule Library**, or **Parser Debug**. The User Guide still calls New Check, Results, Rule Library, Reports, and Settings "Stubbed", even though they are active in the sidebar.

### Walkthrough Across the Three Roles

| Step | Role | What They Do & Expect | What the App Actually Shows | Where Trust Breaks |
|---|---|---|---|---|
| 1. Setup 16 packages | Project Architect | Wants one project ("Anuppur Township") with MP DCR + NBC 2026 and all 16 packages loaded. | **New Check** asks for one file at a time plus a Guideline Pack; no project folder or batch view exists. | Uploading 16 packages sheet by sheet is slower than manual checking. |
| 2. Check `A1.1 Master Plan` | Project Architect | Uploads `A1_1_Master_Plan.pdf` to **Parser Debug**, expecting site checks (roads, parking, setbacks, UGWT). | Draws 166 colored boxes (103 rooms, 28 levels, 10 title block, 9 roads, 7 parking lines, 5 passages, 3 lifts, 1 stair), 489 dashed grey "not recognised" boxes, and 14 findings (`F-01`..`F-14`, 241 cars). | 489 grey boxes clutter the sheet; all 9 roads say `REVIEW_REQUIRED` ("no approved rule yet"). |
| 3. Check `A2.1 Kitchen & Dining` | Project Architect | Uploads `A2.1 Ground Floor Plan.pdf` (`TA-DK-A2.1`) to **Parser Debug**, expecting room areas, doors, and corridors. | Finds 6 rooms (misses Dining Hall, Dishwash, Cold Room, Dry Store), leaves 399 labels unrecognised, and runs **master-plan checks** on a floor plan: 6 findings including false "UGWT tag (32)" and road/parking misses. | **Deal-breaker.** Principal: "I would not use this if it invents site faults on a kitchen floor plan." |
| 4. Trace a rule | Principal Architect | Searches SP 7 2026 to verify why an item failed. | **Source Viewer** finds the clause and highlights it without covering table numbers. | **Parser Debug** findings do not link back to a clause or page in Source Viewer. |
| 5. Send markups | Junior Architect | Downloads marked PDF and Excel to fix ArchiCAD sheets. | Marked PDF has red boxes (`F-01`..`F-14`) and comments; Excel has 6 columns. | On `A2.1`, 4 of 6 findings are irrelevant site checks; Junior wastes time hunting a non-existent UGWT. |

---

## PART 2 — Feature Verdicts

Verdicts: **ESSENTIAL**, **USEFUL**, **USELESS**, **CONFUSING**, **UNTRUSTWORTHY**.

| Screen / Feature / Output | Verdict | One-Sentence Reason |
|---|---|---|
| **Source Viewer** (search + page image) | **ESSENTIAL** | Locates SP 7 2026 clauses and tables without blocking numbers. |
| **Border-only Table/Figure overlays** | **ESSENTIAL** | Marks where tables sit while letting architects read real values safely. |
| **Checklist** (23-item tracker + clause pills) | **USEFUL** | Organizes pre-check items and jumps straight to NBC pages. |
| **Create Rule from Clause** button | **CONFUSING** | Architects want to check drawings, not author software rules mid-submission. |
| **Rule Library** (Draft / Approve / Revoke) | **CONFUSING** | Asking architects to approve 56 draft rules first feels like homework. |
| **Bulk Approve** button | **UNTRUSTWORTHY** | Encourages signing off unverified thresholds under deadline pressure. |
| **New Check** (single-file upload) | **USEFUL** | Needs building-type questions and 16-package batch upload. |
| **Results** screen | **USEFUL** | Clear status filters and sign-off, though disconnected from Parser Debug. |
| **Reports** screen | **USEFUL** | Keeps historical Excel and marked PDF outputs per run. |
| **Settings** (Reviewer, ODA test, AI toggle) | **CONFUSING** | "ODA test" and "Confidence cutoff" are technical jargon; keep only Reviewer and Pack. |
| **Help** screen | **USEFUL** | Plain-language status definitions help staff if synced with live screens. |
| **Parser Debug** (pan/zoom + colored boxes) | **ESSENTIAL** | Showing exactly what the tool read on the sheet builds real trust. |
| **Not Recognised layer** (dashed grey) | **USEFUL** | Helps spot missed rooms when troubleshooting, if turned OFF by default. |
| **Parser Debug on `A1.1 Master Plan`** | **USEFUL** | Totals 241 cars, flags missing 2-wheeler parking and UGWT capacity, and spots legend gaps. |
| **Parser Debug on `A2.1 Floor Plan`** | **UNTRUSTWORTHY** | Runs master-plan checks (roads, parking, UGWT) on a floor plan and misses major rooms. |
| **Download marked PDF** | **ESSENTIAL** | Native red boxes with `F-01` tags and comments on a copy match our red-line workflow. |
| **Download Excel** | **USEFUL** | Good base list, but lacks Sheet No., Building, Clause/Page, and Action Owner. |

### What Is MISSING (In the Order an Architect Would Ask for It)
1. **Sheet-type & building-type gate:** Ask whether a sheet is a Master Plan, Floor Plan, Elevation, or Section, and which building/occupancy group it belongs to, before running any check.
2. **Project & 16-package dashboard:** Group drawings by package (`01` to `16`), show overall readiness, and avoid re-uploading one sheet at a time.
3. **Floor-plan checks that actually read doors, stairs, corridors, and travel distances:** Dining halls, door schedules (`D1`, `D2`, `SD1`), stair widths, and dead-end corridors are currently ignored or left in "not recognised".
4. **Traceability link on every finding:** Show the exact SP 7 2026 clause and page number (or Local DCR tag) on every Excel row and PDF comment.
5. **Clean, forwardable 1-page summary per building:** A sign-off sheet suitable for a Principal, client, or MEP consultant.

---

## PART 3 — Building Type Changes the Specification

### 1. What an Occupancy Group Is (Plain Language, 5 Sentences)
An occupancy group is the legal category that describes what people actually do inside a building—such as sleeping, working, eating in crowds, or watching a film. Because fire risk, alertness, and crowd density differ completely between uses, NBC 2026 sets different safety rules for each group. A residential tower where people sleep at night needs different exit arrangements and fire protection than a daytime office where people are awake and familiar with the corridors. A dining hall or miniplex packs many people into one large space at once, so exit widths, travel distances, and sanitary fixture counts are judged far more strictly than in a small gatehouse. Therefore, the exact same corridor or staircase width on a drawing can pass in one building type and fail in another.

### 2. Proposed Occupancy Groups for the 14 Tender Buildings (Packages 02–15)

| Pkg | Building / Structure | Proposed NBC Occupancy Group | Status | Architect Note |
|---|---|---|---|---|
| `02` | **2BHK Tower** | Group A — Residential (Apartments) | **Likely** | Standard residential tower; check height for high-rise rules. |
| `03` | **3BHK Tower** | Group A — Residential (Apartments) | **Likely** | Confirm if ground floor has club/retail use. |
| `04` | **Hostel Block** | Group A — Residential (Lodging/Dormitory) | **To confirm with a senior** | Confirm lodging/rooming house vs. dormitory sub-division. |
| `05` | **Guest House** | Group A — Residential (Hotels/Lodging) | **To confirm with a senior** | Clarify lodging house vs. hotel if dining is attached. |
| `06` | **Kitchen and Dining** | Group D — Assembly (Dining/Canteen) | **To confirm with a senior** | Dining is Assembly; commercial kitchen has higher fire load. |
| `07` | **Office Block** | Group E — Business (Offices) | **Likely** | Verify if ground reception changes exit load. |
| `08` | **Multipurpose Hall** | Group D — Assembly | **Likely** | Confirm peak occupant load and stage presence. |
| `09` | **Indoor Games** | Group D — Assembly (or E) | **To confirm with a senior** | Depends on floor area and spectator events. |
| `10` | **Gym & Yoga Hall** | Group D — Assembly / E — Business | **To confirm with a senior** | Private gym may be business; yoga gatherings lean Assembly. |
| `11` | **Staff Quarters** | Group A — Residential | **Likely** | Multi-family residential quarters. |
| `12` | **Entrance Gate & Waiting** | Group E — Business / Incidental | **To confirm with a senior** | Confirm if treated as accessory structure. |
| `13` | **Common Toilet** | Accessory / Utility Block | **To confirm with a senior** | Sanitary and accessibility apply, not multi-storey egress. |
| `14` | **Miniplex** | Group D — Assembly (fixed seating) | **Likely** | Fixed-seat cinema rules are strictest in Part F. |
| `15` | **Covered Walkway** | External Circulation Structure | **To confirm with a senior** | Check fire separation, clear width, and headroom only. |

*(Note: Package `01 - MASTER PLAN` and Package `16 - ROAD SECTION` are site-wide packages, not buildings.)*

### 3. Checklist Dependency Matrix
See [`docs/OCCUPANCY_MATRIX.md`](OCCUPANCY_MATRIX.md) for all 23 checklist items mapped against the 9 building/site parameters and verified SP 7 2026 page references.

### 4. Questions the Program Must Ask Before Checking a Building
Asked in form order, with plain-language help:

1. **What type of drawing is this?** *(Master Plan / Building Floor Plan / Elevation / Section)*
   - *Help:* "So we do not run road and parking checks on a kitchen floor plan."
   - *Source:* **Read from drawing title block** (with user confirmation).
2. **Which building / occupancy group is this?** *(Select from NBC Group A–J or Accessory/Site)*
   - *Help:* "Exit widths, travel distances, and toilet counts change completely by building use."
   - *Source:* **Must be selected by a person** (never guessed).
3. **Is this building in Madhya Pradesh (or another state DCR)?** *(Select Guideline Pack)*
   - *Help:* "Setbacks, FAR, parking, and road widths come from local state rules, not SP 7 2026."
   - *Source:* **Must be selected by a person** once per project.
4. **What is the total building height and number of floors (including basements)?**
   - *Help:* "Height triggers fireman's lift, refuge areas, pressurization, and extra exits."
   - *Source:* **Read from section/elevation** when available; **confirmed/typed by a person** on floor-plan-only runs.
5. **Will the building be fully sprinklered?** *(Yes / No / Partial)*
   - *Help:* "Sprinklers change allowed travel distances, compartment sizes, and fire tank sizing."
   - *Source:* **Must be typed by a person** (MEP/fire brief).
6. **What is the expected occupant load (or seat/bed count)?**
   - *Help:* "Required for dining halls, hostels, offices, and miniplexes to check door widths and toilet counts."
   - *Source:* **Partly calculated from room areas**, **confirmed by a person** for fixed seating/beds.
7. **What is the construction type (fire resistance rating)?**
   - *Help:* "Affects allowable height, compartmentation, and travel limits."
   - *Source:* **Must be typed by a person**.

### 5. When the Program Does Not Know the Occupancy Group
It must **stop and block automated Pass/Fail checks**, never guess. The architect should see a clear banner:
> *"Building occupancy group is not set for this drawing. Because NBC 2026 requirements depend on building use, automated compliance checks are paused. Select the occupancy group above (or confirm with a Senior Architect) to continue."*
Extraction boxes (rooms, levels, title block) can still be previewed for inspection, but no compliance findings may be generated.

---

## PART 4 — What the Architect Needs to Trust It

### Red Lines (What Makes Each Architect Stop Using the Tool)
- **Principal Architect:** "If it marks a compliant drawing as FAIL, or misses a real life-safety failure (false PASS), I carry the liability. If a finding cannot be traced to an exact NBC clause and page number, or if the Excel report looks like raw software debug output, I cannot sign or forward it to Newzone India or an MEP consultant."
- **Project Architect:** "If I have to spend 20 minutes deleting false findings—like road and UGWT checks appearing on `A2.1 Kitchen and Dining`—it is slower than checking the PDF myself in Bluebeam. Statuses like `REVIEW_REQUIRED` on every single road label with 'no approved rule yet' just create noise."
- **Junior Architect:** "If red boxes cover room dimensions, door tags, or grid numbers on the PDF, I cannot read what to fix in ArchiCAD. And if `What Is Missing` does not tell me *which room or door tag* needs changing, I have to ask my Project Architect anyway."

### Acceptable Accuracy Before Live Tender Use
- **Principal Architect:** *"Zero invented findings. Never show a FAIL unless a human-approved rule and exact clause/page are attached. Missing something is acceptable only if it clearly says 'Not checked — verify manually'; silently passing a fault is unacceptable."*
- **Project Architect:** *"At least 90% of extracted room names, road widths, and legend tags must match the sheet, and zero site-only checks should ever appear on a floor plan."*
- **Junior Architect:** *"Every red marker must sit beside the tag—never covering text—and 100% of findings must name the exact room, door ID, or legend number on that sheet."*

---

## PART 5 — What They Would Actually Send

### Ideal Deliverables
1. **Excel Workbook (`.xlsx`):** Sorted by Severity (`FAIL` -> `REVIEW_REQUIRED` -> `INSUFFICIENT_DATA` -> `PASS`), one row per issue (not 9 separate rows for identical road widths unless at different locations). Columns in order:
   `Finding # | Sheet No. | Building / Pkg | Status | Discipline | Checklist Item | NBC Clause & Page / Local Rule | Found on Drawing | Required / Missing | Action for Team | Location / Grid`
2. **Marked-up PDF:** Thin red outline beside/around the target tag (`1.5–2 pt` scaled to A1), crisp `F-01` badge offset into open whitespace, never covering dimensions or text. **Maximum 15–20 markers per sheet**; if more exist, group repeated items (e.g., "Typical Toilet W3") into one callout or move them to the summary table.
3. **One-Page Summary per Building:** Top block with Project, Package, Building, Occupancy Group, Height/Floors, Reviewer, Date; middle 5-box status tally; bottom list of top blocking issues for consultant/client circulation.

### Example Mockup — `A2.1 Ground Floor Plan` (Illustrative Only, No Real Thresholds)

**Example One-Page Building Summary (Text Mockup):**
```text
VASTU SHILPA SANGATH — PRE-SUBMISSION COMPLIANCE SUMMARY (EXAMPLE ONLY)
Project: 2x800 MW USCTPP Township, Anuppur (MP)   | Package: 06 - Kitchen & Dining
Sheet: TA-DK-A2.1 (Ground Floor Plan)             | Date: 2026-12-01
Occupancy: Group D - Assembly (To Confirm: Senior) | Floors: G | Sprinklered: [Pending]
-----------------------------------------------------------------------------------
PASS: 0  |  FAIL: 0  |  ACTION NEEDED (Missing Data): 2  |  MANUAL REVIEW: 3
-----------------------------------------------------------------------------------
Top Items Before Tender Issue:
1. [F-01] Confirm occupancy group & peak dining occupant load with Senior Architect.
2. [F-02] Verify Kitchen & Dining exit door widths and swing against occupant load.
3. [F-03] Confirm mechanical/natural ventilation details for 77.62 sqm Kitchen.
```

**Example Excel Findings Row (Illustrative Only, No Real Thresholds):**

| Finding # | Sheet No. | Building / Pkg | Status | Discipline | Checklist Item | Clause & Page | Found on Drawing | Required / Missing | Action for Team | Location / Grid |
|---|---|---|---|---|---|---|---|---|---|---|
| `F-02` | `TA-DK-A2.1` | `06 - Kitchen & Dining` | `ACTION NEEDED` | Architecture / Fire | `INT-06`: Exit doorway clear width & swing | SP 7 Part F `4.4.2.4.1` (p. 2774) | Kitchen (`77.62 sqm`) & Dining shown; door schedule present on sheet | Peak occupant load not stated; exit door swing toward dining exit needs verification | Confirm occupant load with PA; verify exit door tags in ArchiCAD | Dining / Kitchen zone |

---

## PART 6 — Priorities

### 1. Top 10 Things to Build Next (Ranked)

| Rank | What to Build | One-Line Reason | Effort (User View) |
|---|---|---|---|
| 1 | **Sheet-type & Building-type selector before running checks** | Stops site checks (roads, parking, UGWT) from firing falsely on building floor plans like `A2.1`. | Small |
| 2 | **Occupancy intake form (block checks if unknown)** | Prevents guessing and collects height, floors, sprinklers, and occupant load upfront. | Small |
| 3 | **Extract Dining Hall, Door/Window Schedules & Stair widths on floor plans** | Fixes the 399 missed items on `A2.1` so floor-plan checks have real data. | Large |
| 4 | **Attach verified SP 7 Clause & Page Number to every finding** | Gives the Principal Architect instant traceability in PDF comments and Excel. | Small |
| 5 | **Click-through from Finding to Source Viewer page** | Lets architects verify the exact NBC table/figure in one click instead of searching manually. | Small |
| 6 | **16-Package Project Dashboard (batch view)** | Matches how the firm manages a 16-package township tender instead of single-sheet uploads. | Medium |
| 7 | **One-Page Building Summary Sheet in Excel & PDF** | Produces a clean deliverable the Principal can sign and forward to clients/consultants. | Medium |
| 8 | **Plain-language statuses & actionable `Action for Team` wording** | Replaces technical labels (`INSUFFICIENT_DATA`, `REVIEW_REQUIRED`) with clear architect actions. | Small |
| 9 | **Smart marker placement & grouping (max 15–20 per sheet)** | Keeps red boxes and `F-XX` badges off dimensions and groups repeated tags. | Medium |
| 10 | **Madhya Pradesh / Local DCR pack values for setbacks, roads & parking** | Eliminates "no approved rule yet" noise on master plan road and parking checks. | Large |

### 2. Things to Remove or Hide Now
- **Hide `Rule Library` and `Create Rule from Clause` from general architects** (move behind an Admin/Senior Standard mode so drafting teams are not asked to author rules).
- **Hide `Bulk Approve`** (never encourage one-click approval of unverified rules).
- **Turn OFF `Not Recognised` dashed grey boxes by default** (keep as an optional toggle for troubleshooting only).
- **Hide technical `Settings` fields** (`ODA test`, `Confidence cutoff`) from the main sidebar.
- **Stop running master-plan checks inside `Parser Debug` on non-master-plan sheets.**

### 3. Five Questions the Team Must Ask Senior Architects Before Building Anything Else
1. **Occupancy edge cases:** For this township tender, should **Package 06 (Kitchen & Dining)**, **Package 04 (Hostel)**, **Package 05 (Guest House)**, **Package 09 (Indoor Games)**, **Package 10 (Gym/Yoga)**, and **Package 12 (Gate & Waiting)** be checked as standalone occupancies or grouped?
2. **State DCR authority:** Which exact local code applies to the Anuppur, MP site (MP Bhumi Vikas Niyam 2012, or a client/NTPC-style township standard) for roads, parking, setbacks, and two-wheeler counts?
3. **Rule ownership:** Who inside Vastu Shilpa Sangath is authorized to enter and approve numeric thresholds—only Principals/Associates, or Project Architects too?
4. **Submission sign-off:** Will the marked-up PDF and Excel list stay internal for ArchiCAD QC only, or do we intend to issue them to MEP/fire consultants and the client?
5. **Minimum trust bar:** For floor plans, which 5 checks matter most right now (e.g., door widths, stair widths, corridor widths, travel distance, toilet counts) so we perfect those before adding more?
