# Shilp Sahi — Rule Library, BIM Extraction & Formula Reference

Traceable technical reference generated directly from `data/rules/national/*.json`, `data/tables/*.json`, `data/nbc_checker.db`, `addon/Src/BimExtractor.cpp`, `addon/Src/BimGeometry.cpp`, `core/src/rules.rs`, and `core/src/evaluator.rs`.

---

## 1. Rule Catalog & Table Verification Status

| NBC 2026 Part | Rule Count | Source File |
|---|---:|---|
| **Part A — Introduction** | 0 | `data/rules/national/part_a.json` |
| **Part B — Building Materials** | 0 | `data/rules/national/part_b.json` |
| **Part C — Structural Design** | 5 | `data/rules/national/part_c.json` |
| **Part D — Building Services** | 12 | `data/rules/national/part_d.json` |
| **Part E — Plumbing Services (incl. Solid Waste)** | 14 | `data/rules/national/part_e.json` |
| **Part F — Fire and Life Safety** | 55 | `data/rules/national/part_f.json` |
| **Total Rules** | **86** | |

### Lookup Tables (`data/tables/`, 10 files)
| File | Table | Verified in JSON | Pages |
|---|---|---|---|
| `part_d_sec5a_tables_1_to_5_lift_traffic.json` | Tables 1, 2, 3, 4, 5 | `False` | [2226, 2227, 2229] |
| `part_e_sec1_table_1_water_demand.json` | Table 1 | `False` | [2522, 2523] |
| `part_e_sec2_sanitary_fixtures.json` | Tables 1, 4, 6, 10, 13, 14, 15 | `False` | [2591, 2594, 2596, 2600, 2603, 2604, 2605] |
| `part_f_table_2_occupant_load.json` | Table 2 | `False` | [2769, 2770, 2771] |
| `part_f_table_3_capacity_factors.json` | Table 3 | `False` | [2774] |
| `part_f_table_4_travel_distance.json` | Table 4 | `False` | [2775, 2776] |
| `part_f_table_6_compartmentation.json` | Table 6 | `False` | [2784, 2785, 2786] |
| `part_f_table_7a_residential_firefighting.json` | Table 7A | `False` | [2791, 2792, 2793, 2794] |
| `part_f_table_7b_to_7j_firefighting.json` | Tables 7B-7J | `False` | [2796, 2798, 2799, 2800, 2802, 2803, 2804, 2805, 2806, 2807, 2809, 2810, 2811, 2816] |
| `part_f_table_7k_7m_fire_water_base.json` | Table 7K & Table 7M | `False` | [2820, 2821] |

---

## 2. Key Traceability (`BimExtractor.cpp` vs `data/rules/national/*.json` & `evaluator.rs`)
- **Keys produced in `addon/Src/BimExtractor.cpp` (`AppendParam`):** 32
- **Model-sourced rules (`data_source == "model"`):** 31 (28 matched directly in `BimExtractor.cpp`, 3 not extracted)
- **Alias resolution (`core/src/evaluator.rs`):** `param_aliases` (L81–L92) and `resolve_param_entry` (L94–L104) map legacy keys to canonical keys during `handle_run_check` (L708).

### Model-Sourced Rules Not Extracted by `BimExtractor.cpp` (3)
- `NBC_D5A_7_1_1_FIREMAN_LIFT_COUNT` (cl. `7.1.1(k)(1)`): `firemans_lift_count` — not extracted in C++; falls back to manual input or `INSUFFICIENT_DATA`.
- `NBC_F_4_4_2_4_3_2_STAIR_LANDING_WIDTH` (cl. `4.2.13 & 4.4.2.4.3.2(e)`): `stair_landing_width_m` — not extracted in C++; falls back to manual input or `INSUFFICIENT_DATA`.
- `NBC_F_4_4_2_4_3_4_HANDRAIL_HEIGHT` (cl. `4.4.2.4.3.4(h) & 4.4.2.4.3.5(k)`): `handrail_height_m` — not extracted in C++; falls back to manual input or `INSUFFICIENT_DATA`.

