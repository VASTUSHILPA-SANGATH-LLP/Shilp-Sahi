# Shilp Sahi — Rule Library, BIM Extraction & Formula Reference

Complete technical reference for all **86 NBC 2026 (SP 7) rules**, **live Archicad BIM extraction formulas** (`addon/Src/BimExtractor.cpp`), **BIM formula definitions** (`core/src/rules.rs`), and **dynamic lookup-table evaluation** (`core/src/evaluator.rs`).

---

## 1. Rule Library Summary

| NBC 2026 Part | Rule Count | Source Files |
|---|---:|---|
| **Part A — Introduction** | 0 | `data/rules/national/part_a.json` |
| **Part B — Building Materials** | 0 | `data/rules/national/part_b.json` |
| **Part C — Structural Design** | 5 | `data/rules/national/part_c.json` |
| **Part D — Building Services** | 12 | `data/rules/national/part_d.json` |
| **Part E — Plumbing Services (incl. Solid Waste)** | 14 | `data/rules/national/part_e.json` |
| **Part F — Fire and Life Safety** | 55 | `data/rules/national/part_f.json` |
| **Total Active Rules** | **86** | |

### SP 7 Table Data Files (`data/tables/`, 10 files)
1. `part_d_sec5a_tables_1_to_5_lift_traffic.json`
2. `part_e_sec1_table_1_water_demand.json`
3. `part_e_sec2_sanitary_fixtures.json`
4. `part_f_table_2_occupant_load.json`
5. `part_f_table_3_capacity_factors.json`
6. `part_f_table_4_travel_distance.json`
7. `part_f_table_6_compartmentation.json`
8. `part_f_table_7a_residential_firefighting.json`
9. `part_f_table_7b_to_7j_firefighting.json`
10. `part_f_table_7k_7m_fire_water_base.json`

---

## 2. Live Archicad BIM Extraction (`addon/Src/BimExtractor.cpp`)

When **Extract BIM** runs, `BimExtractor::ExtractCurrentModelJson()` queries Archicad's live in-memory model database directly via `ACAPI_*` calls.

### 2.1 Ground Level (`GL = 0.0 m`) Normalization & Story Classification
- **API:** `ACAPI_ProjectSetting_GetStorySettings(&storyInfo)`
- **Ground Level datum (`glOffset`):** Selected as the `level` of the first story whose lowercase name contains `"ground"`, `"plinth"`, equals `"gf"`, or has `index == 0` (falls back to the first story if none match).
- **Normalized story level:** `level_m = Round3(st.level - glOffset)`.
- **Story classification:**
  - **Roof / non-habitable exclusion (`isRoof`):** Story name contains `"roof"`, `"terrace"`, `"mumty"`, `"headroom"`, `"extra"`, or `"template"`.
  - **Basement (`isBas`):** `(level_m < -0.5 || name contains "basement" || name contains "level -")` and name does not contain `"template"`.
  - **Above-ground habitable (`floor_count`):** All remaining stories that are neither `isRoof`, `isBas`, nor `"template"`.

| Parameter Key | Unit | Exact Formula / Logic |
|---|---|---|
| `floor_count` | `count` | Count of above-ground habitable stories (`!isRoof && !isBas && !template`) |
| `basement_count` | `count` | Count of below-ground stories (`isBas`) |
| `floor_to_floor_height_m` | `m` | `min(stories[i+1].level_m - stories[i].level_m)` across habitable stories where `diff > 1.5 m` |
| `exit_passage_clear_height_m` | `m` | `max(0.0, floor_to_floor_height_m - typicalSlab)` |
| `basement_clear_height_m` | `m` | `max(0.0, minBasementF2F - typicalSlab)` across basement stories where `diff > 1.5 m` |

### 2.2 Slabs (`API_SlabID`)
- **API:** `ACAPI_Element_GetElemList(API_SlabID, &slabGuids)` + `ACAPI_Element_Get` + `ACAPI_Element_CalcBounds`
- **Median structural slab thickness (`typicalSlab`):** Median of `elem.slab.thickness` across slabs with `0.08 m <= thickness <= 0.45 m` (defaults to `0.20 m` if none).
- **`max_floor_compartment_area_sqm` (`sqm`):** Maximum bounding-box area `(box.xMax - box.xMin) * (box.yMax - box.yMin)` where `4.0 sqm < area < 50000.0 sqm`.

