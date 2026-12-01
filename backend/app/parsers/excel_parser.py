"""Excel template generator, inspector, and deterministic parser."""

from __future__ import annotations

from io import BytesIO
import re
from typing import Any
from zipfile import BadZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils.exceptions import InvalidFileException

from .models import (
    BuildingTotalsFact,
    CorridorFact,
    DoorFact,
    FactValue,
    ProjectAttributes,
    ProjectFacts,
    RoomFact,
    StairFact,
)
from .units import (
    AREA_TO_SQM,
    LENGTH_TO_M,
    TIME_TO_MIN,
    VOLUME_TO_LITRES,
    ParserError,
    convert_value,
    normalize_unit_name,
    parse_bool_value,
    parse_numeric_with_unit,
)

TEMPLATE_SHEETS: dict[str, list[str]] = {
    "Project": ["parameter", "value", "unit", "notes"],
    "Rooms": [
        "room_id",
        "room_name",
        "room_type",
        "floor",
        "area_sqm",
        "min_width_m",
        "clear_height_m",
        "window_area_sqm",
        "operable_window_area_sqm",
        "unit",
    ],
    "Doors": [
        "door_id",
        "door_label",
        "door_type",
        "floor",
        "clear_width_m",
        "clear_height_m",
        "swing_outward",
        "fire_rating_min",
        "unit",
    ],
    "Stairs": [
        "stair_id",
        "stair_label",
        "stair_type",
        "clear_width_m",
        "tread_mm",
        "riser_mm",
        "handrail_height_m",
        "headroom_m",
        "opening_separation_m",
    ],
    "Corridors": [
        "corridor_id",
        "corridor_label",
        "floor",
        "clear_width_m",
        "clear_height_m",
        "travel_distance_m",
        "dead_end_length_m",
        "unit",
    ],
    "Building": ["parameter", "value", "unit", "location", "notes"],
}

DEFAULT_PROJECT_ROWS = [
    ("project_name", "Sample Tower", "", "Building or block name"),
    ("occupancy_group", "Residential (Group A)", "", "NBC occupancy classification"),
    ("occupancy_subtype", "A-4 Apartment", "", "Subdivision e.g. A-2, A-4, E-1"),
    ("building_height_m", 24.0, "m", "Measured from ground to top habitable floor/terrace"),
    ("floors_above_ground", 8, "count", "Total storeys above ground"),
    ("basements", 1, "count", "Number of basement levels"),
    ("total_bua_sqm", 6400.0, "sqm", "Total built-up area"),
    ("plot_area_sqm", 3200.0, "sqm", "Net plot area"),
    ("is_high_rise", "yes", "bool", "True if building height > 15 m"),
    ("sprinklered", "yes", "bool", "Automatic sprinkler system provided"),
    ("climate_zone", "Hot-Dry", "", "Optional SP 7 climate zone"),
    ("city", "Ahmedabad", "", "Municipality / local jurisdiction"),
    ("authority", "AUDA / GDCR", "", "Governing local development authority"),
]

DEFAULT_BUILDING_ROWS = [
    ("exit_count", 2, "count", "Typical Floor", "Number of independent fire exits"),
    ("basement_exit_count", 2, "count", "Basement B1", "Separate protected basement exits"),
    ("exit_ramp_max_slope_ratio", 0.08, "ratio", "Ground Exit Ramp", "Rise/run gradient"),
    ("ramp_handrail_present", "yes", "bool", "Exit Ramp", "Both sides handrail check"),
    ("max_compartment_area_sqm", 1200, "sqm", "Typical Floor", "Largest single fire compartment"),
    ("refuge_area_sqm", 45, "sqm", "Refuge Floor", "Net clear refuge area"),
    ("fire_water_tank_litres", 150000, "L", "Utility Block", "Static fire reserve tank"),
    ("passenger_lift_count", 2, "count", "Core A", "Passenger lifts"),
    ("firemans_lift_present", "yes", "bool", "Core A", "Dedicated fireman's lift"),
    ("domestic_water_tank_litres", 90000, "L", "UGT + OHT", "Domestic storage reserve"),
    ("wc_count", 16, "count", "Common & Cores", "Total water closets"),
    ("wash_basin_count", 16, "count", "Common & Cores", "Total wash basins"),
    ("percolation_pit_count", 4, "count", "Site Perimeter", "Rainwater recharge wells"),
    ("waste_collection_area_sqm", 20, "sqm", "Ground Utility", "Solid waste room area"),
    ("far_achieved", 2.0, "ratio", "Master Plan", "Achieved FAR / FSI"),
    ("ground_coverage_pct", 32.0, "%", "Master Plan", "Ground coverage percentage"),
    ("front_setback_m", 9.0, "m", "Master Plan", "Front open margin"),
    ("parking_ecs_provided", 64, "ECS", "Basement + Stilt", "Equivalent car spaces"),
    ("access_road_width_m", 12.0, "m", "Road Section", "Fire tender access road width"),
    ("green_cover_pct", 18.0, "%", "Landscape Plan", "Softscape / plantation area"),
]