### Keys Produced by `BimExtractor.cpp` Not Referenced by Any Rule (6)
- `basement_count` (`addon/Src/BimExtractor.cpp:L718`)
- `floor_count` (`addon/Src/BimExtractor.cpp:L717`)
- `floor_to_floor_height_m` (`addon/Src/BimExtractor.cpp:L720`)
- `habitable_room_ceiling_height_m` (`addon/Src/BimExtractor.cpp:L780`)
- `habitable_room_min_area_sqm` (`addon/Src/BimExtractor.cpp:L771`)
- `habitable_room_min_width_m` (`addon/Src/BimExtractor.cpp:L774`)
- `stair_riser_m` (`addon/Src/BimExtractor.cpp:L765`)
- `stair_tread_m` (`addon/Src/BimExtractor.cpp:L768`)
- `window_head_height_m` (`addon/Src/BimExtractor.cpp:L742`)

### Produced Keys & Exact Line Locations (`addon/Src/BimExtractor.cpp`)
| Parameter Key | `BimExtractor.cpp` Line(s) |
|---|---|
| `basement_clear_height_m` | L724 |
| `basement_count` | L718 |
| `bath_shower_count` | L757 |
| `building_height_m` | L716 |
| `building_max_length_m` | L730 |
| `cleaners_sink_count` | L759 |
| `corridor_width_m` | L777 |
| `drinking_water_count` | L760 |
| `exit_count` | L739 |
| `exit_door_min_height_m` | L736 |
| `exit_door_min_width_m` | L733 |
| `exit_passage_clear_height_m` | L721 |
| `floor_count` | L717 |
| `floor_to_floor_height_m` | L720 |
| `habitable_room_ceiling_height_m` | L780 |
| `habitable_room_min_area_sqm` | L771 |
| `habitable_room_min_width_m` | L774 |
| `kitchen_sink_count` | L758 |
| `lift_count` | L785 |
| `max_compartment_area_sqm` | L727 |
| `parapet_max_height_m` | L751 |
| `parapet_max_slenderness` | L754 |
| `parapet_min_thickness_m` | L748 |
| `stair_count` | L756 |
| `stair_riser_m` | L765 |
| `stair_tread_m` | L768 |
| `staircase_width_m` | L762 |
| `unilateral_daylight_depth_ratio` | L744 |
| `urinal_count` | L783 |
| `wash_basin_count` | L784 |
| `wc_count` | L782 |
| `window_head_height_m` | L742 |

---

## 3. Verbatim Clause Quotes (`data/nbc_checker.db`)

| Clause | DB Page | Verbatim Text (truncated to 320 chars) |
|---|---:|---|
| `4.4.2.4.1` | 2774 | a) Every exit doorway should open into an enclosed stairway or a horizontal exit of a corridor or passageway providing continuous and protected means of egress (see Fig. 11 on unaccepted arrangement of doors in a stair). b) No exit doorway should be less than 1 000 mm in width. Door width in exits should also meet requ... |
| `4.4.2.4.2` | 2777 | a) Corridors and passageways should be of width not less than the calculated aggregate width of exit doorways leading from them in the direction of travel to the exit (see Table 3 and Table 4); and b) In the case of buildings where there is a central corridor, which is part of exit access, the doors of rooms (except fo... |
| `6.4.2.2` | 2846 | The following additional requirements should be applicable: a) Assembly occupancies of theatres, cinema halls and multiplexes should be so located in the mall building that their exits will be separate and lead the occupant directly to exit discharge. b) The common path of travel should be 30 m. The maximum dead end of... |
| `4.2.8.4` | 1573 | Unilateral lighting from side openings will, in general, be unsatisfactory if the effective width of the room is more than 2 to 2.5 times the distance from the floor to the top of the opening. In such cases provision of light shelves is always advantageous. |
| `4.2.11` | 2767 | Unless otherwise specified, all the fire exits and exit passageways to exit discharge should have a clear ceiling height of at least 2.4 m. However, the height of fire exit door should be at least 2.0 m (see Fig. 8). |
| `4.2.19.5` | 2769 | fire/smoke. Impulse or duct ventilation system needs to be designed to ensure removal of hot gases and smoke from each compartment to achieve reasonable visibility and heat reduction for firefighting operations. |
| `10.11.3.1` | 884 | If one bay of longitudinal bracing is provided at the centre of the building or building section, the length of the building section may be restricted to 180 m in case of covered buildings and 120 m in case of open gantries (see Fig. 3). |
| `E-1` | 2881 | a) In order for an atrium to be permitted in buildings, the following should be complied with: 1) Atrium should be permitted in buildings of Type 1 and Type 2 construction only. 2) The use of combustible furnishings and decorations on the floor of the atrium should be limited and sparsely distributed. b) Smoke detector... |

---

