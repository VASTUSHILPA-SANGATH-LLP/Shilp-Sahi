"""Versioned NBCS 2026 (SP 7) National Rule Registry, Table Loader, BuildingProfile, and Deterministic Evaluator."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from pathlib import Path
from typing import Any
import uuid

from ..config import DATA_DIR

NATIONAL_RULES_DIR = DATA_DIR / "rules" / "national"
TABLES_DIR = DATA_DIR / "tables"

_OCC_GROUP_MAP = {
    "residential": "A",
    "educational": "B",
    "institutional": "C",
    "assembly": "D",
    "business": "E",
    "mercantile": "F",
    "industrial": "G",
    "storage": "H",
    "hazardous": "J",
}


def _to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return 1.0 if val else 0.0
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _param_entry(extracted_params: dict[str, Any], key: str) -> dict[str, Any]:
    raw = extracted_params.get(key)
    if isinstance(raw, dict):
        return raw
    if raw is None or raw == "":
        return {}
    return {"value": raw}


def _param_val(extracted_params: dict[str, Any], key: str) -> float | None:
    return _to_float(_param_entry(extracted_params, key).get("value"))


class TableStore:
    """Loads structured SP 7 JSON tables from data/tables/ with verification metadata."""

    def __init__(self, tables_dir: Path = TABLES_DIR):
        self.tables_dir = tables_dir
        self._cache: dict[str, dict[str, Any]] = {}

    def get(self, filename: str) -> dict[str, Any]:
        if filename not in self._cache:
            path = self.tables_dir / filename
            if not path.is_file():
                raise FileNotFoundError(f"SP 7 table file not found: {path}")
            self._cache[filename] = json.loads(path.read_text(encoding="utf-8"))
        return self._cache[filename]

    def reload(self) -> None:
        self._cache.clear()


_TABLE_STORE = TableStore()


def load_national_rule_parts(rules_dir: Path = NATIONAL_RULES_DIR) -> list[dict[str, Any]]:
    """Load all versioned Part A-F rule files from data/rules/national/."""
    parts: list[dict[str, Any]] = []
    if not rules_dir.is_dir():
        return parts
    for path in sorted(rules_dir.glob("part_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        parts.append(data)
    return parts


def load_all_national_rules(rules_dir: Path = NATIONAL_RULES_DIR) -> list[dict[str, Any]]:
    rules: list[dict[str, Any]] = []
    for part_doc in load_national_rule_parts(rules_dir):
        for r in part_doc.get("rules", []):
            rules.append(r)
    return rules


def get_national_coverage_summary(rules_dir: Path = NATIONAL_RULES_DIR) -> dict[str, Any]:
    parts = load_national_rule_parts(rules_dir)
    by_part: list[dict[str, Any]] = []
    totals = {"auto_model": 0, "architect_input": 0, "unmeasurable_geometry": 0, "not_checkable_process_or_material": 0, "active_rules": 0}
    for p in parts:
        cov = p.get("coverage_summary") or {}
        cnt = len(p.get("rules") or [])
        by_part.append({
            "part": p.get("part"),
            "version": p.get("version"),
            "active_rules": cnt,
            **cov,
        })
        totals["active_rules"] += cnt
        for k in ("auto_model", "architect_input", "unmeasurable_geometry", "not_checkable_process_or_material"):
            totals[k] += int(cov.get(k) or 0)
    return {"totals": totals, "by_part": by_part}


@dataclass
class BuildingProfile:
    """Normalized building profile derived once per compliance run."""

    occupancy: str
    occupancy_code: str
    height_m: float | None = None
    storeys: int | None = None
    basement_count: int = 0
    total_built_up_area_sqm: float | None = None
    max_floor_area_sqm: float | None = None
    male_population: int | None = None
    female_population: int | None = None
    population: int | None = None
    population_source: str = "missing"
    is_high_rise: bool = False
    is_sprinklered: bool = False
    stair_count: int = 0
    has_stairs: bool = False
    has_parapet_walls: bool = False
    has_low_glazing: bool = False
    has_escalator: bool = False
    has_external_stair: bool = False
    has_exit_ramp: bool = False
    requires_two_exits: bool = False
    requires_fire_water_tank: bool = False
    table_6_applies: bool = False
    has_rooms: bool = True
    has_wide_room_7m: bool = False
    has_mech_parking: bool = False
    has_oht: bool = True
    has_ugt: bool = False
    has_substation: bool = False
    has_turnstiles: bool = False
    has_spiral_stair: bool = False
    has_utility_room: bool = False
    has_commercial_kitchen: bool = False
    has_false_ceiling_over_800mm: bool = False
    has_atrium: bool = False
    has_ev_parking: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "occupancy": self.occupancy,
            "occupancy_code": self.occupancy_code,
            "height_m": self.height_m,
            "storeys": self.storeys,
            "basement_count": self.basement_count,
            "total_built_up_area_sqm": self.total_built_up_area_sqm,
            "max_floor_area_sqm": self.max_floor_area_sqm,
            "male_population": self.male_population,
            "female_population": self.female_population,
            "population": self.population,
            "population_source": self.population_source,
            "is_high_rise": self.is_high_rise,
            "is_sprinklered": self.is_sprinklered,
            "stair_count": self.stair_count,
            "has_stairs": self.has_stairs,
            "has_parapet_walls": self.has_parapet_walls,
            "has_low_glazing": self.has_low_glazing,
            "has_escalator": self.has_escalator,
            "has_external_stair": self.has_external_stair,
            "has_exit_ramp": self.has_exit_ramp,
            "requires_two_exits": self.requires_two_exits,
            "requires_fire_water_tank": self.requires_fire_water_tank,
            "table_6_applies": self.table_6_applies,
        }


def build_building_profile(
    occupancy_group: str,
    extracted_params: dict[str, Any],
    tables: TableStore = _TABLE_STORE,
) -> BuildingProfile:
    occ_clean = (occupancy_group or "Residential").strip()
    if occ_clean.lower().startswith("not sure"):
        occ_clean = "Residential"
    occ_code = _OCC_GROUP_MAP.get(occ_clean.lower(), "A")

    height_m = _param_val(extracted_params, "building_height_m")
    storeys_f = _param_val(extracted_params, "floor_count")
    storeys = int(round(storeys_f)) if storeys_f is not None else None
    basements_f = _param_val(extracted_params, "basement_count")
    basement_count = int(round(basements_f)) if basements_f is not None else 0

    bua = _param_val(extracted_params, "total_built_up_area_sqm")
    max_floor = _param_val(extracted_params, "max_floor_area_sqm")
    stair_f = _param_val(extracted_params, "stair_count")
    stair_count = int(round(stair_f)) if stair_f is not None else 0

    male_f = _param_val(extracted_params, "male_population")
    female_f = _param_val(extracted_params, "female_population")
    male_pop = int(round(male_f)) if male_f is not None else None
    female_pop = int(round(female_f)) if female_f is not None else None

    population: int | None = None
    pop_source = "missing"
    if male_pop is not None or female_pop is not None:
        m = male_pop or 0
        f = female_pop or 0
        if (m + f) > 0:
            population = m + f
            male_pop = m
            female_pop = f
            pop_source = "architect_input"
    if population is None and bua is not None and bua > 0:
        t2 = tables.get("part_f_table_2_occupant_load.json")
        factor = 12.5
        for row in t2.get("rows", []):
            if row.get("occupancy_group") == occ_code:
                factor = float(row.get("net_m2_per_person") or row.get("gross_m2_per_person") or 12.5)
                break
        population = max(1, math.ceil(bua / factor))
        male_pop = math.ceil(population / 2.0)
        female_pop = population - male_pop
        pop_source = f"Table 2 ({factor} m2/person)"

    is_high_rise = bool(height_m is not None and height_m > 15.0)
    is_sprinklered = (_param_val(extracted_params, "is_sprinklered") or 0.0) >= 1.0
    has_parapet = (
        _param_val(extracted_params, "parapet_min_thickness_m") is not None
        or _param_val(extracted_params, "parapet_max_height_m") is not None
    )
    has_low_glazing = (_param_val(extracted_params, "low_glazing_count") or 0.0) > 0.0
    has_escalator = (_param_val(extracted_params, "has_escalator") or 0.0) >= 1.0
    has_external_stair = (_param_val(extracted_params, "has_external_stair") or 0.0) >= 1.0
    has_exit_ramp = (_param_val(extracted_params, "has_exit_ramp") or 0.0) >= 1.0

    requires_two_exits = bool(
        is_high_rise
        or occ_clean.lower() == "business"
        or (max_floor is not None and max_floor >= 500.0)
    )
    requires_fire_water_tank = bool(
        is_high_rise or (max_floor is not None and max_floor > 500.0)
    )
    table_6_applies = bool(
        basement_count > 0
        or is_high_rise
        or occ_clean.lower() in ("institutional", "mercantile", "assembly", "business", "industrial", "storage")
    )

    return BuildingProfile(
        occupancy=occ_clean,
        occupancy_code=occ_code,
        height_m=height_m,
        storeys=storeys,
        basement_count=basement_count,
        total_built_up_area_sqm=bua,
        max_floor_area_sqm=max_floor,
        male_population=male_pop,
        female_population=female_pop,
        population=population,
        population_source=pop_source,
        is_high_rise=is_high_rise,
        is_sprinklered=is_sprinklered,
        stair_count=stair_count,
        has_stairs=stair_count > 0,
        has_parapet_walls=has_parapet,
        has_low_glazing=has_low_glazing,
        has_escalator=has_escalator,
        has_external_stair=has_external_stair,
        has_exit_ramp=has_exit_ramp,
        requires_two_exits=requires_two_exits,
        requires_fire_water_tank=requires_fire_water_tank,
        table_6_applies=table_6_applies,
        has_rooms=(_param_val(extracted_params, "has_rooms") if _param_val(extracted_params, "has_rooms") is not None else 1.0) >= 1.0,
        has_wide_room_7m=(_param_val(extracted_params, "has_wide_room_7m") or 0.0) >= 1.0,
        has_mech_parking=(_param_val(extracted_params, "has_mech_parking") or 0.0) >= 1.0,
        has_oht=(_param_val(extracted_params, "has_oht") if _param_val(extracted_params, "has_oht") is not None else 1.0) >= 1.0,
        has_ugt=(_param_val(extracted_params, "has_ugt") or 0.0) >= 1.0 or (basement_count > 0) or is_high_rise,
        has_substation=(_param_val(extracted_params, "has_substation") or 0.0) >= 1.0,
        has_turnstiles=(_param_val(extracted_params, "has_turnstiles") or 0.0) >= 1.0,
        has_spiral_stair=(_param_val(extracted_params, "has_spiral_stair") or 0.0) >= 1.0,
        has_utility_room=(_param_val(extracted_params, "has_utility_room") or 0.0) >= 1.0 or is_high_rise,
        has_commercial_kitchen=(_param_val(extracted_params, "has_commercial_kitchen") or 0.0) >= 1.0,
        has_false_ceiling_over_800mm=(_param_val(extracted_params, "has_false_ceiling_over_800mm") or 0.0) >= 1.0,
        has_atrium=(_param_val(extracted_params, "has_atrium") or 0.0) >= 1.0,
        has_ev_parking=(_param_val(extracted_params, "has_ev_parking") or 0.0) >= 1.0,
    )


def check_applicability(applies_when: dict[str, Any], profile: BuildingProfile) -> tuple[bool, str]:
    """Return (is_applicable, reason_if_not_applicable)."""
    if not applies_when:
        return True, ""

    if "occupancies" in applies_when:
        allowed = [x.lower() for x in applies_when["occupancies"]]
        if profile.occupancy.lower() not in allowed:
            return False, f"Not applicable: occupancy is {profile.occupancy} (applies to {', '.join(applies_when['occupancies'])})."

    if "occupancies_not" in applies_when:
        excluded = [x.lower() for x in applies_when["occupancies_not"]]
        if profile.occupancy.lower() in excluded:
            return False, f"Not applicable: excluded for {profile.occupancy} occupancy."

    if "min_height_gt_m" in applies_when:
        lim = float(applies_when["min_height_gt_m"])
        if profile.height_m is None or profile.height_m <= lim:
            h_txt = f"{profile.height_m:g} m" if profile.height_m is not None else "unknown"
            return False, f"Not applicable: building height ({h_txt}) does not exceed {lim:g} m."

    if "max_height_m" in applies_when:
        lim = float(applies_when["max_height_m"])
        if profile.height_m is not None and profile.height_m > lim:
            return False, f"Not applicable: building height ({profile.height_m:g} m) exceeds {lim:g} m."

    if "min_storeys" in applies_when:
        lim = int(applies_when["min_storeys"])
        if profile.storeys is None or profile.storeys < lim:
            s_txt = str(profile.storeys) if profile.storeys is not None else "unknown"
            return False, f"Not applicable: storeys ({s_txt}) < {lim}."

    if "min_storeys_gt" in applies_when:
        lim = int(applies_when["min_storeys_gt"])
        if profile.storeys is None or profile.storeys <= lim:
            s_txt = str(profile.storeys) if profile.storeys is not None else "unknown"
            return False, f"Not applicable: storeys ({s_txt}) <= {lim}."

    if "max_storeys" in applies_when:
        lim = int(applies_when["max_storeys"])
        if profile.storeys is not None and profile.storeys > lim:
            return False, f"Not applicable: storeys ({profile.storeys}) > {lim}."

    if "min_basements" in applies_when:
        lim = int(applies_when["min_basements"])
        if profile.basement_count < lim:
            return False, f"Not applicable: model has {profile.basement_count} basement(s)."

    for flag, label in (
        ("has_stairs", "no staircases modeled"),
        ("has_parapet_walls", "no masonry parapet walls modeled"),
        ("has_low_glazing", "no glazing below 1.5 m sill height"),
        ("has_escalator", "no escalators or moving walks"),
        ("has_external_stair", "no external fire staircase"),
        ("has_exit_ramp", "no exit ramp"),
        ("requires_two_exits", "low-rise small floor plate (< 500 sqm)"),
        ("table_6_applies", "low-rise Residential/Educational without basement"),
        ("requires_fire_water_tank", "low-rise <= 15 m and floor area <= 500 sqm"),
        ("has_rooms", "no habitable rooms"),
        ("has_wide_room_7m", "no rooms >= 7.0 m wide"),
        ("has_mech_parking", "no mechanical/automated parking"),
        ("has_oht", "no overhead water tank"),
        ("has_ugt", "no underground water tank"),
        ("has_substation", "no oil-filled substation"),
        ("has_turnstiles", "no turnstiles / one-way access gates"),
        ("has_spiral_stair", "no spiral staircase"),
        ("has_utility_room", "no critical utility room (UPS/server/electrical)"),
        ("has_commercial_kitchen", "no live-cooking commercial kitchen"),
        ("has_false_ceiling_over_800mm", "no false ceiling void > 800 mm"),
        ("has_atrium", "no open atrium"),
        ("has_ev_parking", "no EV parking in basement"),
    ):
        if flag in applies_when:
            want = bool(applies_when[flag])
            actual = bool(getattr(profile, flag))
            if actual != want:
                return False, f"Not applicable: {label}."

    if applies_when.get("min_male_pop_for_urinal"):
        if profile.occupancy.lower() == "business" and (profile.male_population or 0) <= 6:
            return False, "Not applicable: Table 1 requires 0 urinals for <= 6 males."

    return True, ""


def resolve_threshold(
    rule: dict[str, Any],
    profile: BuildingProfile,
    extracted_params: dict[str, Any],
    tables: TableStore = _TABLE_STORE,
) -> tuple[float | list[float] | None, str, bool, str | None]:
    """
    Resolve rule threshold from static value or SP 7 table JSON.
    Returns: (threshold, required_display_text, is_table_unverified, missing_dependency_msg)
    """
    op = rule["comparator"]
    unit = rule.get("unit") or ""

    if "threshold" in rule and rule["threshold"] is not None:
        t = rule["threshold"]
        if isinstance(t, list) and len(t) == 2:
            return t, f"{t[0]:g} - {t[1]:g} {unit}".strip(), False, None
        if unit == "bool":
            return float(t), "Yes (Required)" if float(t) == 1.0 else "No", False, None
        return float(t), f"{op} {float(t):g} {unit}".strip(), False, None

    tl = rule.get("table_lookup") or {}
    mode = tl.get("mode")
    t_file = tl.get("table_file")
    unverified = False
    if t_file:
        t_data = tables.get(t_file)
        unverified = not bool(t_data.get("verified", False))
    else:
        t_data = {}

    if mode == "dead_end_corridor_m":
        lim = 6.0 if profile.occupancy_code in ("B", "C", "D") else 15.0
        return lim, f"<= {lim:g} m ({profile.occupancy})", False, None

    if mode == "stair_min_width_by_occupancy_m":
        lim_map = {"A": 1.25, "B": 1.50, "C": 2.00, "D": 2.00, "E": 1.50, "F": 1.50, "G": 1.50, "H": 1.50}
        lim = lim_map.get(profile.occupancy_code, 1.50)
        return lim, f">= {lim:g} m ({profile.occupancy})", False, None

    if mode == "max_travel_distance_m":
        for row in t_data.get("rows", []):
            if row.get("occupancy_group") == profile.occupancy_code:
                col = "type_1_2_sprinklered_m" if profile.is_sprinklered else "type_1_2_unsprinklered_m"
                lim = float(row[col])
                spr = "Sprinklered" if profile.is_sprinklered else "Unsprinklered"
                return lim, f"<= {lim:g} m (Table 4, {spr})", unverified, None
        return 30.0, "<= 30 m (Table 4)", unverified, None

    if mode == "common_path_m":
        for row in t_data.get("rows", []):
            if row.get("occupancy_group") == profile.occupancy_code:
                col = "type_1_2_sprinklered_m" if profile.is_sprinklered else "type_1_2_unsprinklered_m"
                lim = round(0.5 * float(row[col]), 2)
                if profile.occupancy_code in ("C", "D", "F"):
                    lim = min(lim, 30.0)
                return lim, f"<= {lim:g} m (50% of Table 4)", unverified, None
        return 15.0, "<= 15 m", unverified, None

    if mode == "corridor_capacity_width_m":
        min_floor = float(tl.get("min_floor_m") or 1.0)
        if profile.population is None:
            return min_floor, f">= {min_floor:g} m (min exit width; add population for Table 3)", unverified, None
        mm_per_person = 6.5
        for row in t_data.get("rows", []):
            if row.get("occupancy_group") == profile.occupancy_code:
                mm_per_person = float(row["level_and_ramps_mm_per_person"])
                break
        floor_pop = math.ceil(profile.population / max(1, profile.storeys or 1))
        cap_m = round((floor_pop * mm_per_person) / 1000.0, 2)
        lim = max(min_floor, cap_m)
        return lim, f">= {lim:g} m (Table 3: {mm_per_person:g} mm/p for {floor_pop} p/floor)", unverified, None

    if mode == "per_stair_capacity_width_m":
        if profile.population is None:
            return None, "Table 3 stair capacity", unverified, "Missing male_population / female_population (or floor area) for Table 3 stair capacity."
        mm_per_person = 10.0
        for row in t_data.get("rows", []):
            if row.get("occupancy_group") == profile.occupancy_code:
                mm_per_person = float(row["stairways_mm_per_person"])
                break
        floor_pop = math.ceil(profile.population / max(1, profile.storeys or 1))
        total_req_m = (floor_pop * mm_per_person) / 1000.0
        per_stair = round(total_req_m / max(1, profile.stair_count), 2)
        return per_stair, f">= {per_stair:g} m/stair ({floor_pop} p/floor @ {mm_per_person:g} mm/p across {max(1, profile.stair_count)} stair(s))", unverified, None

    if mode == "max_compartment_area_sqm":
        col = "max_area_sprinklered_m2" if profile.is_sprinklered else "max_area_unsprinklered_m2"
        cat_map = {
            "C": "Hospitals",
            "F": "Mercantile",
            "D": "Assembly",
            "E": "Business",
            "G": "Industrial",
            "H": "Warehouses",
        }
        wanted = cat_map.get(profile.occupancy_code, "Basements other than" if profile.basement_count > 0 else "Business")
        for row in t_data.get("rows", []):
            if wanted.lower() in row["building_category"].lower():
                raw_v = row.get(col)
                if isinstance(raw_v, (int, float)):
                    return float(raw_v), f"<= {float(raw_v):g} sqm (Table 6)", unverified, None
        return 750.0, "<= 750 sqm (Table 6 unsprinklered)", unverified, None

    if mode == "refuge_area_sqm":
        if profile.population is None:
            return 15.0, ">= 15 sqm (D-4.2 min)", unverified, None
        two_floor_pop = math.ceil((profile.population / max(1, profile.storeys or 1)) * 2.0)
        wc_spaces = math.ceil(two_floor_pop / 200.0)
        req_sqm = round(max(15.0, two_floor_pop * 0.3 + wc_spaces * 0.9), 2)
        return req_sqm, f">= {req_sqm:g} sqm (D-4.2 for {two_floor_pop} occupants on 2 floors)", unverified, None

    if mode == "atrium_acph":
        lim = 6.0 if profile.occupancy_code == "E" else 8.0
        return lim, f">= {lim:g} ACPH ({profile.occupancy}, Annex E-1(e))", False, None

    if mode == "fire_water_tank_litres":
        # Determine protection level across Tables 7A-7J, then compute base flow * duration from 7K/7M
        level = "CL-3" if (profile.height_m or 0) > 24.0 else "HL-2"
        if profile.occupancy_code != "A":
            t7_all = tables.get("part_f_table_7b_to_7j_firefighting.json")
            unverified = unverified or (not bool(t7_all.get("verified", False)))
            matches = [r["protection_level"] for r in t7_all.get("rows", []) if r.get("occupancy_group") == profile.occupancy_code]
            if matches:
                level = matches[-1] if (profile.height_m or 0) > 24.0 or (profile.max_floor_area_sqm or 0) > 1000.0 else matches[0]
        for row in t_data.get("rows", []):
            if row.get("level") == level:
                dur = float(row["duration_min_range"][0])
                flow = float(row["hose_flow_lpm"]) * float(row["hose_streams"])
                spr_area = float(row.get("sprinkler_area_m2") or 0)
                spr_dens = float(row.get("sprinkler_density_mm_min") or 0)
                litres = round((flow + spr_area * spr_dens) * dur)
                return litres, f">= {litres:,.0f} L ({level}, {int(dur)} min, Table 7K/7M)", unverified, None
        return 50000.0, ">= 50,000 L", unverified, None

    if mode == "domestic_water_2day_litres":
        if profile.population is None:
            return None, "Table 1 x 2 days", unverified, "Missing male_population / female_population (or built-up area) for Table 1 water demand."
        occ_key_map = {"B": "Schools/Educational (without boarding)", "C": "Hospital (<= 100 beds)", "E": "Offices", "F": "Shopping and retail (mall) - Staff", "D": "Restaurants"}
        target_name = occ_key_map.get(profile.occupancy_code, "Offices")
        l_per_day = 45.0
        for row in t_data.get("rows", []):
            if target_name.lower() in row["building_type"].lower():
                l_per_day = float(row["total_l_per_day"])
                break
        req_l = round(profile.population * l_per_day * 2.0)
        return req_l, f">= {req_l:,.0f} L (2 days @ {l_per_day:g} L/head/day, Table 1)", unverified, None

    if mode in ("sanitary_wc_count", "sanitary_urinal_count", "sanitary_wash_basin_count", "sanitary_cleaners_sink_count"):
        if mode == "sanitary_cleaners_sink_count":
            req = max(1, profile.storeys or 1)
            return float(req), f">= {req} (1 per floor, Table 1-15)", unverified, None
        if profile.male_population is None or profile.female_population is None:
            return None, "Part E Table 1-15", unverified, "Missing male_population and female_population (or built-up area)."
        m_pop = profile.male_population
        f_pop = profile.female_population
        row = next((r for r in t_data.get("rows", []) if r.get("occupancy_group", "").lower() == profile.occupancy.lower()), None)
        if not row:
            row = next((r for r in t_data.get("rows", []) if r.get("occupancy_group") == "Business"), None)
        if mode == "sanitary_wc_count":
            m_wc = math.ceil(m_pop / float(row["male_persons_per_wc"])) if m_pop > 0 else 0
            f_wc = math.ceil(f_pop / float(row["female_persons_per_wc"])) if f_pop > 0 else 0
            req = max(1, m_wc + f_wc)
            return float(req), f">= {req} ({m_wc}M + {f_wc}F, {row['table_ref']})", unverified, None
        if mode == "sanitary_urinal_count":
            exempt = int(row.get("male_urinal_exempt_up_to") or 0)
            req = 0 if m_pop <= exempt else math.ceil(m_pop / float(row["male_persons_per_urinal"]))
            return float(req), f">= {req} ({m_pop}M, {row['table_ref']})", unverified, None
        if mode == "sanitary_wash_basin_count":
            total_p = m_pop + f_pop
            req = max(1, math.ceil(total_p / float(row["persons_per_wash_basin"])))
            return float(req), f">= {req} ({total_p} persons, {row['table_ref']})", unverified, None

    return None, "Threshold missing", unverified, "Rule threshold could not be resolved."


def _compare(val: float, comparator: str, threshold: float | list[float]) -> bool:
    eps = 1e-6
    if comparator == ">=":
        return val + eps >= float(threshold)
    if comparator == "<=":
        return val - eps <= float(threshold)
    if comparator == "==":
        return abs(val - float(threshold)) <= 1e-4
    if comparator == "between" and isinstance(threshold, (list, tuple)) and len(threshold) == 2:
        return (float(threshold[0]) - eps) <= val <= (float(threshold[1]) + eps)
    return False


def evaluate_national_rules(
    run_id: str,
    occupancy_group: str,
    extracted_params: dict[str, Any],
    rules_dir: Path = NATIONAL_RULES_DIR,
    tables: TableStore = _TABLE_STORE,
) -> dict[str, Any]:
    """Evaluate all NBCS 2026 national rules automatically using BuildingProfile."""
    profile = build_building_profile(occupancy_group, extracted_params, tables=tables)
    rules = load_all_national_rules(rules_dir)

    findings: list[dict[str, Any]] = []
    counts = {"PASS": 0, "FAIL": 0, "REVIEW_REQUIRED": 0, "INSUFFICIENT_DATA": 0, "NOT_APPLICABLE": 0}
    issue_seq = 0

    for rule in rules:
        param_key = rule["parameter"]
        pdata = _param_entry(extracted_params, param_key)
        raw_val = pdata.get("value")
        meas_num = _to_float(raw_val)
        unit = rule.get("unit") or ""

        applicable, na_reason = check_applicability(rule.get("applies_when") or {}, profile)
        threshold, req_text, is_table_unverified, missing_dep = (
            resolve_threshold(rule, profile, extracted_params, tables=tables)
            if applicable
            else (None, "", False, None)
        )

        missing_reason: str | None = None
        if not applicable:
            status = "NOT_APPLICABLE"
            issue_code = None
            note = na_reason
            meas_num = None
        elif missing_dep is not None:
            status = "INSUFFICIENT_DATA"
            missing_reason = "NEEDS_INPUT"
            issue_code = None
            note = missing_dep
        elif meas_num is None or threshold is None:
            status = "INSUFFICIENT_DATA"
            missing_reason = "NEEDS_INPUT" if rule.get("data_source") == "input" else "NOT_DRAWN"
            issue_code = None
            note = rule.get("missing_data_message") or f"Missing {param_key}."
        else:
            passed = _compare(meas_num, rule["comparator"], threshold)
            if passed:
                status = "PASS"
                issue_code = None
                note = rule.get("source_text_snippet") or ""
            else:
                status = "FAIL"
                issue_seq += 1
                issue_code = f"ISS-{issue_seq:03d}"
                note = rule.get("fix_message") or ""

        bbox = pdata.get("bbox") or pdata.get("element_box")
        bbox_out = dict(bbox) if isinstance(bbox, dict) else ({} if pdata.get("items") else None)
        raw_cands = []
        if isinstance(bbox_out, dict):
            raw_cands = bbox_out.pop("candidates", None) or pdata.get("items") or []
        location_label = pdata.get("location_label") or ""
        if isinstance(bbox_out, dict) and isinstance(raw_cands, list) and raw_cands:
            is_count = param_key.endswith("_count") or unit == "count"
            diag_items: list[dict[str, Any]] = []
            failing_guids: list[str] = []
            failing_eids: list[str] = []
            for c in raw_cands:
                if not isinstance(c, dict):
                    continue
                ic = {
                    "guid": str(c.get("guid") or ""),
                    "eid": str(c.get("eid") or ""),
                    "story": str(c.get("story") or ""),
                    "val": c.get("val"),
                    "unit": str(c.get("unit") or unit),
                    "detail": str(c.get("detail") or ""),
                    "origin": str(c.get("origin") or "bim"),
                }
                if not is_count and threshold is not None and ic["val"] is not None:
                    cv = _to_float(ic["val"])
                    if cv is not None:
                        ok = _compare(cv, rule["comparator"], threshold)
                        ic["status"] = "PASS" if ok else "FAIL"
                        if not ok and ic["guid"] and ic["guid"] not in failing_guids:
                            failing_guids.append(ic["guid"])
                            if ic["eid"]:
                                failing_eids.append(ic["eid"])
                    else:
                        ic["status"] = "INFO"
                else:
                    ic["status"] = "INFO"
                diag_items.append(ic)
            diag_items.sort(key=lambda x: (0 if x.get("status") == "FAIL" else (1 if x.get("status") == "PASS" else 2)))
            bbox_out["items"] = diag_items[:250]
            all_guids = list(dict.fromkeys(it["guid"] for it in diag_items if it.get("guid")))
            if all_guids:
                bbox_out["all_guids"] = all_guids
            if failing_guids:
                bbox_out["failing_guids"] = failing_guids
                bbox_out["failing_eids"] = failing_eids
        if is_table_unverified:
            bbox_out = bbox_out if isinstance(bbox_out, dict) else {}
            bbox_out["table_unverified"] = True

        counts[status] += 1
        findings.append({
            "id": f"FND-{uuid.uuid4().hex[:10].upper()}",
            "run_id": run_id,
            "issue_code": issue_code,
            "rule_id": rule["id"],
            "pack_name": "National - NBC 2026 (SP 7)",
            "rule_code": f"{rule['part']} {rule['clause']}",
            "rule_title": rule["title"],
            "severity": rule.get("severity") or "Major",
            "status": status,
            "missing_reason": missing_reason,
            "clause_id": rule["clause"],
            "source_page": rule["page"],
            "measured_value": meas_num,
            "required_text": f"{req_text} [table value, unverified]" if is_table_unverified and req_text else req_text,
            "unit": unit,
            "page_number": int(pdata.get("page_number") or 1),
            "bbox_json": json.dumps(bbox_out) if bbox_out else None,
            "location_label": location_label or (na_reason if status == "NOT_APPLICABLE" else ""),
            "remediation_note": note,
            "reviewer_signoff_note": None,
            "part": rule["part"],
            "input_group": rule.get("input_group") or "General",
            "parameter": param_key,
            "data_source": rule.get("data_source") or "input",
            "table_unverified": is_table_unverified,
        })

    return {
        "building_profile": profile.to_dict(),
        "findings": findings,
        "summary_counts": counts,
        "total_rules_evaluated": len(findings),
        "issues_flagged": issue_seq,
        "coverage_summary": get_national_coverage_summary(rules_dir),
    }


def get_grouped_architect_inputs(occupancy_group: str, extracted_params: dict[str, Any]) -> list[dict[str, Any]]:
    """Return applicable grouped architect input definitions for the Review step."""
    profile = build_building_profile(occupancy_group, extracted_params)
    rules = load_all_national_rules()
    groups: dict[str, dict[str, Any]] = {}

    for r in rules:
        if r.get("data_source") != "input":
            continue
        ok, _ = check_applicability(r.get("applies_when") or {}, profile)
        if not ok:
            continue
        gname = r.get("input_group") or "General"
        if gname not in groups:
            groups[gname] = {"group": gname, "fields": {}}
        pkey = r["parameter"]
        if pkey not in groups[gname]["fields"]:
            groups[gname]["fields"][pkey] = {
                "parameter": pkey,
                "label": r["title"],
                "unit": r.get("unit") or "",
                "clauses": [f"{r['part']} {r['clause']} (p. {r['page']})"],
            }
        else:
            cl = f"{r['part']} {r['clause']} (p. {r['page']})"
            if cl not in groups[gname]["fields"][pkey]["clauses"]:
                groups[gname]["fields"][pkey]["clauses"].append(cl)

    return [
        {"group": g["group"], "fields": list(g["fields"].values())}
        for g in groups.values()
    ]
