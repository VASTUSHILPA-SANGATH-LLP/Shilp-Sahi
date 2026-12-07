"""Multi-sheet architectural drawing parser with CAD/PDF aggregation and 5-priority extraction."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any

import ezdxf
import fitz
import httpx

from ..db.database import db_session
from ..parsers.dxf_parser import find_oda_converter

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

CANONICAL_PARAMETERS: list[dict[str, str]] = [
    # Internal Layout Checklist
    {"key": "stair_count", "label": "Number of Stairs", "unit": "count", "category": "Internal Layout"},
    {"key": "staircase_width_m", "label": "Staircase Clear Width", "unit": "m", "category": "Internal Layout"},
    {"key": "stair_landing_width_m", "label": "Staircase Landing Width", "unit": "m", "category": "Internal Layout"},
    {"key": "corridor_width_m", "label": "Corridor Clear Width", "unit": "m", "category": "Internal Layout"},
    {"key": "window_count", "label": "Number of Window Openings", "unit": "count", "category": "Internal Layout"},
    {"key": "window_min_width_m", "label": "Minimum Window Width", "unit": "m", "category": "Internal Layout"},
    {"key": "door_min_width_m", "label": "Minimum Door Clear Width", "unit": "m", "category": "Internal Layout"},
    {"key": "exit_count", "label": "Number of Exits", "unit": "count", "category": "Internal Layout"},
    {"key": "fire_door_count", "label": "Number of Fire Doors", "unit": "count", "category": "Internal Layout"},
    {"key": "wc_count", "label": "Water Closet (WC) Count", "unit": "count", "category": "Sanitary & Services"},
    {"key": "urinal_count", "label": "Urinal Count", "unit": "count", "category": "Sanitary & Services"},
    {"key": "wash_basin_count", "label": "Wash Basin Count", "unit": "count", "category": "Sanitary & Services"},
    {"key": "drinking_water_count", "label": "Drinking Water Points", "unit": "count", "category": "Sanitary & Services"},
    {"key": "expansion_joint_count", "label": "Number of Expansion Joints", "unit": "count", "category": "Internal Layout"},
    {"key": "lift_count", "label": "Number of Lifts", "unit": "count", "category": "Internal Layout"},
    {"key": "service_duct_min_width_m", "label": "Service Duct Min Size", "unit": "m", "category": "Sanitary & Services"},
    {"key": "waiting_chair_count", "label": "Number of Waiting Chairs", "unit": "count", "category": "Internal Layout"},
    {"key": "floor_count", "label": "Number of Floors / Storeys", "unit": "count", "category": "Building Geometry"},
    {"key": "building_height_m", "label": "Building Height", "unit": "m", "category": "Building Geometry"},
    {"key": "floor_to_floor_height_m", "label": "Floor-to-Floor Height", "unit": "m", "category": "Building Geometry"},
    {"key": "parapet_height_m", "label": "Parapet Height", "unit": "m", "category": "Building Geometry"},
    {"key": "max_travel_distance_m", "label": "Max Travel Distance", "unit": "m", "category": "Internal Layout"},
    {"key": "habitable_room_area_sqm", "label": "Min Habitable Room Area", "unit": "sqm", "category": "Internal Layout"},
    # Population & Consultant Inputs
    {"key": "male_population", "label": "Male Population (Design)", "unit": "count", "category": "Population"},
    {"key": "female_population", "label": "Female Population (Design)", "unit": "count", "category": "Population"},
    {"key": "fire_water_tank_litres", "label": "Fire Water Tank Capacity", "unit": "litres", "category": "Sanitary & Services"},
    {"key": "domestic_water_tank_litres", "label": "Domestic Water Tank Capacity", "unit": "litres", "category": "Sanitary & Services"},
    # External Masterplan Checklist
    {"key": "access_road_width_m", "label": "Width of Road", "unit": "m", "category": "External Masterplan"},
    {"key": "road_turning_radius_m", "label": "Turning Radius of Road", "unit": "m", "category": "External Masterplan"},
    {"key": "parking_ecs_total", "label": "Total Parking Provided", "unit": "count", "category": "External Masterplan"},
    {"key": "car_parking_count", "label": "Car Parking Spaces", "unit": "count", "category": "External Masterplan"},
    {"key": "two_wheeler_parking_count", "label": "Two-Wheeler Parking Spaces", "unit": "count", "category": "External Masterplan"},
    {"key": "far_ratio", "label": "FAR (Floor Area Ratio)", "unit": "ratio", "category": "External Masterplan"},
    {"key": "plot_area_sqm", "label": "Plot Area", "unit": "sqm", "category": "External Masterplan"},
    {"key": "dense_landscape_area_sqm", "label": "Area of Dense Landscape", "unit": "sqm", "category": "External Masterplan"},
    {"key": "percolation_pit_count", "label": "Number of Percolating Wells", "unit": "count", "category": "External Masterplan"},
    {"key": "fire_truck_clearance_m", "label": "Fire Truck Movement Clearance", "unit": "m", "category": "External Masterplan"},
    {"key": "inter_building_distance_m", "label": "Distance Between Two Buildings", "unit": "m", "category": "External Masterplan"},
    {"key": "buffer_setback_m", "label": "Perimeter Buffer / Setback", "unit": "m", "category": "External Masterplan"},
    {"key": "front_setback_m", "label": "Front Setback", "unit": "m", "category": "External Masterplan"},
    # NBCS 2026 (SP 7) Extended Model & Feature-Grouped Parameters
    {"key": "exit_door_min_width_m", "label": "Exit Doorway Min Clear Width", "unit": "m", "category": "Egress & Exits"},
    {"key": "exit_door_min_height_m", "label": "Exit Doorway Min Clear Height", "unit": "m", "category": "Egress & Exits"},
    {"key": "exit_door_swing_outward", "label": "Exit Doors Swing Outward (1=Yes, 0=No)", "unit": "bool", "category": "Egress & Exits"},
    {"key": "exit_passage_clear_height_m", "label": "Exit Passageway Clear Ceiling Height", "unit": "m", "category": "Egress & Exits"},
    {"key": "dead_end_length_m", "label": "Max Dead-End Corridor Length", "unit": "m", "category": "Egress & Exits"},
    {"key": "common_path_length_m", "label": "Max Common Path of Travel", "unit": "m", "category": "Egress & Exits"},
    {"key": "is_sprinklered", "label": "Automatic Sprinkler System Installed (1=Yes, 0=No)", "unit": "bool", "category": "Fire Protection"},
    {"key": "stair_headroom_m", "label": "Staircase Min Clear Headroom", "unit": "m", "category": "Staircases & Ramps"},
    {"key": "stair_fire_rating_min", "label": "Internal Staircase Enclosure Fire Rating", "unit": "min", "category": "Staircases & Ramps"},
    {"key": "handrail_height_m", "label": "Stair / Ramp Handrail Height", "unit": "m", "category": "Staircases & Ramps"},
    {"key": "has_exit_ramp", "label": "Has Exit Ramp (1=Yes, 0=No)", "unit": "bool", "category": "Staircases & Ramps"},
    {"key": "exit_ramp_max_slope_pct", "label": "Exit Ramp Max Slope", "unit": "%", "category": "Staircases & Ramps"},
    {"key": "ramp_landing_length_m", "label": "Exit Ramp Landing Length", "unit": "m", "category": "Staircases & Ramps"},
    {"key": "has_external_stair", "label": "Has External Fire Stair (1=Yes, 0=No)", "unit": "bool", "category": "Staircases & Ramps"},
    {"key": "external_stair_width_m", "label": "External Staircase Clear Width", "unit": "m", "category": "Staircases & Ramps"},
    {"key": "external_stair_opening_sep_m", "label": "Distance from External Stair to Unprotected Openings", "unit": "m", "category": "Staircases & Ramps"},
    {"key": "total_built_up_area_sqm", "label": "Total Built-Up Floor Area", "unit": "sqm", "category": "Building Geometry"},
    {"key": "max_floor_area_sqm", "label": "Max Single-Floor Area", "unit": "sqm", "category": "Building Geometry"},
    {"key": "building_max_length_m", "label": "Max Continuous Building Block Length", "unit": "m", "category": "Building Geometry"},
    {"key": "max_compartment_area_sqm", "label": "Max Fire Compartment Area on Any Floor", "unit": "sqm", "category": "Fire Protection"},
    {"key": "stair_fire_door_rating_min", "label": "Stairwell / Lift Lobby Fire Door Rating", "unit": "min", "category": "Fire Protection"},
    {"key": "corridor_fire_door_rating_min", "label": "Guest/Patient Corridor Fire Door Rating", "unit": "min", "category": "Fire Protection"},
    {"key": "service_shaft_fire_rating_min", "label": "Service Duct / Shaft Enclosure Fire Rating", "unit": "min", "category": "Fire Protection"},
    {"key": "duct_fire_rating_min", "label": "HVAC / Service Ductwork Fire Rating", "unit": "min", "category": "Fire Protection"},
    {"key": "basement_count", "label": "Number of Basements", "unit": "count", "category": "Basement"},
    {"key": "basement_exit_count", "label": "Independent Basement Fire Exits", "unit": "count", "category": "Basement"},
    {"key": "basement_clear_height_m", "label": "Basement Clear Ceiling Height", "unit": "m", "category": "Basement"},
    {"key": "basement_fire_door_rating_min", "label": "Basement Access Fire Door Rating", "unit": "min", "category": "Basement"},
    {"key": "basement_vent_area_pct", "label": "Basement Smoke Vent Area (% of floor, or 12 ACPH=2.5)", "unit": "%", "category": "Basement"},
    {"key": "firemans_lift_count", "label": "Number of Fireman's Lifts", "unit": "count", "category": "High-Rise & Lifts"},
    {"key": "firemans_lift_area_sqm", "label": "Fireman's Lift Car Floor Area", "unit": "sqm", "category": "High-Rise & Lifts"},
    {"key": "firemans_lift_door_width_m", "label": "Fireman's Lift Door Clear Width", "unit": "m", "category": "High-Rise & Lifts"},
    {"key": "lift_well_fire_rating_min", "label": "Lift Well Enclosure Fire Rating", "unit": "min", "category": "High-Rise & Lifts"},
    {"key": "refuge_area_sqm", "label": "Provided Refuge Area (> 24 m buildings)", "unit": "sqm", "category": "High-Rise & Lifts"},
    {"key": "kitchen_sink_count", "label": "Kitchen Sink / Wash Place Count", "unit": "count", "category": "Sanitary & Services"},
    {"key": "bath_shower_count", "label": "Bath / Shower Fixture Count", "unit": "count", "category": "Sanitary & Services"},
    {"key": "cleaners_sink_count", "label": "Cleaner's Sink Count", "unit": "count", "category": "Sanitary & Services"},
    {"key": "refuse_chute_present", "label": "Refuse Chute / Solid Waste Collection (> 5 storeys, 1=Yes, 0=No)", "unit": "bool", "category": "Sanitary & Services"},
    {"key": "parapet_min_thickness_m", "label": "Masonry Parapet Min Wall Thickness", "unit": "m", "category": "Structural Geometry"},
    {"key": "parapet_max_height_m", "label": "Masonry Parapet Max Height", "unit": "m", "category": "Structural Geometry"},
    {"key": "parapet_max_slenderness", "label": "Masonry Parapet Max Height/Thickness Ratio", "unit": "ratio", "category": "Structural Geometry"},
    {"key": "low_glazing_count", "label": "Glazing Panels Below 1.5 m Sill Height", "unit": "count", "category": "Structural Geometry"},
    {"key": "low_glazing_safety_glass", "label": "Toughened/Laminated Safety Glass Used Below 1.5 m (1=Yes, 0=No)", "unit": "bool", "category": "Structural Geometry"},
    {"key": "has_escalator", "label": "Has Escalator / Moving Walk (1=Yes, 0=No)", "unit": "bool", "category": "Building Services"},
    {"key": "escalator_clear_height_m", "label": "Escalator / Moving Walk Clear Headroom", "unit": "m", "category": "Building Services"},
    {"key": "escalator_step_width_m", "label": "Escalator Step / Belt Nominal Width", "unit": "m", "category": "Building Services"},
    {"key": "unilateral_daylight_depth_ratio", "label": "Max Room Depth / Window Head Height Ratio", "unit": "ratio", "category": "Daylighting & Ventilation"},
    {"key": "wide_room_dual_side_openings", "label": "Rooms >= 7m Wide Have Dual-Side Windows (1=Yes, 0=No)", "unit": "bool", "category": "Daylighting & Ventilation"},
    {"key": "lift_lobby_depth_ratio", "label": "Lift Lobby Depth / Car Depth Ratio", "unit": "ratio", "category": "High-Rise & Lifts"},
    {"key": "mech_parking_vent_sqm_per_space", "label": "Mechanical Parking Vent Area per Space", "unit": "sqm/space", "category": "Parking & Basement"},
    {"key": "oht_head_above_fixture_m", "label": "OHT Outlet Height Above Top Fixture", "unit": "m", "category": "Sanitary & Services"},
    {"key": "ugt_overflow_height_m", "label": "UGT Overflow Height Above Ground", "unit": "m", "category": "Sanitary & Services"},
    {"key": "refuse_chute_exhaust_acph", "label": "Refuse Chute Exhaust Rate", "unit": "ACPH", "category": "Sanitary & Services"},
    {"key": "fire_wall_door_max_area_sqm", "label": "Max Fire-Wall Doorway Opening Area", "unit": "sqm", "category": "Fire Protection"},
    {"key": "substation_separation_m", "label": "Oil-Filled Substation Distance to Building", "unit": "m", "category": "Fire Protection"},
    {"key": "exit_sign_max_spacing_m", "label": "Max Distance to Visible Exit Sign", "unit": "m", "category": "Egress & Exits"},
    {"key": "turnstile_bypass_door_dist_m", "label": "Bypass Exit Door Distance from Turnstile", "unit": "m", "category": "Egress & Exits"},
    {"key": "exit_walkway_slope_pct", "label": "Exit Access Walkway Max Longitudinal Slope", "unit": "%", "category": "Egress & Exits"},
    {"key": "handrail_projection_mm", "label": "Stair Handrail Projection into Clear Width", "unit": "mm", "category": "Staircases & Ramps"},
    {"key": "external_stair_angle_deg", "label": "External Stair Inclination Angle", "unit": "deg", "category": "Staircases & Ramps"},
    {"key": "baluster_max_gap_mm", "label": "Stair / Ramp Baluster Max Clear Gap", "unit": "mm", "category": "Staircases & Ramps"},
    {"key": "spiral_stair_diameter_m", "label": "Spiral Staircase Diameter", "unit": "m", "category": "Staircases & Ramps"},
    {"key": "utility_room_fire_rating_min", "label": "Critical Utility Room Fire Rating", "unit": "min", "category": "Fire Protection"},
    {"key": "kitchen_fire_separation_min", "label": "Commercial Kitchen Fire Separation Rating", "unit": "min", "category": "Fire Protection"},
    {"key": "basement_intake_exhaust_sep_m", "label": "Basement Air Intake to Exhaust Separation", "unit": "m", "category": "Basement"},
    {"key": "false_ceiling_sprinklered", "label": "False Ceiling Voids > 800mm Sprinklered (1=Yes, 0=No)", "unit": "bool", "category": "Fire Protection"},
    {"key": "large_classroom_min_doors", "label": "Min Doors in Classrooms > 45 Persons", "unit": "count", "category": "Egress & Exits"},
    {"key": "firefighting_shaft_count", "label": "Number of Firefighting Shafts", "unit": "count", "category": "High-Rise & Lifts"},
    {"key": "helipad_present", "label": "Rooftop Helipad Provided (> 200m, 1=Yes, 0=No)", "unit": "bool", "category": "High-Rise & Lifts"},
    {"key": "atrium_smoke_exhaust_acph", "label": "Atrium Smoke Exhaust Rate", "unit": "ACPH", "category": "Fire Protection"},
    {"key": "parking_max_stair_dist_m", "label": "Parking Max Distance to Escape Stair", "unit": "m", "category": "Basement"},
    {"key": "ev_basement_compartment_sqm", "label": "Basement EV Parking Compartment Area", "unit": "sqm", "category": "Basement"},
]

COUNT_PARAM_KEYS: set[str] = {
    "wc_count",
    "urinal_count",
    "wash_basin_count",
    "drinking_water_count",
    "exit_count",
    "fire_door_count",
    "stair_count",
    "window_count",
    "expansion_joint_count",
    "lift_count",
    "waiting_chair_count",
    "floor_count",
    "parking_ecs_total",
    "car_parking_count",
    "two_wheeler_parking_count",
    "percolation_pit_count",
    "male_population",
    "female_population",
}

PAPER_SIZES_PT: list[tuple[str, float, float]] = [
    ("A4", 595.0, 842.0),
    ("A3", 842.0, 1191.0),
    ("A2", 1191.0, 1684.0),
    ("A1", 1684.0, 2384.0),
    ("A0", 2384.0, 3370.0),
]

_PARAM_ENTRY_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "nullable": True,
    "properties": {
        "value": {"type": "NUMBER", "nullable": True},
        "text_block_id": {"type": "STRING", "nullable": True},
        "bbox": {"type": "ARRAY", "items": {"type": "NUMBER"}, "nullable": True},
        "location_label": {"type": "STRING", "nullable": True},
    },
}

_GEMINI_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "project_name": {"type": "STRING", "nullable": True},
        "drawing_no": {"type": "STRING", "nullable": True},
        "sheet_title": {"type": "STRING", "nullable": True},
        "suggested_packs": {"type": "ARRAY", "items": {"type": "STRING"}},
        "parameters": {
            "type": "OBJECT",
            "properties": {p["key"]: _PARAM_ENTRY_SCHEMA for p in CANONICAL_PARAMETERS},
        },
    },
    "required": ["parameters"],
}

_NOTE_SKIP_WORDS = (" SHALL ", " ALL DOORS ", " REFER ", " IN SCHEDULE ARE ", " AS PER DETAIL")

_WC_RE = re.compile(r"\b(?:W\.?C\.?|EWC|WATER\s+CLOSET|TOILET)\b", re.I)
_EXIT_TEXT_RE = re.compile(r"\b(?:FIRE\s+EXIT|EMERGENCY\s+EXIT|EXIT|MAIN\s+DOOR)\b", re.I)
_STAIR_MARKER_RE = re.compile(r"\b(?:UP|DN|STAIR)\b", re.I)

_STAIR_WIDTH_PATS = (
    re.compile(r"\bSTAIR(?:CASE)?\b[^\d\n]{0,28}?(?:WIDTH\s*[-:=]?\s*)?(\d+(?:\.\d+)?)\s*(MM|CM|M)?\b(?:\s*WIDE)?", re.I),
    re.compile(r"\b(\d+(?:\.\d+)?)\s*(MM|CM|M)?\s*WIDE\s*(?:STAIRCASE|STAIR)\b", re.I),
    re.compile(r"\bSTAIR\s*WIDTH\s*[-:=]?\s*(\d+(?:\.\d+)?)\s*(MM|CM|M)?\b", re.I),
)
_GENERIC_WIDTH_RE = re.compile(r"\bWIDTH\s*[-:=]\s*(\d+(?:\.\d+)?)\s*(MM|CM|M)?\b", re.I)
_GENERIC_WIDE_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(MM|CM|M)?\s*WIDE\b", re.I)

_CORRIDOR_WIDTH_PATS = (
    re.compile(r"\b(\d+(?:\.\d+)?)\s*(MM|CM|M)?\s*WIDE\s*(?:CORRIDOR|PASSAGE)\b", re.I),
    re.compile(r"\b(?:CORRIDOR|PASSAGE)\b[^\d\n]{0,28}?(?:WIDTH\s*[-:=]?\s*)?(\d+(?:\.\d+)?)\s*(MM|CM|M)?\b(?:\s*WIDE)?", re.I),
)

_SHEET_NO_RE = re.compile(r"A\d+(?:\.\d+)+\b", re.I)


def detect_sheet_size(width_pt: float, height_pt: float) -> str:
    short_s = min(width_pt, height_pt)
    long_s = max(width_pt, height_pt)
    for name, pw, ph in PAPER_SIZES_PT:
        if abs(short_s - pw) <= 35.0 and abs(long_s - ph) <= 35.0:
            return name
    return f"Custom ({round(width_pt)}x{round(height_pt)}pt)"


def _normalize_text(raw: str) -> str:
    txt = re.sub(r"(?<=\d)[\u2009\u00a0\u202f](?=\d)", "", raw or "")
    return " ".join(txt.replace("\u2009", " ").replace("\u00a0", " ").replace("\u202f", " ").split()).strip()


def _clean_sheet_name(filename: str) -> str:
    return Path(filename).stem.strip() or filename


def _norm_pair_key(filename: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", Path(filename).stem.lower())


def _is_short_label(txt: str) -> bool:
    if not txt or len(txt) > 80:
        return False
    up = f" {txt.upper()} "
    return not any(skip in up for skip in _NOTE_SKIP_WORDS)


def _to_meters(num_raw: str, unit_raw: str | None) -> float | None:
    try:
        val = float(num_raw)
    except (TypeError, ValueError):
        return None
    if val <= 0:
        return None
    u = (unit_raw or "").strip().lower()
    if u == "mm":
        meters = val / 1000.0
    elif u == "cm":
        meters = val / 100.0
    elif u == "m":
        meters = val
    else:
        meters = val / 1000.0 if val >= 100.0 else val
    return round(meters, 3)


def _extract_width_m(text: str, patterns: tuple[re.Pattern[str], ...], min_m: float = 0.6, max_m: float = 10.0) -> float | None:
    for pat in patterns:
        m = pat.search(text)
        if m:
            unit = m.group(2) if m.lastindex and m.lastindex >= 2 else None
            val = _to_meters(m.group(1), unit)
            if val is not None and min_m <= val <= max_m:
                return val
    return None


def reconstruct_pdf_lines(page: fitz.Page) -> list[dict[str, Any]]:
    """Extract PDF text spans grouped by baseline with exact bounding boxes and IDs."""
    raw_dict = page.get_text("dict")
    spans: list[dict[str, Any]] = []
    for block in raw_dict.get("blocks", []):
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            for sp in line.get("spans", []):
                txt = _normalize_text(str(sp.get("text") or ""))
                bbox = sp.get("bbox")
                if not txt or not bbox or len(bbox) != 4:
                    continue
                x0, y0, x1, y1 = [float(v) for v in bbox]
                h = max(float(sp.get("size") or 0.0), abs(y1 - y0), 2.0)
                spans.append({"text": txt, "bbox": [x0, y0, x1, y1], "h": h})

    spans.sort(key=lambda s: (round(s["bbox"][1], 1), s["bbox"][0]))

    blocks: list[dict[str, Any]] = []
    for sp in spans:
        x0, y0, x1, y1 = sp["bbox"]
        sh = sp["h"]
        placed = False
        for grp in reversed(blocks[-25:]):
            gx0, gy0, gx1, gy1 = grp["bbox"]
            ref_h = max(sh, grp["h"])
            if abs(y0 - gy0) <= 0.5 * ref_h and abs(y1 - gy1) <= 0.5 * ref_h and (-0.4 * ref_h) <= (x0 - gx1) <= (0.8 * ref_h):
                grp["text"] = _normalize_text(f"{grp['text']} {sp['text']}")
                grp["bbox"] = [min(gx0, x0), min(gy0, y0), max(gx1, x1), max(gy1, y1)]
                grp["h"] = ref_h
                placed = True
                break
        if not placed:
            blocks.append({"text": sp["text"], "bbox": [x0, y0, x1, y1], "h": sh})

    for idx, blk in enumerate(blocks, start=1):
        blk["text_block_id"] = f"B-{idx}"
        blk["bbox"] = [round(v, 2) for v in blk["bbox"]]
    return blocks


def _extract_priority_params_from_items(
    items: list[dict[str, Any]],
    page_number: int,
    sheet_name: str,
    source_label: str,
) -> dict[str, dict[str, Any]]:
    """Laser-focus extraction of the 5 priority parameters from text/block items."""
    out: dict[str, dict[str, Any]] = {}

    wc_total = 0
    wc_boxes: list[list[float]] = []
    wc_samples: list[str] = []

    exit_total = 0
    exit_boxes: list[list[float]] = []
    exit_samples: list[str] = []

    stair_total = 0
    stair_boxes: list[list[float]] = []
    stair_samples: list[str] = []

    stair_w_candidates: list[tuple[float, list[float] | None, str]] = []
    corridor_w_candidates: list[tuple[float, list[float] | None, str]] = []

    for idx, item in enumerate(items):
        txt = _normalize_text(str(item.get("text") or ""))
        if not txt:
            continue
        bbox = item.get("bbox")
        block_name = str(item.get("block_name") or "")
        up = txt.upper()

        # 1. wc_count: text or CAD block containing WC, EWC, WATER CLOSET, or TOILET
        if block_name and re.search(r"(?:WC|EWC|WATER[_ ]?CLOSET|TOILET|COMMODE)", block_name, re.I):
            wc_total += 1
            if bbox:
                wc_boxes.append(bbox)
            if len(wc_samples) < 3:
                wc_samples.append(f"block:{block_name}")
        elif _is_short_label(txt):
            wc_hits = _WC_RE.findall(txt)
            if wc_hits:
                wc_total += len(wc_hits)
                if bbox:
                    wc_boxes.append(bbox)
                if len(wc_samples) < 3:
                    wc_samples.append(txt)

        # 2. exit_count: text containing EXIT / MAIN DOOR or external/exit door blocks
        if block_name and re.search(r"(?:EXIT|MAIN[_ ]?DOOR|EXT(?:ERNAL)?[_ ]?DOOR|FIRE[_ ]?DOOR|ENTRY[_ ]?DOOR)", block_name, re.I):
            exit_total += 1
            if bbox:
                exit_boxes.append(bbox)
            if len(exit_samples) < 3:
                exit_samples.append(f"block:{block_name}")
        elif _is_short_label(txt):
            ex_hits = _EXIT_TEXT_RE.findall(txt)
            if ex_hits:
                exit_total += len(ex_hits)
                if bbox:
                    exit_boxes.append(bbox)
                if len(exit_samples) < 3:
                    exit_samples.append(txt)

        # 3. stair_count: occurrences of UP, DN, STAIR markers (plus STAIR blocks)
        if block_name and re.search(r"STAIR", block_name, re.I):
            stair_total += 1
            if bbox:
                stair_boxes.append(bbox)
            if len(stair_samples) < 3:
                stair_samples.append(f"block:{block_name}")
        elif _is_short_label(txt):
            st_hits = _STAIR_MARKER_RE.findall(txt)
            if st_hits:
                stair_total += len(st_hits)
                if bbox:
                    stair_boxes.append(bbox)
                if len(stair_samples) < 3:
                    stair_samples.append(txt)

        # 4. staircase_width_m: WIDTH - 1500, STAIRCASE 1500 WIDE, or STAIR near WIDTH
        sw = _extract_width_m(txt, _STAIR_WIDTH_PATS, min_m=0.75, max_m=5.0)
        if sw is None:
            gw = _GENERIC_WIDTH_RE.search(txt)
            if gw:
                sw = _to_meters(gw.group(1), gw.group(2))
                if sw is not None and not (0.75 <= sw <= 5.0):
                    sw = None
        if sw is None and ("STAIR" in up):
            # Look at adjacent items in case STAIRCASE and WIDTH - 1500 are split across spans
            for n_idx in range(max(0, idx - 2), min(len(items), idx + 3)):
                if n_idx == idx:
                    continue
                ntxt = _normalize_text(str(items[n_idx].get("text") or ""))
                m_adj = _GENERIC_WIDTH_RE.search(ntxt) or _GENERIC_WIDE_RE.search(ntxt)
                if m_adj:
                    sw_adj = _to_meters(m_adj.group(1), m_adj.group(2))
                    if sw_adj is not None and 0.75 <= sw_adj <= 5.0:
                        sw = sw_adj
                        bbox = items[n_idx].get("bbox") or bbox
                        txt = f"{txt} ({ntxt})"
                        break
        if sw is not None:
            stair_w_candidates.append((sw, bbox, txt))

        # 5. corridor_width_m: 2100 WIDE PASSAGE, CORRIDOR 1500 WIDE, etc.
        cw = _extract_width_m(txt, _CORRIDOR_WIDTH_PATS, min_m=0.75, max_m=8.0)
        if cw is None and ("CORRIDOR" in up or "PASSAGE" in up):
            for n_idx in range(max(0, idx - 2), min(len(items), idx + 3)):
                if n_idx == idx:
                    continue
                ntxt = _normalize_text(str(items[n_idx].get("text") or ""))
                m_adj = _GENERIC_WIDTH_RE.search(ntxt) or _GENERIC_WIDE_RE.search(ntxt)
                if m_adj:
                    cw_adj = _to_meters(m_adj.group(1), m_adj.group(2))
                    if cw_adj is not None and 0.75 <= cw_adj <= 8.0:
                        cw = cw_adj
                        bbox = items[n_idx].get("bbox") or bbox
                        txt = f"{txt} ({ntxt})"
                        break
        if cw is not None:
            corridor_w_candidates.append((cw, bbox, txt))

    if wc_total > 0:
        out["wc_count"] = {
            "value": float(wc_total),
            "unit": "count",
            "source": source_label,
            "sheet_name": sheet_name,
            "page_number": page_number,
            "bbox": wc_boxes[0] if wc_boxes else None,
            "extra_bboxes": wc_boxes[1:12],
            "location_label": f"Found on {sheet_name} ({wc_total}x: {', '.join(wc_samples)})",
        }
    if exit_total > 0:
        out["exit_count"] = {
            "value": float(exit_total),
            "unit": "count",
            "source": source_label,
            "sheet_name": sheet_name,
            "page_number": page_number,
            "bbox": exit_boxes[0] if exit_boxes else None,
            "extra_bboxes": exit_boxes[1:12],
            "location_label": f"Found on {sheet_name} ({exit_total}x: {', '.join(exit_samples)})",
        }
    if stair_total > 0:
        out["stair_count"] = {
            "value": float(stair_total),
            "unit": "count",
            "source": source_label,
            "sheet_name": sheet_name,
            "page_number": page_number,
            "bbox": stair_boxes[0] if stair_boxes else None,
            "extra_bboxes": stair_boxes[1:12],
            "location_label": f"Found on {sheet_name} ({stair_total}x: {', '.join(stair_samples)})",
        }
    if stair_w_candidates:
        sw_val, sw_box, sw_txt = min(stair_w_candidates, key=lambda c: c[0])
        out["staircase_width_m"] = {
            "value": sw_val,
            "unit": "m",
            "source": source_label,
            "sheet_name": sheet_name,
            "page_number": page_number,
            "bbox": sw_box,
            "location_label": f"Found on {sheet_name}: {sw_txt}",
        }
    if corridor_w_candidates:
        cw_val, cw_box, cw_txt = min(corridor_w_candidates, key=lambda c: c[0])
        out["corridor_width_m"] = {
            "value": cw_val,
            "unit": "m",
            "source": source_label,
            "sheet_name": sheet_name,
            "page_number": page_number,
            "bbox": cw_box,
            "location_label": f"Found on {sheet_name}: {cw_txt}",
        }
    return out


def _extract_priority_params_from_dxf(dxf_path: Path, sheet_name: str, page_number: int) -> dict[str, Any]:
    """Extract CAD TEXT/MTEXT/INSERT block data and run 5-priority extraction."""
    try:
        doc = ezdxf.readfile(str(dxf_path))
    except Exception:
        from ezdxf import recover
        doc, _ = recover.readfile(str(dxf_path))

    msp = doc.modelspace()
    items: list[dict[str, Any]] = []
    for ent in msp:
        etype = ent.dxftype()
        if etype == "TEXT":
            txt = str(getattr(ent.dxf, "text", "") or "")
            if txt.strip():
                items.append({"text": txt, "bbox": None})
        elif etype == "MTEXT":
            txt = ent.plain_text() if hasattr(ent, "plain_text") else str(getattr(ent.dxf, "text", "") or "")
            if txt.strip():
                items.append({"text": txt, "bbox": None})
        elif etype == "INSERT":
            bname = str(getattr(ent.dxf, "name", "") or "")
            items.append({"text": bname, "block_name": bname, "bbox": None})
            for attr in getattr(ent, "attribs", []):
                atxt = str(getattr(attr.dxf, "text", "") or "").strip()
                if atxt:
                    items.append({"text": atxt, "bbox": None})

    params = _extract_priority_params_from_items(items, page_number=page_number, sheet_name=sheet_name, source_label="CAD DXF/DWG")
    return {"params": params, "item_count": len(items)}


def _resolve_gemini_config() -> tuple[str, str]:
    """Read Gemini API key and model from environment first, then app_settings (no hardcoded secrets)."""
    api_key = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or ""
    ).strip()
    model = (os.environ.get("GEMINI_MODEL") or "").strip()

    if not api_key or not model:
        try:
            with db_session() as conn:
                rows = conn.execute(
                    "SELECT key, value FROM app_settings WHERE key IN ('llm_api_key', 'llm_model', 'llm_provider')"
                ).fetchall()
            cfg = {r["key"]: r["value"] for r in rows}
            if not api_key and cfg.get("llm_api_key"):
                api_key = str(cfg["llm_api_key"]).strip()
            if not model and str(cfg.get("llm_provider", "")).lower() == "gemini" and cfg.get("llm_model"):
                model = str(cfg["llm_model"]).strip()
        except Exception:
            pass

    model_name = (model or DEFAULT_GEMINI_MODEL).removeprefix("models/").strip()
    return api_key, model_name


def _render_page_pixmap_bytes(page: fitz.Page) -> bytes:
    """Render a PDF page to RGB JPEG image bytes via PyMuPDF get_pixmap()."""
    scale = min(1.8, 1600.0 / max(float(page.rect.width), float(page.rect.height), 1.0))
    scale = max(1.0, scale)
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    return pix.tobytes("jpeg", jpg_quality=84)


def _build_vision_prompt(page_num: int, text_blocks: list[dict[str, Any]]) -> str:
    param_desc = "\n".join(f"- {p['key']} ({p['label']}, unit: {p['unit']})" for p in CANONICAL_PARAMETERS)
    blocks_dump = "\n".join(
        f"{b['text_block_id']}: {json.dumps(b['text'], ensure_ascii=False)} | bbox={b['bbox']}"
        for b in text_blocks[:350]
    )
    return (
        "You are an expert architectural reviewer. Look at this drawing image and the provided text blocks. "
        "Extract the required building parameters. Understand standard architectural shorthand "
        "(e.g., 'WIDTH - 1500' means a 1.5m width). Return a JSON object where each parameter has a "
        "'value' and the exact matching 'text_block_id' or bounding box coordinate so we can highlight it. "
        "If a parameter is not on the sheet, return null.\n\n"
        f"Page: {page_num}\n"
        "Also extract title-block metadata if visible: project_name, drawing_no, sheet_title, and suggested_packs "
        "(from ['national_nbc_2026', 'state_gujarat_cgdcr', 'state_maharashtra_udcpr', 'state_mp_bvr']).\n\n"
        f"Required Parameters:\n{param_desc}\n\n"
        f"Text Blocks (id: text | bbox=[x0, y0, x1, y1]):\n{blocks_dump}"
    )


def _call_gemini_vision(
    api_key: str,
    model_name: str,
    prompt: str,
    image_data: bytes | str,
) -> dict[str, Any]:
    """Call Gemini v1beta generateContent with Vision image bytes + Structured JSON responseSchema."""
    model_id = model_name.removeprefix("models/").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent"
    image_b64 = (
        base64.b64encode(image_data).decode("ascii")
        if isinstance(image_data, (bytes, bytearray))
        else image_data
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": "image/jpeg", "data": image_b64}},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
            "responseSchema": _GEMINI_RESPONSE_SCHEMA,
        },
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()

    raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(raw_text)


def _map_coordinate(
    entry: dict[str, Any],
    blocks_by_id: dict[str, dict[str, Any]],
) -> tuple[list[float] | None, str]:
    """Map AI returned text_block_id or raw bbox directly to PDF [x0, y0, x1, y1] coordinates."""
    loc_label = str(entry.get("location_label") or "").strip()
    block_id = str(entry.get("text_block_id") or "").strip()
    if block_id and block_id in blocks_by_id:
        blk = blocks_by_id[block_id]
        return list(blk["bbox"]), (loc_label or blk["text"])

    raw_bbox = entry.get("bbox")
    if isinstance(raw_bbox, (list, tuple)) and len(raw_bbox) == 4:
        try:
            coords = [round(float(v), 2) for v in raw_bbox]
            return coords, loc_label
        except (TypeError, ValueError):
            pass

    return None, loc_label


def _parse_pdf_pages(
    pdf_path: Path,
    sheet_name: str | None = None,
    page_offset: int = 0,
) -> dict[str, Any]:
    """Extract priority vector parameters + optional Gemini Vision parameters per PDF sheet."""
    display_sheet = sheet_name or _clean_sheet_name(pdf_path.name)
    doc = fitz.open(str(pdf_path))
    try:
        page_count = len(doc)
        first_page = doc[0]
        sheet_size = detect_sheet_size(float(first_page.rect.width), float(first_page.rect.height))
        api_key, model_name = _resolve_gemini_config()

        params: dict[str, dict[str, Any]] = {}
        dno_m = _SHEET_NO_RE.search(display_sheet)
        title_meta: dict[str, Any] = {
            "drawing_no": dno_m.group(0).upper() if dno_m else "",
            "sheet_title": display_sheet,
            "project_name": "",
            "suggested_packs": ["national_nbc_2026"],
        }
        vlm_status: dict[str, Any] = {
            "used": False,
            "model": model_name,
            "status": "skipped_no_key" if not api_key else "ready",
            "message": "" if api_key else "Deterministic PDF/CAD extraction active (no Gemini key configured).",
        }

        for pno, page in enumerate(doc, start=1):
            global_page = page_offset + pno
            text_blocks = reconstruct_pdf_lines(page)
            blocks_by_id = {b["text_block_id"]: b for b in text_blocks}

            # 1. Deterministic 5-priority extraction from sheet text blocks
            det_params = _extract_priority_params_from_items(
                text_blocks,
                page_number=global_page,
                sheet_name=display_sheet,
                source_label="PDF Text",
            )
            for key, item in det_params.items():
                if key in COUNT_PARAM_KEYS and key in params:
                    params[key]["value"] = float(params[key]["value"]) + float(item["value"])
                    if params[key].get("bbox") is None and item.get("bbox") is not None:
                        params[key]["bbox"] = item["bbox"]
                        params[key]["page_number"] = item["page_number"]
                elif key not in params or (params[key].get("bbox") is None and item.get("bbox") is not None):
                    params[key] = item

            # Fallback deterministic drawing number from PDF text blocks
            if not title_meta["drawing_no"]:
                for blk in text_blocks:
                    m_dn = _SHEET_NO_RE.search(blk["text"])
                    if m_dn:
                        title_meta["drawing_no"] = m_dn.group(0).upper()
                        break

            # 2. Optional Gemini Vision enrichment when key is configured
            if not api_key:
                continue

            image_bytes = _render_page_pixmap_bytes(page)
            prompt = _build_vision_prompt(pno, text_blocks)
            try:
                ai_json = _call_gemini_vision(api_key, model_name, prompt, image_bytes)
            except Exception as exc:
                vlm_status = {
                    "used": False,
                    "model": model_name,
                    "status": "error",
                    "message": f"Gemini Vision skipped ({type(exc).__name__}); deterministic extraction used.",
                }
                continue

            vlm_status = {
                "used": True,
                "model": model_name,
                "status": "verified",
                "message": f"Enriched via {model_name} Structured Vision JSON.",
            }

            if pno == 1:
                if ai_json.get("project_name"):
                    title_meta["project_name"] = str(ai_json["project_name"]).strip()
                if ai_json.get("drawing_no"):
                    title_meta["drawing_no"] = str(ai_json["drawing_no"]).strip()
                if ai_json.get("sheet_title"):
                    title_meta["sheet_title"] = str(ai_json["sheet_title"]).strip()
                if isinstance(ai_json.get("suggested_packs"), list) and ai_json["suggested_packs"]:
                    packs = [str(pk).strip() for pk in ai_json["suggested_packs"] if pk]
                    if "national_nbc_2026" not in packs:
                        packs.insert(0, "national_nbc_2026")
                    title_meta["suggested_packs"] = packs

            ai_params = ai_json.get("parameters") or {}
            for pdef in CANONICAL_PARAMETERS:
                key = pdef["key"]
                entry = ai_params.get(key)
                if not isinstance(entry, dict):
                    continue
                val = entry.get("value")
                if val is None or val == "":
                    continue
                try:
                    num_val = float(val)
                except (TypeError, ValueError):
                    continue

                mapped_bbox, loc_label = _map_coordinate(entry, blocks_by_id)
                if key not in params or (params[key].get("bbox") is None and mapped_bbox is not None):
                    params[key] = {
                        "value": num_val,
                        "unit": pdef["unit"],
                        "source": "Gemini Vision",
                        "sheet_name": display_sheet,
                        "page_number": global_page,
                        "bbox": mapped_bbox,
                        "location_label": f"Found on {display_sheet}: {loc_label}" if loc_label else f"Found on {display_sheet}",
                    }

        return {
            "page_count": page_count,
            "sheet_size": sheet_size,
            "title_meta": title_meta,
            "params": params,
            "vlm_status": vlm_status,
        }
    finally:
        doc.close()


def _render_dxf_to_reference_pdf(dxf_path: Path, out_pdf: Path) -> None:
    """Render DXF modelspace linework and text onto a clean A3 landscape reference PDF via PyMuPDF."""
    doc = ezdxf.readfile(str(dxf_path))
    msp = doc.modelspace()
    pts: list[tuple[float, float]] = []
    lines: list[tuple[tuple[float, float], tuple[float, float]]] = []
    texts: list[tuple[float, float, str]] = []

    for ent in msp:
        t = ent.dxftype()
        if t == "LINE":
            p1 = (float(ent.dxf.start.x), float(ent.dxf.start.y))
            p2 = (float(ent.dxf.end.x), float(ent.dxf.end.y))
            pts.extend([p1, p2])
            lines.append((p1, p2))
        elif t == "LWPOLYLINE":
            p_list = [(float(p[0]), float(p[1])) for p in ent.get_points("xy")]
            pts.extend(p_list)
            for i in range(len(p_list) - 1):
                lines.append((p_list[i], p_list[i + 1]))
            if ent.closed and len(p_list) >= 3:
                lines.append((p_list[-1], p_list[0]))
        elif t == "TEXT":
            pt = (float(ent.dxf.insert.x), float(ent.dxf.insert.y))
            pts.append(pt)
            texts.append((pt[0], pt[1], (ent.dxf.text or "").strip()))

    pdf_doc = fitz.open()
    pw, ph = 1191.0, 842.0  # A3 landscape
    page = pdf_doc.new_page(width=pw, height=ph)

    if pts:
        min_x = min(p[0] for p in pts)
        max_x = max(p[0] for p in pts)
        min_y = min(p[1] for p in pts)
        max_y = max(p[1] for p in pts)
        span_x = max(max_x - min_x, 1.0)
        span_y = max(max_y - min_y, 1.0)
        margin = 60.0
        scale = min((pw - 2 * margin) / span_x, (ph - 2 * margin) / span_y)

        def _tx(x: float, y: float) -> fitz.Point:
            px = margin + (x - min_x) * scale
            py = ph - margin - (y - min_y) * scale
            return fitz.Point(px, py)

        for p1, p2 in lines:
            page.draw_line(_tx(*p1), _tx(*p2), color=(0.25, 0.25, 0.25), width=0.6)
        for tx, ty, txt in texts:
            if txt:
                page.insert_text(_tx(tx, ty), txt, fontsize=8, color=(0.1, 0.1, 0.1))
    else:
        page.insert_text((60, 80), f"Reference sheet from {dxf_path.name}", fontsize=12)

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf_doc.save(str(out_pdf))
    pdf_doc.close()


def parse_drawing_package(
    staging_dir: Path,
    pdf_files: list[tuple[str, bytes]] | None = None,
    dwg_files: list[tuple[str, bytes]] | None = None,
    oda_converter_path: str | None = None,
) -> dict[str, Any]:
    """Parse and aggregate a full multi-sheet building package into merged master_parameters."""
    staging_dir.mkdir(parents=True, exist_ok=True)
    pdf_uploads = [(Path(name).name, data) for name, data in (pdf_files or []) if name and data]
    dwg_uploads = [(Path(name).name, data) for name, data in (dwg_files or []) if name and data]

    # Map pair_key -> {pdf_params, cad_params, sheet_name} so paired PDF+DWG sheets do not double-count
    sheet_buckets: dict[str, dict[str, Any]] = {}
    combined_doc = fitz.open()
    oda_status = "not_needed"
    vlm_status: dict[str, Any] | None = None
    first_sheet_size = "A3"
    merged_title: dict[str, Any] = {
        "drawing_no": "",
        "sheet_title": "",
        "project_name": "",
        "suggested_packs": ["national_nbc_2026"],
    }
    sheet_inventory: list[dict[str, Any]] = []

    try:
        # 1. Process all uploaded PDF sheets in sequence into combined_doc
        for idx, (fname, data) in enumerate(pdf_uploads):
            safe_name = fname if not (staging_dir / fname).exists() else f"{idx + 1}_{fname}"
            pdf_path = staging_dir / safe_name
            pdf_path.write_bytes(data)

            page_offset = len(combined_doc)
            sheet_name = _clean_sheet_name(fname)
            pkey = _norm_pair_key(fname)

            src_doc = fitz.open(str(pdf_path))
            try:
                if len(combined_doc) == 0 and len(src_doc) > 0:
                    first_sheet_size = detect_sheet_size(float(src_doc[0].rect.width), float(src_doc[0].rect.height))
                combined_doc.insert_pdf(src_doc)
            finally:
                src_doc.close()

            pdf_res = _parse_pdf_pages(pdf_path, sheet_name=sheet_name, page_offset=page_offset)
            if vlm_status is None or (pdf_res.get("vlm_status") or {}).get("used"):
                vlm_status = pdf_res.get("vlm_status")

            tmeta = pdf_res["title_meta"]
            if not merged_title["project_name"] and tmeta.get("project_name"):
                merged_title["project_name"] = tmeta["project_name"]
            if not merged_title["drawing_no"] and tmeta.get("drawing_no"):
                merged_title["drawing_no"] = tmeta["drawing_no"]
            if not merged_title["sheet_title"] and tmeta.get("sheet_title"):
                merged_title["sheet_title"] = tmeta["sheet_title"]
            for pk in tmeta.get("suggested_packs") or []:
                if pk and pk not in merged_title["suggested_packs"]:
                    merged_title["suggested_packs"].append(pk)

            bucket = sheet_buckets.setdefault(pkey, {"sheet_name": sheet_name, "pdf": {}, "cad": {}})
            bucket["pdf"] = pdf_res["params"]
            sheet_inventory.append(
                {
                    "filename": fname,
                    "sheet_name": sheet_name,
                    "kind": "pdf",
                    "page_start": page_offset + 1,
                    "page_count": pdf_res["page_count"],
                }
            )

        # 2. Process all uploaded DWG/DXF sheets (converting .dwg via ODA when available)
        if dwg_uploads:
            dwg_in_dir = staging_dir / "dwg_in"
            dxf_out_dir = staging_dir / "dxf_out"
            dwg_in_dir.mkdir(parents=True, exist_ok=True)
            dxf_out_dir.mkdir(parents=True, exist_ok=True)

            oda_exe: str | None = None
            has_dwg = any(Path(fn).suffix.lower() == ".dwg" for fn, _ in dwg_uploads)
            if has_dwg:
                oda_exe = find_oda_converter(oda_converter_path)
                if not oda_exe:
                    oda_status = "not_configured"
                else:
                    for fname, data in dwg_uploads:
                        if Path(fname).suffix.lower() == ".dwg":
                            (dwg_in_dir / fname).write_bytes(data)
                    cmd = [oda_exe, str(dwg_in_dir), str(dxf_out_dir), "ACAD2018", "DXF", "0", "1"]
                    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
                    oda_status = "converted" if proc.returncode == 0 and any(dxf_out_dir.glob("*.dxf")) else "conversion_failed"

            for idx, (fname, data) in enumerate(dwg_uploads):
                cad_path = dwg_in_dir / fname
                if not cad_path.exists():
                    cad_path.write_bytes(data)
                ext = cad_path.suffix.lower()
                dxf_path: Path | None = None
                if ext == ".dxf":
                    dxf_path = cad_path
                    if oda_status == "not_needed":
                        oda_status = "native_dxf"
                elif ext == ".dwg" and oda_status == "converted":
                    cand = dxf_out_dir / f"{cad_path.stem}.dxf"
                    if cand.is_file():
                        dxf_path = cand
                    else:
                        matches = list(dxf_out_dir.glob(f"{cad_path.stem}.*"))
                        if matches:
                            dxf_path = matches[0]

                if dxf_path and dxf_path.is_file():
                    sheet_name = _clean_sheet_name(fname)
                    pkey = _norm_pair_key(fname)
                    bucket = sheet_buckets.setdefault(pkey, {"sheet_name": sheet_name, "pdf": {}, "cad": {}})
                    paired_page = next(
                        (
                            item["page_start"]
                            for item in sheet_inventory
                            if item["kind"] == "pdf" and _norm_pair_key(item["filename"]) == pkey
                        ),
                        None,
                    )
                    target_page = paired_page or (len(combined_doc) + 1)

                    if paired_page is None:
                        ref_pdf = staging_dir / f"ref_{idx + 1}_{cad_path.stem}.pdf"
                        _render_dxf_to_reference_pdf(dxf_path, ref_pdf)
                        src_doc = fitz.open(str(ref_pdf))
                        try:
                            if len(combined_doc) == 0 and len(src_doc) > 0:
                                first_sheet_size = detect_sheet_size(float(src_doc[0].rect.width), float(src_doc[0].rect.height))
                            combined_doc.insert_pdf(src_doc)
                        finally:
                            src_doc.close()

                    cad_res = _extract_priority_params_from_dxf(dxf_path, sheet_name=sheet_name, page_number=target_page)
                    bucket["cad"] = cad_res["params"]
                    sheet_inventory.append(
                        {
                            "filename": fname,
                            "sheet_name": sheet_name,
                            "kind": ext.lstrip("."),
                            "page_start": target_page,
                            "page_count": 1,
                        }
                    )

        working_pdf_path: Path | None = None
        total_pages = len(combined_doc)
        if total_pages > 0:
            working_pdf_path = staging_dir / "package_combined.pdf"
            combined_doc.save(str(working_pdf_path))
    finally:
        combined_doc.close()

    # 3. Merge per-sheet results into master_parameters
    master_params: dict[str, dict[str, Any]] = {}
    for pdef in CANONICAL_PARAMETERS:
        key = pdef["key"]
        if key in COUNT_PARAM_KEYS:
            total_val = 0.0
            sheets_used: list[str] = []
            primary_item: dict[str, Any] | None = None
            for bucket in sheet_buckets.values():
                pdf_item = bucket["pdf"].get(key)
                cad_item = bucket["cad"].get(key)
                chosen: dict[str, Any] | None = None
                if pdf_item and cad_item:
                    pdf_v = float(pdf_item["value"])
                    cad_v = float(cad_item["value"])
                    if cad_v > pdf_v:
                        chosen = dict(cad_item)
                        if pdf_item.get("bbox"):
                            chosen["bbox"] = pdf_item["bbox"]
                            chosen["page_number"] = pdf_item["page_number"]
                        chosen["source"] = "CAD + PDF"
                    else:
                        chosen = dict(pdf_item)
                elif pdf_item:
                    chosen = dict(pdf_item)
                elif cad_item:
                    chosen = dict(cad_item)

                if chosen and chosen.get("value") is not None:
                    total_val += float(chosen["value"])
                    sname = chosen.get("sheet_name") or bucket["sheet_name"]
                    if sname not in sheets_used:
                        sheets_used.append(sname)
                    if primary_item is None or (primary_item.get("bbox") is None and chosen.get("bbox") is not None):
                        primary_item = chosen

            if primary_item is not None and total_val > 0:
                merged_item = dict(primary_item)
                merged_item["value"] = int(total_val) if total_val.is_integer() else round(total_val, 2)
                merged_item["sheet_name"] = ", ".join(sheets_used)
                if len(sheets_used) > 1:
                    merged_item["location_label"] = f"Found across {', '.join(sheets_used)} (total {merged_item['value']})"
                master_params[key] = merged_item
        else:
            candidates: list[dict[str, Any]] = []
            for bucket in sheet_buckets.values():
                if key in bucket["pdf"] and bucket["pdf"][key].get("value") is not None:
                    candidates.append(bucket["pdf"][key])
                if key in bucket["cad"] and bucket["cad"][key].get("value") is not None:
                    candidates.append(bucket["cad"][key])

            if candidates:
                with_box = [c for c in candidates if c.get("bbox") is not None]
                best = with_box[0] if with_box else candidates[0]
                master_params[key] = dict(best)

    # Fill all canonical keys cleanly so UI Step 2 renders full schema
    final_master: dict[str, dict[str, Any]] = {}
    for pdef in CANONICAL_PARAMETERS:
        key = pdef["key"]
        if key in master_params:
            entry = dict(master_params[key])
            sname = entry.get("sheet_name") or ""
            if sname and not str(entry.get("location_label") or "").startswith("Found "):
                raw_loc = str(entry.get("location_label") or "").strip()
                entry["location_label"] = f"Found on {sname}: {raw_loc}" if raw_loc else f"Found on {sname}"
        else:
            entry = {
                "value": None,
                "unit": pdef["unit"],
                "source": "Not on Sheet",
                "sheet_name": "",
                "page_number": 1,
                "bbox": None,
                "location_label": "",
            }
        entry["label"] = pdef["label"]
        entry["unit"] = entry.get("unit") or pdef["unit"]
        final_master[key] = entry

    all_names = [fn for fn, _ in pdf_uploads] + [fn for fn, _ in dwg_uploads]
    fallback_name = Path(all_names[0]).stem if all_names else "Untitled Package"
    if len(all_names) > 1:
        sheet_title_default = f"Building Package ({len(all_names)} files)"
    else:
        sheet_title_default = merged_title.get("sheet_title") or fallback_name

    return {
        "project_name": merged_title.get("project_name") or fallback_name,
        "drawing_no": merged_title.get("drawing_no") or "",
        "sheet_title": sheet_title_default,
        "suggested_packs": merged_title.get("suggested_packs") or ["national_nbc_2026"],
        "page_count": max(1, total_pages),
        "sheet_size": first_sheet_size,
        "oda_status": oda_status,
        "working_pdf_path": str(working_pdf_path) if working_pdf_path else "",
        "vlm_status": vlm_status,
        "files_uploaded": {
            "pdf_filenames": [fn for fn, _ in pdf_uploads],
            "dwg_filenames": [fn for fn, _ in dwg_uploads],
            "sheets": sheet_inventory,
        },
        "master_parameters": final_master,
        "parameters": final_master,
    }


def parse_drawing_upload(
    staging_dir: Path,
    pdf_bytes: bytes | None,
    pdf_filename: str | None,
    dwg_bytes: bytes | None,
    dwg_filename: str | None,
    oda_converter_path: str | None = None,
) -> dict[str, Any]:
    """Single-file backwards-compatible wrapper around parse_drawing_package."""
    pdfs = [(pdf_filename, pdf_bytes)] if pdf_bytes and pdf_filename else []
    dwgs = [(dwg_filename, dwg_bytes)] if dwg_bytes and dwg_filename else []
    return parse_drawing_package(
        staging_dir=staging_dir,
        pdf_files=pdfs,
        dwg_files=dwgs,
        oda_converter_path=oda_converter_path,
    )
