"""Direct live Archicad BIM extractor replacing Vision AI / PDF / CAD guessing."""

from __future__ import annotations

from collections import Counter
import ctypes
import math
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
    cluster_bounds: tuple[float, float, float, float] | None = None,
) -> tuple[float | None, str, str, dict[str, Any] | None]:
    terrace_story = next((s for s in stories if any(rw in s["name"].lower() for rw in _TOP_ROOF_STOP_WORDS)), None)
    upper_slab_zs = sorted({round(b.zMax, 3) for b in major_slabs if b.zMax >= ground_z + 2.2})
    if terrace_story is not None:
        preferred_terrace_z = terrace_story["level"]
    else:
        preferred_terrace_z = upper_slab_zs[-1] if upper_slab_zs else None

    candidates: list[tuple[float, float, bool, str, Any, str, str]] = []  # (h, span, is_top_or_named, eid, bb, story, guid)

    def _in_bldg(bb: Any) -> bool:
        if bb is None or cluster_bounds is None:
            return True
        x0, x1, y0, y1 = cluster_bounds
        return bb.xMax >= x0 - 5.0 and bb.xMin <= x1 + 5.0 and bb.yMax >= y0 - 5.0 and bb.yMin <= y1 + 5.0

    def _scan_group(boxes: list[Any], metas: list[dict[str, Any]], is_railing: bool) -> None:
        for b, meta in zip(boxes, metas):
            if b is None or not _in_bldg(b):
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


def _build_gf_footprint_grid(
    gf_walls: list[Any],
    gf_slabs: list[Any],
    gf_doors: list[Any] | None = None,
    cell_m: float = 0.25,
    pad_m: float = 2.0,
) -> dict[str, Any] | None:
    """Build a 2D exterior mask from ground-floor wall, door, and slab outlines via outer-border flood fill."""
    boxes = [b for b in (gf_walls + gf_slabs + (gf_doors or [])) if b is not None]
    if not boxes:
        return None
    x0 = min(b.xMin for b in boxes) - pad_m
    x1 = max(b.xMax for b in boxes) + pad_m
    y0 = min(b.yMin for b in boxes) - pad_m
    y1 = max(b.yMax for b in boxes) + pad_m
    nx = int(math.ceil((x1 - x0) / cell_m)) + 1
    ny = int(math.ceil((y1 - y0) / cell_m)) + 1
    if nx <= 2 or ny <= 2 or nx * ny > 1_500_000:
        return None

    # 0 = open, 1 = occupied (wall, slab, or door seal)
    occ = bytearray(nx * ny)

    def _fill_box(b: Any, expand: float = 0.0) -> None:
        ix0 = max(0, int(math.floor((b.xMin - expand - x0) / cell_m)))
        ix1 = min(nx - 1, int(math.ceil((b.xMax + expand - x0) / cell_m)))
        iy0 = max(0, int(math.floor((b.yMin - expand - y0) / cell_m)))
        iy1 = min(ny - 1, int(math.ceil((b.yMax + expand - y0) / cell_m)))
        for iy in range(iy0, iy1 + 1):
            row_off = iy * nx
            for ix in range(ix0, ix1 + 1):
                occ[row_off + ix] = 1

    for s in gf_slabs:
        if s is not None:
            _fill_box(s, expand=0.0)
    for w in gf_walls:
        if w is not None:
            _fill_box(w, expand=0.10)
    for d in (gf_doors or []):
        if d is not None:
            _fill_box(d, expand=0.05)

    # Flood-fill from outer border to mark cells strictly outside the building footprint
    ext = bytearray(nx * ny)
    stack: list[tuple[int, int]] = []
    for ix in range(nx):
        for iy in (0, ny - 1):
            idx = iy * nx + ix
            if not occ[idx] and not ext[idx]:
                ext[idx] = 1
                stack.append((ix, iy))
    for iy in range(ny):
        for ix in (0, nx - 1):
            idx = iy * nx + ix
            if not occ[idx] and not ext[idx]:
                ext[idx] = 1
                stack.append((ix, iy))

    while stack:
        cx_i, cy_i = stack.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx_i = cx_i + dx
            ny_i = cy_i + dy
            if 0 <= nx_i < nx and 0 <= ny_i < ny:
                nidx = ny_i * nx + nx_i
                if not occ[nidx] and not ext[nidx]:
                    ext[nidx] = 1
                    stack.append((nx_i, ny_i))

    return {"x0": x0, "y0": y0, "nx": nx, "ny": ny, "cell_m": cell_m, "ext": ext}


def _door_opens_outside_footprint(db: Any, grid: dict[str, Any] | None) -> bool:
    """Return True only if one normal side of the door is inside the footprint and the opposite side is outside."""
    if db is None or grid is None:
        return False
    cx = (db.xMin + db.xMax) / 2.0
    cy = (db.yMin + db.yMax) / 2.0
    dx = db.xMax - db.xMin
    dy = db.yMax - db.yMin
    normals = [(0.0, 1.0), (0.0, -1.0)] if dx >= dy else [(1.0, 0.0), (-1.0, 0.0)]
    x0 = grid["x0"]
    y0 = grid["y0"]
    nx = grid["nx"]
    ny = grid["ny"]
    cell_m = grid["cell_m"]
    ext = grid["ext"]

    side_states: list[str] = []
    for nx_dir, ny_dir in normals:
        outside_hits = 0
        inside_hits = 0
        for dist in (0.75, 1.15):
            px = cx + nx_dir * dist
            py = cy + ny_dir * dist
            ix = int(math.floor((px - x0) / cell_m))
            iy = int(math.floor((py - y0) / cell_m))
            if ix < 0 or ix >= nx or iy < 0 or iy >= ny or ext[iy * nx + ix]:
                outside_hits += 1
            else:
                inside_hits += 1
        side_states.append("out" if outside_hits > inside_hits else "in")
    return set(side_states) == {"in", "out"}


def _group_overlapping_stairs(
    stairs: list[dict[str, Any]],
    stair_boxes_map: dict[str, Any],
) -> list[list[dict[str, Any]]]:
    """Merge stacked/overlapping Stair elements into vertical staircase cores."""
    n = len(stairs)
    if n <= 1:
        return [stairs] if stairs else []
    visited = [False] * n
    groups: list[list[dict[str, Any]]] = []

    def _same_core(i: int, j: int) -> bool:
        si, sj = stairs[i], stairs[j]
        eidi = _elem_id(si).strip().lower()
        eidj = _elem_id(sj).strip().lower()
        if eidi and eidi == eidj and eidi != "stair":
            return True
        bi = stair_boxes_map.get(si["guid"])
        bj = stair_boxes_map.get(sj["guid"])
        if bi is None or bj is None:
            return False
        cxi, cyi = (bi.xMin + bi.xMax) / 2.0, (bi.yMin + bi.yMax) / 2.0
        cxj, cyj = (bj.xMin + bj.xMax) / 2.0, (bj.yMin + bj.yMax) / 2.0
        if math.hypot(cxi - cxj, cyi - cyj) <= 1.0:
            return True
        ix = max(0.0, min(bi.xMax, bj.xMax) - max(bi.xMin, bj.xMin))
        iy = max(0.0, min(bi.yMax, bj.yMax) - max(bi.yMin, bj.yMin))
        inter = ix * iy
        if inter <= 0.0:
            return False
        area_i = max(1e-6, (bi.xMax - bi.xMin) * (bi.yMax - bi.yMin))
        area_j = max(1e-6, (bj.xMax - bj.xMin) * (bj.yMax - bj.yMin))
        return (inter / min(area_i, area_j)) >= 0.30

    for i in range(n):
        if visited[i]:
            continue
        comp = []
        stack = [i]
        visited[i] = True
        while stack:
            cur = stack.pop()
            comp.append(stairs[cur])
            for nxt in range(n):
                if not visited[nxt] and _same_core(cur, nxt):
                    visited[nxt] = True
                    stack.append(nxt)
        groups.append(comp)
    return groups


def _corridor_rect_min_width(zb: Any, story_walls: list[Any], cell_m: float = 0.20) -> float:
    """Decompose a corridor zone into walkable horizontal/vertical rectangles and return its narrowest clear width."""
    dx = abs(zb.xMax - zb.xMin)
    dy = abs(zb.yMax - zb.yMin)
    fallback = round(min(dx, dy), 3)
    if not story_walls or dx < 0.6 or dy < 0.6:
        return fallback
    area = dx * dy
    if area / (cell_m * cell_m) > 200_000:
        cell_m = max(cell_m, math.sqrt(area / 200_000.0))
    nx = max(2, int(math.ceil(dx / cell_m)))
    ny = max(2, int(math.ceil(dy / cell_m)))
    blocked = bytearray(nx * ny)
    for wb in story_walls:
        if wb is None or wb.xMax < zb.xMin or wb.xMin > zb.xMax or wb.yMax < zb.yMin or wb.yMin > zb.yMax:
            continue
        ix0 = max(0, int(math.floor((wb.xMin - 0.02 - zb.xMin) / cell_m)))
        ix1 = min(nx - 1, int(math.ceil((wb.xMax + 0.02 - zb.xMin) / cell_m)))
        iy0 = max(0, int(math.floor((wb.yMin - 0.02 - zb.yMin) / cell_m)))
        iy1 = min(ny - 1, int(math.ceil((wb.yMax + 0.02 - zb.yMin) / cell_m)))
        for iy in range(iy0, iy1 + 1):
            off = iy * nx
            for ix in range(ix0, ix1 + 1):
                blocked[off + ix] = 1

    # Measure contiguous walkable spans across rows (X) and columns (Y)
    spans: list[float] = []
    for iy in range(ny):
        off = iy * nx
        run = 0
        for ix in range(nx):
            if not blocked[off + ix]:
                run += 1
            else:
                if run * cell_m >= 0.60:
                    spans.append(round(run * cell_m, 3))
                run = 0
        if run * cell_m >= 0.60:
            spans.append(round(run * cell_m, 3))
    for ix in range(nx):
        run = 0
        for iy in range(ny):
            if not blocked[iy * nx + ix]:
                run += 1
            else:
                if run * cell_m >= 0.60:
                    spans.append(round(run * cell_m, 3))
                run = 0
        if run * cell_m >= 0.60:
            spans.append(round(run * cell_m, 3))

    valid = [s for s in spans if 0.60 <= s <= 6.0]
    if not valid:
        return fallback
    valid.sort()
    # Use 10th percentile to ignore single-cell corner artifacts while capturing the true narrowest rectangle
    return valid[max(0, int(len(valid) * 0.10))]


