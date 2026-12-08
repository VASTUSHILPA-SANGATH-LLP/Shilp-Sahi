"""Tests for the versioned NBCS 2026 (SP 7) rule registry, table lookups, BuildingProfile, and exit footprint logic."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ingest.archicad_bim import (
    _build_gf_footprint_grid,
    _corridor_rect_min_width,
    _door_opens_outside_footprint,
    _group_overlapping_stairs,
    _query_astar_dist,
    _story_astar_distance_grid,
)
from app.rules.formulas_catalog import build_formulas_payload
from app.rules.national_registry import (
    TABLES_DIR,
    TableStore,
    build_building_profile,
    check_applicability,
    evaluate_national_rules,
    load_all_national_rules,
    load_national_rule_parts,
    resolve_threshold,
)


def _all_rules():
    return load_all_national_rules()


def _base_profile_params():
    return {
        "building_height_m": {"value": 24.5},
        "floor_count": {"value": 7},
        "basement_count": {"value": 1},
        "stair_count": {"value": 2},
        "total_built_up_area_sqm": {"value": 3000.0},
        "max_floor_area_sqm": {"value": 600.0},
        "male_population": {"value": 100},
        "female_population": {"value": 100},
        "parapet_min_thickness_m": {"value": 0.23},
        "parapet_max_height_m": {"value": 1.05},
        "low_glazing_count": {"value": 2},
        "has_escalator": {"value": 1},
        "has_external_stair": {"value": 1},
        "has_exit_ramp": {"value": 1},
        "is_sprinklered": {"value": 0},
        "has_wide_room_7m": {"value": 1},
        "has_mech_parking": {"value": 1},
        "has_oht": {"value": 1},
        "has_ugt": {"value": 1},
        "has_substation": {"value": 1},
        "has_turnstiles": {"value": 1},
        "has_spiral_stair": {"value": 1},
        "has_utility_room": {"value": 1},
        "has_commercial_kitchen": {"value": 1},
        "has_false_ceiling_over_800mm": {"value": 1},
        "has_atrium": {"value": 1},
        "has_ev_parking": {"value": 1},
        "lift_count": {"value": 2},
    }


def _make_passing_value(rule, threshold):
    op = rule["comparator"]
    unit = rule.get("unit") or ""
    if op == "between" and isinstance(threshold, list):
        return round((float(threshold[0]) + float(threshold[1])) / 2.0, 3)
    if unit == "bool":
        return int(threshold)
    t = float(threshold)
    if op == ">=":
        return t + 1.0
    if op == "<=":
        return max(0.0, t - 1.0) if t > 1.0 else round(t * 0.5, 3)
    return t


def _make_failing_value(rule, threshold):
    op = rule["comparator"]
    unit = rule.get("unit") or ""
    if op == "between" and isinstance(threshold, list):
        return round(float(threshold[0]) - 0.3, 3)
    if unit == "bool":
        return 0 if int(threshold) == 1 else 1
    t = float(threshold)
    if op == ">=":
        return max(0.0, t - 0.5) if t >= 0.5 else 0.0
    if op == "<=":
        return t + 5.0
    return t + 1.0


def test_parts_a_and_b_have_zero_geometry_rules_and_all_parts_load():
    parts = {p["part"]: p for p in load_national_rule_parts()}
    assert len(parts["PART A INTRODUCTION"]["rules"]) == 0
    assert len(parts["PART B BUILDING MATERIALS"]["rules"]) == 0
    assert len(_all_rules()) == 86


def _check_single_rule(rule):
    """Verify Pass, Fail, Missing input (never Pass when missing), and Not applicable for one rule."""
    occ = "Residential"
    if "occupancies" in (rule.get("applies_when") or {}):
        occ = rule["applies_when"]["occupancies"][0]
    elif "occupancies_not" in (rule.get("applies_when") or {}) and "Residential" in rule["applies_when"]["occupancies_not"]:
        occ = "Business"

    params = _base_profile_params()
    if rule["id"] == "NBC_F_4_4_2_1_EXIT_COUNT_LOWRISE_SMALL":
        params["building_height_m"] = {"value": 8.0}
        params["floor_count"] = {"value": 2}
        params["max_floor_area_sqm"] = {"value": 150.0}
        occ = "Residential"
    elif rule["id"] == "NBC_F_4_4_2_4_3_1_STAIR_COUNT_MULTISTOREY":
        params["building_height_m"] = {"value": 9.0}
        params["floor_count"] = {"value": 3}
    elif rule["id"] == "NBC_D5A_7_1_2_FIREMAN_LIFT_AREA_OVER_60":
        params["building_height_m"] = {"value": 65.0}
    elif rule["id"] == "NBC_F_D8_HELIPAD_OVER_200M":
        params["building_height_m"] = {"value": 210.0}
    elif rule["id"] == "NBC_C6A_10_11_3_1_BLOCK_LENGTH_EXPANSION":
        params["floor_count"] = {"value": 2}

    profile = build_building_profile(occ, params)
    ok, _ = check_applicability(rule.get("applies_when") or {}, profile)
    assert ok is True

    threshold, _, _, missing_dep = resolve_threshold(rule, profile, params)
    assert missing_dep is None and threshold is not None

    # 1. Missing input -> INSUFFICIENT_DATA (never PASS)
    params_missing = dict(params)
    params_missing.pop(rule["parameter"], None)
    res_missing = evaluate_national_rules("TEST-MISS", occ, params_missing)
    f_miss = next(f for f in res_missing["findings"] if f["rule_id"] == rule["id"])
    assert f_miss["status"] == "INSUFFICIENT_DATA"

    # 2. Pass
    params_pass = dict(params)
    params_pass[rule["parameter"]] = {"value": _make_passing_value(rule, threshold)}
    res_pass = evaluate_national_rules("TEST-PASS", occ, params_pass)
    f_pass = next(f for f in res_pass["findings"] if f["rule_id"] == rule["id"])
    assert f_pass["status"] == "PASS"

    # 3. Fail
    params_fail = dict(params)
    params_fail[rule["parameter"]] = {"value": _make_failing_value(rule, threshold)}
    res_fail = evaluate_national_rules("TEST-FAIL", occ, params_fail)
    f_fail = next(f for f in res_fail["findings"] if f["rule_id"] == rule["id"])
    assert f_fail["status"] == "FAIL"

    # 4. Not applicable (when rule has applicability conditions)
    aw = rule.get("applies_when") or {}
    if aw:
        na_occ = occ
        na_params = dict(params)
        if "occupancies" in aw:
            na_occ = "Storage" if "Storage" not in aw["occupancies"] else "Residential"
        elif "occupancies_not" in aw:
            na_occ = aw["occupancies_not"][0]
        elif "min_height_gt_m" in aw:
            na_params["building_height_m"] = {"value": 9.0}
        elif "max_height_m" in aw:
            na_params["building_height_m"] = {"value": 70.0}
        elif "min_storeys" in aw or "min_storeys_gt" in aw:
            na_params["floor_count"] = {"value": 1}
        elif "max_storeys" in aw:
            na_params["floor_count"] = {"value": 10}
        elif "min_basements" in aw:
            na_params["basement_count"] = {"value": 0}
        elif "has_escalator" in aw:
            na_params["has_escalator"] = {"value": 0}
        elif "has_external_stair" in aw:
            na_params["has_external_stair"] = {"value": 0}
        elif "has_exit_ramp" in aw:
            na_params["has_exit_ramp"] = {"value": 0}
        elif "has_rooms" in aw:
            na_params["has_rooms"] = {"value": 0}
        elif "has_wide_room_7m" in aw:
            na_params["has_wide_room_7m"] = {"value": 0}
        elif "has_mech_parking" in aw:
            na_params["has_mech_parking"] = {"value": 0}
        elif "has_oht" in aw:
            na_params["has_oht"] = {"value": 0}
        elif "has_ugt" in aw:
            na_params["has_ugt"] = {"value": 0}
            na_params["basement_count"] = {"value": 0}
            na_params["building_height_m"] = {"value": 9.0}
        elif "has_substation" in aw:
            na_params["has_substation"] = {"value": 0}
        elif "has_turnstiles" in aw:
            na_params["has_turnstiles"] = {"value": 0}
        elif "has_spiral_stair" in aw:
            na_params["has_spiral_stair"] = {"value": 0}
        elif "has_utility_room" in aw:
            na_params["has_utility_room"] = {"value": 0}
            na_params["building_height_m"] = {"value": 9.0}
        elif "has_commercial_kitchen" in aw:
            na_params["has_commercial_kitchen"] = {"value": 0}
        elif "has_false_ceiling_over_800mm" in aw:
            na_params["has_false_ceiling_over_800mm"] = {"value": 0}
        elif "has_atrium" in aw:
            na_params["has_atrium"] = {"value": 0}
        elif "has_ev_parking" in aw:
            na_params["has_ev_parking"] = {"value": 0}
        elif "has_low_glazing" in aw:
            na_params["low_glazing_count"] = {"value": 0}
        elif "has_parapet_walls" in aw:
            na_params.pop("parapet_min_thickness_m", None)
            na_params.pop("parapet_max_height_m", None)
        elif "has_stairs" in aw:
            na_params["stair_count"] = {"value": 0}
        elif "requires_two_exits" in aw:
            if aw["requires_two_exits"]:
                na_occ = "Residential"
                na_params["building_height_m"] = {"value": 9.0}
                na_params["max_floor_area_sqm"] = {"value": 120.0}
            else:
                na_params["building_height_m"] = {"value": 24.0}
        elif "requires_fire_water_tank" in aw:
            na_occ = "Residential"
            na_params["building_height_m"] = {"value": 9.0}
            na_params["max_floor_area_sqm"] = {"value": 120.0}
        elif "table_6_applies" in aw:
            na_occ = "Residential"
            na_params["building_height_m"] = {"value": 9.0}
            na_params["basement_count"] = {"value": 0}

        res_na = evaluate_national_rules("TEST-NA", na_occ, na_params)
        f_na = next(f for f in res_na["findings"] if f["rule_id"] == rule["id"])
        assert f_na["status"] == "NOT_APPLICABLE", rule["id"]
        assert "Not applicable" in (f_na["remediation_note"] or f_na["location_label"]), rule["id"]


def test_all_national_rules_pass_fail_missing_and_not_applicable():
    """Every one of the 86 national rules must handle Pass, Fail, Missing input, and Not applicable."""
    for rule in _all_rules():
        _check_single_rule(rule)


def test_table_based_threshold_reads_from_json_file_and_flags_unverified(tmp_path):
    """Verify table-based rule reads threshold directly from its JSON file and tags unverified tables."""
    t_path = TABLES_DIR / "part_f_table_4_travel_distance.json"
    data = json.loads(t_path.read_text(encoding="utf-8"))
    # Copy to tmp_path and modify Residential unsprinklered travel distance to verify dynamic lookup
    tmp_tables = tmp_path / "tables"
    tmp_tables.mkdir()
    for f in TABLES_DIR.glob("*.json"):
        (tmp_tables / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")

    custom_t4 = json.loads((tmp_tables / "part_f_table_4_travel_distance.json").read_text(encoding="utf-8"))
    custom_t4["verified"] = False
    for row in custom_t4["rows"]:
        if row["occupancy_group"] == "A":
            row["type_1_2_unsprinklered_m"] = 28.0
    (tmp_tables / "part_f_table_4_travel_distance.json").write_text(json.dumps(custom_t4), encoding="utf-8")

    store = TableStore(tables_dir=tmp_tables)
    res = evaluate_national_rules(
        "TEST-TBL",
        "Residential",
        {"building_height_m": {"value": 9.0}, "max_travel_distance_m": {"value": 29.0}},
        tables=store,
    )
    f_td = next(f for f in res["findings"] if f["rule_id"] == "NBC_F_4_4_2_2_TRAVEL_DISTANCE")
    assert f_td["status"] == "FAIL"
    assert "28 m" in f_td["required_text"]
    assert f_td["table_unverified"] is True
    assert "[table value, unverified]" in f_td["required_text"]


def test_footprint_exit_door_detection_excludes_interior_and_courtyard_doors():
    B = lambda x0, x1, y0, y1: SimpleNamespace(xMin=x0, xMax=x1, yMin=y0, yMax=y1)
    slabs = [B(0.0, 20.0, 0.0, 12.0)]
    walls = [
        B(0.0, 20.0, 0.0, 0.3),
        B(0.0, 20.0, 11.7, 12.0),
        B(0.0, 0.3, 0.0, 12.0),
        B(19.7, 20.0, 0.0, 12.0),
        B(10.0, 10.3, 0.0, 12.0),
    ]
    grid = _build_gf_footprint_grid(walls, slabs)
    assert _door_opens_outside_footprint(B(4.5, 5.7, 0.0, 0.3), grid) is True
    assert _door_opens_outside_footprint(B(10.0, 10.3, 5.0, 6.2), grid) is False


def test_bim_geometry_helpers_and_formulas_catalog():
    B = lambda x0, x1, y0, y1: SimpleNamespace(xMin=x0, xMax=x1, yMin=y0, yMax=y1)

    # 1. Overlapping stairs merge into 1 core; separate stair stays separate
    stairs = [
        {"guid": "s1", "General_ElementID": "STAIR-A"},
        {"guid": "s2", "General_ElementID": "STAIR-A-2"},
        {"guid": "s3", "General_ElementID": "STAIR-B"},
    ]
    s_boxes = {
        "s1": B(0.0, 3.0, 0.0, 5.0),
        "s2": B(0.1, 3.1, 0.1, 5.1),
        "s3": B(20.0, 23.0, 0.0, 5.0),
    }
    cores = _group_overlapping_stairs(stairs, s_boxes)
    assert len(cores) == 2

    # 2. L-shaped corridor divided into rectangles yields ~1.5 m instead of 10 m outer bbox
    corr_zb = B(0.0, 10.0, 0.0, 10.0)
    inner_block_wall = B(1.5, 10.0, 1.5, 10.0)
    assert _corridor_rect_min_width(corr_zb, [inner_block_wall]) <= 1.8

    # 3. Wall-aware A* routes around interior wall through doorway
    walls = [
        B(0.0, 10.0, 0.0, 0.3),
        B(0.0, 10.0, 9.7, 10.0),
        B(0.0, 0.3, 0.0, 10.0),
        B(9.7, 10.0, 0.0, 10.0),
        B(5.0, 5.3, 0.0, 10.0),
    ]
    doors = [B(5.0, 5.3, 7.0, 8.0)]
    zones = [B(0.0, 10.0, 0.0, 10.0)]
    agrid = _story_astar_distance_grid(walls, doors, zones, [(9.0, 1.0)])
    d_walk = _query_astar_dist(agrid, 1.0, 1.0)
    assert d_walk is not None and d_walk > 12.0

    # 4. Formulas catalog covers auto BIM formulas + all 86 rules
    payload = build_formulas_payload()
    assert payload["total_auto_formulas"] >= 20
    assert payload["total_rules"] == 86
