# 23-Item Architectural Pre-Check Checklist — Clause Map

> **Policy:** No numeric thresholds or rule approvals are stored in this map. Values that reside in NBC tables or figures must be read directly from the rendered page image in the **Source Viewer** before an architect enters and approves a rule in Phase 3.

## Summary
- **Total Checklist Items:** 23 (**13 Internal** + **10 External**)
- **Sources:** `NBC_2026` (SP 7 2026 Vol 1 & 2), `LOCAL_RULES` (state/municipal DCRs/GDCR), `FIRM_STANDARD`, `CONSULTANT_INPUT`

---

## A. Internal Building Checks (13 Items)

| ID | Check Item | Rule Source | Mapped Clauses & Pages (SP 7 2026) | Drawing / Data Input | Visual / Note |
|---|---|---|---|---|---|
| `INT-01` | **Occupancy classification & building height** | `NBC_2026` | Part F: `1.2`, `3.1` (p. 2739–2749) | Project attributes (occupancy, height, storeys) | Defines applicability for egress, lifts, and fire protection |
| `INT-02` | **Number of fire exits & exit arrangement** | `NBC_2026` | Part F: `4.2.4`, `4.2.19.2`, `4.3`, `4.4.2.1`, `4.4.2.2` (p. 2766–2772) | Floor plans, occupancy, floor area | Occupant load & capacity tables on p. 2769–2774 (read on page image) |
| `INT-03` | **Maximum travel distance & dead-end corridor** | `NBC_2026` | Part F: `4.4.2.2` (p. 2772) | Exit path lengths, sprinkler status | Travel distance table on p. 2775–2776 (read on page image) |
| `INT-04` | **Internal & external staircase widths, treads, risers & headroom** | `NBC_2026` | Part F: `4.4.2.4.3.1` (p. 2777), `4.4.2.4.3.2` (p. 2778), `4.4.2.4.3.4` (p. 2779) | Staircase layers, flight geometry | Stair figures on p. 2768 (Fig. 8) |
| `INT-05` | **Corridor & exit passageway clear width and height** | `NBC_2026` | Part F: `4.2.11` (p. 2767), `4.4.1` (p. 2771), `4.4.2.4.2` (p. 2777) | Corridor polylines / widths | — |
| `INT-06` | **Exit doorway clear width, height, swing & fire-door rating** | `NBC_2026` | Part F: `4.2.7`, `4.2.9` (p. 2766), `4.2.11` (p. 2767), `4.4.2.4.1` (p. 2774) | Door blocks / schedule, ratings | Landing clearance diagram on p. 2767 (Fig. 7) |
| `INT-07` | **Egress ramps (slope, landings, handrails)** | `NBC_2026` | Part F: `4.2.12` (p. 2767), `4.2.18` (p. 2768), `4.4.2.4.3.5` (p. 2779) | Ramp slope, landing dimensions | — |
| `INT-08` | **Fire compartmentation, pressurized staircases & refuge areas** | `NBC_2026` | Part F: `4.4.2.5` (p. 2782), `4.5.3` (p. 2784), `4.7.8` (p. 2789) | Floor plate areas, refuge floor, height | Pressurization & compartmentation tables on p. 2783–2785 (read on page image) |
| `INT-09` | **Basement exits & clear ceiling height** | `NBC_2026` | Part F: `4.2.19.1`, `4.2.19.2`, `4.2.19.5` (p. 2768–2769) | Basement plans, clear height | — |
| `INT-10` | **Natural lighting & daylighting in habitable spaces** | `NBC_2026` | Part D-1: `3.6`, `3.8` (p. 1540), `4.2`, `4.2.4`, `4.2.5` (p. 1569–1570) | Room areas, window openings | Daylight/sky component tables in Part D-1 (read on page image) |
| `INT-11` | **Natural ventilation & operable openings** | `NBC_2026` | Part D-1: `5.4`, `5.4.3.1` (p. 1600–1602) | Operable window area, orientation | Design chart & free area tables in Part D-1 (read on page image) |
| `INT-12` | **Sanitary fixture counts (WCs, urinals, wash basins)** | `NBC_2026` | Part E-2: `4.2.2`, `4.2.3`, `4.2.4`, `4.2.5`, `4.2.5.1` (p. 2590–2591) | Occupancy count, room/fixture schedule | Occupancy-wise Tables 1–17 on p. 2591–2607 (read on page image) |
| `INT-13` | **Lift provision, accessibility & fireman's lift** | `NBC_2026` | Part D-5A: `3.4` (p. 2222), `4.2` (p. 2225), `9.4` (p. 2319), `11.8` (p. 2329) | Storeys, height, lift car/shaft sizes | Lift planning tables in Part D-5A (read on page image) |

