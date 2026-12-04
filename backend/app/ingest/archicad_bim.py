"""Direct live Archicad BIM extractor replacing Vision AI / PDF / CAD guessing."""

from __future__ import annotations

from collections import Counter
import ctypes
import re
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

_TEMPLATE_STORY_WORDS = ("template", "scrap", "legend", "junk", "sample", "dummy")

_TOP_ROOF_STOP_WORDS = ("terrace", "roof")
_ABOVE_TERRACE_WORDS = ("extra", "mumty", "headroom", "overhead", "tank", "oht", "parapet", "stairhead")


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


def _elem_id(row: dict[str, Any]) -> str:
    for k in ("General_ElementID", "IdAndCategories_ElementID"):
        v = row.get(k)
        if v and str(v).strip().lower() not in ("empty", "none", "n/a", "-", "null"):
            return str(v).strip()
    for k, v in row.items():
        if "elementid" in k.lower() and v and str(v).strip().lower() not in ("empty", "none", "n/a", "-", "null"):
            return str(v).strip()
    lib = str(row.get("IdAndCategories_LibraryPartName") or "").strip()
    if lib:
        if "double" in lib.lower() and "door" in lib.lower():
            return "DD"
        return lib[:14]
    w = row.get("General_Width")
    if isinstance(w, (int, float)) and w > 0:
        return f"W-{int(round(w * 1000))}"
    return ""


def _elem_story_name(row: dict[str, Any]) -> str:
    for k, v in row.items():
        if "homestory" in k.lower() and "name" in k.lower() and v:
            return str(v).strip()
    return ""


def _story_for_z(z: float | None, stories: list[dict[str, Any]]) -> str:
    if z is None or not stories:
        return ""
    best = stories[0]
    for s in stories:
        if s["level"] <= z + 0.35:
            best = s
        else:
            break
    return best["name"]


def _wing_label(bb: Any, ref_bounds: tuple[float, float, float, float] | None) -> str:
    if bb is None or ref_bounds is None:
        return ""
    min_x, max_x, min_y, max_y = ref_bounds
    dx = max(1.0, max_x - min_x)
    dy = max(1.0, max_y - min_y)
    cx = (bb.xMin + bb.xMax) / 2.0
    cy = (bb.yMin + bb.yMax) / 2.0
    rx = (cx - min_x) / dx
    ry = (cy - min_y) / dy
    ns = "south" if ry < 0.33 else ("north" if ry > 0.67 else "central")
    ew = "west" if rx < 0.33 else ("east" if rx > 0.67 else "central")
    if ns == "central" and ew == "central":
        return "central core"
    if ns == "central":
        return f"{ew} wing"
    if ew == "central":
        return f"{ns} side"
    return f"{ns}-{ew} corner"


def _connected_cluster_bounds(boxes: list[Any], seed_boxes: list[Any] | None = None, gap_m: float = 12.0) -> tuple[float, float, float, float] | None:
    """Grow a connected building footprint around the densest Door/Wall core without fixed grid sizes."""
    valid = [b for b in boxes if b is not None]
    if not valid:
        return None
    seeds = [b for b in (seed_boxes or valid) if b is not None] or valid
    # Pick seed element with highest neighbor count within 20m
    best_seed = seeds[0]
    best_cnt = -1
    for cand in seeds[:250]:
        cx = (cand.xMin + cand.xMax) / 2.0
        cy = (cand.yMin + cand.yMax) / 2.0
        cnt = sum(
            1 for o in seeds
            if abs((o.xMin + o.xMax) / 2.0 - cx) <= 20.0 and abs((o.yMin + o.yMax) / 2.0 - cy) <= 20.0
        )
        if cnt > best_cnt:
            best_cnt = cnt
            best_seed = cand

    bx0, bx1, by0, by1 = best_seed.xMin, best_seed.xMax, best_seed.yMin, best_seed.yMax
    changed = True
    while changed:
        changed = False
        for b in valid:
            if b.xMax >= bx0 - gap_m and b.xMin <= bx1 + gap_m and b.yMax >= by0 - gap_m and b.yMin <= by1 + gap_m:
                nx0, nx1 = min(bx0, b.xMin), max(bx1, b.xMax)
                ny0, ny1 = min(by0, b.yMin), max(by1, b.yMax)
                if (nx0, nx1, ny0, ny1) != (bx0, bx1, by0, by1):
                    bx0, bx1, by0, by1 = nx0, nx1, ny0, ny1
                    changed = True
    return bx0, bx1, by0, by1


def _fmt_loc(eid: str, story: str, bb: Any = None, fallback: str = "", ref_bounds: tuple[float, float, float, float] | None = None) -> str:
    parts: list[str] = []
    if eid:
        parts.append(eid)
    if story:
        parts.append(f"Story: {story}")
    wing = _wing_label(bb, ref_bounds)
    if wing:
        parts.append(wing)
    if bb is not None:
        cx = round((bb.xMin + bb.xMax) / 2.0, 2)
        cy = round((bb.yMin + bb.yMax) / 2.0, 2)
        parts.append(f"({cx}m, {cy}m)")
    return " · ".join(parts) if parts else fallback


def _is_template_element(row: dict[str, Any], bb: Any, template_stories: list[dict[str, Any]], min_valid_z: float | None) -> bool:
    sname = _elem_story_name(row).lower()
    if sname and any(tw in sname for tw in _TEMPLATE_STORY_WORDS):
        return True
    if bb is not None:
        if any(ts["level"] - 0.5 <= bb.zMin < ts["level"] + 2.8 for ts in template_stories):
            return True
        if min_valid_z is not None and bb.zMin < min_valid_z - 0.4 and bb.zMin < -0.5:
            return True
    return False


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
                        "level": round(float(lvl), 3),
                    }
                )
        if items and max(abs(it["level"]) for it in items) > 500.0:
            for it in items:
                it["level"] = round(it["level"] / 1000.0, 3)
        items.sort(key=lambda it: it["level"])
        logger.info("Archicad stories extracted (%d): %s", len(items), [(i["number"], i["name"], i["level"]) for i in items])
        return items
    except Exception as exc:
        logger.warning("Archicad story extraction failed: %s", exc, exc_info=True)
        return []


def _compute_floor_to_floor(
    stories: list[dict[str, Any]],
    major_slabs: list[Any],
) -> tuple[float | None, str, str, list[dict[str, Any]]]:
    """Compute habitable floor-to-floor height stopping at Terrace/Roof (excluding Extra/Mumty/Template)."""
    if len(stories) >= 2:
        clean_stories = [
            s for s in stories
            if not any(tw in s["name"].lower() for tw in _TEMPLATE_STORY_WORDS)
            and not any(w in s["name"].lower() for w in ("foundation", "footing"))
        ]
        # Exclude stories above TERRACE / ROOF (like EXTRA 1, MUMTY, OHT)
        habitable_chain: list[dict[str, Any]] = []
        for s in clean_stories:
            lname = s["name"].lower()
            if s["level"] < -0.5 and "basement" not in lname and "level -" not in lname:
                continue
            if any(aw in lname for aw in _ABOVE_TERRACE_WORDS):
                continue
            habitable_chain.append(s)
            if any(rw in lname for rw in _TOP_ROOF_STOP_WORDS):
                break

        spans: list[dict[str, Any]] = []
        for a, b in zip(habitable_chain, habitable_chain[1:]):
            if a["level"] < -0.5:
                continue
            d = round(b["level"] - a["level"], 3)
            if 2.2 <= d <= 6.0:
                spans.append({"from": a["name"], "to": b["name"], "height_m": d})

        if spans:
            min_span = min(spans, key=lambda x: x["height_m"])
            span_desc = "; ".join(f"{s['from']} -> {s['to']}: {s['height_m']}m" for s in spans)
            return (
                min_span["height_m"],
                f"{min_span['from']} -> {min_span['to']} ({min_span['height_m']} m)",
                f"Archicad Story Settings ({len(spans)} habitable span(s): {span_desc})",
                spans,
            )

    if len(major_slabs) >= 2:
        z_levels = sorted(b.zMax for b in major_slabs if b.zMax >= -0.3)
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
            val = min(slab_deltas)
            return (
                val,
                f"Structural Slabs ({len(slab_deltas)} span(s))",
                f"Clustered major Slab top elevations (>= 15 sqm): {slab_deltas}",
                [],
            )

    return None, "", "", []


