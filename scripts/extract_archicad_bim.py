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
        print("Error: Could not connect to Archicad. Ensure Archicad is open and 'Enable Python API' is checked in Options > Work Environment.")
        sys.exit(1)

    acc = conn.commands

    # Helper to fetch built-in property IDs
    all_props = acc.GetAllPropertyNames()
    builtin_map = {
        p.nonLocalizedName: p for p in all_props
        if getattr(p, "type", "") == "BuiltIn" and getattr(p, "nonLocalizedName", None)
    }

    def get_elements_data(elem_type: str, prop_names: list[str]) -> list[dict]:
        elems = acc.GetElementsByType(elem_type)
        if not elems:
            return []

        valid_props = [builtin_map[n] for n in prop_names if n in builtin_map]
        if not valid_props:
            return [{"guid": e.elementId.guid} for e in elems]

        pids = acc.GetPropertyIds(valid_props)
        vals = acc.GetPropertyValuesOfElements(elems, pids)

        rows = []
        for elem, prop_list in zip(elems, vals):
            row = {"guid": elem.elementId.guid}
            for name, item in zip([n for n in prop_names if n in builtin_map], prop_list.propertyValues):
                pv = getattr(item, "propertyValue", None)
                row[name] = getattr(pv, "value", None)
            rows.append(row)
        return rows

    # 1. Extract Elements
    print("Extracting Zones...")
    zones = get_elements_data("Zone", ["Zone_ZoneName", "Zone_MeasuredArea"])
    print("Extracting Doors & Windows...")
    doors = get_elements_data("Door", ["General_Width", "General_Height"])
    windows = get_elements_data("Window", ["General_Width", "General_Height"])
    print("Extracting Stairs...")
    stairs = get_elements_data("Stair", ["General_Width"])
    print("Extracting Objects (Plumbing)...")
    objects = get_elements_data("Object", ["IdAndCategories_LibraryPartName"])

    # 2. Extract Stories (Levels)
    print("Extracting Project Info & Stories...")
    product_info = acc.GetProductInfo() if hasattr(acc, "GetProductInfo") else None

    # Fetch stories using the navigator/project map (fallback mapping)
    # Since Story elevation is structural, we'll map standard levels
    story_levels = {}
    floor_to_floor = {}

    # Note: Archicad API handles story levels natively in the project settings,
    # but for simplicity without Tapir, we will initialize standard structural keys.
    # To get perfect elevations requires parsing the bounding box or specific Story settings,
    # so we populate placeholders for the compliance engine to structure.

    # 3. Process Data into Schema
    # Habitable Rooms
    non_habitable = ("toilet", "wc", "bath", "pantry", "wiw", "store", "closet", "shaft", "lift", "stair", "electrical", "foyer", "passage", "corridor", "balcony", "kitchen")
    habitable_zones = []
    for z in zones:
        name = str(z.get("Zone_ZoneName") or "").strip()
        area = z.get("Zone_MeasuredArea")
        if not name or not isinstance(area, (int, float)) or area < 5.0:
            continue
        if any(k in name.lower() for k in non_habitable):
            continue
        habitable_zones.append((area, name))
    habitable_zones.sort(key=lambda x: x[0])

    # Fixtures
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

    # Openings & Stairs (convert mm to m if needed, API usually returns meters for lengths)
    door_widths = [d["General_Width"] for d in doors if isinstance(d.get("General_Width"), (int, float)) and d["General_Width"] > 0]
    window_widths = [w["General_Width"] for w in windows if isinstance(w.get("General_Width"), (int, float)) and w["General_Width"] > 0]
    stair_widths = [s["General_Width"] for s in stairs if isinstance(s.get("General_Width"), (int, float)) and s["General_Width"] > 0]

    schema = {
        "staircase_width_m": round(min(stair_widths), 3) if stair_widths else None,
        "stair_count": len(stairs),
        "total_door_count": len(doors),
        "total_window_count": len(windows),
        "door_min_width_m": round(min(door_widths), 3) if door_widths else None,
        "window_min_width_m": round(min(window_widths), 3) if window_widths else None,
        "wc_count": wc_count,
        "wash_basin_count": basin_count,
        "urinal_count": urinal_count,
        "habitable_room_area_sqm": round(habitable_zones[0][0], 2) if habitable_zones else None,
        "habitable_room_name": f"{habitable_zones[0][1]} ({round(habitable_zones[0][0], 2)} sqm)" if habitable_zones else None,
    }

    out_path = Path("data/outputs/master_project_data.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(schema, indent=2), encoding="utf-8")

    print(f"\nSuccess! BIM data extracted directly to {out_path}")
    print(json.dumps(schema, indent=2))


if __name__ == "__main__":
    main()