## 4. Known Open Findings, Simplifications & Defaults

The following items are **open** or rely on simplifications/defaults in the current codebase:

1. **Corridor zone identification:** Corridor zones in `BimExtractor.cpp` (L484) are still identified by zone name keywords (`"corridor"`, `"passage"`, `"hall"`, `"lobby"`).
2. **Room depth (`unilateral_daylight_depth_ratio`, Rule 13):** `BimExtractor.cpp` (L482–L498, L695) divides `maxRoomDepth` (longest axis-aligned box side across habitable zones) by `minWinHead` across all windows. Clause `4.2.8.4` (p. 1573) refers to `"effective width of the room"` (`2 to 2.5 times` window head height), whose exact geometric definition is not confirmed in the DB.
3. **Clear height (`exit_passage_clear_height_m`, `basement_clear_height_m`, Rules 36 & 62):** Computed in `BimExtractor.cpp` (L671–L675) as `floor_to_floor - typicalSlab` (upper-bound estimate; beams, ducts, and false ceilings are not subtracted).
4. **Building length (`building_max_length_m`, Rule 4):** `BimGeometry::ComputeMaxBlockLengthM` (`BimGeometry.cpp:L122`) takes the max planar span of wall-box clusters using `jointTolM = 0.25 m` (`0.50 m` split gap), which is a modeling heuristic rather than a value from clause `10.11.3.1`. Only walls `> 1.5 m` tall are clustered, and `180 m` is applied without open-gantry (`120 m`) detection.
5. **Corridor capacity population basis (Rule 39):** `evaluator.rs` computes `floor_pop = (total_pop / storeys).ceil()` (even split across floors). The clause `4.4.2.4.2` basis (storey served vs discharge route) is not confirmed.
6. **Table 3 & all lookup tables unverified:** All 10 files in `data/tables/*.json` currently have `"verified": false`.
7. **Sprinkler default:** `evaluator.rs` (`build_profile`) defaults `is_sprinklered` to `false` (unsprinklered) when not explicitly provided, labeling findings `"defaulted unsprinklered"`.
8. **Slab thickness default:** `BimExtractor.cpp` (L337–L343) defaults `typicalSlab` to `0.20 m` when no slab has `0.08 <= thickness <= 0.45 m`, labeling clear height notes with `"0.20m default slab"`.
9. **Atrium rule (`atrium_acph`, Rule 84):** `evaluator.rs` returns `INSUFFICIENT_DATA` for occupancies other than `A`, `D`, and `E` when `has_atrium` is true (and `NOT_APPLICABLE` when `has_atrium` is false).
10. **Exit flood fill (`FindExteriorExitsFloodFill`, `BimExtractor.cpp:L131`):** Uses a `0.30 m` grid with `0.75 m` door width threshold and axis-aligned wall boxes; upper-floor stair discharge and exit separation independence are not checked.
11. **Stair count & lift count:** `stair_count` (`stairGuids.GetSize()`) counts stair elements rather than independent shafts; `lift_count` counts total lifts rather than lifts in one straight line (Rule 16).
12. **Live `.pln` & C++ ACAPI integration:** `BimGeometry` unit tests cover synthetic polygons/boxes only; end-to-end `BimExtractor.cpp` JSON output on a live `.pln` in Archicad `-DEMO` has not been captured in this session.

---

## 5. Observed Test Results (This Session)
- **C++ Geometry Tests (`addon/tests/corridor_geom_tests.cpp` via `cl.exe`):** `8 passed, 0 failed` (rect, 45-deg rotated, L-shape, duplicate vertices, `< 0.5 m` sliver, inner hole, boundary-crossing hole, `120 m` vs `270 m` wall-cluster heuristic).
- **Rust Core Tests (`core/tests/parity_and_generalization.rs` via `cargo test --offline --release`):** `6 passed; 0 failed` (`0.61s`–`1.14s` across runs: unit conversion, datum normalization, SQLite persistence + Excel/PDF export, `applies_when` exclusivity + alias resolution, missing population & zero-stair guards, 3 unextracted keys `INSUFFICIENT_DATA`, `1.0 m` corridor vs Table 3 `2.6 m`, `190 m` block length FAIL, and atrium applicability).
- **Not run in automated tests:** `BimExtractor.cpp` live `ACAPI_*` calls inside Archicad.

---