def _compute_parapet_height(
    wall_boxes: list[Any],
    railing_boxes: list[Any],
    major_slabs: list[Any],
    ground_z: float,
    walls_meta: list[dict[str, Any]],
    railings_meta: list[dict[str, Any]],
    stories: list[dict[str, Any]],
) -> tuple[float | None, str, str, dict[str, Any] | None]:
    terrace_story = next((s for s in stories if any(rw in s["name"].lower() for rw in _TOP_ROOF_STOP_WORDS)), None)
    upper_slab_zs = sorted({round(b.zMax, 3) for b in major_slabs if b.zMax >= ground_z + 2.2})
    if terrace_story is not None:
        preferred_terrace_z = terrace_story["level"]
    else:
        preferred_terrace_z = upper_slab_zs[-1] if upper_slab_zs else None

    candidates: list[tuple[float, float, bool, str, Any, str, str]] = []  # (h, span, is_top_or_named, eid, bb, story, guid)

    def _scan_group(boxes: list[Any], metas: list[dict[str, Any]], is_railing: bool) -> None:
        for b, meta in zip(boxes, metas):
            if b is None:
                continue
            h = round(b.zMax - b.zMin, 3)
            span = max(b.xMax - b.xMin, b.yMax - b.yMin)
            eid = _elem_id(meta)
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
            elif b.zMin >= ground_z + 2.4:
                on_slab = True

            if preferred_terrace_z is not None and abs(b.zMin - preferred_terrace_z) <= 0.6:
                on_top_terrace = True

            if is_named_parapet or on_slab or is_railing:
                st_name = _elem_story_name(meta) or _story_for_z(b.zMin, stories)
                candidates.append((h, span, bool(is_named_parapet or on_top_terrace), eid or ("Railing" if is_railing else "Wall"), b, st_name, str(meta.get("guid") or "")))

    _scan_group(wall_boxes, walls_meta, is_railing=False)
    _scan_group(railing_boxes, railings_meta, is_railing=True)

    if not candidates:
        return None, "", "", None

    top_only = [c for c in candidates if c[2]]
    pool = sorted(top_only if top_only else candidates, key=lambda c: c[0])

    sample = pool[0]
    final_h = round(sample[0], 3)
    loc = _fmt_loc(sample[3], sample[5], sample[4], f"{len(pool)} segment(s)")
    how = f"min(Wall/Railing height) across {len(pool)} upper-slab parapet segment(s) (0.65-1.65 m)"
    fbox = (
        _compact_box(sample[4], sample[3], {"story": sample[5], "guid": sample[6]})
        if sample[4] is not None
        else ({"eid": sample[3], "story": sample[5], "guid": sample[6]} if sample[6] else None)
    )
    if fbox is not None:
        seen_p_guids: set[str] = set()
        p_cands: list[dict[str, Any]] = []
        for c in pool:
            cg = c[6]
            if cg and cg not in seen_p_guids:
                seen_p_guids.add(cg)
                p_cands.append({
                    "guid": cg,
                    "eid": c[3],
                    "story": c[5],
                    "val": round(c[0], 3),
                    "unit": "m",
                    "detail": f"Length {round(c[1], 2)} m",
                })
        if p_cands:
            fbox["candidates"] = p_cands
    return final_h, loc, how, fbox


def _has_open_cardinal_ray(cx: float, cy: float, bldg_walls: list[Any]) -> bool:
    tol = 0.45
    step = 1.2
    blocked_pos_x = any(w.xMin > cx + step and (w.yMin - tol) <= cy <= (w.yMax + tol) for w in bldg_walls)
    blocked_neg_x = any(w.xMax < cx - step and (w.yMin - tol) <= cy <= (w.yMax + tol) for w in bldg_walls)
    blocked_pos_y = any(w.yMin > cy + step and (w.xMin - tol) <= cx <= (w.xMax + tol) for w in bldg_walls)
    blocked_neg_y = any(w.yMax < cy - step and (w.xMin - tol) <= cx <= (w.xMax + tol) for w in bldg_walls)
    return not (blocked_pos_x and blocked_neg_x and blocked_pos_y and blocked_neg_y)


def _suggest_occupancy(objects: list[dict[str, Any]], zones: list[dict[str, Any]], zone_name_candidates: list[str]) -> tuple[str, str]:
    tokens: list[str] = []
    for o in objects:
        tokens.append(str(o.get("IdAndCategories_LibraryPartName") or "").lower())
    for z in zones:
        for k in zone_name_candidates:
            if z.get(k):
                tokens.append(str(z[k]).lower())
    text_pool = " ".join(tokens)

    scores = {
        "Residential": sum(text_pool.count(k) for k in ("bed", "sofa", "wardrobe", "kitchen", "pantry", "dining", "shower", "commode", "wc", "wash basin")),
        "Business": sum(text_pool.count(k) for k in ("workstation", "office desk", "conference", "cubicle")),
        "Educational": sum(text_pool.count(k) for k in ("classroom", "lecture", "blackboard", "school desk")),
        "Assembly": sum(text_pool.count(k) for k in ("auditorium", "stage", "banquet", "gymnasium")),
        "Institutional": sum(text_pool.count(k) for k in ("hospital bed", "operation", "clinic", "icu")),
    }
    best_occ, best_score = max(scores.items(), key=lambda kv: kv[1])
    if best_score > 0:
        return best_occ, f"Inferred from {best_occ.lower()} BIM fixtures/objects ({best_score} matches)"
    return "Residential", "Default architectural occupancy (verify in dropdown)"


