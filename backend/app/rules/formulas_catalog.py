"""Plain-English architect explanations and exact formulas for every BIM calculation and NBCS 2026 rule."""

from __future__ import annotations

from typing import Any

from ..ingest.drawing_parser import CANONICAL_PARAMETERS
from .national_registry import load_national_rule_parts

BIM_FORMULA_DOCS: dict[str, dict[str, str]] = {
    "building_height_m": {
        "elements": "Walls, Slabs, Roofs (main connected building cluster)",
        "formula": "max(zMax) - max(0, min(zMin))",
        "architect_explanation": (
            "Finds the highest structural roof/wall/slab point inside the main building footprint "
            "(ignoring far-away legend or site boundary walls) and subtracts the ground datum (0.0 m)."
        ),
    },
    "floor_to_floor_height_m": {
        "elements": "Archicad Story Settings & Major Floor Slabs",
        "formula": "min(next_story_level - current_story_level) across habitable stories",
        "architect_explanation": (
            "Reads Archicad Story elevations (e.g. Ground Floor 0.0 m -> First Floor +3.3 m = 3.3 m) "
            "and takes the smallest floor-to-floor height between habitable stories."
        ),
    },
    "floor_count": {
        "elements": "Archicad Story Settings (above ground)",
        "formula": "count(stories where level >= -0.5m and not Roof/Terrace/Template)",
        "architect_explanation": (
            "Counts above-ground habitable stories from Archicad Story Settings, excluding Terrace/Roof "
            "levels, Basements, and Template/Drafting stories."
        ),
    },
    "basement_count": {
        "elements": "Archicad Story Settings (below ground)",
        "formula": "count(stories where level < -0.5m or name contains 'Basement')",
        "architect_explanation": (
            "Counts stories whose elevation is below -0.5 m (or explicitly named Basement), such as LEVEL -1 and LEVEL -2."
        ),
    },
    "basement_clear_height_m": {
        "elements": "Basement Story Elevations & Slabs",
        "formula": "(story_above_level - basement_level) - slab_thickness (0.20 m)",
        "architect_explanation": (
            "Takes the floor-to-floor height of each basement story and subtracts the structural slab "
            "thickness (0.20 m) to give clear ceiling height under the soffit."
        ),
    },
    "exit_count": {
        "elements": "Ground-Floor Doors, Tall Walls (> 2.0 m), Floor Slabs",
        "formula": "count(GF Doors >= 0.75m wide where Position='Exterior' OR door separates inside footprint from outside)",
        "architect_explanation": (
            "Seals ground-floor walls and doors on a 0.25 m grid and flood-fills from outside the plot. "
            "A ground-floor door (>= 0.75 m wide) counts as an outside exit only if it is marked Exterior "
            "or has building interior on one side and open exterior air on the opposite side."
        ),
    },
    "exit_door_min_width_m": {
        "elements": "Ground-Floor Exterior Exit Doors",
        "formula": "min(Door General_Width) across detected GF exterior exit doors",
        "architect_explanation": (
            "Finds the narrowest door width among all ground-floor doors identified as outside fire exits."
        ),
    },
    "exit_door_min_height_m": {
        "elements": "Ground-Floor Exterior Exit Doors",
        "formula": "min(Door General_Height or zMax - zMin) across detected GF exterior exit doors",
        "architect_explanation": (
            "Finds the lowest clear opening height among all ground-floor exterior exit doors."
        ),
    },
    "exit_passage_clear_height_m": {
        "elements": "Story Elevations & Structural Slabs",
        "formula": "floor_to_floor_height_m - median(slab_thickness in 0.08..0.45 m)",
        "architect_explanation": (
            "Subtracts the typical structural slab thickness from the floor-to-floor story height to "
            "estimate clear ceiling height in exit passageways."
        ),
    },
    "stair_count": {
        "elements": "Archicad Stair Elements",
        "formula": "count(connected components where 2D bbox overlap >= 30% OR centers <= 1.0 m OR same Element ID)",
        "architect_explanation": (
            "Groups stacked Stair elements across different floors that sit on top of each other (same "
            "(X, Y) shaft footprint or same ID) so one multi-storey staircase counts as 1 core, not 2-4."
        ),
    },
    "staircase_width_m": {
        "elements": "Archicad Stair Elements",
        "formula": "min(Stair Width property) across all non-template Stair flight segments",
        "architect_explanation": (
            "Reads the Stair Width built-in property from every modeled stair flight and reports the narrowest flight."
        ),
    },
    "corridor_width_m": {
        "elements": "Corridor/Passage Zones, Story Walls, 2D Text/Labels",
        "formula": "10th-percentile shortest walkable horizontal/vertical rectangle span inside Zone minus Walls",
        "architect_explanation": (
            "Splits each corridor Zone into walkable rectangles by subtracting intersecting story walls "
            "(so L-shaped or U-shaped corridors aren't over-measured by their outer box) and takes the "
            "narrowest rectangle width. Falls back to 2D Text labels (e.g. '1500 WIDE PASSAGE') if no Zones exist."
        ),
    },
    "max_travel_distance_m": {
        "elements": "Habitable Zones, Story Walls, Story Doors, Stairs & GF Exits",
        "formula": "max_room(max_corner(8-connected A* shortest path on 0.35 m grid routing through doors to nearest exit/stair))",
        "architect_explanation": (
            "Draws each floor on a 0.35 m grid with walls blocked and doors open, then measures the "
            "shortest walking path around walls and through doorways from all 4 corners of every room "
            "to the nearest stair or ground-floor outside exit. Reports the farthest corner of the farthest room."
        ),
    },
    "parking_max_stair_dist_m": {
        "elements": "Basement Zones, Basement Walls/Doors, Basement Stairs",
        "formula": "max_basement_zone(max_corner(A* shortest path to nearest basement stair))",
        "architect_explanation": (
            "Uses the same wall-aware walking path calculation specifically on basement levels to find "
            "the farthest corner distance to the nearest staircase reaching the basement."
        ),
    },
    "basement_exit_count": {
        "elements": "Stairs reaching below ground + Exterior Basement Doors",
        "formula": "count(Stairs with zMin < ground_z - 0.5) + count(Exterior Doors with zMin < ground_z - 0.5)",
        "architect_explanation": (
            "Counts every staircase whose 3D box descends into the basement levels plus any direct "
            "exterior exit doors located below ground level."
        ),
    },
    "basement_vent_area_pct": {
        "elements": "Basement Windows & Basement Floor Slabs/Zones",
        "formula": "(sum(basement_window_width * basement_window_height) / basement_floor_area) * 100",
        "architect_explanation": (
            "Sums the opening area of all windows/ventilators located on basement stories and divides "
            "by the basement floor area as a percentage."
        ),
    },
    "unilateral_daylight_depth_ratio": {
        "elements": "Habitable Zones & Overlapping Story Windows",
        "formula": "max(room_depth_perpendicular_to_window / (window_zMax - story_level))",
        "architect_explanation": (
            "For each room with windows on one wall, divides the room's depth perpendicular to that "
            "window wall by the window's head height above the finished floor."
        ),
    },
    "total_built_up_area_sqm": {
        "elements": "Habitable Zones (or Major Floor Slabs)",
        "formula": "sum(habitable Zone areas) or sum(above-ground Slab areas)",
        "architect_explanation": (
            "Sums the measured areas of all habitable Zones across above-ground stories (or major "
            "floor slabs if Zones are not modeled)."
        ),
    },
    "max_floor_area_sqm": {
        "elements": "Major Floor Slabs / Habitable Zones",
        "formula": "max(story slab area) across habitable stories",
        "architect_explanation": (
            "Finds the largest single floor plate area across above-ground stories."
        ),
    },
    "max_compartment_area_sqm": {
        "elements": "Major Floor Slabs / Habitable Zones",
        "formula": "max_floor_area_sqm (when no fire-wall compartment subdivision is modeled)",
        "architect_explanation": (
            "Uses the largest unsubdivided floor plate area as the fire compartment area unless "
            "entered separately."
        ),
    },
    "building_max_length_m": {
        "elements": "Main Connected Building Cluster",
        "formula": "max(cluster_xMax - cluster_xMin, cluster_yMax - cluster_yMin)",
        "architect_explanation": (
            "Measures the longest overall X or Y dimension of the connected building envelope to check "
            "expansion joint requirements."
        ),
    },
    "parapet_height_m": {
        "elements": "Terrace-Level Walls & Railings above top main slab",
        "formula": "median/min height (zMax - zMin) of perimeter Walls/Railings on top slab",
        "architect_explanation": (
            "Detects perimeter walls or railings sitting at the top habitable slab level and measures their height."
        ),
    },
    "habitable_room_area_sqm": {
        "elements": "Habitable Archicad Zones",
        "formula": "min(Zone Measured/Calculated Area >= 5.0 sqm, excluding baths/stores/corridors)",
        "architect_explanation": (
            "Finds the smallest habitable room (e.g. Bedroom, Living) excluding toilets, shafts, stores, and corridors."
        ),
    },
    "door_min_width_m": {
        "elements": "All Non-Template Archicad Doors",
        "formula": "min(Door General_Width)",
        "architect_explanation": "Finds the narrowest door opening across the entire building.",
    },
    "window_min_width_m": {
        "elements": "All Non-Template Archicad Windows",
        "formula": "min(Window General_Width)",
        "architect_explanation": "Finds the narrowest window opening across the entire building.",
    },
    "wc_count": {
        "elements": "Archicad Library Objects (WC / Toilet / Commode)",
        "formula": "count(Objects where LibraryPartName matches wc/water closet/toilet/commode)",
        "architect_explanation": "Counts every WC/toilet fixture placed in the Archicad model.",
    },
    "wash_basin_count": {
        "elements": "Archicad Library Objects (Basin / Sink / Wash)",
        "formula": "count(Objects where LibraryPartName matches basin/sink/wash)",
        "architect_explanation": "Counts every wash basin fixture placed in the Archicad model.",
    },
    "bath_shower_count": {
        "elements": "Archicad Library Objects (Shower / Bathtub)",
        "formula": "count(Objects where LibraryPartName matches shower/bathtub/bath tub)",
        "architect_explanation": "Counts every shower or bathtub fixture placed in the Archicad model.",
    },
    "low_glazing_count": {
        "elements": "Archicad Windows",
        "formula": "count(Windows where (window_zMin - story_level) < 1.50 m)",
        "architect_explanation": (
            "Counts windows whose sill sits less than 1.50 m above the floor (critical impact zone requiring safety glass)."
        ),
    },
}


