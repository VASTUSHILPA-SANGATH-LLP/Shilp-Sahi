"""Generate deterministic synthetic Excel, DXF, and vector PDF fixtures in samples/."""

from __future__ import annotations

from pathlib import Path
import sys

import ezdxf
import fitz
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLES_DIR = ROOT_DIR / "samples"


def _write_excel(
    out_path: Path,
    project_rows: list[tuple],
    rooms: list[list],
    doors: list[list],
    stairs: list[list],
    corridors: list[list],
    building_rows: list[tuple],
) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    fill = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
    font = Font(color="FFFFFF", bold=True)

    sheets = [
        ("Project", ["parameter", "value", "unit", "notes"], [list(r) for r in project_rows]),
        (
            "Rooms",
            [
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
            rooms,
        ),
        (
            "Doors",
            [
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
            doors,
        ),
        (
            "Stairs",
            [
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
            stairs,
        ),
        (
            "Corridors",
            [
                "corridor_id",
                "corridor_label",
                "floor",
                "clear_width_m",
                "clear_height_m",
                "travel_distance_m",
                "dead_end_length_m",
                "unit",
            ],
            corridors,
        ),
        ("Building", ["parameter", "value", "unit", "location", "notes"], [list(r) for r in building_rows]),
    ]

    for title, headers, rows in sheets:
        ws = wb.create_sheet(title=title)
        ws.append(headers)
        for idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=idx)
            c.fill = fill
            c.font = font
        for row in rows:
            ws.append(row)

    wb.save(out_path)


def _write_dxf(out_path: Path, compliant: bool) -> None:
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4  # mm
    msp = doc.modelspace()

    for layer_name in ("ROOMS", "CORRIDORS", "STAIRS", "DOORS", "META"):
        if layer_name not in doc.layers:
            doc.layers.add(layer_name)

    # Door block definition with attributes
    blk = doc.blocks.new(name="EXIT_DOOR_BLK")
    blk.add_lwpolyline([(0, 0), (1200, 0), (1200, 100), (0, 100)], close=True)
    blk.add_attdef("WIDTH", (0, -150))
    blk.add_attdef("HEIGHT", (0, -300))
    blk.add_attdef("FIRE_RATING", (0, -450))
    blk.add_attdef("SWING", (0, -600))

    # Global building notes
    msp.add_text("BUILDING HEIGHT: 24.0 m", dxfattribs={"layer": "META", "insert": (0, 14000)})
    msp.add_text("OCCUPANCY: Residential (Group A)", dxfattribs={"layer": "META", "insert": (0, 13200)})
    msp.add_text("FLOORS: 8", dxfattribs={"layer": "META", "insert": (0, 12400)})

    # Room 1: Living Room (compliant: 5000 x 4000 mm = 20 sqm; violation: 2500 x 2400 mm = 6.0 sqm)
    rw, rh = (5000, 4000) if compliant else (2500, 2400)
    msp.add_lwpolyline([(0, 0), (rw, 0), (rw, rh), (0, rh)], close=True, dxfattribs={"layer": "ROOMS"})
    msp.add_text("Living Room HT: 3.0m" if compliant else "Small Study HT: 2.3m", dxfattribs={"layer": "ROOMS", "insert": (400, 400)})

    # Corridor (compliant: 1800 mm x 20000 mm; violation: 900 mm x 42000 mm)
    cw, cl = (1800, 20000) if compliant else (900, 42000)
    msp.add_lwpolyline([(6000, 0), (6000 + cl, 0), (6000 + cl, cw), (6000, cw)], close=True, dxfattribs={"layer": "CORRIDORS"})
    corridor_txt = "Main Corridor HT: 2.6m DE: 6.0m" if compliant else "Narrow Corridor HT: 2.1m DE: 16.0m"
    msp.add_text(corridor_txt, dxfattribs={"layer": "CORRIDORS", "insert": (6500, 300)})

    # Staircase (compliant: 1500 mm wide, T=300 R=150; violation: 850 mm wide, T=210 R=210)
    sw = 1500 if compliant else 850
    msp.add_lwpolyline([(0, 6000), (4500, 6000), (4500, 6000 + sw), (0, 6000 + sw)], close=True, dxfattribs={"layer": "STAIRS"})
    stair_txt = "Internal Staircase TREAD: 300mm RISER: 150mm" if compliant else "Internal Staircase TREAD: 210mm RISER: 210mm"
    msp.add_text(stair_txt, dxfattribs={"layer": "STAIRS", "insert": (300, 6300)})

    # Door inserts (2 exit doors when compliant, 1 narrow door when non-compliant)
    d1 = msp.add_blockref("EXIT_DOOR_BLK", (6000, 0), dxfattribs={"layer": "DOORS"})
    d1.add_auto_attribs(
        {
            "WIDTH": "1200" if compliant else "750",
            "HEIGHT": "2100" if compliant else "1850",
            "FIRE_RATING": "120" if compliant else "30",
            "SWING": "outward" if compliant else "inward",
        }
    )
    if compliant:
        d2 = msp.add_blockref("EXIT_DOOR_BLK", (18000, 0), dxfattribs={"layer": "DOORS"})
        d2.add_auto_attribs({"WIDTH": "1200", "HEIGHT": "2100", "FIRE_RATING": "120", "SWING": "outward"})

    doc.saveas(out_path)


def _write_vector_pdf(out_path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    lines = [
        "SCHEMATIC FLOOR PLAN - VECTOR PDF BETA TEST",
        "BUILDING HEIGHT: 21.0 m",
        "LIVING ROOM 4.5 x 3.6 m",
        "BEDROOM 3.5 x 3.2 m",
        "CORRIDOR WIDTH: 1.6 m",
        "STAIRCASE WIDTH: 1.4 m",
        "EXIT DOOR WIDTH: 1.1 m",
        "TRAVEL DISTANCE: 22.0 m",
    ]
    y = 72
    for ln in lines:
        page.insert_text((50, y), ln, fontsize=11)
        y += 22
    doc.save(out_path)
    doc.close()


def generate_all() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    _write_excel(
        SAMPLES_DIR / "sample_compliant.xlsx",
        project_rows=[
            ("project_name", "Compliant Tower A", "", ""),
            ("occupancy_group", "Residential (Group A)", "", ""),
            ("building_height_m", 24.0, "m", ""),
            ("floors_above_ground", 8, "count", ""),
            ("basements", 1, "count", ""),
            ("total_bua_sqm", 6000.0, "sqm", ""),
            ("plot_area_sqm", 3000.0, "sqm", ""),
            ("is_high_rise", "yes", "bool", ""),
            ("sprinklered", "yes", "bool", ""),
        ],
        rooms=[
            ["R-101", "Living Room", "habitable", "Floor 1", 22.5, 3.2, 3.0, 4.5, 2.7, "sqm/m"],
            ["R-102", "Master Bedroom", "habitable", "Floor 1", 16.0, 3.0, 3.0, 3.2, 2.0, "sqm/m"],
            ["B-01", "Basement Pump Room", "basement", "Basement B1", 28.0, 4.0, 2.6, 0.0, 0.0, "sqm/m"],
        ],
        doors=[
            ["D-101", "Main Stair Exit Door", "exit", "Floor 1", 1.2, 2.1, "yes", 120, "m"],
            ["D-102", "Fire Stair Door", "fire_exit", "Floor 1", 1.2, 2.1, "yes", 120, "m"],
        ],
        stairs=[
            ["ST-01", "Staircase A", "internal", 1.5, 300, 150, 1.0, 2.4, 3.5],
            ["ST-02", "Staircase B", "internal", 1.5, 300, 150, 1.0, 2.4, 3.5],
        ],
        corridors=[
            ["C-101", "North Corridor", "Floor 1", 1.8, 2.6, 20.0, 5.0, "m"],
        ],
        building_rows=[
            ("exit_count", 2, "count", "Typical Floor", ""),
            ("basement_exit_count", 2, "count", "Basement B1", ""),
            ("exit_ramp_max_slope_ratio", 0.08, "ratio", "Ramp", ""),
            ("ramp_handrail_present", "yes", "bool", "Ramp", ""),
            ("max_compartment_area_sqm", 1100, "sqm", "Floor 1", ""),
            ("refuge_area_sqm", 40, "sqm", "Refuge", ""),
            ("fire_water_tank_litres", 150000, "L", "UGT", ""),
            ("passenger_lift_count", 2, "count", "Core", ""),
            ("firemans_lift_present", "yes", "bool", "Core", ""),
            ("domestic_water_tank_litres", 90000, "L", "UGT", ""),
            ("wc_count", 16, "count", "Core", ""),
            ("wash_basin_count", 16, "count", "Core", ""),
            ("percolation_pit_count", 4, "count", "Site", ""),
            ("waste_collection_area_sqm", 20, "sqm", "Utility", ""),
            ("far_achieved", 2.0, "ratio", "Site", ""),
            ("ground_coverage_pct", 30.0, "%", "Site", ""),
            ("front_setback_m", 9.0, "m", "Site", ""),
            ("parking_ecs_provided", 60, "ECS", "Basement", ""),
            ("access_road_width_m", 12.0, "m", "Road", ""),
            ("green_cover_pct", 18.0, "%", "Site", ""),
        ],
    )

    _write_excel(
        SAMPLES_DIR / "sample_violations.xlsx",
        project_rows=[
            ("project_name", "Violation Block B", "", ""),
            ("occupancy_group", "Residential (Group A)", "", ""),
            ("building_height_m", 24.0, "m", ""),
            ("floors_above_ground", 8, "count", ""),
            ("basements", 0, "count", ""),
            ("total_bua_sqm", 9600.0, "sqm", ""),
            ("plot_area_sqm", 3000.0, "sqm", ""),
            ("is_high_rise", "yes", "bool", ""),
            ("sprinklered", "no", "bool", ""),
        ],
        rooms=[
            ["R-101", "Undersized Bedroom", "habitable", "Floor 1", 6.5, 1.9, 2.2, 0.4, 0.2, "sqm/m"],
        ],
        doors=[
            ["D-101", "Narrow Exit Door", "exit", "Floor 1", 750, 1850, "no", 30, "mm"],
        ],
        stairs=[
            ["ST-01", "Steep Narrow Stair", "internal", 0.85, 210, 215, 0.7, 1.9, 1.0],
        ],
        corridors=[
            ["C-101", "Long Narrow Corridor", "Floor 1", 0.9, 2.0, 48.0, 18.0, "m"],
        ],
        building_rows=[
            ("exit_count", 1, "count", "Typical Floor", ""),
            ("far_achieved", 3.2, "ratio", "Site", ""),
            ("ground_coverage_pct", 58.0, "%", "Site", ""),
            ("front_setback_m", 3.0, "m", "Site", ""),
            ("access_road_width_m", 4.5, "m", "Road", ""),
        ],
    )

    _write_dxf(SAMPLES_DIR / "sample_compliant.dxf", compliant=True)
    _write_dxf(SAMPLES_DIR / "sample_violations.dxf", compliant=False)
    _write_vector_pdf(SAMPLES_DIR / "sample_vector_beta.pdf")
    print(f"Generated sample fixtures in {SAMPLES_DIR}")


if __name__ == "__main__":
    generate_all()