def _detect_archicad_window_project_name() -> str | None:
    """Read the open Archicad project name from the OS window title (e.g. 'Guest House - Archicad 29')."""
    try:
        user32 = ctypes.windll.user32
        titles: list[str] = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def _enum_cb(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    if "archicad" in buf.value.lower():
                        titles.append(buf.value)
            return True

        user32.EnumWindows(_enum_cb, 0)
        for t in titles:
            m = re.match(r"^(.*?)\s*-\s*Archicad\b", t, flags=re.IGNORECASE)
            if m:
                cand = m.group(1).strip()
                if cand and cand.lower() not in ("untitled", "archicad"):
                    return cand
    except Exception:
        pass
    return None


def _extract_layout_summary(conn: Any) -> tuple[str | None, int]:
    """Return (first_layout_label, total_layouts) from Archicad LayoutBook."""
    acc = conn.commands
    act = getattr(conn, "types", None)
    acu = getattr(conn, "utilities", None)
    if not (act and acu and hasattr(acc, "GetNavigatorItemTree")):
        return None, 0
    try:
        tree = acc.GetNavigatorItemTree(act.NavigatorTreeId("LayoutBook"))
        layouts = acu.FindInNavigatorItemTree(tree.rootItem, lambda item: getattr(item, "type", "") == "LayoutItem")
        if not layouts:
            return None, 0
        first = layouts[0]
        prefix = str(getattr(first, "prefix", "") or "").strip()
        name = str(getattr(first, "name", "") or "").strip()
        label = f"{prefix} {name}".strip() if (prefix or name) else None
        return label, len(layouts)
    except Exception:
        return None, 0


def _compact_box(bb: Any, eid: str = "", extra: dict[str, Any] | None = None) -> dict[str, Any]:
    item = {
        "xMin": round(bb.xMin, 3),
        "xMax": round(bb.xMax, 3),
        "yMin": round(bb.yMin, 3),
        "yMax": round(bb.yMax, 3),
        "eid": eid,
    }
    if extra:
        item.update(extra)
    return item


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

    pos_prop_names = [
        n for n in builtin_map
        if n in ("IdAndCategories_Position", "General_Position") or n.lower().endswith("_position")
    ]
    common_meta_props = [
        n for n in builtin_map
        if any(k in n.lower() for k in ("elementid", "layer", "homestory", "librarypartname"))
    ] + pos_prop_names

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
        try:
            raw_pids = acc.GetPropertyIds([builtin_map[n] for n in dedup])
            valid_pairs = [
                (n, r.propertyId)
                for n, r in zip(dedup, raw_pids)
                if hasattr(r, "propertyId") and r.propertyId is not None
            ]
            if not valid_pairs:
                return [{"guid": e.elementId.guid, "_elem": e} for e in elems]
            valid_names = [p[0] for p in valid_pairs]
            pids = [p[1] for p in valid_pairs]
            missing_enum = [n for n in valid_names if n not in enum_cache]
            if missing_enum:
                _build_enum_lookup(pids, valid_names)
            rows: list[dict[str, Any]] = []
            for start in range(0, len(elems), 150):
                chunk = elems[start:start + 150]
                try:
                    vals = acc.GetPropertyValuesOfElements(chunk, pids)
                    for elem, prop_list in zip(chunk, vals):
                        row: dict[str, Any] = {"guid": elem.elementId.guid, "_elem": elem}
                        for name, item in zip(valid_names, prop_list.propertyValues):
                            pv = getattr(item, "propertyValue", None)
                            row[name] = _resolve_pv(name, pv)
                        rows.append(row)
                except Exception as chunk_exc:
                    logger.warning("Property chunk failed for %s (%d elems): %s", elem_type, len(chunk), chunk_exc)
                    rows.extend({"guid": e.elementId.guid, "_elem": e} for e in chunk)
            return rows
        except Exception as exc:
            logger.warning("Property fetch failed for %s (%d elems), using bare elements: %s", elem_type, len(elems), exc)
            return [{"guid": e.elementId.guid, "_elem": e} for e in elems]

    stories = _extract_stories(conn)
    template_stories = [s for s in stories if any(tw in s["name"].lower() for tw in _TEMPLATE_STORY_WORDS)]
    non_template_stories = [s for s in stories if s not in template_stories]
    min_valid_story_z = min((s["level"] for s in non_template_stories if s["level"] >= -0.5), default=None)

    home_story_props = [n for n in builtin_map if "homestory" in n.lower() and "name" in n.lower()]
    light_meta_props = list(dict.fromkeys([n for n in ("General_ElementID", "IdAndCategories_ElementID") if n in builtin_map] + home_story_props))
    zones_all = _get_elements("Zone", zone_name_candidates + zone_area_candidates + light_meta_props)
    doors_all = _get_elements("Door", ["General_Width", "General_Height"] + common_meta_props)
    windows_all = _get_elements("Window", ["General_Width", "General_Height"] + light_meta_props)
    stairs_all = _get_elements("Stair", stair_prop_names + ["General_Width"] + light_meta_props)
    objects_all = _get_elements("Object", ["IdAndCategories_LibraryPartName"] + light_meta_props)
    walls_all = _get_elements("Wall", common_meta_props)
    slabs_all = _get_elements("Slab", light_meta_props)
    roofs_all = _get_elements("Roof", light_meta_props)
    railings_all = _get_elements("Railing", light_meta_props)
    curtain_walls_all = _get_elements("CurtainWall", light_meta_props)
    columns_all = _get_elements("Column", light_meta_props)
    beams_all = _get_elements("Beam", light_meta_props)
    morphs_all = _get_elements("Morph", light_meta_props)

    tapir_details_available = False
    if hasattr(acc, "IsAddOnCommandAvailable") and hasattr(conn, "types"):
        try:
            tapir_details_available = bool(
                acc.IsAddOnCommandAvailable(conn.types.AddOnCommandId("TapirCommand", "GetDetailsOfElements"))
            )
        except Exception:
            tapir_details_available = False

    def _get_boxes_map(rows: list[dict[str, Any]]) -> dict[str, Any]:
        if not rows or not hasattr(acc, "Get3DBoundingBoxes"):
            return {}
        try:
            raw_boxes = acc.Get3DBoundingBoxes([r["_elem"].elementId for r in rows])
            return {r["guid"]: _unpack_bbox(b) for r, b in zip(rows, raw_boxes)}
        except Exception:
            return {}

    door_boxes_map = _get_boxes_map(doors_all)
    window_boxes_map = _get_boxes_map(windows_all)
    stair_boxes_map = _get_boxes_map(stairs_all)
    object_boxes_map = _get_boxes_map(objects_all)
    wall_boxes_map = _get_boxes_map(walls_all)
    slab_boxes_map = _get_boxes_map(slabs_all)
    roof_boxes_map = _get_boxes_map(roofs_all)
    railing_boxes_map = _get_boxes_map(railings_all)
    zone_boxes_map = _get_boxes_map(zones_all)
    cw_boxes_map = _get_boxes_map(curtain_walls_all)
    col_boxes_map = _get_boxes_map(columns_all)
    beam_boxes_map = _get_boxes_map(beams_all)
    morph_boxes_map = _get_boxes_map(morphs_all)

    def _filter_non_template(rows: list[dict[str, Any]], bmap: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            r for r in rows
            if not _is_template_element(r, bmap.get(r["guid"]), template_stories, min_valid_story_z)
        ]

    zones = _filter_non_template(zones_all, zone_boxes_map)
    doors = _filter_non_template(doors_all, door_boxes_map)
    windows = _filter_non_template(windows_all, window_boxes_map)
    stairs = _filter_non_template(stairs_all, stair_boxes_map)
    objects = _filter_non_template(objects_all, object_boxes_map)
    walls_meta = _filter_non_template(walls_all, wall_boxes_map)
    slabs_meta = _filter_non_template(slabs_all, slab_boxes_map)
    roofs_meta = _filter_non_template(roofs_all, roof_boxes_map)
    railings_meta = _filter_non_template(railings_all, railing_boxes_map)
    cw_meta = _filter_non_template(curtain_walls_all, cw_boxes_map)
    col_meta = _filter_non_template(columns_all, col_boxes_map)
    beam_meta = _filter_non_template(beams_all, beam_boxes_map)
    morph_meta = _filter_non_template(morphs_all, morph_boxes_map)

    logger.info(
        "Archicad BIM raw->filtered counts: Tapir=%s Wall=%d->%d CW=%d->%d Col=%d->%d Beam=%d->%d Slab=%d->%d Stair=%d->%d Railing=%d->%d Morph=%d->%d Door=%d->%d Win=%d->%d Zone=%d->%d",
        tapir_details_available,
        len(walls_all), len(walls_meta),
        len(curtain_walls_all), len(cw_meta),
        len(columns_all), len(col_meta),
        len(beams_all), len(beam_meta),
        len(slabs_all), len(slabs_meta),
        len(stairs_all), len(stairs),
        len(railings_all), len(railings_meta),
        len(morphs_all), len(morph_meta),
        len(doors_all), len(doors),
        len(windows_all), len(windows),
        len(zones_all), len(zones),
    )
    if not stairs:
        logger.warning("Archicad Stair elements returned 0 (check Morphs/Slabs for stair core).")
    else:
        logger.info(
            "Archicad stairs boxes: %s",
            [( _elem_id(s), round(sb.zMin, 2), round(sb.zMax, 2), round(sb.xMin, 1), round(sb.yMin, 1) ) for s in stairs for sb in [stair_boxes_map.get(s["guid"])] if sb is not None],
        )

    wall_boxes = [wall_boxes_map.get(r["guid"]) for r in walls_meta]
    slab_boxes = [slab_boxes_map.get(r["guid"]) for r in slabs_meta]
    roof_boxes = [roof_boxes_map.get(r["guid"]) for r in roofs_meta]
    railing_boxes = [railing_boxes_map.get(r["guid"]) for r in railings_meta]

    valid_wall_boxes = [b for b in wall_boxes if b is not None]
    valid_slab_boxes = [b for b in slab_boxes if b is not None]

    above_ground_walls = [b.zMin for b in valid_wall_boxes if b.zMin >= -0.3]
    ground_z = min(above_ground_walls) if above_ground_walls else (min(b.zMin for b in valid_wall_boxes) if valid_wall_boxes else 0.0)

    major_slabs = [
        b for b in valid_slab_boxes
        if (b.xMax - b.xMin) * (b.yMax - b.yMin) >= 15.0
    ]

    # Building Height + exact top element
    building_height_m: float | None = None
    bh_loc = ""
    bh_how = ""
    bh_box: dict[str, Any] | None = None
    struct_pairs = [
        (b, r, typ)
        for rows, bmap, typ in ((walls_meta, wall_boxes_map, "Wall"), (slabs_meta, slab_boxes_map, "Slab"), (roofs_meta, roof_boxes_map, "Roof"))
        for r in rows
        for b in [bmap.get(r["guid"])]
        if b is not None
    ]
    if struct_pairs:
        min_z = min(b.zMin for b, _, _ in struct_pairs)
        top_b, top_r, top_typ = max(struct_pairs, key=lambda x: x[0].zMax)
        bh = round(top_b.zMax - max(0.0, min_z), 3)
        if 2.0 <= bh <= 150.0:
            building_height_m = bh
            top_eid = _elem_id(top_r) or top_typ
            top_story = _elem_story_name(top_r) or _story_for_z(top_b.zMin, non_template_stories)
            bh_loc = _fmt_loc(top_eid, top_story, top_b, "Highest structural element")
            bh_how = f"3D Bounding Box max(zMax) - max(0, min(zMin)) across {len(walls_meta)} Walls, {len(slabs_meta)} Slabs, {len(roofs_meta)} Roofs (top at z={round(top_b.zMax, 3)}m)"
            bh_box = _compact_box(
                top_b,
                top_eid,
                {
                    "story": top_story,
                    "guid": str(top_r.get("guid") or ""),
                    "candidates": [
                        {
                            "guid": str(top_r.get("guid") or ""),
                            "eid": top_eid,
                            "story": top_story,
                            "val": building_height_m,
                            "unit": "m",
                            "detail": f"{top_typ} top z={round(top_b.zMax, 3)} m",
                        }
                    ],
                },
            )

    floor_to_floor_height_m, f2f_loc, f2f_how, story_spans = _compute_floor_to_floor(stories, major_slabs)
    parapet_height_m, parapet_loc, parapet_how, parapet_box = _compute_parapet_height(
        wall_boxes, railing_boxes, major_slabs, ground_z, walls_meta, railings_meta, non_template_stories
    )

    # Ground-Floor Exit Count
    exit_count: int | None = None
    exit_loc = "Archicad Ground-Floor Perimeter Doors (>= 0.9m)"
    exit_how = ""
    gf_exit_boxes: list[dict[str, Any]] = []

    if doors:
        door_boxes = [door_boxes_map.get(d["guid"]) for d in doors]
        valid_door_zs = [db.zMin for db in door_boxes if db is not None and db.zMin >= -0.3]
        gf_door_z = min(valid_door_zs) if valid_door_zs else ground_z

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

        gf_exits = 0
        exit_tags: list[str] = []
        gf_wide_count = 0
        for d, db in zip(doors, door_boxes):
            if db is None:
                continue
            w = d.get("General_Width")
            w_m = (float(w) / 1000.0 if float(w) > 20.0 else float(w)) if isinstance(w, (int, float)) and w > 0 else None
            span_w = max(db.xMax - db.xMin, db.yMax - db.yMin)
            eff_w = w_m if w_m is not None else span_w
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
                (str(d[k]).strip().lower() for k in pos_prop_names if d.get(k)),
                "",
            )
            if pos_str == "interior":
                continue

            id_layer_text = " ".join(
                str(d.get(k) or "")
                for k in d
                if k not in ("guid", "_elem") and any(t in k.lower() for t in ("elementid", "layer"))
            ).lower()
            cx = (db.xMin + db.xMax) / 2.0
            cy = (db.yMin + db.yMax) / 2.0
            is_exit = False
            if pos_str == "exterior" or any(good in id_layer_text for good in _EXPLICIT_EXIT_WORDS):
                is_exit = True
            elif gf_tall_walls and _has_open_cardinal_ray(cx, cy, gf_tall_walls):
                is_exit = True

            if is_exit:
                gf_exits += 1
                eid = _elem_id(d) or "Door"
                if eid not in exit_tags:
                    exit_tags.append(eid)
                gf_exit_boxes.append(
                    _compact_box(
                        db,
                        eid,
                        {
                            "story": _elem_story_name(d) or _story_for_z(db.zMin, non_template_stories),
                            "guid": str(d.get("guid") or ""),
                            "val": round(eff_w, 3),
                        },
                    )
                )

        exit_count = gf_exits
        exit_how = f"Checked {gf_wide_count} GF doors >= 0.9m via Archicad Position=Exterior and 2D open-side ray check against {len(gf_tall_walls)} GF building walls"
        if exit_tags:
            exit_loc = f"GF Exterior Doors ({', '.join(exit_tags[:6])}) · Story: {_story_for_z(gf_door_z, non_template_stories) or 'GROUND FLOOR'}"

    # Zones -> habitable room & corridor width
    habitable_zones: list[tuple[float, str, dict[str, Any], Any]] = []
    corridor_widths: list[tuple[float, str, dict[str, Any], Any]] = []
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
                corridor_widths.append((short_side, zname, z, zb))
        if zarea >= 5.0 and not any(nw in lname for nw in _NON_HABITABLE_ZONE_WORDS):
            habitable_zones.append((round(float(zarea), 2), zname, z, zb))
    habitable_zones.sort(key=lambda x: x[0])
    corridor_widths.sort(key=lambda x: x[0])

    # Plumbing objects (track every matched fixture with ID, Story, library name, GUID)
    wc_items: list[dict[str, Any]] = []
    wash_basin_items: list[dict[str, Any]] = []
    urinal_items: list[dict[str, Any]] = []
    for o in objects:
        raw_lib = str(o.get("IdAndCategories_LibraryPartName") or "").strip()
        lib_name = raw_lib.lower()
        ob = object_boxes_map.get(o["guid"])
        o_story = _elem_story_name(o) or (_story_for_z(ob.zMin, non_template_stories) if ob is not None else "")
        o_item = {
            "guid": str(o.get("guid") or ""),
            "eid": _elem_id(o) or raw_lib[:18] or "Object",
            "story": o_story,
            "val": None,
            "unit": "",
            "detail": raw_lib or "Plumbing Object",
        }
        if any(k in lib_name for k in ("wc", "water closet", "toilet", "commode")):
            wc_items.append(o_item)
        if any(k in lib_name for k in ("basin", "sink", "wash")):
            wash_basin_items.append(o_item)
        if "urinal" in lib_name:
            urinal_items.append(o_item)
    wc_count = len(wc_items)
    wash_basin_count = len(wash_basin_items)
    urinal_count = len(urinal_items)

    # Limiting Door, Window, Stair elements with exact ID / Story / (x, y)
    def _norm_len_m(raw_v: Any) -> float | None:
        if not isinstance(raw_v, (int, float)) or raw_v <= 0:
            return None
        v = float(raw_v)
        return round(v / 1000.0 if v > 20.0 else v, 3)

    door_candidates: list[tuple[float, dict[str, Any], Any]] = []
    all_door_items: list[dict[str, Any]] = []
    for idx_d, d in enumerate(doors):
        db = door_boxes_map.get(d["guid"])
        dw = _norm_len_m(d.get("General_Width"))
        d_eid = _elem_id(d) or f"Door {idx_d + 1}"
        d_story = _elem_story_name(d) or (_story_for_z(db.zMin, non_template_stories) if db is not None else "")
        if dw is not None:
            door_candidates.append((dw, d, db))
            all_door_items.append({"guid": str(d.get("guid") or ""), "eid": d_eid, "story": d_story, "val": dw, "unit": "m", "detail": "Door Opening"})
        else:
            all_door_items.append({"guid": str(d.get("guid") or ""), "eid": d_eid, "story": d_story, "val": None, "unit": "m", "detail": "Width not exposed — click Select to inspect"})
    door_candidates.sort(key=lambda x: x[0])
    all_door_items.sort(key=lambda x: (x["val"] is None, x["val"] if x["val"] is not None else 9999.0))
    min_door = door_candidates[0] if door_candidates else None

    win_candidates: list[tuple[float, dict[str, Any], Any]] = []
    all_win_items: list[dict[str, Any]] = []
    for idx_w, w in enumerate(windows):
        wb = window_boxes_map.get(w["guid"])
        ww = _norm_len_m(w.get("General_Width"))
        w_eid = _elem_id(w) or f"Window {idx_w + 1}"
        w_story = _elem_story_name(w) or (_story_for_z(wb.zMin, non_template_stories) if wb is not None else "")
        if ww is not None:
            win_candidates.append((ww, w, wb))
            all_win_items.append({"guid": str(w.get("guid") or ""), "eid": w_eid, "story": w_story, "val": ww, "unit": "m", "detail": "Window Opening"})
        else:
            all_win_items.append({"guid": str(w.get("guid") or ""), "eid": w_eid, "story": w_story, "val": None, "unit": "m", "detail": "Width not exposed — click Select to inspect"})
    win_candidates.sort(key=lambda x: x[0])
    all_win_items.sort(key=lambda x: (x["val"] is None, x["val"] if x["val"] is not None else 9999.0))
    min_win = win_candidates[0] if win_candidates else None

    stair_by_guid: dict[str, tuple[float, dict[str, Any], Any]] = {}
    all_stair_items: list[dict[str, Any]] = []
    for idx_st, s in enumerate(stairs):
        sb = stair_boxes_map.get(s["guid"])
        widths_for_s: list[float] = []
        for k, v in s.items():
            if k in ("guid", "_elem") or not isinstance(v, (int, float)):
                continue
            val_m = v / 1000.0 if v > 20.0 else float(v)
            if 0.25 <= val_m <= 10.0:
                widths_for_s.append(round(val_m, 3))
        st_name = _elem_story_name(s) or (_story_for_z(sb.zMin, non_template_stories) if sb is not None else "")
        st_eid = _elem_id(s) or f"Stair {idx_st + 1}"
        if widths_for_s:
            w_best = min(widths_for_s)
            stair_by_guid[s["guid"]] = (w_best, s, sb)
            all_stair_items.append({
                "guid": str(s.get("guid") or ""),
                "eid": st_eid,
                "story": st_name,
                "val": w_best,
                "unit": "m",
                "detail": "Staircase Flight",
            })
        else:
            all_stair_items.append({
                "guid": str(s.get("guid") or ""),
                "eid": st_eid,
                "story": st_name,
                "val": None,
                "unit": "m",
                "detail": "Width property not exposed by Archicad API — click Select to inspect",
            })
    stair_candidates = sorted(stair_by_guid.values(), key=lambda x: x[0])
    min_stair = stair_candidates[0] if stair_candidates else None

    def _build_box_with_candidates(
        primary: tuple[float, dict[str, Any], Any] | None,
        cands: list[tuple[float, dict[str, Any], Any]],
        fallback_eid: str,
        unit: str = "m",
        detail_label: str = "",
    ) -> dict[str, Any] | None:
        if not primary:
            return None
        val, elem, bb = primary
        eid = _elem_id(elem) or fallback_eid
        st = _elem_story_name(elem) or (_story_for_z(bb.zMin, non_template_stories) if bb is not None else "")
        guid = str(elem.get("guid") or "")
        box = _compact_box(bb, eid, {"story": st, "guid": guid}) if bb is not None else {"eid": eid, "story": st, "guid": guid}
        cand_list = [
            {
                "guid": str(el.get("guid") or ""),
                "eid": _elem_id(el) or fallback_eid,
                "story": _elem_story_name(el) or (_story_for_z(cbb.zMin, non_template_stories) if cbb is not None else ""),
                "val": cv,
                "unit": unit,
                "detail": detail_label or fallback_eid,
            }
            for cv, el, cbb in cands
            if el.get("guid")
        ]
        if cand_list:
            box["candidates"] = cand_list
        return box

    def _box_from_items(items: list[dict[str, Any]], fallback_eid: str = "") -> dict[str, Any] | None:
        if not items:
            return None
        first = items[0]
        return {
            "eid": first.get("eid") or fallback_eid,
            "story": first.get("story") or "",
            "guid": first.get("guid") or "",
            "candidates": items,
        }

    exit_items = [
        {
            "guid": str(b.get("guid") or ""),
            "eid": str(b.get("eid") or "Exit"),
            "story": str(b.get("story") or "GROUND FLOOR"),
            "val": b.get("val"),
            "unit": "m" if b.get("val") is not None else "",
            "detail": "GF Exterior Exit",
        }
        for b in gf_exit_boxes
    ]
    exit_box = (
        {**gf_exit_boxes[0], "candidates": exit_items}
        if gf_exit_boxes
        else None
    )
    corridor_items = [
        {
            "guid": str(z.get("guid") or ""),
            "eid": zname,
            "story": _elem_story_name(z) or (_story_for_z(zb.zMin, non_template_stories) if zb is not None else ""),
            "val": w_val,
            "unit": "m",
            "detail": "Corridor Zone",
        }
        for w_val, zname, z, zb in corridor_widths
    ]
    habitable_items = [
        {
            "guid": str(z.get("guid") or ""),
            "eid": zname,
            "story": _elem_story_name(z) or (_story_for_z(zb.zMin, non_template_stories) if zb is not None else ""),
            "val": area_val,
            "unit": "sqm",
            "detail": "Habitable Zone",
        }
        for area_val, zname, z, zb in habitable_zones
    ]
    f2f_items = [
        {
            "guid": "",
            "eid": f"{sp['from']} -> {sp['to']}",
            "story": sp["from"],
            "val": sp["height_m"],
            "unit": "m",
            "detail": "Story Elevation Span",
        }
        for sp in story_spans
    ]
    stair_box = _build_box_with_candidates(min_stair, stair_candidates, "Stair", unit="m", detail_label="Staircase Flight")
    if all_stair_items:
        if stair_box is None:
            stair_box = _box_from_items(all_stair_items, "Stair")
        else:
            stair_box["candidates"] = all_stair_items

    door_box = _build_box_with_candidates(min_door, door_candidates, "Door", unit="m", detail_label="Door Opening")
    if all_door_items:
        if door_box is None:
            door_box = _box_from_items(all_door_items, "Door")
        else:
            door_box["candidates"] = all_door_items

    win_box = _build_box_with_candidates(min_win, win_candidates, "Window", unit="m", detail_label="Window Opening")
    if all_win_items:
        if win_box is None:
            win_box = _box_from_items(all_win_items, "Window")
        else:
            win_box["candidates"] = all_win_items

    suggested_occupancy, occ_reason = _suggest_occupancy(objects, zones, zone_name_candidates)

    # Build extracted values: (value, location_label, how_found, fault_box_dict)
    extracted_values: dict[str, tuple[float | int | None, str, str, dict[str, Any] | None]] = {
        "staircase_width_m": (
            min_stair[0] if min_stair else None,
            _fmt_loc(_elem_id(min_stair[1]) or "Stair", _elem_story_name(min_stair[1]) or _story_for_z(min_stair[2].zMin if min_stair[2] else None, non_template_stories), min_stair[2], f"{len(stairs)} stair(s)") if min_stair else "",
            f"min(Stair Width) across {len(stairs)} non-template Stair element(s)",
            stair_box,
        ),
        "corridor_width_m": (
            corridor_widths[0][0] if corridor_widths else None,
            _fmt_loc(corridor_widths[0][1], _elem_story_name(corridor_widths[0][2]), corridor_widths[0][3]) if corridor_widths else "No Corridor Zone placed in BIM",
            f"min(Zone BBox width) across corridor/passage Zones" if corridor_widths else "Requires Archicad Corridor/Passage Zone or manual input",
            (_compact_box(corridor_widths[0][3], corridor_widths[0][1], {"story": _elem_story_name(corridor_widths[0][2]), "guid": str(corridor_widths[0][2].get("guid") or ""), "candidates": corridor_items}) if (corridor_widths and corridor_widths[0][3]) else _box_from_items(corridor_items)),
        ),
        "stair_count": (
            len(stairs) if stairs else None,
            f"{len(stairs)} Stair element(s)",
            f"Count of non-template Archicad Stair elements",
            stair_box,
        ),
        "exit_count": (
            exit_count,
            exit_loc,
            exit_how,
            exit_box,
        ),
        "door_min_width_m": (
            min_door[0] if min_door else None,
            _fmt_loc(_elem_id(min_door[1]) or "Door", _elem_story_name(min_door[1]) or _story_for_z(min_door[2].zMin if min_door[2] else None, non_template_stories), min_door[2], f"{len(doors)} total") if min_door else "",
            f"min(General_Width) across {len(doors)} non-template Doors -> smallest: {_elem_id(min_door[1]) or 'Door'} ({min_door[0]}m)" if min_door else "",
            door_box,
        ),
        "window_min_width_m": (
            min_win[0] if min_win else None,
            _fmt_loc(_elem_id(min_win[1]) or "Window", _elem_story_name(min_win[1]) or _story_for_z(min_win[2].zMin if min_win[2] else None, non_template_stories), min_win[2], f"{len(windows)} total") if min_win else "",
            f"min(General_Width) across {len(windows)} non-template Windows -> smallest: {_elem_id(min_win[1]) or 'Window'} ({min_win[0]}m)" if min_win else "",
            win_box,
        ),
        "wc_count": (
            wc_count if wc_count > 0 else None,
            f"{wc_count} WC object(s)",
            f"Matched {wc_count} Object library parts containing wc/water closet/toilet/commode",
            _box_from_items(wc_items, "WC"),
        ),
        "urinal_count": (
            urinal_count,
            f"{urinal_count} Urinal object(s)",
            f"Matched {urinal_count} Object library parts containing urinal",
            _box_from_items(urinal_items, "Urinal"),
        ),
        "wash_basin_count": (
            wash_basin_count if wash_basin_count > 0 else None,
            f"{wash_basin_count} Wash Basin object(s)",
            f"Matched {wash_basin_count} Object library parts containing basin/sink/wash",
            _box_from_items(wash_basin_items, "Wash Basin"),
        ),
        "habitable_room_area_sqm": (
            habitable_zones[0][0] if habitable_zones else None,
            _fmt_loc(habitable_zones[0][1], _elem_story_name(habitable_zones[0][2]), habitable_zones[0][3]) if habitable_zones else "No Zone elements placed in BIM",
            "min(Zone_MeasuredArea) for habitable Zones (>= 5 sqm)" if habitable_zones else "Requires Archicad Zone elements or manual input",
            (_compact_box(habitable_zones[0][3], habitable_zones[0][1], {"story": _elem_story_name(habitable_zones[0][2]), "guid": str(habitable_zones[0][2].get("guid") or ""), "candidates": habitable_items}) if (habitable_zones and habitable_zones[0][3]) else _box_from_items(habitable_items)),
        ),
        "building_height_m": (
            building_height_m,
            bh_loc,
            bh_how,
            bh_box,
        ),
        "floor_to_floor_height_m": (
            floor_to_floor_height_m,
            f2f_loc,
            f2f_how,
            _box_from_items(f2f_items, "Story Span"),
        ),
        "parapet_height_m": (
            parapet_height_m,
            parapet_loc,
            parapet_how,
            parapet_box,
        ),
    }

    master_params: dict[str, dict[str, Any]] = {}
    for pdef in CANONICAL_PARAMETERS:
        key = pdef["key"]
        val, loc, how, fbox = extracted_values.get(key, (None, "", "", None))
        items_list = list(fbox.get("candidates") or []) if isinstance(fbox, dict) else []
        master_params[key] = {
            "value": val,
            "unit": pdef["unit"],
            "label": pdef["label"],
            "source": "Archicad Live BIM" if val is not None else "Not in BIM",
            "sheet_name": "Archicad Live Model",
            "page_number": 1,
            "bbox": None,
            "location_label": loc,
            "how_found": how,
            "element_box": fbox,
            "items": items_list,
        }

    # Build compact per-story 2D plan geometry using Z-range overlap and connected-footprint clustering
    plan_stories_list = non_template_stories or [{"name": "GROUND FLOOR", "level": ground_z, "number": 0}]
    cluster_bounds = _connected_cluster_bounds(
        valid_wall_boxes + [door_boxes_map.get(d["guid"]) for d in doors],
        [door_boxes_map.get(d["guid"]) for d in doors] or valid_wall_boxes,
        gap_m=12.0,
    )
    if cluster_bounds:
        cb_x0, cb_x1, cb_y0, cb_y1 = cluster_bounds
        logger.info("Archicad connected cluster extent: %.1fm x %.1fm", cb_x1 - cb_x0, cb_y1 - cb_y0)

    def _in_cluster(bb: Any) -> bool:
        if bb is None or cluster_bounds is None:
            return True
        x0, x1, y0, y1 = cluster_bounds
        return bb.xMax >= x0 - 2.0 and bb.xMin <= x1 + 2.0 and bb.yMax >= y0 - 2.0 and bb.yMin <= y1 + 2.0

    story_plans: list[dict[str, Any]] = []
    for idx_s, st in enumerate(plan_stories_list):
        if any(aw in st["name"].lower() for aw in _ABOVE_TERRACE_WORDS):
            continue
        z_lo = st["level"] - 0.15
        z_hi = (plan_stories_list[idx_s + 1]["level"] - 0.15) if idx_s + 1 < len(plan_stories_list) else (st["level"] + 4.5)

        def _collect_story(rows: list[dict[str, Any]], bmap: dict[str, Any], limit: int = 500, merge_overlap: bool = False) -> list[dict[str, Any]]:
            out: list[dict[str, Any]] = []
            seen_boxes: set[tuple[float, float, float, float]] = set()
            kept_raw: list[tuple[float, float, float, float]] = []
            for r in rows:
                b = bmap.get(r["guid"])
                if b is None or not _in_cluster(b):
                    continue
                if abs(b.xMax - b.xMin) < 0.01 and abs(b.yMax - b.yMin) < 0.01:
                    continue
                if b.zMax >= z_lo and b.zMin <= z_hi:
                    sig = (round(b.xMin, 2), round(b.yMin, 2), round(b.xMax, 2), round(b.yMax, 2))
                    if sig in seen_boxes:
                        continue
                    if merge_overlap:
                        area_b = max(1e-6, (b.xMax - b.xMin) * (b.yMax - b.yMin))
                        dup_overlap = False
                        for kx0, ky0, kx1, ky1 in kept_raw:
                            ix0, iy0 = max(b.xMin, kx0), max(b.yMin, ky0)
                            ix1, iy1 = min(b.xMax, kx1), min(b.yMax, ky1)
                            if ix1 > ix0 and iy1 > iy0:
                                inter = (ix1 - ix0) * (iy1 - iy0)
                                min_a = min(area_b, max(1e-6, (kx1 - kx0) * (ky1 - ky0)))
                                if inter / min_a >= 0.90:
                                    dup_overlap = True
                                    break
                        if dup_overlap:
                            continue
                    seen_boxes.add(sig)
                    kept_raw.append((b.xMin, b.yMin, b.xMax, b.yMax))
                    out.append(_compact_box(b, _elem_id(r)))
                    if len(out) >= limit:
                        break
            return out

        s_walls = _collect_story(walls_meta, wall_boxes_map, 600, merge_overlap=True)
        s_cw = _collect_story(cw_meta, cw_boxes_map, 200)
        s_cols = _collect_story(col_meta, col_boxes_map, 250)
        s_beams = _collect_story(beam_meta, beam_boxes_map, 250)
        s_slabs = _collect_story(slabs_meta, slab_boxes_map, 100)
        s_doors = _collect_story(doors, door_boxes_map, 250)
        s_wins = _collect_story(windows, window_boxes_map, 250)
        s_stairs = _collect_story(stairs, stair_boxes_map, 80)
        s_railings = _collect_story(railings_meta, railing_boxes_map, 150)
        s_morphs = _collect_story(morph_meta, morph_boxes_map, 150)

        if s_doors or s_wins or s_stairs:
            story_plans.append(
                {
                    "name": st["name"],
                    "level": st["level"],
                    "bounds": list(cluster_bounds) if cluster_bounds else None,
                    "walls": s_walls,
                    "curtain_walls": s_cw,
                    "columns": s_cols,
                    "beams": s_beams,
                    "slabs": s_slabs,
                    "doors": s_doors,
                    "windows": s_wins,
                    "stairs": s_stairs,
                    "railings": s_railings,
                    "morphs": s_morphs,
                }
            )

    meshes = _get_elements("Mesh", common_meta_props)
    has_site_mesh = len(meshes) > 0 or any((b.xMax - b.xMin) * (b.yMax - b.yMin) >= 600.0 for b in valid_slab_boxes)
    suggested_sheet_type = "site_and_building_bim" if has_site_mesh else "architectural_bim"

    ac_ver = getattr(conn, "version", "") or ""
    ac_build = getattr(conn, "build", "") or ""
    win_proj = _detect_archicad_window_project_name()
    project_name = (project_name_override or "").strip() or win_proj or f"Archicad {ac_ver} Project".strip()
    first_layout, layout_count = _extract_layout_summary(conn)
    drawing_no = f"AC{ac_ver} ({layout_count} layouts)" if layout_count else (f"AC{ac_ver}-BIM" if ac_ver else "BIM-MODEL")
    sheet_title = f"{project_name} — Archicad {ac_ver} (Build {ac_build})".strip() if ac_ver else f"{project_name} (Live Archicad Model)"

    return {
        "project_name": project_name,
        "drawing_no": drawing_no,
        "sheet_title": sheet_title,
        "suggested_packs": ["national_nbc_2026"],
        "suggested_sheet_type": suggested_sheet_type,
        "suggested_occupancy": suggested_occupancy,
        "occupancy_reason": occ_reason,
        "first_layout": first_layout,
        "layout_count": layout_count,
        "page_count": max(1, len(story_plans) + 1),
        "sheet_size": "BIM",
        "oda_status": "not_needed",
        "working_pdf_path": "",
        "vlm_status": None,
        "bim_summary": {
            "zone_count": len(zones),
            "story_count": len(non_template_stories) or len(stories),
            "stair_count": len(stairs),
            "total_door_count": len(doors),
            "total_window_count": len(windows),
            "wc_count": wc_count,
            "wash_basin_count": wash_basin_count,
            "urinal_count": urinal_count,
            "habitable_room_name": f"{habitable_zones[0][1]} ({habitable_zones[0][0]} sqm)" if habitable_zones else None,
            "stories": non_template_stories or stories,
            "story_spans": story_spans,
        },
        "bim_plan_geometry": {
            "stories": story_plans,
            "gf_exits": gf_exit_boxes,
        },
        "master_parameters": master_params,
        "parameters": master_params,
    }