## 6. Formulas Tab Definitions (`core/src/rules.rs`)
| Parameter Key | `rules.rs` Line |
|---|---|
| `building_height_m` | L183 |
| `floor_to_floor_height_m` | L193 |
| `floor_count` | L203 |
| `basement_count` | L213 |
| `exit_door_min_width_m` | L223 |
| `exit_door_min_height_m` | L233 |
| `staircase_width_m` | L243 |

---

## 7. Complete Catalog of All 86 Rules (with `applies_when`)

### Part C — Structural Design (5 Rules)

| # | Clause | Page | Title | Parameter | Unit | Source | Severity | Applies When | Lookup Mode |
|---:|---|---:|---|---|---|---|---|---|---|
| 1 | `10.2.5.2` | 751 | Masonry parapet wall minimum thickness (>= 200 mm) | `parapet_min_thickness_m` | `m` | `model` | Major | `has_parapet_walls=true` | — |
| 2 | `10.2.5.2` | 751 | Masonry parapet height-to-thickness ratio (<= 3.0) | `parapet_max_slenderness` | `ratio` | `model` | Major | `has_parapet_walls=true` | — |
| 3 | `9.1.5.2` | 732 | Masonry parapet maximum height with top tie-beam (<= 1.20 m) | `parapet_max_height_m` | `m` | `model` | Major | `has_parapet_walls=true` | — |
| 4 | `10.11.3.1` | 884 | Maximum continuous covered building block length without expansion joint (<= 180 m) | `building_max_length_m` | `m` | `model` | Minor | `max_storeys=3` | — |
| 5 | `7.1.3` | 1426 | Safety glass (toughened/laminated) for glazing within 1.5 m above floor level | `low_glazing_safety_glass` | `bool` | `input` | Major | `has_low_glazing=true` | — |

### Part D — Building Services (12 Rules)

| # | Clause | Page | Title | Parameter | Unit | Source | Severity | Applies When | Lookup Mode |
|---:|---|---:|---|---|---|---|---|---|---|
| 6 | `7.1.1(k)(1)` | 2294 | Minimum fireman's lift provision for buildings > 15 m height | `firemans_lift_count` | `count` | `model` | Critical | `min_height_gt_m=15.0` | — |
| 7 | `7.1.1(k)(iv)` | 2295 | Fireman's lift minimum car floor area (>= 1.43 sqm for 15-60 m height) | `firemans_lift_area_sqm` | `sqm` | `input` | Major | `min_height_gt_m=15.0`, `max_height_m=60.0` | — |
| 8 | `7.1.2(a)(1)` | 2296 | Fireman's lift minimum car floor area (>= 2.35 sqm for > 60 m height) | `firemans_lift_area_sqm` | `sqm` | `input` | Major | `min_height_gt_m=60.0` | — |
| 9 | `7.1.1(k)(v)` | 2295 | Fireman's lift minimum power-operated door clear width (>= 0.80 m) | `firemans_lift_door_width_m` | `m` | `input` | Major | `min_height_gt_m=15.0` | — |
| 10 | `7.1.1(c)` | 2294 | Lift well enclosure minimum fire resistance rating (>= 120 min) | `lift_well_fire_rating_min` | `min` | `input` | Critical | `min_height_gt_m=15.0` | — |
| 11 | `6.1.1` | 2378 | Escalator / moving walk minimum clear height above steps (>= 2.30 m) | `escalator_clear_height_m` | `m` | `input` | Major | `has_escalator=true` | — |
| 12 | `8.3` | 2390 | Escalator nominal step width range (0.58 m to 1.10 m) | `escalator_step_width_m` | `m` | `input` | Minor | `has_escalator=true` | — |
| 13 | `4.2.8.4` | 1573 | Unilateral daylighting room depth-to-window-head-height ratio (<= 2.5) | `unilateral_daylight_depth_ratio` | `ratio` | `input` | Minor | `has_rooms=true` | — |
| 14 | `4.2.8.5` | 1573 | Rooms >= 7.0 m wide provided with daylight openings on two opposite sides | `wide_room_dual_side_openings` | `bool` | `input` | Minor | `has_wide_room_7m=true` | — |
| 15 | `5.2` | 2237 | Dual-line lift lobby depth (>= 1.5x lift car depth) | `lift_lobby_depth_ratio` | `ratio` | `input` | Major | `min_height_gt_m=15.0` | — |
| 16 | `5.6.1` | 2238 | Maximum passenger lifts in a single straight line without destination control (<= 4) | `lift_count` | `count` | `model` | Minor | `min_height_gt_m=15.0` | — |
| 17 | `8.5.3` | 2456 | Automatic parking permanent ventilation cross-section (>= 0.15 sqm per space) | `mech_parking_vent_sqm_per_space` | `sqm/space` | `input` | Major | `has_mech_parking=true` | — |