### 2.3 Doors (`API_DoorID`) & Exterior Ground-Floor Exits
- **API:** `ACAPI_Element_GetElemList(API_DoorID, &doorGuids)` + `ACAPI_Element_Get` + `ACAPI_Element_CalcBounds`
- **`exit_door_min_width_m` (`m`):** `min(elem.door.openingBase.width)` for doors with `width > 0.2 m` (also collects per-element `items` for **Inspect elements**).
- **`exit_door_min_height_m` (`m`):** `min(elem.door.openingBase.height)` for doors with `height > 0.5 m` (also collects per-element `items`).
- **`exit_count` (`count`, `CountExteriorExitsFloodFill`):**
  1. Collects all ground-floor doors (`floorInd == groundFloorInd` where `|level_m| < 0.25`) with `width >= 0.75 m`, plus all ground-floor walls (`height > 1.5 m`, `dx < 300.0 m`).
  2. Rasterizes a 2D occupancy grid (`cell = 0.30 m`, `pad = 1.5 m`, up to `1200 x 1200` cells): `1` = wall footprint, `3` = door seal (`3x3` cells around door center).
  3. Runs BFS flood-fill from `(0, 0)` outside air (`2`).
  4. Counts ground-floor doors (`width >= 0.75 m`) whose `9x9`-cell neighborhood (`[-4..4]`) touches **both** outside air (`2`) and enclosed interior space (`0`).

### 2.4 Windows (`API_WindowID`)
- **API:** `ACAPI_Element_GetElemList(API_WindowID, &winGuids)` + `ACAPI_Element_CalcBounds`
- **`window_head_height_m` (`m`):** Minimum of `relHead = box.zMax - storyRawLevels[floorInd]` (if `0.5 < relHead < 6.0`, else `openingBase.height`), filtered by `headH > 0.5 m`.
- **`daylighting_depth_to_window_head_ratio` (`ratio`):** `maxRoomDepth / window_head_height_m` (when `maxRoomDepth > 0.5 m` and `window_head_height_m` is finite).

### 2.5 Stairs (`API_StairID`)
- **API:** `ACAPI_Element_GetElemList(API_StairID, &stairGuids)` + `ACAPI_Element_Get`
- **`stair_count` (`count`):** Total count of `API_StairID` elements (`stairGuids.GetSize()`).
- **`stair_width_m` (`m`):** `min(elem.stair.flightWidth)` for `flightWidth > 0.3 m` (collects per-element `items`).
- **`stair_riser_m` (`m`):** `max(elem.stair.riserHeight)` for `riserHeight > 0.05 m`.
- **`stair_tread_m` (`m`):** `min(elem.stair.treadDepth)` for `treadDepth > 0.1 m`.

### 2.6 Zones (`API_ZoneID`) & 2D Text/Label Fallback (`API_TextID`, `API_LabelID`)
- **API:** `ACAPI_Element_GetElemList(API_ZoneID, &zoneGuids)` + `ACAPI_Element_CalcBounds`
- Each Zone's bounding box gives `dx`, `dy`, `shortSide = min(dx, dy)`, `longSide = max(dx, dy)`, `area = dx * dy`.
- **Corridors/Passages** (zone name contains `"corridor"`, `"passage"`, `"hall"`, or `"lobby"`):
  - **`corridor_min_width_m` (`m`):** `min(shortSide)` where `shortSide >= 0.5 m`.
- **Habitable Rooms** (not corridor and not service `"toilet"`, `"wc"`, `"bath"`, `"shaft"`, `"store"`, `"lift"`, and `area > 2.0 sqm`):
  - **`habitable_room_min_area_sqm` (`sqm`):** `min(area)`
  - **`habitable_room_min_width_m` (`m`):** `min(shortSide)` (`shortSide > 0.5 m`)
  - **`maxRoomDepth` (`m`, internal):** `max(longSide)` (`longSide < 20.0 m`), used for `daylighting_depth_to_window_head_ratio`
  - **`habitable_room_ceiling_height_m` (`m`):** `min(elem.zone.roomHeight)` (`roomHeight > 1.5 m`)