def _resolve_guid_by_element_id(conn: Any, element_id: str) -> str | None:
    """Resolve an Archicad element GUID by matching General_ElementID / IdAndCategories_ElementID."""
    target = (element_id or "").strip().lower()
    if not target:
        return None
    acc = conn.commands
    try:
        all_props = acc.GetAllPropertyNames()
        id_props = [p for p in all_props if getattr(p, "type", "") == "BuiltIn" and getattr(p, "nonLocalizedName", "") in ("General_ElementID", "IdAndCategories_ElementID")]
        if not id_props:
            return None
        prop_ids = [r.propertyId for r in acc.GetPropertyIds(id_props) if hasattr(r, "propertyId") and r.propertyId is not None]
        if not prop_ids:
            return None
        for etype in ("Wall", "Door", "Window", "Stair", "Railing", "Zone", "Slab", "Roof", "Object"):
            try:
                elems = acc.GetElementsByType(etype)
            except Exception:
                continue
            if not elems:
                continue
            for i in range(0, len(elems), 150):
                chunk = elems[i:i + 150]
                try:
                    vals = acc.GetPropertyValuesOfElements(chunk, prop_ids)
                except Exception:
                    continue
                for el, row in zip(chunk, vals):
                    pvs = getattr(row, "propertyValues", None) or []
                    for pv_item in pvs:
                        pv = getattr(pv_item, "propertyValue", None)
                        v = getattr(pv, "value", None) if pv is not None else None
                        if v is not None and str(v).strip().lower() == target:
                            return str(el.elementId.guid)
    except Exception:
        return None
    return None