def _story_astar_distance_grid(
    story_walls: list[Any],
    story_doors: list[Any],
    story_zones: list[Any],
    targets: list[tuple[float, float]],
    cell_m: float = 0.35,
) -> dict[str, Any] | None:
    """Compute shortest wall-aware walking distance (Dijkstra/A* routing through doors) from exit targets."""
    import heapq
    boxes = [b for b in (story_walls + story_doors + story_zones) if b is not None]
    if not boxes or not targets:
        return None
    x0 = min(min(b.xMin for b in boxes), min(tx for tx, _ in targets)) - 1.0
    x1 = max(max(b.xMax for b in boxes), max(tx for tx, _ in targets)) + 1.0
    y0 = min(min(b.yMin for b in boxes), min(ty for _, ty in targets)) - 1.0
    y1 = max(max(b.yMax for b in boxes), max(ty for _, ty in targets)) + 1.0
    area = (x1 - x0) * (y1 - y0)
    if area / (cell_m * cell_m) > 250_000:
        cell_m = max(cell_m, math.sqrt(area / 250_000.0))
    nx = max(3, int(math.ceil((x1 - x0) / cell_m)) + 1)
    ny = max(3, int(math.ceil((y1 - y0) / cell_m)) + 1)
    blocked = bytearray(nx * ny)

    def _mark(b: Any, val: int, expand: float) -> None:
        ix0 = max(0, int(math.floor((b.xMin - expand - x0) / cell_m)))
        ix1 = min(nx - 1, int(math.ceil((b.xMax + expand - x0) / cell_m)))
        iy0 = max(0, int(math.floor((b.yMin - expand - y0) / cell_m)))
        iy1 = min(ny - 1, int(math.ceil((b.yMax + expand - y0) / cell_m)))
        for iy in range(iy0, iy1 + 1):
            off = iy * nx
            for ix in range(ix0, ix1 + 1):
                blocked[off + ix] = val

    for wb in story_walls:
        if wb is not None:
            _mark(wb, 1, 0.05)
    for db in story_doors:
        if db is not None:
            _mark(db, 0, 0.25)

    inf = 1e9
    dist = [inf] * (nx * ny)
    pq: list[tuple[float, int, int]] = []
    for tx, ty in targets:
        ix = max(0, min(nx - 1, int(round((tx - x0) / cell_m))))
        iy = max(0, min(ny - 1, int(round((ty - y0) / cell_m))))
        idx = iy * nx + ix
        blocked[idx] = 0
        if dist[idx] > 0.0:
            dist[idx] = 0.0
            heapq.heappush(pq, (0.0, ix, iy))

    diag = 1.41421356 * cell_m
    nbrs = (
        (1, 0, cell_m), (-1, 0, cell_m), (0, 1, cell_m), (0, -1, cell_m),
        (1, 1, diag), (1, -1, diag), (-1, 1, diag), (-1, -1, diag),
    )
    while pq:
        d_cur, cx_i, cy_i = heapq.heappop(pq)
        if d_cur > dist[cy_i * nx + cx_i]:
            continue
        for dx_i, dy_i, step_cost in nbrs:
            nx_i = cx_i + dx_i
            ny_i = cy_i + dy_i
            if 0 <= nx_i < nx and 0 <= ny_i < ny:
                nidx = ny_i * nx + nx_i
                if blocked[nidx]:
                    continue
                nd = d_cur + step_cost
                if nd < dist[nidx]:
                    dist[nidx] = nd
                    heapq.heappush(pq, (nd, nx_i, ny_i))

    return {"x0": x0, "y0": y0, "nx": nx, "ny": ny, "cell_m": cell_m, "dist": dist, "inf": inf}


def _query_astar_dist(grid: dict[str, Any] | None, px: float, py: float) -> float | None:
    if grid is None:
        return None
    nx, ny, cell_m = grid["nx"], grid["ny"], grid["cell_m"]
    ix = max(0, min(nx - 1, int(round((px - grid["x0"]) / cell_m))))
    iy = max(0, min(ny - 1, int(round((py - grid["y0"]) / cell_m))))
    best = grid["inf"]
    for dx in (0, -1, 1, -2, 2):
        for dy in (0, -1, 1, -2, 2):
            jx, jy = ix + dx, iy + dy
            if 0 <= jx < nx and 0 <= jy < ny:
                val = grid["dist"][jy * nx + jx]
                if val < best:
                    best = val
    return round(best, 2) if best < grid["inf"] * 0.5 else None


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


def _norm_dim_m(num_str: str, unit_hint: str = "") -> float:
    val = float(num_str)
    u = (unit_hint or "").strip().lower()
    if u == "mm":
        return round(val / 1000.0, 3)
    if u == "m":
        return round(val, 3)
    return round(val / 1000.0 if val >= 100.0 else val, 3)