- **2D Text & Label Fallback (`API_TextID`, `API_LabelID`):**
  - Reads `API_ElementMemo::textContent` (`char**` on AC27; `GS::UniString*` on AC28+).
  - If text contains `"passage"` or `"corridor"`, parses leading number `num` (`wM = num > 100 ? num / 1000 : num`), and updates `corridor_min_width_m` if `0.6 <= wM <= 6.0` and `wM < minCorridorW`.

### 2.7 Objects (`API_ObjectID`) — Sanitary Fixtures & Lifts
- **API:** `ACAPI_Element_GetElemList(API_ObjectID, &objGuids)` + `ACAPI_LibraryPart_Get`
- Matches lowercase `(lp.docu_UName + " " + lp.file_UName + " " + ElemInfoId(g))`:
  - **`wc_count`:** `"wc"`, `"water closet"`, `"toilet"`, `"commode"`
  - **`urinal_count`:** `"urinal"`
  - **`wash_basin_count`:** `"basin"`, `"lavatory"`, `"sink"`, `"vanity"`
  - **`bathing_place_count`:** `"shower"`, `"bathtub"`, `"bath"`
  - **`drinking_water_count`:** `"drinking"`, `"water cooler"`, `"fountain"`
  - **`lift_count`:** `"lift"`, `"elevator"`

### 2.8 Walls (`API_WallID`) & Roofs (`API_RoofID`)
- **API:** `ACAPI_Element_GetElemList(API_WallID, ...)` and `ACAPI_Element_GetElemList(API_RoofID, ...)` + `ACAPI_Element_CalcBounds`
- **`building_height_m` (`m`):** `max(maxHabitableTop, max(box.zMax - glOffset))` across Walls and Roofs where `0.5 < relTop < 400.0`.
- **`building_length_without_expansion_joint_m` (`m`):** `max(maxX - minX, maxY - minY)` across structural walls (`wh > 1.5 m` and `dx < 300.0 m`), capped at `<= 500.0 m`.
- **Parapets** (walls with `0.45 m <= wh <= 1.5 m` and `0.07 m <= wall.thickness <= 0.60 m`):
  - **`parapet_wall_thickness_m` (`m`):** `min(wall.thickness)`
  - **`parapet_height_m` (`m`):** `max(wh)`

---

## 3. Core BIM Formulas Displayed in the `Formulas` Tab (`core/src/rules.rs`)

| Parameter Key | Label | Elements | Formula |
|---|---|---|---|
| `building_height_m` | Building Height | Walls, Slabs, Roofs (main connected building cluster) | `max(zMax) - GL_datum` |
| `floor_to_floor_height_m` | Floor-to-Floor Height | Archicad Story Settings | `min(next_story_level - current_story_level)` |
| `floor_count` | Above-Ground Storeys | Archicad Story Settings | `count(stories where normalized_level >= -0.5m and habitable)` |
| `basement_count` | Basement Storeys | Archicad Story Settings | `count(stories where normalized_level < -0.5m or Basement)` |
| `exit_door_min_width_m` | Minimum Exit Doorway Clear Width | Doors (clear opening width) | `min(Door.width)` |
| `exit_door_min_height_m` | Minimum Exit Doorway Clear Height | Doors (clear opening height) | `min(Door.height)` |
| `stair_min_width_m` | Minimum Staircase Flight Width | Stairs | `min(Stair.flightWidth)` |

---

## 4. Rule Evaluation & Dynamic Table Lookups (`core/src/evaluator.rs`)