def highlight_archicad_element(
    guid: str | None = None,
    element_id: str | None = None,
    guids: list[str] | None = None,
) -> dict[str, Any]:
    """Select (and optionally highlight) one or more elements in the open Archicad instance via Tapir Add-On."""
    eid = (element_id or "").strip()
    target_guids: list[str] = []
    for g in (guids or []):
        gs = str(g or "").strip()
        if gs and gs not in target_guids:
            target_guids.append(gs)
    if guid and str(guid).strip() and str(guid).strip() not in target_guids:
        target_guids.append(str(guid).strip())

    try:
        conn = _connect_live_archicad()
    except Exception:
        return {
            "highlighted": False,
            "method": "archicad_offline",
            "tapir_installed": False,
            "guid": target_guids[0] if target_guids else None,
            "guids": target_guids,
            "element_id": eid or None,
            "message": f"Archicad is not running. Copied '{eid or (target_guids[0] if target_guids else '')}' — open Archicad and press Ctrl+F (Find & Select).",
        }

    acc = conn.commands
    act = getattr(conn, "types", None)

    if not target_guids and eid:
        resolved = _resolve_guid_by_element_id(conn, eid)
        if resolved:
            target_guids.append(resolved)

    if not target_guids:
        return {
            "highlighted": False,
            "method": "not_found",
            "tapir_installed": False,
            "guid": None,
            "guids": [],
            "element_id": eid or None,
            "message": f"Could not locate '{eid}' in the open Archicad model. Copied ID for manual Ctrl+F search.",
        }

    has_select = False
    has_highlight = False
    if act and hasattr(acc, "IsAddOnCommandAvailable") and hasattr(acc, "ExecuteAddOnCommand"):
        try:
            has_select = bool(acc.IsAddOnCommandAvailable(act.AddOnCommandId("TapirCommand", "ChangeSelectionOfElements")))
        except Exception:
            has_select = False
        try:
            has_highlight = bool(acc.IsAddOnCommandAvailable(act.AddOnCommandId("TapirCommand", "HighlightElements")))
        except Exception:
            has_highlight = False

    if not has_select and not has_highlight:
        return {
            "highlighted": False,
            "method": "clipboard_fallback",
            "tapir_installed": False,
            "guid": target_guids[0],
            "guids": target_guids,
            "element_id": eid or None,
            "message": f"Archicad connected, but the free Tapir add-on is not installed for 1-click selection. Copied '{eid or target_guids[0]}' — press Ctrl+F (Find & Select) in Archicad.",
        }

    actions_done: list[str] = []
    if has_select:
        try:
            current_sel = acc.GetSelectedElements() or []
            remove_list = [{"elementId": {"guid": str(s.elementId.guid)}} for s in current_sel if getattr(s, "elementId", None)]
            acc.ExecuteAddOnCommand(
                act.AddOnCommandId("TapirCommand", "ChangeSelectionOfElements"),
                {
                    "addElementsToSelection": [{"elementId": {"guid": g}} for g in target_guids],
                    "removeElementsFromSelection": remove_list,
                },
            )
            actions_done.append("selected")
        except Exception as exc:
            logger.warning("Tapir ChangeSelectionOfElements failed: %s", exc)

    # Fall back to HighlightElements only when ChangeSelectionOfElements is unavailable
    if has_highlight and not actions_done:
        try:
            acc.ExecuteAddOnCommand(
                act.AddOnCommandId("TapirCommand", "HighlightElements"),
                {
                    "elements": [{"elementId": {"guid": g}} for g in target_guids],
                    "highlightedColors": [[239, 68, 68, 255] for _ in target_guids],
                    "wireframe3D": False,
                },
            )
            actions_done.append("highlighted")
        except Exception as exc:
            logger.warning("Tapir HighlightElements failed: %s", exc)

    if actions_done:
        count = len(target_guids)
        label = f"{count} elements ({eid})" if (count > 1 and eid) else (f"{count} elements" if count > 1 else f"'{eid or target_guids[0]}'")
        return {
            "highlighted": True,
            "method": "tapir",
            "tapir_installed": True,
            "count": count,
            "guid": target_guids[0],
            "guids": target_guids,
            "element_id": eid or None,
            "message": f"{' & '.join(actions_done).capitalize()} {label} in Archicad.",
        }

    return {
        "highlighted": False,
        "method": "tapir_error",
        "tapir_installed": True,
        "guid": target_guids[0],
        "guids": target_guids,
        "element_id": eid or None,
        "message": f"Tapir command failed for '{eid or target_guids[0]}'. Copied ID — press Ctrl+F in Archicad.",
    }