### Part E — Plumbing Services (incl. Solid Waste) (14 Rules)

| # | Clause | Page | Title | Parameter | Unit | Source | Severity | Applies When | Lookup Mode |
|---:|---|---:|---|---|---|---|---|---|---|
| 18 | `3.1.1` | 2517 | Potable drinking water provision for occupied premises | `drinking_water_count` | `count` | `model` | Major | Always | — |
| 19 | `4.1.2 & 4.4.10` | 2522 | Domestic water storage capacity (UGT + OHT = 2 days demand per Table 1) | `domestic_water_tank_litres` | `litres` | `input` | Major | `occupancies_not=["Residential"]` | `domestic_water_2day_litres` |
| 20 | `4.2.2` | 2590 | Residential dwelling minimum water closet (WC) provision (>= 1) | `wc_count` | `count` | `model` | Critical | `occupancies=["Residential"]` | — |
| 21 | `4.2.2` | 2590 | Residential dwelling minimum kitchen sink / wash place (>= 1) | `kitchen_sink_count` | `count` | `model` | Major | `occupancies=["Residential"]` | — |
| 22 | `4.2.2` | 2590 | Residential dwelling minimum bathing place / shower (>= 1) | `bath_shower_count` | `count` | `model` | Major | `occupancies=["Residential"]` | — |
| 23 | `4.2.3 & 3.1.5` | 2590 | Minimum wash basin / lavatory cleaning fixture (>= 1) | `wash_basin_count` | `count` | `model` | Major | Always | — |
| 24 | `4.2.5.1` | 2590 | Non-residential WC count by population (Part E Sec 2 Tables 1-15) | `wc_count` | `count` | `model` | Critical | `occupancies=["Educational", "Institutional", "Assembly", "Business", "Mercantile"]` | `sanitary_wc_count` |
| 25 | `4.2.5.1` | 2590 | Non-residential Male Urinal count by population (Part E Sec 2 Tables 1-15) | `urinal_count` | `count` | `model` | Major | `occupancies=["Educational", "Institutional", "Assembly", "Business", "Mercantile"]`, `min_male_pop_for_urinal=true` | `sanitary_urinal_count` |
| 26 | `4.2.5.1` | 2590 | Non-residential Wash Basin count by population (Part E Sec 2 Tables 1-15) | `wash_basin_count` | `count` | `model` | Major | `occupancies=["Educational", "Institutional", "Assembly", "Business", "Mercantile"]` | `sanitary_wash_basin_count` |
| 27 | `4.2.5.1` | 2591 | Cleaner's sink provision (1 per floor for non-residential buildings) | `cleaners_sink_count` | `count` | `model` | Minor | `occupancies=["Educational", "Institutional", "Assembly", "Business", "Mercantile"]` | `sanitary_cleaners_sink_count` |
| 28 | `4.3.1 & 4.4` | 2693 | Refuse chute or waste dumb-waiter system for buildings > 5 storeys | `refuse_chute_present` | `bool` | `input` | Major | `min_storeys_gt=5` | — |
| 29 | `4.4.8` | 2527 | Overhead water tank outlet elevation above highest top-floor fixture (>= 2.0 m) | `oht_head_above_fixture_m` | `m` | `input` | Major | `has_oht=true` | — |
| 30 | `4.4.7` | 2527 | Underground water tank overflow pipe height above external ground (>= 0.60 m) | `ugt_overflow_height_m` | `m` | `input` | Minor | `has_ugt=true` | — |
| 31 | `4.3.2(b)` | 2694 | Refuse chute mechanical exhaust ventilation rate (25 to 35 ACPH) | `refuse_chute_exhaust_acph` | `ACPH` | `input` | Minor | `min_storeys_gt=5` | — |

### Part F — Fire and Life Safety (55 Rules)