- **Numeric comparison (`eval_numeric`):** Uses `1e-6` floating-point tolerance (`>=`, `>`, `<=`, `<`, `==` with `1e-4`, `between [lo, hi]`).
- **Applicability (`rule_applies`):** Checks `applies_when` (`occupancies`, `occupancies_not`, `min_height_gt_m`, `max_height_lte_m`, `min_storeys_gt`, `requires_basement`, `requires_flag`, etc.) against the active building profile (`occupancy`, `height_m`, `storeys`, `basement_count`, `population`). Non-applicable rules are marked `NOT_APPLICABLE`.
- **12 Dynamic `table_lookup` Modes:**
  1. `dead_end_corridor_m`: `6.0 m` for Group B/C/D; `15.0 m` otherwise.
  2. `stair_min_width_by_occupancy_m`: `1.25 m` (A), `2.00 m` (C/D), `1.50 m` (B/E/F/G/H/J).
  3. `max_travel_distance_m`: Reads `part_f_table_4_travel_distance.json` (`type_1_2_sprinklered_m` or `type_1_2_unsprinklered_m` by occupancy).
  4. `common_path_m`: `50%` of Table 4 travel distance (capped at `30.0 m` for C/D).
  5. `corridor_capacity_width_m`: Reads `part_f_table_3_capacity_factors.json` (`exit_horizontal_ramp_corridor_mm_per_person * pop / 1000`, floored at `1.0 m`).
  6. `per_stair_capacity_width_m`: Reads `part_f_table_3_capacity_factors.json` (`stair_mm_per_person * (pop / stair_count) / 1000`).
  7. `max_compartment_area_sqm`: Reads `part_f_table_6_compartmentation.json` (`max_area_sprinklered_m2` or `max_area_unsprinklered_m2` by occupancy).
  8. `refuge_area_sqm`: `max(15.0, pop_per_floor * 2 * 0.3)` (defaults to `15.0 sqm` if population not set).
  9. `atrium_acph`: `6.0 ACPH` (Group E Business), `8.0 ACPH` (others).
  10. `fire_water_tank_litres`: Reads `part_f_table_7b_to_7j_firefighting.json` + `part_f_table_7k_7m_fire_water_base.json` (`HL-2` or `CL-3` based on `height_m > 24.0`).
  11. `domestic_water_2day_litres`: Reads `part_e_sec1_table_1_water_demand.json` (`total_pop * lpcd * 2`).
  12. `sanitary_cleaners_sink_count` / `sanitary_wc_count` / `sanitary_urinal_count` / `sanitary_wash_basin_count`: Reads `part_e_sec2_sanitary_fixtures.json` using `male_population`, `female_population`, and `storeys`.

---

## 5. Complete Catalog of All 86 Rules

### Part C — Structural Design (5 Rules)

| # | Clause | Page | Title | Parameter | Unit | Source | Severity |
|---:|---|---:|---|---|---|---|---|
| 1 | `10.2.5.2` | 751 | Masonry parapet wall minimum thickness (>= 200 mm) | `parapet_min_thickness_m` | `m` | `model` | Major |
| 2 | `10.2.5.2` | 751 | Masonry parapet height-to-thickness ratio (<= 3.0) | `parapet_max_slenderness` | `ratio` | `model` | Major |
| 3 | `9.1.5.2` | 732 | Masonry parapet maximum height with top tie-beam (<= 1.20 m) | `parapet_max_height_m` | `m` | `model` | Major |
| 4 | `10.11.3.1` | 884 | Maximum continuous covered building block length without expansion joint (<= 180 m) | `building_max_length_m` | `m` | `model` | Minor |
| 5 | `7.1.3` | 1426 | Safety glass (toughened/laminated) for glazing within 1.5 m above floor level | `low_glazing_safety_glass` | `bool` | `input` | Major |

### Part D — Building Services (12 Rules)