def _parse_text_annotation(raw_text: str) -> dict[str, Any] | None:
    """Parse room, corridor, duct, lift, landscape, plot, or road dimensions from an Archicad 2D Text/Label string."""
    txt = re.sub(r"\s+", " ", str(raw_text or "")).strip()
    if not txt or len(txt) > 140:
        return None
    low = txt.lower()
    if any(skip in low for skip in ("cut out", "cut-out", "cutout", "scale ", "section", "elevation", "detail")):
        return None

    # 1. Explicit W x H dimensions (e.g. "BEDROOM 3830 X 5700", "LIFT 1950 X 2150", "DUCT 1.2 X 0.9")
    m_wh = re.search(r"(\d+(?:\.\d+)?)\s*(mm|m)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(mm|m)?", txt)
    if m_wh:
        w_m = _norm_dim_m(m_wh.group(1), m_wh.group(2) or m_wh.group(4) or "")
        d_m = _norm_dim_m(m_wh.group(3), m_wh.group(4) or m_wh.group(2) or "")
        if 0.2 <= w_m <= 60.0 and 0.2 <= d_m <= 60.0:
            area_sqm = round(w_m * d_m, 2)
            short_m = round(min(w_m, d_m), 3)
            if any(k in low for k in _CORRIDOR_ZONE_WORDS) and 0.6 <= short_m <= 6.0:
                return {"kind": "corridor", "val": short_m, "unit": "m", "label": txt, "detail": f"From 2D Text ({w_m}m x {d_m}m)"}
            if any(k in low for k in ("duct", "service shaft", "plumbing shaft", "electrical shaft")) and 0.15 <= short_m <= 6.0:
                return {"kind": "duct", "val": short_m, "unit": "m", "label": txt, "detail": f"From 2D Text ({w_m}m x {d_m}m)"}
            if any(k in low for k in ("lift", "elevator")):
                return {"kind": "lift", "val": area_sqm, "unit": "sqm", "label": txt, "detail": f"From 2D Text ({w_m}m x {d_m}m)"}
            if area_sqm >= 4.0 and not any(nw in low for nw in _NON_HABITABLE_ZONE_WORDS):
                return {"kind": "habitable", "val": area_sqm, "unit": "sqm", "label": txt, "detail": f"From 2D Text ({w_m}m x {d_m}m)"}
            return None

    # 2. Single width on Corridor / Passage / Road (e.g. "2460 WIDE PASSAGE", "12M WIDE ROAD")
    m_wide = re.search(r"(\d+(?:\.\d+)?)\s*(mm|m)?\s*wide", low)
    if m_wide:
        w_m = _norm_dim_m(m_wide.group(1), m_wide.group(2) or "")
        if any(k in low for k in _CORRIDOR_ZONE_WORDS) and 0.6 <= w_m <= 6.0:
            return {"kind": "corridor", "val": w_m, "unit": "m", "label": txt, "detail": f"From 2D Text ({w_m}m wide)"}
        if "road" in low and 3.0 <= w_m <= 60.0:
            return {"kind": "road", "val": w_m, "unit": "m", "label": txt, "detail": f"From 2D Text ({w_m}m wide)"}

    if any(k in low for k in _CORRIDOR_ZONE_WORDS):
        m_cw = re.search(r"(?:corridor|passage|hallway|lobby|foyer|verandah|veranda)\s*[:=-]?\s*(\d+(?:\.\d+)?)\s*(mm|m)?", low)
        if m_cw:
            w_m = _norm_dim_m(m_cw.group(1), m_cw.group(2) or "")
            if 0.6 <= w_m <= 6.0:
                return {"kind": "corridor", "val": w_m, "unit": "m", "label": txt, "detail": f"From 2D Text ({w_m}m)"}

    # 3. Explicit Area in SQM (e.g. "PLOT AREA 4500 SQM", "LANDSCAPE 850 SQ.M", "BEDROOM 16.5 SQM")
    m_sqm = re.search(r"(\d+(?:\.\d+)?)\s*(?:sq\.?\s*m|sqm|m2|m²)", low)
    if m_sqm:
        area = round(float(m_sqm.group(1)), 2)
        if area > 0:
            if any(k in low for k in ("plot", "site area", "site boundary")):
                return {"kind": "plot", "val": area, "unit": "sqm", "label": txt, "detail": "From 2D Text"}
            if any(k in low for k in ("landscape", "green", "garden", "lawn", "plantation")):
                return {"kind": "landscape", "val": area, "unit": "sqm", "label": txt, "detail": "From 2D Text"}
            if area >= 4.0 and not any(nw in low for nw in _NON_HABITABLE_ZONE_WORDS):
                return {"kind": "habitable", "val": area, "unit": "sqm", "label": txt, "detail": "From 2D Text"}

    # 4. Lift label without dimensions
    if any(k in low for k in ("lift", "elevator")) and len(txt) <= 30:
        return {"kind": "lift", "val": None, "unit": "", "label": txt, "detail": "From 2D Text"}

    return None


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
        n for n in builtin_map if "stair" in n.lower() and ("width" in n.lower() or "landing" in n.lower())
    )
    fire_prop_names = sorted(
        n for n in builtin_map if "fire" in n.lower() and any(k in n.lower() for k in ("rating", "resist", "door", "class"))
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
    ] + pos_prop_names + fire_prop_names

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
                (n, r.propertyId if hasattr(r, "propertyId") else r)
                for n, r in zip(dedup, raw_pids)
                if (hasattr(r, "propertyId") and r.propertyId is not None) or isinstance(r, str)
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

    cluster_bounds = _connected_cluster_bounds(
        valid_wall_boxes + [door_boxes_map.get(d["guid"]) for d in doors],
        [door_boxes_map.get(d["guid"]) for d in doors] or valid_wall_boxes,
        gap_m=12.0,
    )
    if cluster_bounds:
        cb_x0, cb_x1, cb_y0, cb_y1 = cluster_bounds
        logger.info("Archicad connected cluster extent: %.1fm x %.1fm", cb_x1 - cb_x0, cb_y1 - cb_y0)

    def _in_cluster(bb: Any, margin: float = 5.0) -> bool:
        if bb is None or cluster_bounds is None:
            return True
        x0, x1, y0, y1 = cluster_bounds
        return bb.xMax >= x0 - margin and bb.xMin <= x1 + margin and bb.yMax >= y0 - margin and bb.yMin <= y1 + margin

    clustered_wall_boxes = [b for b in valid_wall_boxes if _in_cluster(b)] or valid_wall_boxes
    above_ground_walls = [b.zMin for b in clustered_wall_boxes if b.zMin >= -0.3]
    ground_z = min(above_ground_walls) if above_ground_walls else (min(b.zMin for b in clustered_wall_boxes) if clustered_wall_boxes else 0.0)

    major_slabs = [
        b for b in valid_slab_boxes
        if (b.xMax - b.xMin) * (b.yMax - b.yMin) >= 15.0 and _in_cluster(b, margin=10.0)
    ] or [
        b for b in valid_slab_boxes
        if (b.xMax - b.xMin) * (b.yMax - b.yMin) >= 15.0
    ]

    # Building Height + exact top element (restricted to main building cluster to ignore far-away scrap/legend walls)
    building_height_m: float | None = None
    bh_loc = ""
    bh_how = ""
    bh_box: dict[str, Any] | None = None
    struct_pairs = [
        (b, r, typ)
        for rows, bmap, typ in ((walls_meta, wall_boxes_map, "Wall"), (slabs_meta, slab_boxes_map, "Slab"), (roofs_meta, roof_boxes_map, "Roof"))
        for r in rows
        for b in [bmap.get(r["guid"])]
        if b is not None and _in_cluster(b, margin=8.0)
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
        wall_boxes, railing_boxes, major_slabs, ground_z, walls_meta, railings_meta, non_template_stories, cluster_bounds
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
        gf_slabs: list[Any] = []
        if major_slabs and gf_tall_walls:
            gf_slabs = [s for s in major_slabs if gf_door_z - 1.5 <= s.zMax <= gf_door_z + 4.5] or major_slabs
            sx0 = min(s.xMin for s in gf_slabs) - 1.5
            sx1 = max(s.xMax for s in gf_slabs) + 1.5
            sy0 = min(s.yMin for s in gf_slabs) - 1.5
            sy1 = max(s.yMax for s in gf_slabs) + 1.5
            slab_walls = [w for w in gf_tall_walls if w.xMax >= sx0 and w.xMin <= sx1 and w.yMax >= sy0 and w.yMin <= sy1]
            if slab_walls:
                gf_tall_walls = slab_walls

        gf_doors_boxes = [
            db for d in doors
            for db in [door_boxes_map.get(d["guid"])]
            if db is not None and abs(db.zMin - gf_door_z) <= 1.2
        ]
        gf_footprint_grid = _build_gf_footprint_grid(gf_tall_walls, gf_slabs, gf_doors=gf_doors_boxes)

        gf_exits = 0
        exit_tags: list[str] = []
        gf_wide_count = 0
        exit_door_height_items: list[dict[str, Any]] = []
        for d, db in zip(doors, door_boxes):
            if db is None:
                continue
            w = d.get("General_Width")
            w_m = (float(w) / 1000.0 if float(w) > 20.0 else float(w)) if isinstance(w, (int, float)) and w > 0 else None
            span_w = max(db.xMax - db.xMin, db.yMax - db.yMin)
            eff_w = w_m if w_m is not None else span_w
            if eff_w < 0.75:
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

            is_exit = False
            if pos_str == "interior":
                is_exit = False
            elif pos_str == "exterior":
                is_exit = True
            elif gf_footprint_grid is not None and _door_opens_outside_footprint(db, gf_footprint_grid):
                is_exit = True

            if is_exit:
                gf_exits += 1
                eid = _elem_id(d) or "Door"
                st_lbl = _elem_story_name(d) or _story_for_z(db.zMin, non_template_stories) or "GROUND FLOOR"
                if eid not in exit_tags:
                    exit_tags.append(eid)
                gf_exit_boxes.append(
                    _compact_box(
                        db,
                        eid,
                        {
                            "story": st_lbl,
                            "guid": str(d.get("guid") or ""),
                            "val": round(eff_w, 3),
                        },
                    )
                )
                dh_raw = d.get("General_Height")
                dh_m = (float(dh_raw) / 1000.0 if float(dh_raw) > 20.0 else float(dh_raw)) if isinstance(dh_raw, (int, float)) and dh_raw > 0 else round(db.zMax - db.zMin, 3)
                if dh_m and dh_m > 0.5:
                    exit_door_height_items.append({
                        "guid": str(d.get("guid") or ""),
                        "eid": eid,
                        "story": st_lbl,
                        "val": round(dh_m, 3),
                        "unit": "m",
                        "detail": "GF Exterior Exit Door Height",
                    })

        exit_count = gf_exits
        exit_how = f"Checked {gf_wide_count} GF doors >= 0.75m via Archicad Position=Exterior and 2D building footprint exterior check ({len(gf_tall_walls)} walls, {len(gf_slabs)} slabs)"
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
            z_mid = (zb.zMin + zb.zMax) / 2.0
            story_walls_for_z = [
                wb for wb in clustered_wall_boxes
                if wb.zMin - 0.5 <= z_mid <= wb.zMax + 0.5
            ]
            short_side = _corridor_rect_min_width(zb, story_walls_for_z)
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

    # Additional Internal Layout & External Masterplan auto-extractors
    # 1. Staircase Landing Width (from Stair landing properties if exposed by Archicad)
    landing_items: list[dict[str, Any]] = []
    for idx_st, s in enumerate(stairs):
        sb = stair_boxes_map.get(s["guid"])
        st_name = _elem_story_name(s) or (_story_for_z(sb.zMin, non_template_stories) if sb is not None else "")
        st_eid = _elem_id(s) or f"Stair {idx_st + 1}"
        l_vals: list[float] = []
        for k, v in s.items():
            if "landing" in k.lower() and isinstance(v, (int, float)) and v > 0:
                vm = v / 1000.0 if v > 20.0 else float(v)
                if 0.4 <= vm <= 8.0:
                    l_vals.append(round(vm, 3))
        if l_vals:
            landing_items.append({
                "guid": str(s.get("guid") or ""),
                "eid": st_eid,
                "story": st_name,
                "val": min(l_vals),
                "unit": "m",
                "detail": "Stair Landing Width",
            })
    landing_items.sort(key=lambda x: x["val"])

    # 2. Fire Doors (built-in Fire Rating property + ElementID / Layer / Library keywords)
    fire_door_items: list[dict[str, Any]] = []
    for d in doors:
        db = door_boxes_map.get(d["guid"])
        d_eid = _elem_id(d) or "Door"
        d_story = _elem_story_name(d) or (_story_for_z(db.zMin, non_template_stories) if db is not None else "")
        fire_rating = ""
        for fk in fire_prop_names:
            fv = str(d.get(fk) or "").strip()
            if fv and fv.lower() not in ("0", "none", "n/a", "-", "false", "no", "undefined", "not rated"):
                fire_rating = fv
                break
        meta_fd = " ".join(str(d.get(k) or "") for k in d if k not in ("guid", "_elem")).lower()
        is_fire_door = bool(fire_rating) or any(
            tok in meta_fd for tok in ("fire door", "fire rated", "fire-rated", "fd-", "fd ", "f.d.", "2 hr", "120 min", "60 min")
        )
        if is_fire_door:
            dw = _norm_len_m(d.get("General_Width"))
            fire_door_items.append({
                "guid": str(d.get("guid") or ""),
                "eid": d_eid,
                "story": d_story,
                "val": dw,
                "unit": "m" if dw is not None else "",
                "detail": f"Fire Rating: {fire_rating}" if fire_rating else "Matched Fire Door tag/layer",
            })

    # 3. Drinking Water Points, Lifts, Waiting Chairs, Car/2W Parking, Percolating Wells & Duct Objects
    drinking_water_items: list[dict[str, Any]] = []
    lift_items: list[dict[str, Any]] = []
    waiting_chair_items: list[dict[str, Any]] = []
    car_parking_items: list[dict[str, Any]] = []
    tw_parking_items: list[dict[str, Any]] = []
    percolation_items: list[dict[str, Any]] = []
    duct_items: list[dict[str, Any]] = []
    expansion_joint_items: list[dict[str, Any]] = []

    for o in objects:
        raw_lib = str(o.get("IdAndCategories_LibraryPartName") or "").strip()
        o_eid = _elem_id(o) or raw_lib[:20] or "Object"
        o_meta = f"{raw_lib} {o_eid} {o.get('General_Layer') or ''}".lower()
        ob = object_boxes_map.get(o["guid"])
        o_story = _elem_story_name(o) or (_story_for_z(ob.zMin, non_template_stories) if ob is not None else "")
        base_item = {"guid": str(o.get("guid") or ""), "eid": o_eid, "story": o_story, "val": None, "unit": "", "detail": raw_lib or "Object"}
        if any(k in o_meta for k in ("drinking", "water cooler", "fountain", "water dispenser", "ro purifier")):
            drinking_water_items.append(base_item)
        if any(k in o_meta for k in ("lift", "elevator")):
            lift_items.append(base_item)
        if any(k in o_meta for k in ("waiting", "chair", "sofa", "bench", "seating", "couch")) and "wheelchair" not in o_meta:
            waiting_chair_items.append(base_item)
        if any(k in o_meta for k in ("parking", "car ", " car", "sedan", "suv", "vehicle")) and not any(b in o_meta for b in ("bike", "scooter", "two", "cycle")):
            car_parking_items.append(base_item)
        if any(k in o_meta for k in ("two wheeler", "two-wheeler", "scooter", "motorcycle", "motorbike", "bicycle", "bike parking")):
            tw_parking_items.append(base_item)
        if any(k in o_meta for k in ("percolat", "recharge well", "rainwater pit", "rwh pit", "soak pit")):
            percolation_items.append(base_item)
        if any(k in o_meta for k in ("duct", "service shaft", "plumbing shaft", "electrical shaft")) and ob is not None:
            dmin = round(min(abs(ob.xMax - ob.xMin), abs(ob.yMax - ob.yMin)), 3)
            if 0.15 <= dmin <= 6.0:
                duct_items.append({**base_item, "val": dmin, "unit": "m", "detail": raw_lib or "Service Duct Object"})
        if any(k in o_meta for k in ("expansion joint", "exp joint", "ej-")):
            expansion_joint_items.append(base_item)

    # Also check Doors for Lift doors if no Lift Object was found
    if not lift_items:
        for d in doors:
            d_meta = " ".join(str(d.get(k) or "") for k in d if k not in ("guid", "_elem")).lower()
            if any(k in d_meta for k in ("elevator", "lift door", "lift_door")):
                db = door_boxes_map.get(d["guid"])
                lift_items.append({
                    "guid": str(d.get("guid") or ""),
                    "eid": _elem_id(d) or "Lift Door",
                    "story": _elem_story_name(d) or (_story_for_z(db.zMin, non_template_stories) if db is not None else ""),
                    "val": None,
                    "unit": "",
                    "detail": "Lift Door",
                })

    # Also check Walls/Slabs/Beams for Expansion Joint layers/IDs
    for grp in (walls_meta, slabs_meta, beam_meta):
        for el in grp:
            el_meta = " ".join(str(el.get(k) or "") for k in el if k not in ("guid", "_elem")).lower()
            if any(k in el_meta for k in ("expansion joint", "exp joint", "ej-")):
                expansion_joint_items.append({
                    "guid": str(el.get("guid") or ""),
                    "eid": _elem_id(el) or "Expansion Joint",
                    "story": _elem_story_name(el),
                    "val": None,
                    "unit": "",
                    "detail": "Expansion Joint Element",
                })

    # Zones for Lift, Service Duct, Dense Landscape, Plot Area, Built-Up Area (FAR)
    landscape_items: list[dict[str, Any]] = []
    plot_area_zones: list[dict[str, Any]] = []
    built_up_zone_area = 0.0
    for z in zones:
        zname = next((str(z[k]).strip() for k in zone_name_candidates if z.get(k)), "")
        zarea = next((z[k] for k in zone_area_candidates if isinstance(z.get(k), (int, float)) and z[k] > 0), None)
        if not zname:
            continue
        lname = zname.lower()
        zb = zone_boxes_map.get(z["guid"])
        z_story = _elem_story_name(z) or (_story_for_z(zb.zMin, non_template_stories) if zb is not None else "")
        if any(k in lname for k in ("lift", "elevator")) and not any(it["guid"] == str(z.get("guid") or "") for it in lift_items):
            lift_items.append({"guid": str(z.get("guid") or ""), "eid": zname, "story": z_story, "val": round(float(zarea), 2) if zarea else None, "unit": "sqm" if zarea else "", "detail": "Lift Zone"})
        if any(k in lname for k in ("duct", "shaft")) and zb is not None:
            dmin = round(min(abs(zb.xMax - zb.xMin), abs(zb.yMax - zb.yMin)), 3)
            if 0.15 <= dmin <= 6.0:
                duct_items.append({"guid": str(z.get("guid") or ""), "eid": zname, "story": z_story, "val": dmin, "unit": "m", "detail": "Service Duct/Shaft Zone"})
        if zarea and any(k in lname for k in ("landscape", "green", "garden", "lawn", "plantation")):
            landscape_items.append({"guid": str(z.get("guid") or ""), "eid": zname, "story": z_story, "val": round(float(zarea), 2), "unit": "sqm", "detail": "Landscape Zone"})
        elif zarea and any(k in lname for k in ("plot", "site area", "site boundary")):
            plot_area_zones.append({"guid": str(z.get("guid") or ""), "eid": zname, "story": z_story, "val": round(float(zarea), 2), "unit": "sqm", "detail": "Plot Zone"})
        elif zarea and not any(k in lname for k in ("road", "parking", "open", "setback")):
            built_up_zone_area += float(zarea)
    duct_items.sort(key=lambda x: x["val"] if x["val"] is not None else 9999.0)

    # 2D Text & Label fallback via Tapir GetDetailsOfElements (reads "2460 WIDE PASSAGE", "BEDROOM 3830 X 5700", etc.)
    text_corridor_items: list[dict[str, Any]] = []
    text_habitable_items: list[dict[str, Any]] = []
    text_duct_items: list[dict[str, Any]] = []
    text_lift_items: list[dict[str, Any]] = []
    text_landscape_items: list[dict[str, Any]] = []
    text_plot_items: list[dict[str, Any]] = []
    text_road_items: list[dict[str, Any]] = []

    if tapir_details_available and hasattr(conn, "types") and hasattr(acc, "ExecuteAddOnCommand"):
        text_rows: list[dict[str, Any]] = []
        tapir_get_type_cmd = conn.types.AddOnCommandId("TapirCommand", "GetElementsByType")
        for t_etype in ("Text", "Label"):
            try:
                res_t = acc.ExecuteAddOnCommand(tapir_get_type_cmd, {"elementType": t_etype})
                elems_t = res_t.get("elements") if isinstance(res_t, dict) else []
                for el in (elems_t or []):
                    g = (el.get("elementId") or {}).get("guid") if isinstance(el, dict) else None
                    if g:
                        text_rows.append({"guid": str(g), "_etype": t_etype})
            except Exception as exc:
                logger.warning("Tapir GetElementsByType(%s) failed: %s", t_etype, exc)
        logger.info("Tapir 2D Text/Label elements found: %d", len(text_rows))
        story_num_to_name = {int(round(float(s["number"]))): s["name"] for s in non_template_stories if isinstance(s.get("number"), (int, float))}
        template_nums = {int(round(float(s["number"]))) for s in template_stories if isinstance(s.get("number"), (int, float))}
        cmd_id = conn.types.AddOnCommandId("TapirCommand", "GetDetailsOfElements")
        for start in range(0, len(text_rows), 100):
            chunk = text_rows[start:start + 100]
            try:
                det_res = acc.ExecuteAddOnCommand(
                    cmd_id,
                    {"elements": [{"elementId": {"guid": r["guid"]}} for r in chunk]},
                )
                det_list = det_res.get("detailsOfElements") if isinstance(det_res, dict) else (det_res if isinstance(det_res, list) else [])
                if not isinstance(det_list, list):
                    continue
                for r, d_item in zip(chunk, det_list):
                    if not isinstance(d_item, dict):
                        continue
                    inner = d_item.get("details") if isinstance(d_item.get("details"), dict) else d_item
                    raw_txt = inner.get("content") or inner.get("textContent") or inner.get("text") or d_item.get("content") or ""
                    parsed_t = _parse_text_annotation(str(raw_txt))
                    if not parsed_t:
                        continue
                    f_idx = d_item.get("floorIndex") if d_item.get("floorIndex") is not None else inner.get("floorIndex")
                    if isinstance(f_idx, (int, float)) and int(round(float(f_idx))) in template_nums:
                        continue
                    st_name = _elem_story_name(r) or (story_num_to_name.get(int(round(float(f_idx))), "") if isinstance(f_idx, (int, float)) else "")
                    if st_name and any(tw in st_name.lower() for tw in _TEMPLATE_STORY_WORDS):
                        continue
                    pt = inner.get("begC") or inner.get("anchorPoint") or inner.get("position") or inner.get("location")
                    if isinstance(pt, dict) and "x" in pt and "y" in pt and cluster_bounds is not None:
                        px, py = float(pt["x"]), float(pt["y"])
                        cx0, cx1, cy0, cy1 = cluster_bounds
                        if parsed_t["kind"] in ("corridor", "habitable", "duct", "lift") and not (cx0 - 8.0 <= px <= cx1 + 8.0 and cy0 - 8.0 <= py <= cy1 + 8.0):
                            continue
                    item_obj = {
                        "guid": str(r.get("guid") or ""),
                        "eid": parsed_t["label"],
                        "story": st_name,
                        "val": parsed_t["val"],
                        "unit": parsed_t["unit"],
                        "detail": parsed_t["detail"],
                        "origin": "text",
                    }
                    knd = parsed_t["kind"]
                    if knd == "corridor":
                        text_corridor_items.append(item_obj)
                    elif knd == "habitable":
                        text_habitable_items.append(item_obj)
                    elif knd == "duct":
                        text_duct_items.append(item_obj)
                    elif knd == "lift":
                        text_lift_items.append(item_obj)
                    elif knd == "landscape":
                        text_landscape_items.append(item_obj)
                    elif knd == "plot":
                        text_plot_items.append(item_obj)
                    elif knd == "road":
                        text_road_items.append(item_obj)
            except Exception as exc:
                logger.warning("Tapir GetDetailsOfElements for Text/Label failed: %s", exc)
                break

        text_corridor_items.sort(key=lambda x: x["val"] if x["val"] is not None else 9999.0)
        text_habitable_items.sort(key=lambda x: x["val"] if x["val"] is not None else 9999.0)
        text_duct_items.sort(key=lambda x: x["val"] if x["val"] is not None else 9999.0)
        text_road_items.sort(key=lambda x: x["val"] if x["val"] is not None else 9999.0)
        if not lift_items and text_lift_items:
            lift_items.extend(text_lift_items)
        if not duct_items and text_duct_items:
            duct_items.extend(text_duct_items)
        if not landscape_items and text_landscape_items:
            landscape_items.extend(text_landscape_items)
        if not plot_area_zones and text_plot_items:
            plot_area_zones.extend(text_plot_items)
        if not corridor_items and text_corridor_items:
            corridor_items.extend(text_corridor_items)
        if not habitable_items and text_habitable_items:
            habitable_items.extend(text_habitable_items)

    # Habitable floor count & Basement detection
    habitable_floors: list[dict[str, Any]] = []
    basement_stories: list[dict[str, Any]] = []
    sorted_stories = sorted(non_template_stories, key=lambda x: x["level"])
    for s in sorted_stories:
        lname = s["name"].lower()
        if s["level"] < -0.5 or "basement" in lname:
            basement_stories.append(s)
            continue
        if any(aw in lname for aw in _ABOVE_TERRACE_WORDS) or any(rw in lname for rw in _TOP_ROOF_STOP_WORDS):
            continue
        habitable_floors.append(s)
    floor_items = [
        {"guid": "", "eid": s["name"], "story": s["name"], "val": s["level"], "unit": "m", "detail": f"Story #{s['number']}"}
        for s in habitable_floors
    ]

    basement_count_val = len(basement_stories)
    basement_clear_h: float | None = None
    basement_h_items: list[dict[str, Any]] = []
    for bs in basement_stories:
        next_above = [st for st in sorted_stories if st["level"] > bs["level"] + 1.5]
        if next_above:
            # Subtract nominal 0.20 m slab thickness for clear ceiling height estimate
            ch = round((next_above[0]["level"] - bs["level"]) - 0.20, 3)
            basement_h_items.append({"guid": "", "eid": bs["name"], "story": bs["name"], "val": ch, "unit": "m", "detail": f"Span to {next_above[0]['name']} minus 0.20m slab"})
    if basement_h_items:
        basement_h_items.sort(key=lambda x: x["val"])
        basement_clear_h = basement_h_items[0]["val"]

    # Exit door min width & height (only across exterior exit doors, never internal toilet doors)
    exit_width_items = sorted([it for it in exit_items if it.get("val") is not None], key=lambda x: x["val"])
    exit_door_min_w = exit_width_items[0]["val"] if exit_width_items else None
    exit_height_sorted = sorted(exit_door_height_items if doors else [], key=lambda x: x["val"])
    exit_door_min_h = exit_height_sorted[0]["val"] if exit_height_sorted else None

    # Built-up area & max single floor area (from Zones if available, else major Slabs)
    slab_story_areas: dict[str, float] = {}
    for s_meta in slabs_meta:
        sb = slab_boxes_map.get(s_meta["guid"])
        if sb is None or not _in_cluster(sb, margin=10.0):
            continue
        a_s = (sb.xMax - sb.xMin) * (sb.yMax - sb.yMin)
        if a_s >= 15.0:
            st_n = _elem_story_name(s_meta) or _story_for_z(sb.zMax, non_template_stories) or "Floor"
            if not any(tw in st_n.lower() for tw in _TOP_ROOF_STOP_WORDS + _ABOVE_TERRACE_WORDS):
                slab_story_areas[st_n] = slab_story_areas.get(st_n, 0.0) + a_s
    total_bua_val = round(built_up_zone_area, 2) if built_up_zone_area > 10.0 else (round(sum(slab_story_areas.values()), 2) if slab_story_areas else None)
    max_floor_area_val = round(max(slab_story_areas.values()), 2) if slab_story_areas else (round(built_up_zone_area / max(1, len(habitable_floors)), 2) if built_up_zone_area > 10.0 else None)
    bldg_max_len_val = round(max(cluster_bounds[1] - cluster_bounds[0], cluster_bounds[3] - cluster_bounds[2]), 2) if cluster_bounds else None

    # Masonry parapet thickness, max height, and slenderness (Part C Sec 4 9.1.5.2 & 10.2.5.2)
    parapet_thick_items: list[dict[str, Any]] = []
    parapet_max_h_items: list[dict[str, Any]] = []
    parapet_slender_items: list[dict[str, Any]] = []
    if isinstance(parapet_box, dict):
        p_guids = {c.get("guid") for c in (parapet_box.get("candidates") or []) if c.get("guid")}
        for wm in walls_meta:
            wg = str(wm.get("guid") or "")
            if wg in p_guids:
                wb = wall_boxes_map.get(wg)
                if wb is None:
                    continue
                ph = round(wb.zMax - wb.zMin, 3)
                pt = round(min(wb.xMax - wb.xMin, wb.yMax - wb.yMin), 3)
                if 0.05 <= pt <= 0.80 and ph > 0.3:
                    peid = _elem_id(wm) or "Parapet Wall"
                    pst = _elem_story_name(wm) or _story_for_z(wb.zMin, non_template_stories)
                    parapet_thick_items.append({"guid": wg, "eid": peid, "story": pst, "val": pt, "unit": "m", "detail": f"Height {ph}m"})
                    parapet_max_h_items.append({"guid": wg, "eid": peid, "story": pst, "val": ph, "unit": "m", "detail": f"Thickness {pt}m"})
                    parapet_slender_items.append({"guid": wg, "eid": peid, "story": pst, "val": round(ph / pt, 2), "unit": "ratio", "detail": f"{ph}m / {pt}m"})
    parapet_thick_items.sort(key=lambda x: x["val"])
    parapet_max_h_items.sort(key=lambda x: -x["val"])
    parapet_slender_items.sort(key=lambda x: -x["val"])

    # Handrail height from Railing elements
    handrail_items: list[dict[str, Any]] = []
    for rm in railings_meta:
        rb = railing_boxes_map.get(rm["guid"])
        if rb is None or not _in_cluster(rb):
            continue
        rh = round(rb.zMax - rb.zMin, 3)
        if 0.50 <= rh <= 1.60:
            handrail_items.append({
                "guid": str(rm.get("guid") or ""),
                "eid": _elem_id(rm) or "Railing",
                "story": _elem_story_name(rm) or _story_for_z(rb.zMin, non_template_stories),
                "val": rh,
                "unit": "m",
                "detail": "Railing / Handrail Height",
            })
    handrail_items.sort(key=lambda x: x["val"])

    # Kitchen sinks, bath/showers, cleaner's sinks, fireman's lifts, escalators, and low glazing (< 1.5 m above floor)
    kitchen_sink_items: list[dict[str, Any]] = []
    bath_shower_items: list[dict[str, Any]] = []
    cleaners_sink_items: list[dict[str, Any]] = []
    firemans_lift_items: list[dict[str, Any]] = []
    escalator_items: list[dict[str, Any]] = []
    for o in objects:
        raw_lib = str(o.get("IdAndCategories_LibraryPartName") or "").strip()
        o_eid = _elem_id(o) or raw_lib[:20] or "Object"
        o_meta = f"{raw_lib} {o_eid} {o.get('General_Layer') or ''}".lower()
        ob = object_boxes_map.get(o["guid"])
        o_story = _elem_story_name(o) or (_story_for_z(ob.zMin, non_template_stories) if ob is not None else "")
        bi = {"guid": str(o.get("guid") or ""), "eid": o_eid, "story": o_story, "val": None, "unit": "", "detail": raw_lib or "Object"}
        if any(k in o_meta for k in ("kitchen sink", "double sink", "single sink", "pantry sink")) or ("sink" in o_meta and "wash" not in o_meta and "basin" not in o_meta and "cleaner" not in o_meta):
            kitchen_sink_items.append(bi)
        if any(k in o_meta for k in ("shower", "bathtub", "bath tub", "jacuzzi")):
            bath_shower_items.append(bi)
        if any(k in o_meta for k in ("cleaner", "janitor", "slop sink", "mop sink")):
            cleaners_sink_items.append(bi)
        if any(k in o_meta for k in ("fireman", "fire lift", "evacuation lift")):
            firemans_lift_items.append(bi)
        if any(k in o_meta for k in ("escalator", "moving walk", "travelator")):
            escalator_items.append(bi)

    low_glazing_items: list[dict[str, Any]] = []
    for w in windows:
        wb = window_boxes_map.get(w["guid"])
        if wb is None or not _in_cluster(wb):
            continue
        st_name = _elem_story_name(w) or _story_for_z(wb.zMin, non_template_stories)
        st_lvl = next((s["level"] for s in non_template_stories if s["name"] == st_name), ground_z)
        sill_h = round(max(0.0, wb.zMin - st_lvl), 3)
        if sill_h < 1.50:
            low_glazing_items.append({
                "guid": str(w.get("guid") or ""),
                "eid": _elem_id(w) or "Window",
                "story": st_name,
                "val": sill_h,
                "unit": "m",
                "detail": f"Sill {sill_h}m above story (< 1.5m critical impact zone)",
            })

    dense_landscape_total = round(sum(it["val"] for it in landscape_items if it.get("val")), 2) if landscape_items else None
    plot_area_auto = round(sum(it["val"] for it in plot_area_zones if it.get("val")), 2) if plot_area_zones else None
    far_auto = round(built_up_zone_area / plot_area_auto, 3) if (plot_area_auto and plot_area_auto > 0 and built_up_zone_area > 0) else None
    parking_total_auto = (len(car_parking_items) + len(tw_parking_items)) if (car_parking_items or tw_parking_items) else None

    suggested_occupancy, occ_reason = _suggest_occupancy(objects, zones, zone_name_candidates)

    # 1. Exit passageway clear height (floor-to-floor minus typical structural slab thickness)
    slab_thicks = [
        round(b.zMax - b.zMin, 3)
        for b in valid_slab_boxes
        if 0.08 <= (b.zMax - b.zMin) <= 0.45
    ]
    typical_slab_t = sorted(slab_thicks)[len(slab_thicks) // 2] if slab_thicks else 0.20
    exit_passage_clear_h = round(floor_to_floor_height_m - typical_slab_t, 3) if floor_to_floor_height_m else None

    # 2. Basement independent fire exits (stairs reaching basement + exterior basement doors)
    basement_exit_items: list[dict[str, Any]] = []
    if basement_stories:
        for idx_st, s in enumerate(stairs):
            sb = stair_boxes_map.get(s["guid"])
            if sb is not None and sb.zMin < ground_z - 0.5:
                basement_exit_items.append({
                    "guid": str(s.get("guid") or ""),
                    "eid": _elem_id(s) or f"Stair {idx_st + 1}",
                    "story": _elem_story_name(s) or _story_for_z(sb.zMin, non_template_stories),
                    "val": 1,
                    "unit": "count",
                    "detail": "Basement Escape Stair",
                })
        for idx_d, d in enumerate(doors):
            db = door_boxes_map.get(d["guid"])
            pos = str(next((d.get(p) for p in pos_prop_names if d.get(p)), "") or "").lower()
            if db is not None and db.zMin < ground_z - 0.5 and "exterior" in pos:
                basement_exit_items.append({
                    "guid": str(d.get("guid") or ""),
                    "eid": _elem_id(d) or f"Door {idx_d + 1}",
                    "story": _elem_story_name(d) or _story_for_z(db.zMin, non_template_stories),
                    "val": 1,
                    "unit": "count",
                    "detail": "Basement Exterior Exit Door",
                })
    basement_exit_count_val = len(basement_exit_items) if basement_stories else None

    # 3. Unilateral daylighting ratio (room depth / window head height above story floor)
    daylight_items: list[dict[str, Any]] = []
    for area_val, zname, z, zb in habitable_zones:
        if zb is None:
            continue
        z_story = _elem_story_name(z) or _story_for_z(zb.zMin, non_template_stories)
        st_lvl = next((s["level"] for s in non_template_stories if s["name"] == z_story), zb.zMin)
        touching_wins = []
        for w in windows:
            wb = window_boxes_map.get(w["guid"])
            if wb is None or not _in_cluster(wb):
                continue
            if wb.zMax < zb.zMin - 0.3 or wb.zMin > zb.zMax + 0.5:
                continue
            if wb.xMax >= zb.xMin - 0.6 and wb.xMin <= zb.xMax + 0.6 and wb.yMax >= zb.yMin - 0.6 and wb.yMin <= zb.yMax + 0.6:
                touching_wins.append(wb)
        if not touching_wins:
            continue
        dx = abs(zb.xMax - zb.xMin)
        dy = abs(zb.yMax - zb.yMin)
        if dx < 1.0 or dy < 1.0:
            continue
        head_h = max(round(wb.zMax - st_lvl, 3) for wb in touching_wins)
        if head_h < 1.2:
            continue
        # Estimate depth perpendicular to the dominant window wall
        wx_span = max(wb.xMax for wb in touching_wins) - min(wb.xMin for wb in touching_wins)
        wy_span = max(wb.yMax for wb in touching_wins) - min(wb.yMin for wb in touching_wins)
        depth_m = dy if wx_span >= wy_span else dx
        ratio = round(depth_m / head_h, 2)
        if 0.3 <= ratio <= 12.0:
            daylight_items.append({
                "guid": str(z.get("guid") or ""),
                "eid": zname,
                "story": z_story,
                "val": ratio,
                "unit": "ratio",
                "detail": f"Depth {round(depth_m, 2)}m / Window head {head_h}m",
            })
    daylight_items.sort(key=lambda x: x["val"], reverse=True)

    # 4. Wall-aware A* shortest walking path (farthest corner of farthest room to nearest stair/exit)
    travel_items: list[dict[str, Any]] = []
    bsmt_parking_dist_items: list[dict[str, Any]] = []
    gf_targets = [
        ((float(b["xMin"]) + float(b["xMax"])) / 2.0, (float(b["yMin"]) + float(b["yMax"])) / 2.0)
        for b in gf_exit_boxes
        if all(k in b for k in ("xMin", "xMax", "yMin", "yMax"))
    ]
    stair_boxes_list = [
        (sb, _elem_id(s) or "Stair")
        for s in stairs
        for sb in [stair_boxes_map.get(s["guid"])]
        if sb is not None
    ]
    astar_cache: dict[str, dict[str, Any] | None] = {}
    for area_val, zname, z, zb in habitable_zones:
        if zb is None:
            continue
        z_story = _elem_story_name(z) or _story_for_z(zb.zMin, non_template_stories)
        z_mid = (zb.zMin + zb.zMax) / 2.0
        story_targets: list[tuple[float, float]] = []
        if abs(zb.zMin - ground_z) <= 0.8 and gf_targets:
            story_targets.extend(gf_targets)
        for sb, _ in stair_boxes_list:
            if sb.zMin - 0.5 <= z_mid <= sb.zMax + 0.5:
                story_targets.append(((sb.xMin + sb.xMax) / 2.0, (sb.yMin + sb.yMax) / 2.0))
        if not story_targets:
            continue
        if z_story not in astar_cache:
            st_walls = [wb for wb in clustered_wall_boxes if wb.zMin - 0.5 <= z_mid <= wb.zMax + 0.5]
            st_doors = [
                db for d in doors
                for db in [door_boxes_map.get(d["guid"])]
                if db is not None and db.zMin - 0.5 <= z_mid <= db.zMax + 0.5
            ]
            st_zones = [
                ozb for _, _, _, ozb in habitable_zones
                if ozb is not None and ozb.zMin - 0.5 <= z_mid <= ozb.zMax + 0.5
            ]
            astar_cache[z_story] = _story_astar_distance_grid(st_walls, st_doors, st_zones, story_targets)
        grid = astar_cache[z_story]
        corners = [(zb.xMin, zb.yMin), (zb.xMin, zb.yMax), (zb.xMax, zb.yMin), (zb.xMax, zb.yMax)]
        corner_dists = []
        used_astar = False
        for cx, cy in corners:
            ad = _query_astar_dist(grid, cx, cy)
            if ad is not None:
                corner_dists.append(ad)
                used_astar = True
            else:
                corner_dists.append(round(min(math.hypot(cx - tx, cy - ty) for tx, ty in story_targets), 2))
        dist_m = round(max(corner_dists), 2)
        item = {
            "guid": str(z.get("guid") or ""),
            "eid": zname,
            "story": z_story,
            "val": dist_m,
            "unit": "m",
            "detail": (
                "Wall-aware A* walking distance from farthest room corner to nearest exit/stair"
                if used_astar
                else "Straight-line distance from farthest room corner to nearest exit/stair (no door path)"
            ),
        }
        travel_items.append(item)
        if zb.zMin < ground_z - 0.5:
            bsmt_parking_dist_items.append(item)
    travel_items.sort(key=lambda x: x["val"], reverse=True)
    bsmt_parking_dist_items.sort(key=lambda x: x["val"], reverse=True)

    stair_cores = _group_overlapping_stairs(stairs, stair_boxes_map)
    stair_core_count = len(stair_cores) if stairs else None

    # 5. Basement natural smoke ventilation area (%) from basement windows / basement floor area
    bsmt_vent_pct_val: float | None = None
    bsmt_win_area = 0.0
    bsmt_win_count = 0
    for w in windows:
        wb = window_boxes_map.get(w["guid"])
        if wb is None or not _in_cluster(wb) or wb.zMin >= ground_z - 0.5:
            continue
        ww = _norm_len_m(w.get("General_Width"))
        wh = _norm_len_m(w.get("General_Height")) or round(max(0.0, wb.zMax - wb.zMin), 3)
        if ww and wh and ww > 0 and wh > 0:
            bsmt_win_area += ww * wh
            bsmt_win_count += 1
    if basement_stories and bsmt_win_count > 0:
        bsmt_slab_area = sum(
            (b.xMax - b.xMin) * (b.yMax - b.yMin)
            for b in major_slabs
            if b.zMin < ground_z - 0.5
        )
        bsmt_zone_area = sum(
            area_val
            for area_val, _, _, zb in habitable_zones
            if zb is not None and zb.zMin < ground_z - 0.5
        )
        bsmt_floor_area = bsmt_zone_area if bsmt_zone_area > 10.0 else bsmt_slab_area
        if bsmt_floor_area > 10.0:
            bsmt_vent_pct_val = round((bsmt_win_area / bsmt_floor_area) * 100.0, 2)

    # Build extracted values: (value, location_label, how_found, fault_box_dict)
    extracted_values: dict[str, tuple[float | int | None, str, str, dict[str, Any] | None]] = {
        "staircase_width_m": (
            min_stair[0] if min_stair else None,
            _fmt_loc(_elem_id(min_stair[1]) or "Stair", _elem_story_name(min_stair[1]) or _story_for_z(min_stair[2].zMin if min_stair[2] else None, non_template_stories), min_stair[2], f"{len(stairs)} stair(s)") if min_stair else "",
            f"min(Stair Width) across {len(stairs)} non-template Stair element(s)",
            stair_box,
        ),
        "corridor_width_m": (
            corridor_items[0]["val"] if corridor_items else None,
            (_fmt_loc(corridor_widths[0][1], _elem_story_name(corridor_widths[0][2]), corridor_widths[0][3]) if corridor_widths else (f"{corridor_items[0]['eid']} · Story: {corridor_items[0]['story']}" if corridor_items else "No Corridor Zone or 2D Text placed in BIM")),
            ("min(Zone BBox width) across corridor/passage Zones" if corridor_widths else (f"Parsed from {len(corridor_items)} Archicad 2D Text/Label(s)" if corridor_items else "Requires Archicad Corridor Zone, 2D Text (e.g. '2460 WIDE PASSAGE'), or manual input")),
            (_compact_box(corridor_widths[0][3], corridor_widths[0][1], {"story": _elem_story_name(corridor_widths[0][2]), "guid": str(corridor_widths[0][2].get("guid") or ""), "candidates": corridor_items}) if (corridor_widths and corridor_widths[0][3]) else _box_from_items(corridor_items)),
        ),
        "stair_count": (
            stair_core_count,
            f"{stair_core_count} Staircase core(s) ({len(stairs)} segment(s))" if stair_core_count else "",
            f"Merged overlapping/stacked Archicad Stair elements by 2D footprint ({len(stairs)} segment(s) -> {stair_core_count} core(s))" if stair_core_count else "No Stair element in BIM",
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
            habitable_items[0]["val"] if habitable_items else None,
            (_fmt_loc(habitable_zones[0][1], _elem_story_name(habitable_zones[0][2]), habitable_zones[0][3]) if habitable_zones else (f"{habitable_items[0]['eid']} · Story: {habitable_items[0]['story']}" if habitable_items else "No Zone or Room Dimension Text placed in BIM")),
            ("min(Zone_MeasuredArea) for habitable Zones (>= 5 sqm)" if habitable_zones else (f"Parsed from {len(habitable_items)} Archicad 2D Room Text/Label(s)" if habitable_items else "Requires Archicad Zones, room dimension text (e.g. 'BEDROOM 3830 X 5700'), or manual input")),
            (_compact_box(habitable_zones[0][3], habitable_zones[0][1], {"story": _elem_story_name(habitable_zones[0][2]), "guid": str(habitable_zones[0][2].get("guid") or ""), "candidates": habitable_items}) if (habitable_zones and habitable_zones[0][3]) else _box_from_items(habitable_items)),
        ),
        "access_road_width_m": (
            text_road_items[0]["val"] if text_road_items else None,
            f"{text_road_items[0]['eid']} · Story: {text_road_items[0]['story']}" if text_road_items else "",
            f"Parsed from {len(text_road_items)} Archicad 2D Road Text/Label(s)" if text_road_items else "Enter Road Width manually for building-only models",
            _box_from_items(text_road_items, "Road"),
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
        "stair_landing_width_m": (
            landing_items[0]["val"] if landing_items else None,
            f"{landing_items[0]['eid']} · Story: {landing_items[0]['story']}" if landing_items else "",
            f"min(Stair Landing Width) across {len(landing_items)} stair(s)" if landing_items else "Not exposed on Stair elements — enter manually if required",
            _box_from_items(landing_items, "Stair Landing"),
        ),
        "window_count": (
            len(windows) if windows else None,
            f"{len(windows)} Window element(s)",
            "Count of non-template Archicad Window elements",
            win_box,
        ),
        "fire_door_count": (
            len(fire_door_items) if fire_door_items else None,
            f"{len(fire_door_items)} Fire Door(s)" if fire_door_items else "",
            f"Matched {len(fire_door_items)} Door(s) with Fire Resistance Rating or Fire Door tag/layer" if fire_door_items else "No Fire Rating / Fire Door tag set in BIM",
            _box_from_items(fire_door_items, "Fire Door"),
        ),
        "drinking_water_count": (
            len(drinking_water_items) if drinking_water_items else None,
            f"{len(drinking_water_items)} Drinking Water point(s)" if drinking_water_items else "",
            f"Matched {len(drinking_water_items)} Object(s) containing drinking/water cooler/fountain" if drinking_water_items else "No Drinking Water object found in BIM",
            _box_from_items(drinking_water_items, "Drinking Water"),
        ),
        "expansion_joint_count": (
            len(expansion_joint_items) if expansion_joint_items else None,
            f"{len(expansion_joint_items)} Expansion Joint(s)" if expansion_joint_items else "",
            f"Matched {len(expansion_joint_items)} element(s) on expansion joint layer/ID" if expansion_joint_items else "No Expansion Joint layer/ID found in BIM",
            _box_from_items(expansion_joint_items, "Expansion Joint"),
        ),
        "lift_count": (
            len(lift_items) if lift_items else None,
            f"{len(lift_items)} Lift element(s)" if lift_items else "",
            f"Matched {len(lift_items)} Lift Object/Zone/Door element(s)" if lift_items else "No Lift Object or Lift Zone found in BIM",
            _box_from_items(lift_items, "Lift"),
        ),
        "service_duct_min_width_m": (
            duct_items[0]["val"] if duct_items else None,
            f"{duct_items[0]['eid']} · Story: {duct_items[0]['story']}" if duct_items else "",
            f"min(BBox short side) across {len(duct_items)} Duct/Shaft Zone/Object(s)" if duct_items else "No Duct/Shaft Zone or Object placed in BIM",
            _box_from_items(duct_items, "Service Duct"),
        ),
        "waiting_chair_count": (
            len(waiting_chair_items) if waiting_chair_items else None,
            f"{len(waiting_chair_items)} Seating/Chair object(s)" if waiting_chair_items else "",
            f"Matched {len(waiting_chair_items)} Object(s) containing chair/sofa/bench/waiting" if waiting_chair_items else "No Seating/Waiting Chair objects found in BIM",
            _box_from_items(waiting_chair_items, "Waiting Chair"),
        ),
        "floor_count": (
            len(habitable_floors) if habitable_floors else None,
            ", ".join(s["name"] for s in habitable_floors) if habitable_floors else "",
            f"Count of habitable stories below Terrace/Roof ({len(habitable_floors)} floor(s))" if habitable_floors else "",
            _box_from_items(floor_items, "Floor"),
        ),
        "car_parking_count": (
            len(car_parking_items) if car_parking_items else None,
            f"{len(car_parking_items)} Car Parking object(s)" if car_parking_items else "",
            f"Matched {len(car_parking_items)} Car/Parking Object(s)" if car_parking_items else "Not modeled in building BIM",
            _box_from_items(car_parking_items, "Car Parking"),
        ),
        "two_wheeler_parking_count": (
            len(tw_parking_items) if tw_parking_items else None,
            f"{len(tw_parking_items)} Two-Wheeler object(s)" if tw_parking_items else "",
            f"Matched {len(tw_parking_items)} Two-Wheeler/Bike Object(s)" if tw_parking_items else "Not modeled in building BIM",
            _box_from_items(tw_parking_items, "Two-Wheeler Parking"),
        ),
        "parking_ecs_total": (
            parking_total_auto,
            f"{parking_total_auto} Parking object(s)" if parking_total_auto else "",
            "Sum of matched Car & Two-Wheeler parking objects" if parking_total_auto else "Requires Site BIM parking objects or manual input",
            _box_from_items(car_parking_items + tw_parking_items, "Parking"),
        ),
        "percolation_pit_count": (
            len(percolation_items) if percolation_items else None,
            f"{len(percolation_items)} Percolating Well(s)" if percolation_items else "",
            f"Matched {len(percolation_items)} Percolation/RWH Object(s)" if percolation_items else "Not modeled in building BIM",
            _box_from_items(percolation_items, "Percolating Well"),
        ),
        "dense_landscape_area_sqm": (
            dense_landscape_total,
            f"{len(landscape_items)} Landscape Zone(s)" if landscape_items else "",
            "Sum of Zone_MeasuredArea across Landscape/Green Zones" if landscape_items else "Requires Site Landscape Zones or manual input",
            _box_from_items(landscape_items, "Landscape"),
        ),
        "plot_area_sqm": (
            plot_area_auto,
            f"{len(plot_area_zones)} Plot Zone(s)" if plot_area_zones else "",
            "Sum of Zone_MeasuredArea across Plot/Site Zones" if plot_area_zones else "Enter Plot Area manually",
            _box_from_items(plot_area_zones, "Plot"),
        ),
        "far_ratio": (
            far_auto,
            f"Built-up {round(built_up_zone_area, 1)} sqm / Plot {plot_area_auto} sqm" if far_auto is not None else "",
            "Computed from Built-up Floor Zones / Plot Zone" if far_auto is not None else "Requires Plot Area + Floor Zones or manual input",
            None,
        ),
        "parapet_height_m": (
            parapet_height_m,
            parapet_loc,
            parapet_how,
            parapet_box,
        ),
        "exit_door_min_width_m": (
            exit_door_min_w,
            f"{exit_width_items[0]['eid']} · Story: {exit_width_items[0]['story']}" if exit_width_items else "No exterior exit door detected on Ground Floor",
            f"min(Clear Width) across {len(exit_width_items)} exterior exit door(s) leading outside building footprint" if exit_width_items else "Requires exterior exit door in BIM",
            _box_from_items(exit_width_items, "Exit Door"),
        ),
        "exit_door_min_height_m": (
            exit_door_min_h,
            f"{exit_height_sorted[0]['eid']} · Story: {exit_height_sorted[0]['story']}" if exit_height_sorted else "No exterior exit door detected on Ground Floor",
            f"min(Height) across {len(exit_height_sorted)} exterior exit door(s)" if exit_height_sorted else "Requires exterior exit door in BIM",
            _box_from_items(exit_height_sorted, "Exit Door"),
        ),
        "basement_count": (
            basement_count_val,
            ", ".join(s["name"] for s in basement_stories) if basement_stories else "0 basements in story settings",
            f"Count of Archicad stories below ground (level < -0.5m or named Basement): {basement_count_val}",
            None,
        ),
        "basement_clear_height_m": (
            basement_clear_h,
            f"{basement_h_items[0]['eid']}" if basement_h_items else "",
            "Basement story elevation span minus 0.20m slab" if basement_h_items else "No basement in model",
            _box_from_items(basement_h_items, "Basement"),
        ),
        "total_built_up_area_sqm": (
            total_bua_val,
            f"{len(habitable_floors)} habitable floor(s)" if total_bua_val else "",
            "Sum of floor Zones (or major floor Slabs) across habitable floors" if total_bua_val else "Requires floor Slabs/Zones or manual input",
            None,
        ),
        "max_floor_area_sqm": (
            max_floor_area_val,
            "Largest habitable floor plate" if max_floor_area_val else "",
            "max(Floor Slab/Zone area) across habitable stories" if max_floor_area_val else "Requires floor Slabs/Zones or manual input",
            None,
        ),
        "building_max_length_m": (
            bldg_max_len_val,
            "Connected building cluster envelope" if bldg_max_len_val else "",
            "max(ΔX, ΔY) of connected building footprint" if bldg_max_len_val else "",
            None,
        ),
        "parapet_min_thickness_m": (
            parapet_thick_items[0]["val"] if parapet_thick_items else None,
            f"{parapet_thick_items[0]['eid']} · Story: {parapet_thick_items[0]['story']}" if parapet_thick_items else "",
            f"min(Wall thickness) across {len(parapet_thick_items)} parapet wall segment(s)" if parapet_thick_items else "No masonry parapet wall detected",
            _box_from_items(parapet_thick_items, "Parapet Wall"),
        ),
        "parapet_max_height_m": (
            parapet_max_h_items[0]["val"] if parapet_max_h_items else None,
            f"{parapet_max_h_items[0]['eid']} · Story: {parapet_max_h_items[0]['story']}" if parapet_max_h_items else "",
            f"max(Wall height) across {len(parapet_max_h_items)} parapet wall segment(s)" if parapet_max_h_items else "No masonry parapet wall detected",
            _box_from_items(parapet_max_h_items, "Parapet Wall"),
        ),
        "parapet_max_slenderness": (
            parapet_slender_items[0]["val"] if parapet_slender_items else None,
            f"{parapet_slender_items[0]['eid']} · Story: {parapet_slender_items[0]['story']}" if parapet_slender_items else "",
            f"max(Height / Thickness) across {len(parapet_slender_items)} parapet wall segment(s)" if parapet_slender_items else "No masonry parapet wall detected",
            _box_from_items(parapet_slender_items, "Parapet Wall"),
        ),
        "handrail_height_m": (
            handrail_items[0]["val"] if handrail_items else None,
            f"{handrail_items[0]['eid']} · Story: {handrail_items[0]['story']}" if handrail_items else "",
            f"Railing height across {len(handrail_items)} Railing element(s)" if handrail_items else "No Railing element modeled — enter manually if stairs/ramps have handrails",
            _box_from_items(handrail_items, "Railing"),
        ),
        "kitchen_sink_count": (
            len(kitchen_sink_items) if kitchen_sink_items else None,
            f"{len(kitchen_sink_items)} Kitchen Sink(s)" if kitchen_sink_items else "",
            f"Matched {len(kitchen_sink_items)} Kitchen/Pantry Sink Object(s)" if kitchen_sink_items else "No Kitchen Sink object detected in BIM",
            _box_from_items(kitchen_sink_items, "Kitchen Sink"),
        ),
        "bath_shower_count": (
            len(bath_shower_items) if bath_shower_items else None,
            f"{len(bath_shower_items)} Bath/Shower fixture(s)" if bath_shower_items else "",
            f"Matched {len(bath_shower_items)} Shower/Bathtub Object(s)" if bath_shower_items else "No Shower/Bathtub object detected in BIM",
            _box_from_items(bath_shower_items, "Shower/Bath"),
        ),
        "cleaners_sink_count": (
            len(cleaners_sink_items) if cleaners_sink_items else None,
            f"{len(cleaners_sink_items)} Cleaner's Sink(s)" if cleaners_sink_items else "",
            f"Matched {len(cleaners_sink_items)} Cleaner/Janitor Sink Object(s)" if cleaners_sink_items else "No Cleaner's Sink object detected in BIM",
            _box_from_items(cleaners_sink_items, "Cleaner's Sink"),
        ),
        "firemans_lift_count": (
            len(firemans_lift_items) if firemans_lift_items else None,
            f"{len(firemans_lift_items)} Fireman's Lift(s)" if firemans_lift_items else "",
            f"Matched {len(firemans_lift_items)} Fireman's Lift Object(s)" if firemans_lift_items else "Enter Fireman's Lift count if height > 15m",
            _box_from_items(firemans_lift_items, "Fireman's Lift"),
        ),
        "low_glazing_count": (
            len(low_glazing_items),
            f"{len(low_glazing_items)} glazing opening(s) < 1.5m sill" if low_glazing_items else "0 low glazing panels",
            f"Windows with sill < 1.5m above floor level ({len(low_glazing_items)} found)",
            _box_from_items(low_glazing_items, "Low Glazing"),
        ),
        "has_escalator": (
            1 if escalator_items else 0,
            f"{len(escalator_items)} Escalator(s)" if escalator_items else "0 Escalators in BIM",
            "Detected Escalator/Moving Walk objects in BIM",
            _box_from_items(escalator_items, "Escalator"),
        ),
        "max_compartment_area_sqm": (
            max_floor_area_val,
            "Largest unsubdivided floor plate" if max_floor_area_val else "",
            "Fallback to max_floor_area_sqm (no fire-wall compartment subdivision modeled)" if max_floor_area_val else "Requires floor Slabs/Zones",
            None,
        ),
        "exit_passage_clear_height_m": (
            exit_passage_clear_h,
            f"Floor-to-floor ({floor_to_floor_height_m}m) - slab ({typical_slab_t}m)" if exit_passage_clear_h else "",
            f"floor_to_floor_height_m - median slab thickness ({typical_slab_t}m)" if exit_passage_clear_h else "Requires story span height",
            None,
        ),
        "basement_exit_count": (
            basement_exit_count_val,
            f"{basement_exit_count_val} basement exit(s)" if basement_exit_count_val is not None else "",
            "Count of Stairs reaching basement + exterior basement Doors" if basement_exit_count_val is not None else "No basement in model",
            _box_from_items(basement_exit_items, "Basement Exit"),
        ),
        "unilateral_daylight_depth_ratio": (
            daylight_items[0]["val"] if daylight_items else None,
            f"{daylight_items[0]['eid']} · Story: {daylight_items[0]['story']}" if daylight_items else "",
            f"max(Room depth / Window head height) across {len(daylight_items)} daylit Zone(s)" if daylight_items else "Requires habitable Zones overlapping Windows",
            _box_from_items(daylight_items, "Daylit Room"),
        ),
        "max_travel_distance_m": (
            travel_items[0]["val"] if travel_items else None,
            f"{travel_items[0]['eid']} · Story: {travel_items[0]['story']}" if travel_items else "",
            f"max(Manhattan distance from Zone corner to nearest exit/stair) across {len(travel_items)} Zone(s)" if travel_items else "Requires Zones and exit/stair coordinates",
            _box_from_items(travel_items, "Travel Distance"),
        ),
        "parking_max_stair_dist_m": (
            bsmt_parking_dist_items[0]["val"] if bsmt_parking_dist_items else None,
            f"{bsmt_parking_dist_items[0]['eid']} · Story: {bsmt_parking_dist_items[0]['story']}" if bsmt_parking_dist_items else "",
            f"max(Manhattan distance from basement Zone to nearest basement stair) across {len(bsmt_parking_dist_items)} basement Zone(s)" if bsmt_parking_dist_items else "Requires basement Zones and basement stairs",
            _box_from_items(bsmt_parking_dist_items, "Basement Stair Distance"),
        ),
        "basement_vent_area_pct": (
            bsmt_vent_pct_val,
            f"{bsmt_win_count} basement window(s)" if bsmt_vent_pct_val is not None else "",
            f"sum(basement window area) / basement floor area * 100 ({round(bsmt_win_area, 2)} sqm)" if bsmt_vent_pct_val is not None else "No basement windows modeled (enter mechanical ACPH or vent %)",
            None,
        ),
    }

    master_params: dict[str, dict[str, Any]] = {}
    for pdef in CANONICAL_PARAMETERS:
        key = pdef["key"]
        val, loc, how, fbox = extracted_values.get(key, (None, "", "", None))
        items_list = list(fbox.get("candidates") or []) if isinstance(fbox, dict) else []
        is_text_mode = val is not None and bool(items_list) and all(it.get("origin") == "text" for it in items_list)
        if val is not None and not is_text_mode and "from 2d" in (how or "").lower():
            is_text_mode = True
        master_params[key] = {
            "value": val,
            "unit": pdef["unit"],
            "label": pdef["label"],
            "category": pdef.get("category", "General"),
            "source": "Archicad Live BIM" if val is not None else "Not in BIM",
            "extraction_mode": ("text" if is_text_mode else ("bim" if val is not None else "manual")),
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
            if remove_list:
                acc.ExecuteAddOnCommand(
                    act.AddOnCommandId("TapirCommand", "ChangeSelectionOfElements"),
                    {
                        "addElementsToSelection": [],
                        "removeElementsFromSelection": remove_list,
                    },
                )
            acc.ExecuteAddOnCommand(
                act.AddOnCommandId("TapirCommand", "ChangeSelectionOfElements"),
                {
                    "addElementsToSelection": [{"elementId": {"guid": g}} for g in target_guids],
                    "removeElementsFromSelection": [],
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

