"""Direct live Archicad BIM extractor replacing Vision AI / PDF / CAD guessing."""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..logging_config import logger
from .drawing_parser import CANONICAL_PARAMETERS

_NON_HABITABLE_ZONE_WORDS = (
    "toilet", "wc", "bath", "pantry", "kitchenette", "wiw", "wardrobe",
    "store", "closet", "janitor", "shaft", "lift", "stair", "electrical",
    "foyer", "entrance", "passage", "corridor", "balcony", "kitchen",
)

_CORRIDOR_ZONE_WORDS = ("corridor", "passage", "hallway", "lobby", "foyer", "verandah", "veranda")

_EXCLUDE_EXIT_DOOR_WORDS = (
    "toilet", "wc", "bath", "wiw", "store", "closet", "balcony",
    "terrace", "duct", "shaft", "pantry", "cupboard", "utility",
)

_EXPLICIT_EXIT_WORDS = ("exit", "main", "entrance", "entry", "front", "foyer")

_NON_HABITABLE_STORY_WORDS = (
    "foundation", "footing", "plinth", "sub", "terrace", "roof",
    "mumty", "headroom", "overhead", "tank", "oht", "parapet",
)


def _connect_live_archicad() -> Any:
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
    return conn


def _unpack_bbox(raw_box: Any) -> Any:
    if raw_box is None:
        return None
    bb = getattr(raw_box, "boundingBox3D", None)
    if bb is not None and hasattr(bb, "zMin"):
        return bb
    if hasattr(raw_box, "zMin"):
        return raw_box
    return None


def _extract_stories(conn: Any) -> list[dict[str, Any]]:
    acc = conn.commands
    act = getattr(conn, "types", None)
    acu = getattr(conn, "utilities", None)
    if not (act and acu and hasattr(acc, "GetNavigatorItemTree") and hasattr(acc, "GetStoryNavigatorItems")):
        return []
    try:
        tree = acc.GetNavigatorItemTree(act.NavigatorTreeId("ProjectMap"))
        story_nodes = acu.FindInNavigatorItemTree(tree.rootItem, lambda item: getattr(item, "type", "") == "StoryItem")
        if not story_nodes:
            return []
        wrappers = [act.NavigatorItemIdWrapper(node.navigatorItemId) for node in story_nodes]
        story_results = acc.GetStoryNavigatorItems(wrappers)
        items: list[dict[str, Any]] = []
        for sr in story_results:
            st = getattr(sr, "storyNavigatorItem", None)
            if st is None:
                continue
            lvl = getattr(st, "floorLevel", None)
            if isinstance(lvl, (int, float)):
                items.append(
                    {
                        "number": getattr(st, "floorNumber", 0),
                        "name": str(getattr(st, "name", "") or "").strip(),
                        "level": float(lvl),
                    }
                )
        if items and max(abs(it["level"]) for it in items) > 500.0:
            for it in items:
                it["level"] /= 1000.0
        items.sort(key=lambda it: it["level"])
        logger.info("Archicad stories extracted (%d): %s", len(items), [(i["number"], i["name"], i["level"]) for i in items])
        return items
    except Exception as exc:
        logger.warning("Archicad story extraction failed: %s", exc, exc_info=True)
        return []


def _compute_floor_to_floor(
    stories: list[dict[str, Any]],
    major_slabs: list[Any],
) -> tuple[float | None, str]:
    # 1. Primary: Story floorLevel deltas (habitable floor range 2.2m .. 6.0m)
    if len(stories) >= 2:
        deltas: list[float] = []
        for a, b in zip(stories, stories[1:]):
            # Skip sub-basement / foundation steps cleanly
            if a["level"] < -0.5 or any(w in a["name"].lower() for w in ("foundation", "footing")):
                continue
            d = round(b["level"] - a["level"], 3)
            if 2.2 <= d <= 6.0:
                deltas.append(d)
        if deltas:
            return min(deltas), f"Archicad Story Levels ({len(deltas)} floor span(s))"

    # 2. Fallback: Structural Slab top-Z clusters (>= 15 sqm slabs)
    if len(major_slabs) >= 2:
        z_levels = sorted(b.zMax for b in major_slabs)
        clusters: list[float] = []
        for z in z_levels:
            if not clusters or (z - clusters[-1]) > 0.25:
                clusters.append(z)
        slab_deltas = [
            round(b - a, 3)
            for a, b in zip(clusters, clusters[1:])
            if 2.2 <= (b - a) <= 6.0
        ]
        if slab_deltas:
            return min(slab_deltas), f"Archicad Structural Slab Levels ({len(slab_deltas)} floor span(s))"

    return None, ""