| # | Clause | Page | Title | Parameter | Unit | Source | Severity |
|---:|---|---:|---|---|---|---|---|
| 6 | `7.1.1(k)(1)` | 2294 | Minimum fireman's lift provision for buildings > 15 m height | `firemans_lift_count` | `count` | `model` | Critical |
| 7 | `7.1.1(k)(iv)` | 2295 | Fireman's lift minimum car floor area (>= 1.43 sqm for 15-60 m height) | `firemans_lift_area_sqm` | `sqm` | `input` | Major |
| 8 | `7.1.2(a)(1)` | 2296 | Fireman's lift minimum car floor area (>= 2.35 sqm for > 60 m height) | `firemans_lift_area_sqm` | `sqm` | `input` | Major |
| 9 | `7.1.1(k)(v)` | 2295 | Fireman's lift minimum power-operated door clear width (>= 0.80 m) | `firemans_lift_door_width_m` | `m` | `input` | Major |
| 10 | `7.1.1(c)` | 2294 | Lift well enclosure minimum fire resistance rating (>= 120 min) | `lift_well_fire_rating_min` | `min` | `input` | Critical |
| 11 | `6.1.1` | 2378 | Escalator / moving walk minimum clear height above steps (>= 2.30 m) | `escalator_clear_height_m` | `m` | `input` | Major |
| 12 | `8.3` | 2390 | Escalator nominal step width range (0.58 m to 1.10 m) | `escalator_step_width_m` | `m` | `input` | Minor |
| 13 | `4.2.8.4` | 1573 | Unilateral daylighting room depth-to-window-head-height ratio (<= 2.5) | `unilateral_daylight_depth_ratio` | `ratio` | `input` | Minor |
| 14 | `4.2.8.5` | 1573 | Rooms >= 7.0 m wide provided with daylight openings on two opposite sides | `wide_room_dual_side_openings` | `bool` | `input` | Minor |
| 15 | `5.2` | 2237 | Dual-line lift lobby depth (>= 1.5x lift car depth) | `lift_lobby_depth_ratio` | `ratio` | `input` | Major |
| 16 | `5.6.1` | 2238 | Maximum passenger lifts in a single straight line without destination control (<= 4) | `lift_count` | `count` | `model` | Minor |
| 17 | `8.5.3` | 2456 | Automatic parking permanent ventilation cross-section (>= 0.15 sqm per space) | `mech_parking_vent_sqm_per_space` | `sqm/space` | `input` | Major |

### Part E — Plumbing Services (14 Rules)

| # | Clause | Page | Title | Parameter | Unit | Source | Severity | Lookup Mode |
|---:|---|---:|---|---|---|---|---|---|
| 18 | `3.1.1` | 2517 | Potable drinking water provision for occupied premises | `drinking_water_count` | `count` | `model` | Major | — |
| 19 | `4.1.2 & 4.4.10` | 2522 | Domestic water storage capacity (UGT + OHT = 2 days demand per Table 1) | `domestic_water_tank_litres` | `litres` | `input` | Major | `domestic_water_2day_litres` |
| 20 | `4.2.2` | 2590 | Residential dwelling minimum water closet (WC) provision (>= 1) | `wc_count` | `count` | `model` | Critical | — |
| 21 | `4.2.2` | 2590 | Residential dwelling minimum kitchen sink / wash place (>= 1) | `kitchen_sink_count` | `count` | `model` | Major | — |
| 22 | `4.2.2` | 2590 | Residential dwelling minimum bathing place / shower (>= 1) | `bath_shower_count` | `count` | `model` | Major | — |
| 23 | `4.2.3 & 3.1.5` | 2590 | Minimum wash basin / lavatory cleaning fixture (>= 1) | `wash_basin_count` | `count` | `model` | Major | — |
| 24 | `4.2.5.1` | 2590 | Non-residential WC count by population (Part E Sec 2 Tables 1-15) | `wc_count` | `count` | `model` | Critical | `sanitary_wc_count` |
| 25 | `4.2.5.1` | 2590 | Non-residential Male Urinal count by population (Part E Sec 2 Tables 1-15) | `urinal_count` | `count` | `model` | Major | `sanitary_urinal_count` |
| 26 | `4.2.5.1` | 2590 | Non-residential Wash Basin count by population (Part E Sec 2 Tables 1-15) | `wash_basin_count` | `count` | `model` | Major | `sanitary_wash_basin_count` |
| 27 | `4.2.5.1` | 2591 | Cleaner's sink provision (1 per floor for non-residential buildings) | `cleaners_sink_count` | `count` | `model` | Minor | `sanitary_cleaners_sink_count` |
| 28 | `4.3.1 & 4.4` | 2693 | Refuse chute or waste dumb-waiter system for buildings > 5 storeys | `refuse_chute_present` | `bool` | `input` | Major | — |
| 29 | `4.4.8` | 2527 | Overhead water tank outlet elevation above highest top-floor fixture (>= 2.0 m) | `oht_head_above_fixture_m` | `m` | `input` | Major | — |
| 30 | `4.4.7` | 2527 | Underground water tank overflow pipe height above external ground (>= 0.60 m) | `ugt_overflow_height_m` | `m` | `input` | Minor | — |
| 31 | `4.3.2(b)` | 2694 | Refuse chute mechanical exhaust ventilation rate (25 to 35 ACPH) | `refuse_chute_exhaust_acph` | `ACPH` | `input` | Minor | — |