def generate_template_bytes() -> bytes:
    """Create the standardized multi-sheet Excel input template."""
    wb = Workbook()
    default_sheet = wb.active
    wb.remove(default_sheet)

    header_fill = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    for sheet_name, headers in TEMPLATE_SHEETS.items():
        ws = wb.create_sheet(title=sheet_name)
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            ws.column_dimensions[cell.column_letter].width = 22

        if sheet_name == "Project":
            for row in DEFAULT_PROJECT_ROWS:
                ws.append(list(row))
        elif sheet_name == "Building":
            for row in DEFAULT_BUILDING_ROWS:
                ws.append(list(row))
        elif sheet_name == "Rooms":
            ws.append(["R-101", "Living Room", "habitable", "1st Floor", 22.5, 3.2, 3.0, 4.5, 2.7, "sqm/m"])
        elif sheet_name == "Doors":
            ws.append(["D-101", "Staircase Exit Door", "exit", "1st Floor", 1.2, 2.1, "yes", 120, "m"])
        elif sheet_name == "Stairs":
            ws.append(["ST-01", "Main Staircase 1", "internal", 1.5, 300, 150, 1.0, 2.4, 3.5])
        elif sheet_name == "Corridors":
            ws.append(["C-101", "Main Lobby Corridor", "1st Floor", 1.8, 2.6, 22.0, 6.0, "m"])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


_SHEET_ALIASES: dict[str, tuple[str, ...]] = {
    "project": ("project", "building info", "project info", "summary", "attributes", "metadata"),
    "rooms": ("rooms", "room", "spaces", "room schedule", "area statement"),
    "doors": ("doors", "door", "door schedule", "exit doors"),
    "stairs": ("stairs", "stair", "staircase", "staircases", "staircase schedule"),
    "corridors": ("corridors", "corridor", "passages", "egress corridors"),
    "building": ("building", "building totals", "totals", "site", "external", "metrics"),
}

_COL_SYNONYMS: dict[str, tuple[str, ...]] = {
    "parameter": ("parameter", "param", "metric", "attribute", "key", "item", "name"),
    "value": ("value", "val", "measured", "provided", "reading", "qty"),
    "unit": ("unit", "units", "uom"),
    "location": ("location", "floor", "level", "zone", "block"),
    "room_id": ("room_id", "id", "code", "room no"),
    "room_name": ("room_name", "name", "room", "space", "label", "description"),
    "room_type": ("room_type", "type", "category", "use"),
    "area_sqm": ("area_sqm", "area", "carpet area", "floor area", "area m2", "area_sqft"),
    "min_width_m": ("min_width_m", "min_width", "width", "clear_width", "width_m"),
    "clear_height_m": ("clear_height_m", "clear_height", "height", "ceiling_height", "height_m"),
    "window_area_sqm": ("window_area_sqm", "window_area", "glazing_area"),
    "operable_window_area_sqm": ("operable_window_area_sqm", "operable_area", "ventilation_area", "openable_area"),
    "door_id": ("door_id", "id", "mark", "tag"),
    "door_label": ("door_label", "label", "door_name", "name", "description"),
    "door_type": ("door_type", "type", "category"),
    "clear_width_m": ("clear_width_m", "clear_width", "width", "width_m", "width_mm"),
    "swing_outward": ("swing_outward", "outward_swing", "swing", "egress_swing"),
    "fire_rating_min": ("fire_rating_min", "fire_rating", "rating_min", "fd_rating"),
    "stair_id": ("stair_id", "id", "tag"),
    "stair_label": ("stair_label", "label", "name", "staircase"),
    "stair_type": ("stair_type", "type", "category"),
    "tread_mm": ("tread_mm", "tread", "going", "tread_width"),
    "riser_mm": ("riser_mm", "riser", "riser_height"),
    "handrail_height_m": ("handrail_height_m", "handrail_height", "handrail"),
    "headroom_m": ("headroom_m", "headroom", "clear_headroom"),
    "opening_separation_m": ("opening_separation_m", "separation_m", "distance_to_opening"),
    "corridor_id": ("corridor_id", "id", "tag"),
    "corridor_label": ("corridor_label", "label", "name", "corridor"),
    "travel_distance_m": ("travel_distance_m", "travel_distance", "max_travel"),
    "dead_end_length_m": ("dead_end_length_m", "dead_end", "dead_end_m"),
}