def _compute_parapet_height(
    wall_boxes: list[Any],
    railing_boxes: list[Any],
    major_slabs: list[Any],
    ground_z: float,
    walls_meta: list[dict[str, Any]],
    railings_meta: list[dict[str, Any]],
) -> tuple[float | None, str]:
    upper_slab_zs = sorted({round(b.zMax, 3) for b in major_slabs if b.zMax >= ground_z + 2.2})
    max_slab_z = upper_slab_zs[-1] if upper_slab_zs else None

    candidates: list[tuple[float, float, bool]] = []  # (height, span_weight, is_explicit_or_top)

    def _scan_group(boxes: list[Any], metas: list[dict[str, Any]], is_railing: bool) -> None:
        for b, meta in zip(boxes, metas):
            if b is None:
                continue
            h = round(b.zMax - b.zMin, 3)
            span = max(b.xMax - b.xMin, b.yMax - b.yMin)
            tag_text = " ".join(
                str(meta.get(k) or "")
                for k in meta
                if k not in ("guid", "_elem") and any(t in k.lower() for t in ("layer", "elementid", "name", "id"))
            ).lower()
            is_named_parapet = "parapet" in tag_text

            if b.zMin < ground_z + 2.0 and not is_named_parapet:
                continue
            if not (0.65 <= h <= 1.65) or span < 0.8:
                continue

            on_slab = False
            on_top_terrace = False
            if upper_slab_zs:
                on_slab = any(abs(b.zMin - sz) <= 0.55 for sz in upper_slab_zs)
                on_top_terrace = max_slab_z is not None and abs(b.zMin - max_slab_z) <= 0.55
            elif b.zMin >= ground_z + 2.4:
                on_slab = True

            if is_named_parapet or on_slab or is_railing:
                candidates.append((h, span, bool(is_named_parapet or on_top_terrace)))

    _scan_group(wall_boxes, walls_meta, is_railing=False)
    _scan_group(railing_boxes, railings_meta, is_railing=True)

    if not candidates:
        return None, ""

    top_only = [c for c in candidates if c[2]]
    pool = top_only if top_only else candidates

    # Cluster heights within 0.03m and pick the longest total parapet run
    buckets: dict[float, float] = {}
    for h, weight, _ in pool:
        key = round(round(h / 0.02) * 0.02, 2)
        buckets[key] = buckets.get(key, 0.0) + weight

    best_bucket = max(buckets.items(), key=lambda kv: (round(kv[1], 1), -kv[0]))[0]
    matching = [h for h, _, _ in pool if abs(h - best_bucket) <= 0.03]
    final_h = round(Counter(matching).most_common(1)[0][0], 3)
    return final_h, f"Archicad Terrace Parapet Elements ({len(pool)} segment(s))"


def _has_open_cardinal_ray(cx: float, cy: float, bldg_walls: list[Any]) -> bool:
    """Return True if at least one of (+X, -X, +Y, -Y) has no building wall beyond 1.2m."""
    tol = 0.45
    step = 1.2
    blocked_pos_x = any(w.xMin > cx + step and (w.yMin - tol) <= cy <= (w.yMax + tol) for w in bldg_walls)
    blocked_neg_x = any(w.xMax < cx - step and (w.yMin - tol) <= cy <= (w.yMax + tol) for w in bldg_walls)
    blocked_pos_y = any(w.yMin > cy + step and (w.xMin - tol) <= cx <= (w.xMax + tol) for w in bldg_walls)
    blocked_neg_y = any(w.yMax < cy - step and (w.xMin - tol) <= cx <= (w.xMax + tol) for w in bldg_walls)
    return not (blocked_pos_x and blocked_neg_x and blocked_pos_y and blocked_neg_y)