def deselect_archicad_elements(guids: list[str] | None = None) -> dict[str, Any]:
    """Deselect specific GUIDs (or all currently selected elements) in the open Archicad instance via Tapir."""
    try:
        conn = _connect_live_archicad()
    except Exception:
        return {"deselected": False, "message": "Archicad is not running."}
    acc = conn.commands
    act = getattr(conn, "types", None)
    if not (act and hasattr(acc, "IsAddOnCommandAvailable") and hasattr(acc, "ExecuteAddOnCommand")):
        return {"deselected": False, "message": "Tapir add-on is not available."}
    try:
        if not acc.IsAddOnCommandAvailable(act.AddOnCommandId("TapirCommand", "ChangeSelectionOfElements")):
            return {"deselected": False, "message": "Tapir ChangeSelectionOfElements command is not available."}
        if guids:
            remove_list = [{"elementId": {"guid": str(g).strip()}} for g in guids if str(g or "").strip()]
        else:
            current_sel = acc.GetSelectedElements() or []
            remove_list = [{"elementId": {"guid": str(s.elementId.guid)}} for s in current_sel if getattr(s, "elementId", None)]
        if remove_list:
            acc.ExecuteAddOnCommand(
                act.AddOnCommandId("TapirCommand", "ChangeSelectionOfElements"),
                {
                    "addElementsToSelection": [],
                    "removeElementsFromSelection": remove_list,
                },
            )
        return {"deselected": True, "count": len(remove_list), "message": f"Deselected {len(remove_list)} element(s) in Archicad."}
    except Exception as exc:
        return {"deselected": False, "message": f"Failed to deselect: {exc}"}


def clear_archicad_highlight() -> dict[str, Any]:
    """Clear any persistent Tapir HighlightElements fade in the open Archicad instance."""
    try:
        conn = _connect_live_archicad()
    except Exception:
        return {"cleared": False, "message": "Archicad is not running."}
    acc = conn.commands
    act = getattr(conn, "types", None)
    if not (act and hasattr(acc, "IsAddOnCommandAvailable") and hasattr(acc, "ExecuteAddOnCommand")):
        return {"cleared": False, "message": "Tapir add-on is not available."}
    try:
        if acc.IsAddOnCommandAvailable(act.AddOnCommandId("TapirCommand", "HighlightElements")):
            acc.ExecuteAddOnCommand(
                act.AddOnCommandId("TapirCommand", "HighlightElements"),
                {"elements": [], "highlightedColors": []},
            )
            return {"cleared": True, "message": "Cleared Archicad highlight."}
    except Exception as exc:
        return {"cleared": False, "message": f"Failed to clear highlight: {exc}"}
    return {"cleared": False, "message": "Tapir HighlightElements command is not available."}