def _norm_header(name: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name or "").strip().lower()).strip("_")


def _open_workbook_safe(file_bytes: bytes, filename: str):
    if not file_bytes:
        raise ParserError("Uploaded Excel file is empty (0 bytes).", hint="Upload a populated .xlsx workbook.")
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in ("xlsx", "xlsm"):
        raise ParserError(
            f"Unsupported Excel extension '.{ext or 'unknown'}'. Only .xlsx/.xlsm workbooks are supported.",
            hint="Download and fill the standard Input template.xlsx.",
        )
    try:
        return load_workbook(BytesIO(file_bytes), data_only=True, read_only=True)
    except (InvalidFileException, BadZipFile, KeyError, OSError, EOFError) as exc:
        raise ParserError(
            f"Could not read Excel file '{filename}': {exc}",
            hint="Ensure the file is a valid, unencrypted .xlsx workbook.",
        ) from exc


def _suggest_sheet_role(sheet_name: str, headers: list[str]) -> str | None:
    low = sheet_name.strip().lower()
    for role, aliases in _SHEET_ALIASES.items():
        if low in aliases or any(a in low for a in aliases):
            return role
    norm_headers = {_norm_header(h) for h in headers}
    if {"parameter", "value"}.issubset(norm_headers):
        return "building"
    if any("room" in h for h in norm_headers):
        return "rooms"
    if any("door" in h for h in norm_headers):
        return "doors"
    if any("stair" in h or "tread" in h for h in norm_headers):
        return "stairs"
    if any("corridor" in h or "travel" in h for h in norm_headers):
        return "corridors"
    return None


def _map_columns(headers: list[str], overrides: dict[str, str] | None = None) -> dict[str, int]:
    """Map canonical field names to 0-based column indices."""
    col_map: dict[str, int] = {}
    norm_to_idx = {_norm_header(h): i for i, h in enumerate(headers) if str(h or "").strip()}
    if overrides:
        for canonical, user_col in overrides.items():
            idx = norm_to_idx.get(_norm_header(user_col))
            if idx is not None:
                col_map[canonical] = idx

    for canonical, synonyms in _COL_SYNONYMS.items():
        if canonical in col_map:
            continue
        for syn in synonyms:
            norm_syn = _norm_header(syn)
            if norm_syn in norm_to_idx:
                col_map[canonical] = norm_to_idx[norm_syn]
                break
    return col_map


