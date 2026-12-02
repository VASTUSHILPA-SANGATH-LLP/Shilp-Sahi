"""Direct live Archicad BIM extractor replacing Vision AI / PDF / CAD guessing."""

from __future__ import annotations

from typing import Any

from .drawing_parser import CANONICAL_PARAMETERS

_NON_HABITABLE_ZONE_WORDS = (
    "toilet", "wc", "bath", "pantry", "kitchenette", "wiw", "wardrobe",
    "store", "closet", "janitor", "shaft", "lift", "stair", "electrical",
    "foyer", "entrance", "passage", "corridor", "balcony", "kitchen",
)


def extract_from_live_archicad(project_name_override: str | None = None) -> dict[str, Any]:
    """Connect to the open Archicad instance and map 3D BIM elements to CANONICAL_PARAMETERS."""
    try:
        from archicad import ACConnection
    except ImportError as exc:
        raise RuntimeError(
            "The 'archicad' Python package is missing in .venv. Run: uv pip install archicad"
        ) from exc

    port = ACConnection.find_first_port() if hasattr(ACConnection, "find_first_port") else None
    if port:
        conn = ACConnection.connect(port)
    else:
        arg_port = ACConnection.port_from_args() if hasattr(ACConnection, "port_from_args") else None
        valid_ports = ACConnection._port_range() if hasattr(ACConnection, "_port_range") else ()
        if arg_port is not None and valid_ports and arg_port not in valid_ports:
            conn = None
        else:
            conn = ACConnection.connect()
    if not conn:
        raise RuntimeError(
            "Could not connect to Archicad. Open your .pla/.pln project in Archicad first."
        )

    acc = conn.commands
    all_props = acc.GetAllPropertyNames()
    builtin_map = {
        p.nonLocalizedName: p
        for p in all_props
        if getattr(p, "type", "") == "BuiltIn" and getattr(p, "nonLocalizedName", None)
    }

    stair_prop_names = sorted(
        n for n in builtin_map if "stair" in n.lower() and "width" in n.lower()
    )
    zone_name_candidates = [
        n for n in ("Zone_ZoneName", "Zone_ZoneNumber", "General_Name", "IdAndCategories_Name")
        if n in builtin_map
    ] + sorted(n for n in builtin_map if "zone" in n.lower() and "name" in n.lower())
    zone_area_candidates = [
        n for n in ("Zone_MeasuredArea", "Zone_CalculatedArea", "Zone_NetArea", "General_Area")
        if n in builtin_map
    ] + sorted(n for n in builtin_map if "zone" in n.lower() and "area" in n.lower())

    def _get_elements(elem_type: str, prop_names: list[str]) -> list[dict[str, Any]]:
        elems = acc.GetElementsByType(elem_type) or []
        if not elems:
            return []
        dedup = [n for n in dict.fromkeys(prop_names) if n in builtin_map]
        if not dedup:
            return [{"guid": e.elementId.guid, "_elem": e} for e in elems]
        pids = acc.GetPropertyIds([builtin_map[n] for n in dedup])
        vals = acc.GetPropertyValuesOfElements(elems, pids)
        rows: list[dict[str, Any]] = []
        for elem, prop_list in zip(elems, vals):
            row: dict[str, Any] = {"guid": elem.elementId.guid, "_elem": elem}
            for name, item in zip(dedup, prop_list.propertyValues):
                pv = getattr(item, "propertyValue", None)
                row[name] = getattr(pv, "value", None)
            rows.append(row)
        return rows

    zones = _get_elements("Zone", zone_name_candidates + zone_area_candidates)
    doors = _get_elements("Door", ["General_Width", "General_Height"])
    windows = _get_elements("Window", ["General_Width", "General_Height"])
    stairs = _get_elements("Stair", stair_prop_names + ["General_Width"])
    objects = _get_elements("Object", ["IdAndCategories_LibraryPartName"])

    building_height_m: float | None = None
    exit_count: int | None = None

    if hasattr(acc, "Get3DBoundingBoxes"):
        walls = acc.GetElementsByType("Wall") or []
        slabs = acc.GetElementsByType("Slab") or []
        roofs = acc.GetElementsByType("Roof") or []
        struct_elems = walls + slabs + roofs

        if struct_elems:
            bboxes = acc.Get3DBoundingBoxes([e.elementId for e in struct_elems])
            valid_boxes = [getattr(b, "boundingBox3D", b) for b in bboxes if getattr(b, "boundingBox3D", b) is not None]
            if valid_boxes:
                min_z = min(b.zMin for b in valid_boxes)
                max_z = max(b.zMax for b in valid_boxes)
                bh = round(max_z - max(0.0, min_z), 3)
                if 2.0 <= bh <= 150.0:
                    building_height_m = bh

        # Ground-floor exterior Wall envelope (excludes roof overhangs) for exit_count
        if walls and doors:
            wall_boxes_raw = acc.Get3DBoundingBoxes([w.elementId for w in walls])
            wall_boxes = [getattr(b, "boundingBox3D", b) for b in wall_boxes_raw if getattr(b, "boundingBox3D", b) is not None]
            if wall_boxes:
                above_ground = [b.zMin for b in wall_boxes if b.zMin >= -0.3]
                ground_z = min(above_ground) if above_ground else min(b.zMin for b in wall_boxes)
                gf_walls = [
                    b for b in wall_boxes
                    if ground_z - 0.5 <= b.zMin <= ground_z + 2.0 and b.zMax >= ground_z + 1.0
                ] or wall_boxes
                min_x = min(b.xMin for b in gf_walls)
                max_x = max(b.xMax for b in gf_walls)
                min_y = min(b.yMin for b in gf_walls)
                max_y = max(b.yMax for b in gf_walls)

                door_boxes = acc.Get3DBoundingBoxes([d["_elem"].elementId for d in doors])
                gf_exits = 0
                for d, db_raw in zip(doors, door_boxes):
                    db = getattr(db_raw, "boundingBox3D", db_raw)
                    w = d.get("General_Width")
                    if db is None or not isinstance(w, (int, float)) or w < 0.9:
                        continue
                    if db.zMin < ground_z - 0.5 or db.zMin > ground_z + 2.0:
                        continue
                    cx = (db.xMin + db.xMax) / 2.0
                    cy = (db.yMin + db.yMax) / 2.0
                    if (
                        abs(cx - min_x) <= 1.2 or abs(cx - max_x) <= 1.2
                        or abs(cy - min_y) <= 1.2 or abs(cy - max_y) <= 1.2
                    ):
                        gf_exits += 1
                exit_count = gf_exits

    habitable_zones: list[tuple[float, str]] = []
    for z in zones:
        zname = next((str(z[k]).strip() for k in zone_name_candidates if z.get(k)), "")
        zarea = next((z[k] for k in zone_area_candidates if isinstance(z.get(k), (int, float)) and z[k] > 0), None)
        if not zname or zarea is None or zarea < 5.0:
            continue
        if any(nw in zname.lower() for nw in _NON_HABITABLE_ZONE_WORDS):
            continue
        habitable_zones.append((round(float(zarea), 2), zname))
    habitable_zones.sort(key=lambda x: x[0])

    wc_count = 0
    wash_basin_count = 0
    urinal_count = 0
    for o in objects:
        lib_name = str(o.get("IdAndCategories_LibraryPartName") or "").lower()
        if any(k in lib_name for k in ("wc", "water closet", "toilet", "commode")):
            wc_count += 1
        if any(k in lib_name for k in ("basin", "sink", "wash")):
            wash_basin_count += 1
        if "urinal" in lib_name:
            urinal_count += 1

    door_widths = [d["General_Width"] for d in doors if isinstance(d.get("General_Width"), (int, float)) and d["General_Width"] > 0]
    window_widths = [w["General_Width"] for w in windows if isinstance(w.get("General_Width"), (int, float)) and w["General_Width"] > 0]

    stair_widths: list[float] = []
    for s in stairs:
        for k, v in s.items():
            if k in ("guid", "_elem") or not isinstance(v, (int, float)):
                continue
            val_m = v / 1000.0 if v > 20.0 else float(v)
            if 0.6 <= val_m <= 5.0:
                stair_widths.append(round(val_m, 3))

    extracted_values: dict[str, tuple[float | int | None, str]] = {
        "staircase_width_m": (min(stair_widths) if stair_widths else None, f"Archicad Stair element ({len(stairs)} stair(s))"),
        "stair_count": (len(stairs) if stairs else None, f"Archicad Stair elements ({len(stairs)})"),
        "exit_count": (exit_count, "Archicad Ground-Floor Perimeter Doors (>= 0.9m)"),
        "door_min_width_m": (round(min(door_widths), 3) if door_widths else None, f"Archicad Door elements ({len(doors)} total)"),
        "window_min_width_m": (round(min(window_widths), 3) if window_widths else None, f"Archicad Window elements ({len(windows)} total)"),
        "wc_count": (wc_count if wc_count > 0 else None, f"Archicad Plumbing Objects ({wc_count} WC)"),
        "wash_basin_count": (wash_basin_count if wash_basin_count > 0 else None, f"Archicad Plumbing Objects ({wash_basin_count} Basin)"),
        "habitable_room_area_sqm": (
            habitable_zones[0][0] if habitable_zones else None,
            f"Archicad Zone: {habitable_zones[0][1]}" if habitable_zones else "No Zone elements found in BIM",
        ),
        "building_height_m": (building_height_m, "Archicad 3D Structural Bounding Box (Walls/Slabs/Roofs)"),
    }

    master_params: dict[str, dict[str, Any]] = {}
    for pdef in CANONICAL_PARAMETERS:
        key = pdef["key"]
        val, loc = extracted_values.get(key, (None, ""))
        master_params[key] = {
            "value": val,
            "unit": pdef["unit"],
            "label": pdef["label"],
            "source": "Archicad Live BIM" if val is not None else "Not in BIM",
            "sheet_name": "Archicad Live Model",
            "page_number": 1,
            "bbox": None,
            "location_label": loc if val is not None else "",
        }

    project_name = (project_name_override or "").strip() or "Archicad BIM Project"
    return {
        "project_name": project_name,
        "drawing_no": "BIM-MODEL",
        "sheet_title": f"{project_name} (Live Archicad Model)",
        "suggested_packs": ["national_nbc_2026"],
        "page_count": 1,
        "sheet_size": "BIM",
        "oda_status": "not_needed",
        "working_pdf_path": "",
        "vlm_status": None,
        "bim_summary": {
            "zone_count": len(zones),
            "stair_count": len(stairs),
            "total_door_count": len(doors),
            "total_window_count": len(windows),
            "wc_count": wc_count,
            "wash_basin_count": wash_basin_count,
            "urinal_count": urinal_count,
            "habitable_room_name": f"{habitable_zones[0][1]} ({habitable_zones[0][0]} sqm)" if habitable_zones else None,
        },
        "master_parameters": master_params,
        "parameters": master_params,
    }