---

## B. External / Site & Services Checks (10 Items)

| ID | Check Item | Rule Source | Mapped Clauses & Pages (SP 7 2026) | Drawing / Data Input | Visual / Note |
|---|---|---|---|---|---|
| `EXT-01` | **Floor Area Ratio (FAR / FSI)** | `LOCAL_RULES` | Not in SP 7 2026 (excluded per Foreword, p. 6; Part F `4.4.2.4.3.1` note on staircase FAR exemption, p. 2777) | Plot area, total built-up area | Requires local authority DCR / GDCR rule |
| `EXT-02` | **Ground coverage & open spaces / setbacks** | `LOCAL_RULES` | Not in SP 7 2026 (excluded per Foreword, p. 6) | Master plan, plot boundary, footprints | Requires local authority DCR / GDCR rule |
| `EXT-03` | **Vehicular parking & basement/puzzle parking geometry** | `LOCAL_RULES` | Parking norms excluded per Foreword (p. 6); mechanical systems in Part D-5C `4.2`, `4.3` (p. 2428–2432) | Master plan, basement parking plan | Quantity norms come from `LOCAL_RULES` |
| `EXT-04` | **Fire tender movement / external access road width & turning** | `LOCAL_RULES` | Part A `ANNEX A` general reference (p. 49); detailed site fire access via local fire norms & Part F | Master plan, road section | Requires `LOCAL_RULES` / local fire NOC norms |
| `EXT-05` | **External staircases & facade opening separation** | `NBC_2026` | Part F: `4.4.2.4.3.4` (p. 2779) | Building elevations & site plan | Opening restriction diagram on p. 2781 (Fig. 14) |
| `EXT-06` | **Firefighting water storage tanks & pump room access** | `NBC_2026` | Part F: `5.1.2` (p. 2823) | Master plan, utility block, tank capacity | Fire installation Tables 7A–7M on p. 2791–2821 (read on page image) |
| `EXT-07` | **Domestic water demand & storage / water conservation** | `NBC_2026` | Part E-1: `4.2`, `4.2.5`, `4.3` (p. 2524–2525) | Population / occupancy, tank sizing | Water requirement Table 1 on p. 2522 (read on page image) |
| `EXT-08` | **Solid waste collection room & refuse chute space** | `NBC_2026` | Part E-3: `4.2`, `4.3`, `4.3.4` (p. 2693–2695) | Master plan / ground floor utility plan | — |
| `EXT-09` | **Landscape / green cover / tree plantation** | `LOCAL_RULES` | Not in SP 7 2026 (Part 10 Landscaping removed per Foreword, p. 6–7) | Master plan landscape areas | Requires `LOCAL_RULES` / `FIRM_STANDARD` |
| `EXT-10` | **Rainwater harvesting & percolation wells** | `CONSULTANT_INPUT` | Roof drainage & ground recharge overview in Part E-2 `4.7` (p. 2655); sizing norms via local code / MEP consultant | Site drainage plan, plot area | Recharge diagram on p. 2645 (Fig. 12); local norms required |