def inspect_excel(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Return sheet names, headers, first 10 preview rows, and suggested mappings."""
    wb = _open_workbook_safe(file_bytes, filename)
    try:
        sheets_info: list[dict[str, Any]] = []
        suggested_sheets: dict[str, str] = {}
        for title in wb.sheetnames:
            ws = wb[title]
            rows_iter = ws.iter_rows(values_only=True)
            header_row = next(rows_iter, None)
            if not header_row:
                sheets_info.append({"name": title, "headers": [], "preview_rows": []})
                continue
            headers = [str(c).strip() if c is not None else "" for c in header_row]
            preview: list[list[Any]] = []
            for _ in range(10):
                row = next(rows_iter, None)
                if row is None:
                    break
                if any(v is not None and str(v).strip() != "" for v in row):
                    preview.append(["" if v is None else v for v in row[: len(headers)]])

            role = _suggest_sheet_role(title, headers)
            if role and role not in suggested_sheets:
                suggested_sheets[role] = title
            sheets_info.append(
                {
                    "name": title,
                    "suggested_role": role,
                    "headers": headers,
                    "preview_rows": preview,
                }
            )
        return {
            "file_name": filename,
            "file_type": "xlsx",
            "sheets": sheets_info,
            "suggested_mapping": {"sheets": suggested_sheets},
        }
    finally:
        wb.close()


def _cell(row: tuple[Any, ...], idx: int | None) -> Any:
    if idx is None or idx >= len(row):
        return None
    return row[idx]


def _unit_family(u: str | None) -> str | None:
    if not u:
        return None
    low = (normalize_unit_name(u) or u).lower()
    if low in LENGTH_TO_M:
        return "length"
    if low in AREA_TO_SQM:
        return "area"
    if low in VOLUME_TO_LITRES:
        return "volume"
    if low in TIME_TO_MIN:
        return "time"
    return None


def _pick_compatible_unit(raw_sheet_unit: str | None, expected_unit: str) -> str:
    if not raw_sheet_unit:
        return expected_unit
    exp_fam = _unit_family(expected_unit)
    parts = [p.strip() for p in re.split(r"[/,;]+", raw_sheet_unit) if p.strip()]
    if exp_fam:
        for p in parts:
            norm_p = normalize_unit_name(p)
            if _unit_family(norm_p) == exp_fam:
                return norm_p or expected_unit
        return expected_unit
    return normalize_unit_name(parts[0]) or expected_unit


def _normalize_fact(val: Any, unit: str | None, expected_unit: str, source: str, location: str) -> FactValue | None:
    if expected_unit == "bool":
        parsed = parse_bool_value(val)
        if parsed is None:
            return None
        return FactValue(value=parsed, unit="bool", source=source, location=location, confidence=1.0)

    default_u = _pick_compatible_unit(unit, expected_unit)
    num, parsed_unit = parse_numeric_with_unit(val, default_unit=default_u)
    if num is None:
        return None
    final_val = num
    final_unit = parsed_unit or expected_unit
    try:
        if expected_unit and final_unit and expected_unit not in ("ratio", "%", "count", "ECS"):
            final_val, final_unit = convert_value(num, final_unit, expected_unit)
    except ValueError:
        pass
    return FactValue(value=final_val, unit=final_unit, source=source, location=location, confidence=1.0)


def parse_excel(
    file_bytes: bytes,
    filename: str,
    project_name: str | None = None,
    mapping: dict[str, Any] | None = None,
) -> ProjectFacts:
    """Parse structured Excel sheets into canonical ProjectFacts with unit normalization."""
    wb = _open_workbook_safe(file_bytes, filename)
    mapping = mapping or {}
    sheet_overrides: dict[str, str] = mapping.get("sheets", {}) if isinstance(mapping.get("sheets"), dict) else {}
    col_overrides: dict[str, dict[str, str]] = (
        mapping.get("columns", {}) if isinstance(mapping.get("columns"), dict) else {}
    )

    attrs = ProjectAttributes()
    rooms: list[RoomFact] = []
    doors: list[DoorFact] = []
    stairs: list[StairFact] = []
    corridors: list[CorridorFact] = []
    building_facts: dict[str, FactValue] = {}
    warnings: list[str] = []
    recognized_sheets = 0

    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows_iter = ws.iter_rows(values_only=True)
            header_row = next(rows_iter, None)
            if not header_row:
                continue
            headers = [str(c).strip() if c is not None else "" for c in header_row]
            role = None
            for k, v in sheet_overrides.items():
                if v == sheet_name:
                    role = k
                    break
            if role is None:
                role = _suggest_sheet_role(sheet_name, headers)
            if role is None:
                continue

            recognized_sheets += 1
            cmap = _map_columns(headers, col_overrides.get(role))

            for row_idx, row in enumerate(rows_iter, start=2):
                if not any(v is not None and str(v).strip() != "" for v in row):
                    continue
                loc = f"{sheet_name}!Row {row_idx}"

                if role == "project":
                    key = _norm_header(_cell(row, cmap.get("parameter")))
                    raw_val = _cell(row, cmap.get("value"))
                    unit_val = normalize_unit_name(str(_cell(row, cmap.get("unit")) or ""))
                    if not key or raw_val is None or str(raw_val).strip() == "":
                        continue
                    if key == "project_name":
                        attrs.occupancy_group = attrs.occupancy_group
                        if not project_name:
                            project_name = str(raw_val).strip()
                    elif key == "occupancy_group":
                        attrs.occupancy_group = str(raw_val).strip()
                    elif key == "occupancy_subtype":
                        attrs.occupancy_subtype = str(raw_val).strip()
                    elif key == "building_height_m":
                        fv = _normalize_fact(raw_val, unit_val, "m", "excel", loc)
                        if fv and isinstance(fv.value, (int, float)):
                            attrs.building_height_m = float(fv.value)
                    elif key in ("floors_above_ground", "basements"):
                        num, _ = parse_numeric_with_unit(raw_val)
                        if num is not None:
                            setattr(attrs, key, int(num))
                    elif key in ("total_bua_sqm", "plot_area_sqm"):
                        fv = _normalize_fact(raw_val, unit_val, "sqm", "excel", loc)
                        if fv and isinstance(fv.value, (int, float)):
                            setattr(attrs, key, float(fv.value))
                    elif key in ("is_high_rise", "sprinklered"):
                        b = parse_bool_value(raw_val)
                        if b is not None:
                            setattr(attrs, key, b)
                    elif key in ("climate_zone", "city", "authority"):
                        setattr(attrs, key, str(raw_val).strip())

                elif role == "building":
                    key = _norm_header(_cell(row, cmap.get("parameter")))
                    raw_val = _cell(row, cmap.get("value"))
                    unit_val = normalize_unit_name(str(_cell(row, cmap.get("unit")) or ""))
                    row_loc = str(_cell(row, cmap.get("location")) or loc)
                    if not key or raw_val is None or str(raw_val).strip() == "":
                        continue
                    expected = "m"
                    if "pct" in key:
                        expected = "%"
                    elif "litres" in key or "tank" in key:
                        expected = "L"
                    elif "area" in key:
                        expected = "sqm"
                    elif "count" in key or "ecs" in key:
                        expected = "count" if "count" in key else "ECS"
                    elif "present" in key or "bool" == (unit_val or ""):
                        expected = "bool"
                    elif "ratio" in key or "far" in key:
                        expected = "ratio"

                    fv = _normalize_fact(raw_val, unit_val, expected, "excel", f"{loc} ({row_loc})")
                    if fv is not None:
                        building_facts[key] = fv

                elif role == "rooms":
                    r_id = str(_cell(row, cmap.get("room_id")) or f"R-{row_idx}")
                    r_name = str(_cell(row, cmap.get("room_name")) or r_id)
                    r_type = str(_cell(row, cmap.get("room_type")) or "habitable").strip().lower()
                    r_unit = str(_cell(row, cmap.get("unit")) or "").strip() or None
                    facts: dict[str, FactValue] = {}
                    for col_key, exp_unit in (
                        ("area_sqm", "sqm"),
                        ("min_width_m", "m"),
                        ("clear_height_m", "m"),
                        ("window_area_sqm", "sqm"),
                        ("operable_window_area_sqm", "sqm"),
                    ):
                        fv = _normalize_fact(_cell(row, cmap.get(col_key)), r_unit, exp_unit, "excel", loc)
                        if fv is not None:
                            facts[col_key] = fv

                    if "area_sqm" in facts and isinstance(facts["area_sqm"].value, (int, float)) and facts["area_sqm"].value > 0:
                        area_val = float(facts["area_sqm"].value)
                        if "window_area_sqm" in facts and isinstance(facts["window_area_sqm"].value, (int, float)):
                            facts["window_to_floor_ratio"] = FactValue(
                                value=round(float(facts["window_area_sqm"].value) / area_val, 4),
                                unit="ratio",
                                source="excel",
                                location=loc,
                                confidence=1.0,
                            )
                        if "operable_window_area_sqm" in facts and isinstance(facts["operable_window_area_sqm"].value, (int, float)):
                            facts["operable_ventilation_ratio"] = FactValue(
                                value=round(float(facts["operable_window_area_sqm"].value) / area_val, 4),
                                unit="ratio",
                                source="excel",
                                location=loc,
                                confidence=1.0,
                            )
                    rooms.append(RoomFact(entity_id=r_id, label=r_name, type=r_type, location=loc, facts=facts))

                elif role == "doors":
                    d_id = str(_cell(row, cmap.get("door_id")) or f"D-{row_idx}")
                    d_label = str(_cell(row, cmap.get("door_label")) or d_id)
                    d_type = str(_cell(row, cmap.get("door_type")) or "exit").strip().lower()
                    d_unit = str(_cell(row, cmap.get("unit")) or "").strip() or None
                    facts = {}
                    for col_key, exp_unit in (
                        ("clear_width_m", "m"),
                        ("clear_height_m", "m"),
                        ("swing_outward", "bool"),
                        ("fire_rating_min", "min"),
                    ):
                        fv = _normalize_fact(_cell(row, cmap.get(col_key)), d_unit, exp_unit, "excel", loc)
                        if fv is not None:
                            facts[col_key] = fv
                    doors.append(DoorFact(entity_id=d_id, label=d_label, type=d_type, location=loc, facts=facts))

                elif role == "stairs":
                    s_id = str(_cell(row, cmap.get("stair_id")) or f"ST-{row_idx}")
                    s_label = str(_cell(row, cmap.get("stair_label")) or s_id)
                    s_type = str(_cell(row, cmap.get("stair_type")) or "internal").strip().lower()
                    facts = {}
                    for col_key, exp_unit in (
                        ("clear_width_m", "m"),
                        ("tread_mm", "mm"),
                        ("riser_mm", "mm"),
                        ("handrail_height_m", "m"),
                        ("headroom_m", "m"),
                        ("opening_separation_m", "m"),
                    ):
                        fv = _normalize_fact(_cell(row, cmap.get(col_key)), None, exp_unit, "excel", loc)
                        if fv is not None:
                            facts[col_key] = fv
                    stairs.append(StairFact(entity_id=s_id, label=s_label, type=s_type, location=loc, facts=facts))

                elif role == "corridors":
                    c_id = str(_cell(row, cmap.get("corridor_id")) or f"C-{row_idx}")
                    c_label = str(_cell(row, cmap.get("corridor_label")) or c_id)
                    c_unit = str(_cell(row, cmap.get("unit")) or "").strip() or None
                    facts = {}
                    for col_key, exp_unit in (
                        ("clear_width_m", "m"),
                        ("clear_height_m", "m"),
                        ("travel_distance_m", "m"),
                        ("dead_end_length_m", "m"),
                    ):
                        fv = _normalize_fact(_cell(row, cmap.get(col_key)), c_unit, exp_unit, "excel", loc)
                        if fv is not None:
                            facts[col_key] = fv
                    corridors.append(CorridorFact(entity_id=c_id, label=c_label, type="corridor", location=loc, facts=facts))

        if recognized_sheets == 0:
            raise ParserError(
                f"No recognizable sheets or headers found in '{filename}'.",
                hint="Download the Input template.xlsx or map your sheet names in Inspect & Map.",
            )

        if attrs.is_high_rise is None and attrs.building_height_m is not None:
            attrs.is_high_rise = attrs.building_height_m > 15.0

        if "far_achieved" not in building_facts and attrs.total_bua_sqm and attrs.plot_area_sqm and attrs.plot_area_sqm > 0:
            building_facts["far_achieved"] = FactValue(
                value=round(attrs.total_bua_sqm / attrs.plot_area_sqm, 3),
                unit="ratio",
                source="excel_derived",
                location="Project BUA / Plot Area",
                confidence=1.0,
            )

        final_name = (project_name or filename.rsplit(".", 1)[0]).strip()
        return ProjectFacts(
            project_name=final_name,
            file_name=filename,
            file_type="xlsx",
            attributes=attrs,
            rooms=rooms,
            doors=doors,
            stairs=stairs,
            corridors=corridors,
            building_totals=BuildingTotalsFact(facts=building_facts),
            warnings=warnings,
            parse_metadata={"recognized_sheets": recognized_sheets},
        )
    finally:
        wb.close()