### Part F — Fire and Life Safety (55 Rules)

| # | Clause | Page | Title | Parameter | Unit | Source | Severity | Lookup Mode |
|---:|---|---:|---|---|---|---|---|---|
| 32 | `4.4.2.4.1(b)` | 2774 | Minimum exit doorway clear width (>= 1.0 m; >= 2.0 m for Assembly) | `exit_door_min_width_m` | `m` | `model` | Critical | — |
| 33 | `4.4.2.4.1(b)` | 2774 | Minimum exit doorway clear width for Assembly buildings (>= 2.0 m) | `exit_door_min_width_m` | `m` | `model` | Critical | — |
| 34 | `4.4.2.4.1(b) & 4.2.11` | 2774 | Minimum fire exit doorway clear height (>= 2.0 m) | `exit_door_min_height_m` | `m` | `model` | Critical | — |
| 35 | `4.2.9` | 2766 | Fire exit doors swing outward in direction of exit (non-sliding/non-overhead) | `exit_door_swing_outward` | `bool` | `input` | Major | — |
| 36 | `4.2.11` | 2767 | Fire exits and exit passageways minimum clear ceiling height (>= 2.4 m) | `exit_passage_clear_height_m` | `m` | `input` | Major | — |
| 37 | `4.4.2.1, 6.1.1.1(d) & 6.5.1` | 2771 | Minimum 2 independent fire exits (high-rise, Business, or floor area >= 500 sqm) | `exit_count` | `count` | `model` | Critical | — |
| 38 | `4.4.2.1` | 2771 | Minimum exterior exit provision for low-rise small buildings (>= 1 exit) | `exit_count` | `count` | `model` | Critical | — |
| 39 | `4.4.2.4.2(a)` | 2777 | Minimum exit corridor clear width (>= Table 3 capacity width, min 1.0 m) | `corridor_width_m` | `m` | `model` | Critical | `corridor_capacity_width_m` |
| 40 | `6.4.2.2(c)` | 2846 | Minimum exit passageway clear width for Assembly / Mercantile (>= 2.0 m) | `corridor_width_m` | `m` | `model` | Critical | — |
| 41 | `4.4.2.2(a)` | 2772 | Maximum travel distance to nearest fire exit (Table 4) | `max_travel_distance_m` | `m` | `input` | Critical | `max_travel_distance_m` |
| 42 | `4.4.2.2(c)` | 2772 | Maximum dead-end corridor length (<= 6 m Edu/Inst/Asm; <= 15 m others) | `dead_end_length_m` | `m` | `input` | Critical | `dead_end_corridor_m` |
| 43 | `Table 4 Note 1, 6.3.2(a) & 6.4.2.2(b)` | 2776 | Maximum common path of travel (<= 50% of Table 4 travel distance; <= 30 m Inst/Asm) | `common_path_length_m` | `m` | `input` | Major | `common_path_m` |
| 44 | `4.4.2.4.3.1 & 6.1` | 2777 | Minimum 2 staircases for high-rise (> 15 m) buildings | `stair_count` | `count` | `model` | Critical | — |
| 45 | `4.4.2.4.3.1` | 2777 | Minimum staircase provision for multi-storey low-rise buildings (>= 1) | `stair_count` | `count` | `model` | Critical | — |
| 46 | `4.4.2.4.3.2(e)` | 2778 | Minimum internal staircase clear width by occupancy (1.25 m Res; 1.50 m Edu/Bus/Merc; 2.00 m Inst/Asm) | `staircase_width_m` | `m` | `model` | Critical | `stair_min_width_by_occupancy_m` |
| 47 | `4.4.2.3(c)` | 2772 | Staircase width sufficient for floor occupant load (Tables 2 & 3) | `staircase_width_m` | `m` | `model` | Critical | `per_stair_capacity_width_m` |
| 48 | `4.2.13 & 4.4.2.4.3.2(e)` | 2768 | Minimum staircase landing clear width (>= required stair width) | `stair_landing_width_m` | `m` | `model` | Major | `stair_min_width_by_occupancy_m` |
| 49 | `4.4.2.4.3.2(h)(1)` | 2778 | Minimum clear headroom under staircase and landings (>= 2.2 m) | `stair_headroom_m` | `m` | `input` | Major | — |
| 50 | `4.4.2.4.3.2(a) & 3.4.1` | 2778 | Internal staircase construction & enclosure fire rating (>= 120 min) | `stair_fire_rating_min` | `min` | `input` | Critical | — |
| 51 | `4.4.2.4.3.4(h) & 4.4.2.4.3.5(k)` | 2779 | Stair and ramp handrail height range (1.00 m to 1.20 m) | `handrail_height_m` | `m` | `model` | Major | — |
| 52 | `4.4.2.4.3.4(g)` | 2779 | External fire staircase minimum clear flight width (>= 1.50 m) | `external_stair_width_m` | `m` | `input` | Major | — |
| 53 | `4.4.2.4.3.4(d)` | 2779 | External staircase distance from unprotected wall openings (>= 3.0 m) | `external_stair_opening_sep_m` | `m` | `input` | Major | — |
| 54 | `4.4.2.4.3.5(b)` | 2779 | Exit ramp maximum slope (<= 8.0% / 1 in 12) | `exit_ramp_max_slope_pct` | `%` | `input` | Major | — |
| 55 | `4.4.2.4.3.5(d),(h)` | 2779 | Exit ramp minimum landing length (>= 1.50 m) | `ramp_landing_length_m` | `m` | `input` | Major | — |
| 56 | `4.5.3` | 2784 | Maximum floor fire compartment area (Table 6) | `max_compartment_area_sqm` | `sqm` | `model` | Critical | `max_compartment_area_sqm` |
| 57 | `4.2.7 & 4.4.2.4.3.2(h)(2)` | 2766 | Exit stairwell and pressurized lift lobby fire door rating (>= 120 min) | `stair_fire_door_rating_min` | `min` | `input` | Critical | — |
| 58 | `4.6.1` | 2786 | Sleeping / patient exit access corridor self-closing fire door rating (>= 30 min) | `corridor_fire_door_rating_min` | `min` | `input` | Major | — |
| 59 | `3.5.4.4` | 2756 | Service ducts/shafts enclosure and inspection door fire rating (>= 120 min) | `service_shaft_fire_rating_min` | `min` | `input` | Critical | — |
| 60 | `3.5.7.3.4` | 2763 | HVAC / service ductwork minimum fire resistance rating within compartment (>= 30 min) | `duct_fire_rating_min` | `min` | `input` | Major | — |
| 61 | `4.2.19.2` | 2768 | Minimum independent fire exits from basement (>= 2) | `basement_exit_count` | `count` | `input` | Critical | — |
| 62 | `4.2.19.5` | 2769 | Basement minimum clear ceiling height (>= 3.4 m) | `basement_clear_height_m` | `m` | `model` | Critical | — |
| 63 | `4.2.19.4` | 2769 | Car-parking basement approach fire door rating (>= 120 min) | `basement_fire_door_rating_min` | `min` | `input` | Critical | — |
| 64 | `4.6.2(b)` | 2787 | Basement smoke ventilation area (>= 2.5% of floor area, or 12 ACPH mechanical) | `basement_vent_area_pct` | `%` | `input` | Major | — |
| 65 | `D-4.2(c)` | 2873 | Refuge area provision for buildings > 24 m height (>= 15 sqm or 0.3 sqm/person for 2 floors) | `refuge_area_sqm` | `sqm` | `input` | Critical | `refuge_area_sqm` |
| 66 | `5.1.2.1 & 5.1.1(a)` | 2823 | Static firefighting water storage tank capacity (Tables 7A, 7K & 7M) | `fire_water_tank_litres` | `litres` | `input` | Critical | `fire_water_tank_litres` |
| 67 | `6.4.1.2` | 2844 | Mixed-use Assembly / Mercantile (mall) occupancy height limit (<= 30.0 m) | `building_height_m` | `m` | `model` | Major | — |
| 68 | `3.5.4.2` | 2755 | Fire-resistant wall doorway maximum opening area (<= 5.6 sqm) | `fire_wall_door_max_area_sqm` | `sqm` | `input` | Major | — |
| 69 | `3.5.5.3.1` | 2758 | Oil-filled substation / utility building distance from adjoining building (>= 6.0 m) | `substation_separation_m` | `m` | `input` | Critical | — |
| 70 | `3.5.6.4` | 2762 | Maximum distance from any exit access point to visible exit directional sign (<= 30 m) | `exit_sign_max_spacing_m` | `m` | `input` | Major | — |
| 71 | `4.2.15` | 2768 | Alternative hinged exit door within 3.0 m of turnstiles / access-control gates | `turnstile_bypass_door_dist_m` | `m` | `input` | Major | — |
| 72 | `4.2.18(b)` | 2768 | Exit access walking surface maximum longitudinal slope (<= 5.0% / 1 in 20) | `exit_walkway_slope_pct` | `%` | `input` | Major | — |
| 73 | `4.4.2.4.3.2(f),(g)` | 2778 | Staircase handrail projection into clear width (<= 90 mm) | `handrail_projection_mm` | `mm` | `input` | Minor | — |
| 74 | `4.4.2.4.3.4(f)` | 2779 | External staircase maximum inclination angle (<= 45 deg) | `external_stair_angle_deg` | `deg` | `input` | Major | — |
| 75 | `4.4.2.4.3.4(h)` | 2779 | Staircase / ramp railing maximum clear baluster gap (<= 150 mm) | `baluster_max_gap_mm` | `mm` | `input` | Major | — |
| 76 | `4.4.2.4.3.4(j)` | 2779 | Spiral staircase minimum diameter (>= 1.50 m, max building height 9.0 m) | `spiral_stair_diameter_m` | `m` | `input` | Major | — |
| 77 | `4.5.3.2` | 2786 | Critical utility rooms (Electrical, UPS, Server, Lift Machine) fire enclosure (>= 120 min) | `utility_room_fire_rating_min` | `min` | `input` | Critical | — |
| 78 | `4.5.3.6` | 2786 | Commercial / live-cooking kitchen fire separation rating (>= 120 min) | `kitchen_fire_separation_min` | `min` | `input` | Critical | — |
| 79 | `4.6.2(g)` | 2787 | Basement fresh supply air intake separation from smoke exhaust discharge (>= 5.0 m) | `basement_intake_exhaust_sep_m` | `m` | `input` | Major | — |
| 80 | `5.1.3(c)` | 2828 | Automatic sprinklers in false ceiling voids > 800 mm height | `false_ceiling_sprinklered` | `bool` | `input` | Major | — |
| 81 | `6.2.2(a)` | 2841 | Educational rooms with capacity > 45 persons must have >= 2 doorways | `large_classroom_min_doors` | `count` | `input` | Critical | — |
| 82 | `D-2` | 2872 | Minimum firefighting shafts for high-rise buildings (>= 1; >= 2 if >= 3 compartments) | `firefighting_shaft_count` | `count` | `input` | Critical | — |
| 83 | `D-8` | 2880 | Rooftop helipad provision for super-tall buildings (> 200 m) | `helipad_present` | `bool` | `input` | Minor | — |
| 84 | `E-1(e)` | 2881 | Atrium smoke extraction rate (>= 6 ACPH Business; >= 8 ACPH Hotel/Assembly) | `atrium_smoke_exhaust_acph` | `ACPH` | `input` | Critical | `atrium_acph` |
| 85 | `G-5(f)` | 2887 | Automated/basement parking max distance to nearest escape stair (<= 45 m) & stair width >= 1.25 m | `parking_max_stair_dist_m` | `m` | `input` | Major | — |
| 86 | `G-6` | 2887 | Basement EV parking & charging compartment maximum area (<= 1000 sqm) | `ev_basement_compartment_sqm` | `sqm` | `input` | Critical | — |