def extract_from_live_archicad(project_name_override: str | None = None) -> dict[str, Any]:
    """Connect to the open Archicad instance and map 3D BIM elements to CANONICAL_PARAMETERS."""
    conn = _connect_live_archicad()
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
    common_meta_props = [
        n for n in builtin_map
        if any(k in n.lower() for k in ("elementid", "position", "layer", "homestory", "librarypartname"))
    ]

    # Resolve enum display names upfront (single batch call per property group)
    enum_cache: dict[str, dict[str, str]] = {}

    def _build_enum_lookup(pid_list: list[Any], prop_names_used: list[str]) -> None:
        if not hasattr(acc, "GetDetailsOfProperties"):
            return
        try:
            details = acc.GetDetailsOfProperties(pid_list)
            for pname, det in zip(prop_names_used, details):
                pdef = getattr(det, "propertyDefinition", None)
                possible = getattr(pdef, "possibleEnumValues", None) or []
                if possible:
                    mapping: dict[str, str] = {}
                    for item in possible:
                        ev = getattr(item, "enumValue", None)
                        ev_id = getattr(ev, "enumValueId", None)
                        disp = getattr(ev, "displayValue", None)
                        nonloc = getattr(ev_id, "nonLocalizedValue", None) if ev_id else None
                        key = str(nonloc or getattr(ev_id, "displayValue", "") or disp or "")
                        if key and disp:
                            mapping[key] = str(disp)
                        if hasattr(ev_id, "to_dict"):
                            mapping[repr(sorted(ev_id.to_dict().items()))] = str(disp)
                    enum_cache[pname] = mapping
        except Exception:
            pass

    def _resolve_pv(pname: str, pv: Any) -> Any:
        if pv is None:
            return None
        val = getattr(pv, "value", None)
        if getattr(pv, "type", "") == "singleEnum" and val is not None:
            if hasattr(val, "to_dict"):
                k = repr(sorted(val.to_dict().items()))
                if k in enum_cache.get(pname, {}):
                    return enum_cache[pname][k]
            return getattr(val, "displayValue", None) or getattr(val, "nonLocalizedValue", None) or str(val)
        return val

    def _get_elements(elem_type: str, prop_names: list[str]) -> list[dict[str, Any]]:
        try:
            elems = acc.GetElementsByType(elem_type) or []
        except Exception:
            return []
        if not elems:
            return []
        dedup = [n for n in dict.fromkeys(prop_names) if n in builtin_map]
        if not dedup:
            return [{"guid": e.elementId.guid, "_elem": e} for e in elems]
        pids = acc.GetPropertyIds([builtin_map[n] for n in dedup])
        missing_enum = [n for n in dedup if n not in enum_cache]
        if missing_enum:
            _build_enum_lookup(pids, dedup)
        vals = acc.GetPropertyValuesOfElements(elems, pids)
        rows: list[dict[str, Any]] = []
        for elem, prop_list in zip(elems, vals):
            row: dict[str, Any] = {"guid": elem.elementId.guid, "_elem": elem}
            for name, item in zip(dedup, prop_list.propertyValues):
                pv = getattr(item, "propertyValue", None)
                row[name] = _resolve_pv(name, pv)
            rows.append(row)
        return rows

    zones = _get_elements("Zone", zone_name_candidates + zone_area_candidates + common_meta_props)
    doors = _get_elements("Door", ["General_Width", "General_Height"] + common_meta_props)
    windows = _get_elements("Window", ["General_Width", "General_Height"])
    stairs = _get_elements("Stair", stair_prop_names + ["General_Width"])
    objects = _get_elements("Object", ["IdAndCategories_LibraryPartName"])
    walls_meta = _get_elements("Wall", common_meta_props)
    railings_meta = _get_elements("Railing", common_meta_props)

    stories = _extract_stories(conn)

    building_height_m: float | None = None
    floor_to_floor_height_m: float | None = None
    f2f_loc = ""
    parapet_height_m: float | None = None
    parapet_loc = ""
    exit_count: int | None = None
    exit_loc = "Archicad Ground-Floor Perimeter Doors (>= 0.9m)"

    if hasattr(acc, "Get3DBoundingBoxes"):
        walls = [w["_elem"] for w in walls_meta] if walls_meta else (acc.GetElementsByType("Wall") or [])
        slabs = acc.GetElementsByType("Slab") or []
        roofs = acc.GetElementsByType("Roof") or []
        railings = [r["_elem"] for r in railings_meta] if railings_meta else []
        struct_elems = walls + slabs + roofs

        wall_boxes: list[Any] = []
        slab_boxes: list[Any] = []
        railing_boxes: list[Any] = []

        if walls:
            wall_boxes = [_unpack_bbox(b) for b in acc.Get3DBoundingBoxes([w.elementId for w in walls])]
        if slabs:
            slab_boxes = [_unpack_bbox(b) for b in acc.Get3DBoundingBoxes([s.elementId for s in slabs])]
        if railings:
            try:
                railing_boxes = [_unpack_bbox(b) for b in acc.Get3DBoundingBoxes([r.elementId for r in railings])]
            except Exception:
                railing_boxes = []

        valid_wall_boxes = [b for b in wall_boxes if b is not None]
        valid_slab_boxes = [b for b in slab_boxes if b is not None]

        if struct_elems:
            bboxes = acc.Get3DBoundingBoxes([e.elementId for e in struct_elems])
            valid_boxes = [_unpack_bbox(b) for b in bboxes if _unpack_bbox(b) is not None]
            if valid_boxes:
                min_z = min(b.zMin for b in valid_boxes)
                max_z = max(b.zMax for b in valid_boxes)
                bh = round(max_z - max(0.0, min_z), 3)
                if 2.0 <= bh <= 150.0:
                    building_height_m = bh

        above_ground_walls = [b.zMin for b in valid_wall_boxes if b.zMin >= -0.3]
        ground_z = min(above_ground_walls) if above_ground_walls else (min(b.zMin for b in valid_wall_boxes) if valid_wall_boxes else 0.0)

        major_slabs = [
            b for b in valid_slab_boxes
            if (b.xMax - b.xMin) * (b.yMax - b.yMin) >= 15.0
        ]

        floor_to_floor_height_m, f2f_loc = _compute_floor_to_floor(stories, major_slabs)
        parapet_height_m, parapet_loc = _compute_parapet_height(
            wall_boxes, railing_boxes, major_slabs, ground_z, walls_meta, railings_meta
        )

        # Ground-Floor Exit Count (Position=="Exterior" OR 2D Open-Air Ray against building walls)
        if doors:
            door_boxes = [_unpack_bbox(b) for b in acc.Get3DBoundingBoxes([d["_elem"].elementId for d in doors])]
            valid_door_zs = [db.zMin for db in door_boxes if db is not None and db.zMin >= -0.3]
            gf_door_z = min(valid_door_zs) if valid_door_zs else ground_z

            # Filter building walls on ground floor (exclude low <2m compound walls & isolated out-of-slab walls)
            gf_tall_walls = [
                b for b in valid_wall_boxes
                if (b.zMax - b.zMin) >= 2.0 and b.zMin <= gf_door_z + 1.5 and b.zMax >= gf_door_z + 1.5
            ]
            if major_slabs and gf_tall_walls:
                gf_slabs = [s for s in major_slabs if gf_door_z - 1.5 <= s.zMax <= gf_door_z + 4.5] or major_slabs
                sx0 = min(s.xMin for s in gf_slabs) - 1.5
                sx1 = max(s.xMax for s in gf_slabs) + 1.5
                sy0 = min(s.yMin for s in gf_slabs) - 1.5
                sy1 = max(s.yMax for s in gf_slabs) + 1.5
                slab_walls = [w for w in gf_tall_walls if w.xMax >= sx0 and w.xMin <= sx1 and w.yMax >= sy0 and w.yMin <= sy1]
                if slab_walls:
                    gf_tall_walls = slab_walls

            pos_values = {
                str(d[k]).strip().lower()
                for d in doors
                for k in d
                if "position" in k.lower() and d.get(k)
            }
            gf_exits = 0
            exit_tags: list[str] = []
            gf_wide_count = 0
            for d, db in zip(doors, door_boxes):
                w = d.get("General_Width")
                if db is None:
                    continue
                span_w = max(db.xMax - db.xMin, db.yMax - db.yMin)
                eff_w = float(w) if isinstance(w, (int, float)) and w > 0 else span_w
                if eff_w < 0.9:
                    continue
                if db.zMin < gf_door_z - 0.6 or db.zMin > gf_door_z + 1.8:
                    continue
                gf_wide_count += 1

                meta_text = " ".join(
                    str(d.get(k) or "")
                    for k in d
                    if k not in ("guid", "_elem", "General_Width", "General_Height")
                ).lower()
                if any(bad in meta_text for bad in _EXCLUDE_EXIT_DOOR_WORDS):
                    continue

                pos_str = next(
                    (str(d[k]).strip().lower() for k in d if "position" in k.lower() and d.get(k)),
                    "",
                )
                cx = (db.xMin + db.xMax) / 2.0
                cy = (db.yMin + db.yMax) / 2.0
                is_exit = False
                if pos_str == "exterior" or any(good in meta_text for good in _EXPLICIT_EXIT_WORDS):
                    is_exit = True
                elif pos_str != "interior" and gf_tall_walls and _has_open_cardinal_ray(cx, cy, gf_tall_walls):
                    is_exit = True

                if is_exit:
                    gf_exits += 1
                    eid = next((str(d[k]).strip() for k in d if "elementid" in k.lower() and d.get(k)), "")
                    if eid and eid not in exit_tags:
                        exit_tags.append(eid)

            logger.info(
                "Archicad BIM exit diag: ground_z=%.3f gf_door_z=%.3f walls=%d(tall_gf=%d) slabs=%d(major=%d) gf_wide_doors=%d exits=%d pos_vals=%s",
                ground_z,
                gf_door_z,
                len(valid_wall_boxes),
                len(gf_tall_walls),
                len(valid_slab_boxes),
                len(major_slabs),
                gf_wide_count,
                gf_exits,
                sorted(pos_values),
            )
            exit_count = gf_exits
            if exit_tags:
                exit_loc = f"Archicad Exterior GF Doors >= 0.9m ({', '.join(exit_tags[:6])})"

    # Zones -> habitable room & corridor width (when Zones are placed in BIM)
    habitable_zones: list[tuple[float, str]] = []
    corridor_widths: list[tuple[float, str]] = []
    zone_boxes_map: dict[str, Any] = {}
    if zones and hasattr(acc, "Get3DBoundingBoxes"):
        try:
            zboxes = acc.Get3DBoundingBoxes([z["_elem"].elementId for z in zones])
            for z, zb in zip(zones, zboxes):
                zone_boxes_map[z["guid"]] = _unpack_bbox(zb)
        except Exception:
            pass

    for z in zones:
        zname = next((str(z[k]).strip() for k in zone_name_candidates if z.get(k)), "")
        zarea = next((z[k] for k in zone_area_candidates if isinstance(z.get(k), (int, float)) and z[k] > 0), None)
        if not zname or zarea is None:
            continue
        lname = zname.lower()
        zb = zone_boxes_map.get(z["guid"])
        if any(cw in lname for cw in _CORRIDOR_ZONE_WORDS) and zb is not None:
            dx = abs(zb.xMax - zb.xMin)
            dy = abs(zb.yMax - zb.yMin)
            short_side = round(min(dx, dy), 3)
            if 0.6 <= short_side <= 6.0:
                corridor_widths.append((short_side, zname))
        if zarea >= 5.0 and not any(nw in lname for nw in _NON_HABITABLE_ZONE_WORDS):
            habitable_zones.append((round(float(zarea), 2), zname))
    habitable_zones.sort(key=lambda x: x[0])
    corridor_widths.sort(key=lambda x: x[0])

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
        "corridor_width_m": (
            corridor_widths[0][0] if corridor_widths else None,
            f"Archicad Zone: {corridor_widths[0][1]}" if corridor_widths else "No Corridor Zone placed in BIM",
        ),
        "stair_count": (len(stairs) if stairs else None, f"Archicad Stair elements ({len(stairs)})"),
        "exit_count": (exit_count, exit_loc),
        "door_min_width_m": (round(min(door_widths), 3) if door_widths else None, f"Archicad Door elements ({len(doors)} total)"),
        "window_min_width_m": (round(min(window_widths), 3) if window_widths else None, f"Archicad Window elements ({len(windows)} total)"),
        "wc_count": (wc_count if wc_count > 0 else None, f"Archicad Plumbing Objects ({wc_count} WC)"),
        "wash_basin_count": (wash_basin_count if wash_basin_count > 0 else None, f"Archicad Plumbing Objects ({wash_basin_count} Basin)"),
        "habitable_room_area_sqm": (
            habitable_zones[0][0] if habitable_zones else None,
            f"Archicad Zone: {habitable_zones[0][1]}" if habitable_zones else "No Zone elements placed in BIM",
        ),
        "building_height_m": (building_height_m, "Archicad 3D Structural Bounding Box (Walls/Slabs/Roofs)"),
        "floor_to_floor_height_m": (floor_to_floor_height_m, f2f_loc),
        "parapet_height_m": (parapet_height_m, parapet_loc),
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
            "location_label": loc if (val is not None or loc) else "",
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
            "story_count": len(stories),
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
