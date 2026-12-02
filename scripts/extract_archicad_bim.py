import json
import sys
from pathlib import Path

try:
    from archicad import ACConnection
except ImportError:
    print("Error: The 'archicad' Python package is missing. Run: pip install archicad")
    sys.exit(1)


def main():
    conn = ACConnection.connect()
    if not conn:
        print("Error: Could not connect to Archicad. Ensure Archicad is open.")
        sys.exit(1)

    acc = conn.commands

    # Helper to fetch built-in property IDs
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

    print("Discovered Stair width props:", stair_prop_names)
    print("Discovered Zone name props:", list(dict.fromkeys(zone_name_candidates)))
    print("Discovered Zone area props:", list(dict.fromkeys(zone_area_candidates)))

    def get_elements_data(elem_type: str, prop_names: list[str]) -> list[dict]:
        elems = acc.GetElementsByType(elem_type)
        if not elems:
            return []

        dedup_names = [n for n in dict.fromkeys(prop_names) if n in builtin_map]
        if not dedup_names:
            return [{"guid": e.elementId.guid, "_elem": e} for e in elems]

        pids = acc.GetPropertyIds([builtin_map[n] for n in dedup_names])
        vals = acc.GetPropertyValuesOfElements(elems, pids)

        rows = []
        for elem, prop_list in zip(elems, vals):
            row = {"guid": elem.elementId.guid, "_elem": elem}
            for name, item in zip(dedup_names, prop_list.propertyValues):
                pv = getattr(item, "propertyValue", None)
                row[name] = getattr(pv, "value", None)
            rows.append(row)
        return rows

    # 1. Extract Elements
    print("Extracting Zones...")
    zones = get_elements_data("Zone", zone_name_candidates + zone_area_candidates)
    print(f"  Zones found: {len(zones)}")

    print("Extracting Doors & Windows...")
    doors = get_elements_data("Door", ["General_Width", "General_Height"])
    windows = get_elements_data("Window", ["General_Width", "General_Height"])

    print("Extracting Stairs...")
    stairs = get_elements_data("Stair", stair_prop_names + ["General_Width"])
    if stairs:
        sample_stair = {k: v for k, v in stairs[0].items() if k not in ("guid", "_elem") and v is not None}
        print("  Sample Stair values:", sample_stair)

    print("Extracting Objects (Plumbing)...")
    objects = get_elements_data("Object", ["IdAndCategories_LibraryPartName"])

    # 2. 3D Bounding Boxes for Building Height & Ground-Floor Perimeter Exits
    building_height_m = None
    exit_count = None
    if hasattr(acc, "Get3DBoundingBoxes"):
        try:
            walls = acc.GetElementsByType("Wall") or []
            slabs = acc.GetElementsByType("Slab") or []
            roofs = acc.GetElementsByType("Roof") or []
            struct_elems = walls + slabs + roofs
            if struct_elems:
                bboxes = acc.Get3DBoundingBoxes([e.elementId for e in struct_elems])
                valid_boxes = [getattr(b, "boundingBox3D", b) for b in bboxes if getattr(b, "boundingBox3D", b) is not None]
                if valid_boxes:
                    min_x = min(b.xMin for b in valid_boxes)
                    max_x = max(b.xMax for b in valid_boxes)
                    min_y = min(b.yMin for b in valid_boxes)
                    max_y = max(b.yMax for b in valid_boxes)
                    min_z = min(b.zMin for b in valid_boxes)
                    max_z = max(b.zMax for b in valid_boxes)
                    bh = round(max_z - max(0.0, min_z), 3)
                    if 2.0 <= bh <= 150.0:
                        building_height_m = bh

                    if doors:
                        door_boxes = acc.Get3DBoundingBoxes([d["_elem"].elementId for d in doors])
                        gf_perim_exits = 0
                        for d, db_raw in zip(doors, door_boxes):
                            db = getattr(db_raw, "boundingBox3D", db_raw)
                            w = d.get("General_Width")
                            if db is None or not isinstance(w, (int, float)) or w < 0.9:
                                continue
                            if db.zMin > 1.5:  # upper floor interior/balcony door
                                continue
                            cx = (db.xMin + db.xMax) / 2.0
                            cy = (db.yMin + db.yMax) / 2.0
                            if (
                                abs(cx - min_x) <= 1.2 or abs(cx - max_x) <= 1.2
                                or abs(cy - min_y) <= 1.2 or abs(cy - max_y) <= 1.2
                            ):
                                gf_perim_exits += 1
                        exit_count = gf_perim_exits
        except Exception as exc:
            print(f"  3D BoundingBox check skipped: {exc}")

    # 3. Process Data into Schema
    non_habitable = (
        "toilet", "wc", "bath", "pantry", "wiw", "store", "closet", "shaft",
        "lift", "stair", "electrical", "foyer", "passage", "corridor", "balcony", "kitchen",
    )
    habitable_zones = []
    for z in zones:
        name = next((str(z[k]).strip() for k in zone_name_candidates if z.get(k)), "")
        area = next((z[k] for k in zone_area_candidates if isinstance(z.get(k), (int, float)) and z[k] > 0), None)
        if not name or area is None or area < 5.0:
            continue
        if any(k in name.lower() for k in non_habitable):
            continue
        habitable_zones.append((float(area), name))
    habitable_zones.sort(key=lambda x: x[0])

    wc_count = 0
    basin_count = 0
    urinal_count = 0
    for o in objects:
        lib_name = str(o.get("IdAndCategories_LibraryPartName") or "").lower()
        if any(k in lib_name for k in ("wc", "water closet", "toilet", "commode")):
            wc_count += 1
        if any(k in lib_name for k in ("basin", "sink", "wash")):
            basin_count += 1
        if "urinal" in lib_name:
            urinal_count += 1

    door_widths = [d["General_Width"] for d in doors if isinstance(d.get("General_Width"), (int, float)) and d["General_Width"] > 0]
    window_widths = [w["General_Width"] for w in windows if isinstance(w.get("General_Width"), (int, float)) and w["General_Width"] > 0]

    stair_widths = []
    for s in stairs:
        for k, v in s.items():
            if k in ("guid", "_elem") or not isinstance(v, (int, float)):
                continue
            val_m = v / 1000.0 if v > 20.0 else float(v)
            if 0.6 <= val_m <= 5.0:
                stair_widths.append(val_m)

    schema = {
        "staircase_width_m": round(min(stair_widths), 3) if stair_widths else None,
        "stair_count": len(stairs),
        "exit_count": exit_count,
        "total_door_count": len(doors),
        "total_window_count": len(windows),
        "door_min_width_m": round(min(door_widths), 3) if door_widths else None,
        "window_min_width_m": round(min(window_widths), 3) if window_widths else None,
        "wc_count": wc_count,
        "wash_basin_count": basin_count,
        "urinal_count": urinal_count,
        "habitable_room_area_sqm": round(habitable_zones[0][0], 2) if habitable_zones else None,
        "habitable_room_name": f"{habitable_zones[0][1]} ({round(habitable_zones[0][0], 2)} sqm)" if habitable_zones else None,
        "building_height_m": building_height_m,
    }

    out_path = Path("data/outputs/master_project_data.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")

    print(f"\nSuccess! BIM data extracted directly to {out_path}")
    print(json.dumps(schema, indent=2))


if __name__ == "__main__":
    main()