def _rule_formula_text(rule: dict[str, Any]) -> str:
    comp = rule.get("comparator", ">=")
    param = rule.get("parameter", "")
    unit = rule.get("unit") or ""
    if rule.get("threshold") is not None:
        t = rule["threshold"]
        if isinstance(t, list) and len(t) == 2:
            return f"{t[0]} <= {param} <= {t[1]} {unit}".strip()
        return f"{param} {comp} {t} {unit}".strip()
    tl = rule.get("table_lookup") or {}
    mode = tl.get("mode") or "table"
    tfile = tl.get("table_file") or "SP 7 Table"
    return f"{param} {comp} lookup({mode} in {tfile}) {unit}".strip()


def build_formulas_payload() -> dict[str, Any]:
    """Return plain-English explanations and exact formulas for BIM parameters and all 86 NBCS 2026 rules."""
    bim_formulas: list[dict[str, Any]] = []
    for pdef in CANONICAL_PARAMETERS:
        key = pdef["key"]
        doc = BIM_FORMULA_DOCS.get(key)
        bim_formulas.append({
            "key": key,
            "label": pdef["label"],
            "unit": pdef.get("unit") or "",
            "category": pdef.get("category") or "General",
            "auto_extracted": doc is not None,
            "elements": doc["elements"] if doc else "Manual Architect / Specification Input",
            "formula": doc["formula"] if doc else f"User-entered value for {key}",
            "architect_explanation": (
                doc["architect_explanation"]
                if doc
                else "Not auto-calculated from 3D geometry (fire rating, MEP specification, or site data entered manually in New Check)."
            ),
        })

    rule_parts = load_national_rule_parts()
    rule_groups: list[dict[str, Any]] = []
    for part in rule_parts:
        rules_out = []
        for r in part.get("rules", []):
            rules_out.append({
                "id": r["id"],
                "clause": r.get("clause", ""),
                "page": r.get("page"),
                "title": r.get("title", ""),
                "parameter": r.get("parameter", ""),
                "formula": _rule_formula_text(r),
                "architect_explanation": r.get("fix_message") or r.get("source_text_snippet") or "",
                "applies_when": r.get("applies_when") or {},
            })
        rule_groups.append({
            "part": part.get("part", ""),
            "note": part.get("note", ""),
            "rule_count": len(rules_out),
            "rules": rules_out,
        })

    return {
        "bim_formulas": bim_formulas,
        "rule_groups": rule_groups,
        "total_bim_params": len(bim_formulas),
        "total_auto_formulas": sum(1 for b in bim_formulas if b["auto_extracted"]),
        "total_rules": sum(g["rule_count"] for g in rule_groups),
    }