| # | Clause | Page | Title | Parameter | Unit | Source | Severity | Applies When | Lookup Mode |
|---:|---|---:|---|---|---|---|---|---|---|
| 32 | `4.4.2.4.1(b)` | 2774 | Minimum exit doorway clear width (>= 1.0 m; >= 2.0 m for Assembly) | `exit_door_min_width_m` | `m` | `model` | Critical | `occupancies_not=["Assembly"]` | — |
| 33 | `4.4.2.4.1(b)` | 2774 | Minimum exit doorway clear width for Assembly buildings (>= 2.0 m) | `exit_door_min_width_m` | `m` | `model` | Critical | `occupancies=["Assembly"]` | — |
| 34 | `4.4.2.4.1(b) & 4.2.11` | 2774 | Minimum fire exit doorway clear height (>= 2.0 m) | `exit_door_min_height_m` | `m` | `model` | Critical | Always | — |
| 35 | `4.2.9` | 2766 | Fire exit doors swing outward in direction of exit (non-sliding/non-overhead) | `exit_door_swing_outward` | `bool` | `input` | Major | Always | — |
| 36 | `4.2.11` | 2767 | Fire exits and exit passageways minimum clear ceiling height (>= 2.4 m) | `exit_passage_clear_height_m` | `m` | `input` | Major | Always | — |
| 37 | `4.4.2.1, 6.1.1.1(d) & 6.5.1` | 2771 | Minimum 2 independent fire exits (high-rise, Business, or floor area >= 500 sqm) | `exit_count` | `count` | `model` | Critical | `requires_two_exits=true` | — |
| 38 | `4.4.2.1` | 2771 | Minimum exterior exit provision for low-rise small buildings (>= 1 exit) | `exit_count` | `count` | `model` | Critical | `requires_two_exits=false` | — |
| 39 | `4.4.2.4.2(a)` | 2777 | Minimum exit corridor clear width (>= Table 3 capacity width, min 1.0 m) | `corridor_width_m` | `m` | `model` | Critical | `occupancies_not=["Assembly", "Mercantile"]` | `corridor_capacity_width_m` |
| 40 | `6.4.2.2(c)` | 2846 | Minimum exit passageway clear width for Assembly / Mercantile (>= 2.0 m) | `corridor_width_m` | `m` | `model` | Critical | `occupancies=["Assembly", "Mercantile"]` | — |
| 41 | `4.4.2.2(a)` | 2772 | Maximum travel distance to nearest fire exit (Table 4) | `max_travel_distance_m` | `m` | `input` | Critical | Always | `max_travel_distance_m` |
| 42 | `4.4.2.2(c)` | 2772 | Maximum dead-end corridor length (<= 6 m Edu/Inst/Asm; <= 15 m others) | `dead_end_length_m` | `m` | `input` | Critical | Always | `dead_end_corridor_m` |
| 43 | `Table 4 Note 1, 6.3.2(a) & 6.4.2.2(b)` | 2776 | Maximum common path of travel (<= 50% of Table 4 travel distance; <= 30 m Inst/Asm) | `common_path_length_m` | `m` | `input` | Major | Always | `common_path_m` |
| 44 | `4.4.2.4.3.1 & 6.1` | 2777 | Minimum 2 staircases for high-rise (> 15 m) buildings | `stair_count` | `count` | `model` | Critical | `min_height_gt_m=15.0` | — |
| 45 | `4.4.2.4.3.1` | 2777 | Minimum staircase provision for multi-storey low-rise buildings (>= 1) | `stair_count` | `count` | `model` | Critical | `min_storeys=2`, `max_height_m=15.0` | — |
| 46 | `4.4.2.4.3.2(e)` | 2778 | Minimum internal staircase clear width by occupancy (1.25 m Res; 1.50 m Edu/Bus/Merc; 2.00 m Inst/Asm) | `staircase_width_m` | `m` | `model` | Critical | `has_stairs=true` | `stair_min_width_by_occupancy_m` |
| 47 | `4.4.2.3(c)` | 2772 | Staircase width sufficient for floor occupant load (Tables 2 & 3) | `staircase_width_m` | `m` | `model` | Critical | `has_stairs=true` | `per_stair_capacity_width_m` |
| 48 | `4.2.13 & 4.4.2.4.3.2(e)` | 2768 | Minimum staircase landing clear width (>= required stair width) | `stair_landing_width_m` | `m` | `model` | Major | `has_stairs=true` | `stair_min_width_by_occupancy_m` |
| 49 | `4.4.2.4.3.2(h)(1)` | 2778 | Minimum clear headroom under staircase and landings (>= 2.2 m) | `stair_headroom_m` | `m` | `input` | Major | `has_stairs=true` | — |
| 50 | `4.4.2.4.3.2(a) & 3.4.1` | 2778 | Internal staircase construction & enclosure fire rating (>= 120 min) | `stair_fire_rating_min` | `min` | `input` | Critical | `has_stairs=true`, `min_storeys=2` | — |
| 51 | `4.4.2.4.3.4(h) & 4.4.2.4.3.5(k)` | 2779 | Stair and ramp handrail height range (1.00 m to 1.20 m) | `handrail_height_m` | `m` | `model` | Major | `has_stairs=true` | — |
| 52 | `4.4.2.4.3.4(g)` | 2779 | External fire staircase minimum clear flight width (>= 1.50 m) | `external_stair_width_m` | `m` | `input` | Major | `has_external_stair=true` | — |
| 53 | `4.4.2.4.3.4(d)` | 2779 | External staircase distance from unprotected wall openings (>= 3.0 m) | `external_stair_opening_sep_m` | `m` | `input` | Major | `has_external_stair=true` | — |
| 54 | `4.4.2.4.3.5(b)` | 2779 | Exit ramp maximum slope (<= 8.0% / 1 in 12) | `exit_ramp_max_slope_pct` | `%` | `input` | Major | `has_exit_ramp=true` | — |
| 55 | `4.4.2.4.3.5(d),(h)` | 2779 | Exit ramp minimum landing length (>= 1.50 m) | `ramp_landing_length_m` | `m` | `input` | Major | `has_exit_ramp=true` | — |
| 56 | `4.5.3` | 2784 | Maximum floor fire compartment area (Table 6) | `max_compartment_area_sqm` | `sqm` | `model` | Critical | `table_6_applies=true` | `max_compartment_area_sqm` |
| 57 | `4.2.7 & 4.4.2.4.3.2(h)(2)` | 2766 | Exit stairwell and pressurized lift lobby fire door rating (>= 120 min) | `stair_fire_door_rating_min` | `min` | `input` | Critical | `min_height_gt_m=15.0` | — |
| 58 | `4.6.1` | 2786 | Sleeping / patient exit access corridor self-closing fire door rating (>= 30 min) | `corridor_fire_door_rating_min` | `min` | `input` | Major | `occupancies=["Institutional"]` | — |
| 59 | `3.5.4.4` | 2756 | Service ducts/shafts enclosure and inspection door fire rating (>= 120 min) | `service_shaft_fire_rating_min` | `min` | `input` | Critical | `min_storeys=2` | — |
| 60 | `3.5.7.3.4` | 2763 | HVAC / service ductwork minimum fire resistance rating within compartment (>= 30 min) | `duct_fire_rating_min` | `min` | `input` | Major | `occupancies_not=["Residential"]` | — |
| 61 | `4.2.19.2` | 2768 | Minimum independent fire exits from basement (>= 2) | `basement_exit_count` | `count` | `input` | Critical | `min_basements=1` | — |
| 62 | `4.2.19.5` | 2769 | Basement minimum clear ceiling height (>= 3.4 m) | `basement_clear_height_m` | `m` | `model` | Critical | `min_basements=1` | — |
| 63 | `4.2.19.4` | 2769 | Car-parking basement approach fire door rating (>= 120 min) | `basement_fire_door_rating_min` | `min` | `input` | Critical | `min_basements=1` | — |
| 64 | `4.6.2(b)` | 2787 | Basement smoke ventilation area (>= 2.5% of floor area, or 12 ACPH mechanical) | `basement_vent_area_pct` | `%` | `input` | Major | `min_basements=1` | — |
| 65 | `D-4.2(c)` | 2873 | Refuge area provision for buildings > 24 m height (>= 15 sqm or 0.3 sqm/person for 2 floors) | `refuge_area_sqm` | `sqm` | `input` | Critical | `min_height_gt_m=24.0` | `refuge_area_sqm` |
| 66 | `5.1.2.1 & 5.1.1(a)` | 2823 | Static firefighting water storage tank capacity (Tables 7A, 7K & 7M) | `fire_water_tank_litres` | `litres` | `input` | Critical | `requires_fire_water_tank=true` | `fire_water_tank_litres` |
| 67 | `6.4.1.2` | 2844 | Mixed-use Assembly / Mercantile (mall) occupancy height limit (<= 30.0 m) | `building_height_m` | `m` | `model` | Major | `occupancies=["Assembly", "Mercantile"]` | — |
| 68 | `3.5.4.2` | 2755 | Fire-resistant wall doorway maximum opening area (<= 5.6 sqm) | `fire_wall_door_max_area_sqm` | `sqm` | `input` | Major | `table_6_applies=true` | — |
| 69 | `3.5.5.3.1` | 2758 | Oil-filled substation / utility building distance from adjoining building (>= 6.0 m) | `substation_separation_m` | `m` | `input` | Critical | `has_substation=true` | — |
| 70 | `3.5.6.4` | 2762 | Maximum distance from any exit access point to visible exit directional sign (<= 30 m) | `exit_sign_max_spacing_m` | `m` | `input` | Major | Always | — |
| 71 | `4.2.15` | 2768 | Alternative hinged exit door within 3.0 m of turnstiles / access-control gates | `turnstile_bypass_door_dist_m` | `m` | `input` | Major | `has_turnstiles=true` | — |
| 72 | `4.2.18(b)` | 2768 | Exit access walking surface maximum longitudinal slope (<= 5.0% / 1 in 20) | `exit_walkway_slope_pct` | `%` | `input` | Major | Always | — |
| 73 | `4.4.2.4.3.2(f),(g)` | 2778 | Staircase handrail projection into clear width (<= 90 mm) | `handrail_projection_mm` | `mm` | `input` | Minor | `has_stairs=true` | — |
| 74 | `4.4.2.4.3.4(f)` | 2779 | External staircase maximum inclination angle (<= 45 deg) | `external_stair_angle_deg` | `deg` | `input` | Major | `has_external_stair=true` | — |
| 75 | `4.4.2.4.3.4(h)` | 2779 | Staircase / ramp railing maximum clear baluster gap (<= 150 mm) | `baluster_max_gap_mm` | `mm` | `input` | Major | `has_stairs=true` | — |
| 76 | `4.4.2.4.3.4(j)` | 2779 | Spiral staircase minimum diameter (>= 1.50 m, max building height 9.0 m) | `spiral_stair_diameter_m` | `m` | `input` | Major | `has_spiral_stair=true` | — |
| 77 | `4.5.3.2` | 2786 | Critical utility rooms (Electrical, UPS, Server, Lift Machine) fire enclosure (>= 120 min) | `utility_room_fire_rating_min` | `min` | `input` | Critical | `has_utility_room=true` | — |
| 78 | `4.5.3.6` | 2786 | Commercial / live-cooking kitchen fire separation rating (>= 120 min) | `kitchen_fire_separation_min` | `min` | `input` | Critical | `has_commercial_kitchen=true` | — |
| 79 | `4.6.2(g)` | 2787 | Basement fresh supply air intake separation from smoke exhaust discharge (>= 5.0 m) | `basement_intake_exhaust_sep_m` | `m` | `input` | Major | `min_basements=1` | — |
| 80 | `5.1.3(c)` | 2828 | Automatic sprinklers in false ceiling voids > 800 mm height | `false_ceiling_sprinklered` | `bool` | `input` | Major | `has_false_ceiling_over_800mm=true` | — |
| 81 | `6.2.2(a)` | 2841 | Educational rooms with capacity > 45 persons must have >= 2 doorways | `large_classroom_min_doors` | `count` | `input` | Critical | `occupancies=["Educational"]` | — |
| 82 | `D-2` | 2872 | Minimum firefighting shafts for high-rise buildings (>= 1; >= 2 if >= 3 compartments) | `firefighting_shaft_count` | `count` | `input` | Critical | `min_height_gt_m=15.0` | — |
| 83 | `D-8` | 2880 | Rooftop helipad provision for super-tall buildings (> 200 m) | `helipad_present` | `bool` | `input` | Minor | `min_height_gt_m=200.0` | — |
| 84 | `E-1(e)` | 2881 | Atrium smoke extraction rate (>= 6 ACPH Business; >= 8 ACPH Hotel/Assembly) | `atrium_smoke_exhaust_acph` | `ACPH` | `input` | Critical | `has_atrium=true` | `atrium_acph` |
| 85 | `G-5(f)` | 2887 | Automated/basement parking max distance to nearest escape stair (<= 45 m) & stair width >= 1.25 m | `parking_max_stair_dist_m` | `m` | `input` | Major | `min_basements=1` | — |
| 86 | `G-6` | 2887 | Basement EV parking & charging compartment maximum area (<= 1000 sqm) | `ev_basement_compartment_sqm` | `sqm` | `input` | Critical | `min_basements=1`, `has_ev_parking=true` | — |
