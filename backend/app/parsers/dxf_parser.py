"""DXF parser and optional DWG converter wrapper using ezdxf."""

from __future__ import annotations

from collections import Counter
from io import StringIO
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any

import ezdxf

from .models import (
    BuildingTotalsFact,
    CorridorFact,
    DoorFact,
    FactValue,
    ProjectAttributes,
    ProjectFacts,
    RoomFact,
    StairFact,
    WindowFact,
)
from .units import ParserError, convert_value, normalize_unit_name

INSUNITS_MAP: dict[int, str | None] = {
    0: None,   # Unitless
    1: "in",
    2: "ft",
    4: "mm",
    5: "cm",
    6: "m",
}

LAYER_CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "rooms": ("room", "space", "area", "zone", "habitable", "floor_plan", "a-area", "a-room"),
    "doors": ("door", "exit", "a-door", "opening"),
    "stairs": ("stair", "staircase", "a-stair", "egress_stair"),
    "corridors": ("corridor", "passage", "hall", "lobby", "egress_path", "travel"),
    "windows": ("window", "glaz", "a-glaz", "vent"),
}


def find_oda_converter(configured_path: str | None = None) -> str | None:
    """Locate ODAFileConverter.exe if installed; return None without failing."""
    candidates: list[Path] = []
    if configured_path and configured_path.strip():
        candidates.append(Path(configured_path.strip()))
    which_hit = shutil.which("ODAFileConverter") or shutil.which("ODAFileConverter.exe")
    if which_hit:
        candidates.append(Path(which_hit))

    for root_dir in (Path(r"C:\Program Files\ODA"), Path(r"C:\Program Files (x86)\ODA")):
        if root_dir.exists():
            for match in root_dir.rglob("ODAFileConverter.exe"):
                candidates.append(match)

    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def convert_dwg_to_dxf(dwg_bytes: bytes, filename: str, oda_path: str | None = None) -> bytes:
    """Convert .dwg to .dxf using ODAFileConverter if present, else raise clear ParserError."""
    if not dwg_bytes:
        raise ParserError("Uploaded DWG file is empty (0 bytes).")
    exe = find_oda_converter(oda_path)
    if not exe:
        raise ParserError(
            "DWG conversion requires ODA File Converter, which is not installed or configured on this PC.",
            hint="Save/export the drawing as .dxf from AutoCAD, or install ODA File Converter and set its path in Settings.",
        )

    with tempfile.TemporaryDirectory() as tmp:
        in_dir = Path(tmp) / "in"
        out_dir = Path(tmp) / "out"
        in_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(filename).name
        if not safe_name.lower().endswith(".dwg"):
            safe_name = f"{safe_name}.dwg"
        in_file = in_dir / safe_name
        in_file.write_bytes(dwg_bytes)

        cmd = [exe, str(in_dir), str(out_dir), "ACAD2018", "DXF", "0", "1"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        dxf_files = list(out_dir.glob("*.dxf"))
        if proc.returncode != 0 or not dxf_files:
            raise ParserError(
                f"ODA File Converter failed to convert '{filename}' (exit {proc.returncode}).",
                hint=proc.stderr.strip() or "Export as ASCII .dxf from CAD and retry.",
            )
        return dxf_files[0].read_bytes()


def _load_dxf_from_bytes(file_bytes: bytes, filename: str) -> ezdxf.document.Drawing:
    if not file_bytes:
        raise ParserError("Uploaded DXF file is empty (0 bytes).")
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            text = file_bytes.decode(enc).replace("\r\n", "\n").replace("\r", "\n")
            return ezdxf.read(StringIO(text))
        except (UnicodeDecodeError, ezdxf.DXFError, ValueError):
            continue
    raise ParserError(
        f"Could not parse DXF file '{filename}'.",
        hint="Ensure the file is a valid ASCII DXF drawing.",
    )


def _suggest_layer_category(layer_name: str) -> str | None:
    low = layer_name.strip().lower()
    for category, words in LAYER_CATEGORY_KEYWORDS.items():
        if any(w in low for w in words):
            return category
    return None


def inspect_dxf(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Inspect DXF header units, layers, entity counts, and suggested category mappings."""
    doc = _load_dxf_from_bytes(file_bytes, filename)
    msp = doc.modelspace()

    insunits_raw = int(doc.header.get("$INSUNITS", 0) or 0)
    detected_unit = INSUNITS_MAP.get(insunits_raw)

    layer_counts: dict[str, Counter[str]] = {}
    blocks: Counter[str] = Counter()

    for ent in msp:
        layer = str(ent.dxf.layer or "0")
        dxftype = ent.dxftype()
        layer_counts.setdefault(layer, Counter())[dxftype] += 1
        if dxftype == "INSERT":
            blocks[str(ent.dxf.name)] += 1

    layers_info: list[dict[str, Any]] = []
    suggested: dict[str, list[str]] = {k: [] for k in LAYER_CATEGORY_KEYWORDS}
    for layer_name, counts in sorted(layer_counts.items()):
        cat = _suggest_layer_category(layer_name)
        if cat:
            suggested[cat].append(layer_name)
        layers_info.append(
            {
                "name": layer_name,
                "total_entities": sum(counts.values()),
                "entity_types": dict(counts),
                "suggested_category": cat,
            }
        )

    return {
        "file_name": filename,
        "file_type": "dxf",
        "insunits_code": insunits_raw,
        "detected_unit": detected_unit or "unitless",
        "layers": layers_info,
        "blocks": [{"name": k, "count": v} for k, v in blocks.most_common(50)],
        "suggested_mapping": {"layers": suggested, "unit": detected_unit or "mm"},
    }


def _polygon_area_and_bounds(points: list[tuple[float, float]]) -> tuple[float, float, float, float, float, float]:
    """Return (area, width, height, min_x, min_y, max_x, max_y) in drawing units."""
    n = len(points)
    area2 = 0.0
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        area2 += x1 * y2 - x2 * y1
    area = abs(area2) * 0.5
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    return area, (max_x - min_x), (max_y - min_y), min_x, min_y, max_x, max_y


def _clean_mtext(raw: str) -> str:
    txt = re.sub(r"\\[A-Za-z][^;]*;", " ", raw or "")
    txt = txt.replace("{", "").replace("}", "").replace(r"\P", " ")
    return re.sub(r"\s+", " ", txt).strip()


def _parse_text_hints(label: str) -> dict[str, Any]:
    """Extract explicit dimension tags annotated inside CAD room/stair/corridor text."""
    hints: dict[str, Any] = {}
    low = label.lower()
    m_h = re.search(r"(?:ht|height|clear\s*ht|ch)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?", low)
    if m_h:
        hints["clear_height"] = (float(m_h.group(1)), m_h.group(2) or "m")
    m_w = re.search(r"(?:width|w)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)?", low)
    if m_w:
        hints["width"] = (float(m_w.group(1)), m_w.group(2))
    m_tr = re.search(r"(?:tread|t)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|m)?", low)
    if m_tr:
        hints["tread"] = (float(m_tr.group(1)), m_tr.group(2) or "mm")
    m_ri = re.search(r"(?:riser|r)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|m)?", low)
    if m_ri:
        hints["riser"] = (float(m_ri.group(1)), m_ri.group(2) or "mm")
    m_tv = re.search(r"(?:travel|dist)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|m)?", low)
    if m_tv:
        hints["travel"] = (float(m_tv.group(1)), m_tv.group(2) or "m")
    m_de = re.search(r"(?:dead\s*end|de)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|m)?", low)
    if m_de:
        hints["dead_end"] = (float(m_de.group(1)), m_de.group(2) or "m")
    m_fr = re.search(r"(?:fire|fd)\s*[:=]?\s*(\d+)\s*(?:min|m)?", low)
    if m_fr:
        hints["fire_rating_min"] = float(m_fr.group(1))
    return hints


def parse_dxf(
    file_bytes: bytes,
    filename: str,
    project_name: str | None = None,
    mapping: dict[str, Any] | None = None,
    unit_override: str | None = None,
) -> ProjectFacts:
    """Parse CAD DXF layers/polylines/blocks/text into normalized ProjectFacts."""
    doc = _load_dxf_from_bytes(file_bytes, filename)
    msp = doc.modelspace()
    mapping = mapping or {}

    insunits_raw = int(doc.header.get("$INSUNITS", 0) or 0)
    detected_unit = INSUNITS_MAP.get(insunits_raw)
    warnings: list[str] = []

    drawing_unit = normalize_unit_name(unit_override or mapping.get("unit") or detected_unit)
    if drawing_unit not in ("mm", "cm", "m", "ft", "in"):
        drawing_unit = "mm"
        warnings.append("DXF $INSUNITS was unitless (0); defaulted drawing units to millimeters (mm).")

    area_unit = "sqft" if drawing_unit in ("ft", "in") else "sqm"
    layer_overrides: dict[str, list[str]] = (
        mapping.get("layers", {}) if isinstance(mapping.get("layers"), dict) else {}
    )

    def _category_for_layer(layer_name: str) -> str | None:
        low = layer_name.strip().lower()
        for cat, names in layer_overrides.items():
            if any(low == str(n).strip().lower() for n in (names or [])):
                return cat
        return _suggest_layer_category(layer_name)

    # Collect text entities first so we can spatially bind labels to closed polylines
    text_items: list[tuple[float, float, str, str]] = []
    for ent in msp:
        dxftype = ent.dxftype()
        if dxftype == "TEXT":
            pt = ent.dxf.insert
            txt = (ent.dxf.text or "").strip()
            if txt:
                text_items.append((float(pt.x), float(pt.y), txt, str(ent.dxf.layer or "0")))
        elif dxftype == "MTEXT":
            pt = ent.dxf.insert
            txt = _clean_mtext(ent.text)
            if txt:
                text_items.append((float(pt.x), float(pt.y), txt, str(ent.dxf.layer or "0")))

    rooms: list[RoomFact] = []
    doors: list[DoorFact] = []
    stairs: list[StairFact] = []
    corridors: list[CorridorFact] = []
    windows: list[WindowFact] = []
    building_facts: dict[str, FactValue] = {}
    attrs = ProjectAttributes()

    # Check global metadata annotations in CAD text (e.g. HEIGHT: 24M, OCCUPANCY: RESIDENTIAL)
    for _, _, txt, _ in text_items:
        low = txt.lower()
        mh = re.search(r"building\s+height\s*[:=]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m|ft)?", low)
        if mh and attrs.building_height_m is None:
            val_m, _ = convert_value(float(mh.group(1)), mh.group(2) or "m", "m")
            attrs.building_height_m = val_m
        mf = re.search(r"floors\s*[:=]\s*(\d+)", low)
        if mf and attrs.floors_above_ground is None:
            attrs.floors_above_ground = int(mf.group(1))
        mo = re.search(r"occupancy\s*[:=]\s*([a-z0-9\-\s()/]+)", low)
        if mo and not attrs.occupancy_group:
            attrs.occupancy_group = mo.group(1).strip().title()

    poly_idx = 0
    for ent in msp:
        dxftype = ent.dxftype()
        layer = str(ent.dxf.layer or "0")

        if dxftype in ("LWPOLYLINE", "POLYLINE"):
            is_closed = bool(getattr(ent, "closed", False) or getattr(ent, "is_closed", False))
            if dxftype == "LWPOLYLINE":
                pts = [(float(p[0]), float(p[1])) for p in ent.get_points("xy")]
            else:
                pts = [(float(v.dxf.location.x), float(v.dxf.location.y)) for v in ent.vertices]
            if len(pts) < 3 or not is_closed:
                continue

            poly_idx += 1
            raw_area, dx, dy, min_x, min_y, max_x, max_y = _polygon_area_and_bounds(pts)
            if raw_area <= 0:
                continue

            # Convert drawing linear units to meters and square meters
            width_m, _ = convert_value(min(dx, dy), drawing_unit, "m")
            length_m, _ = convert_value(max(dx, dy), drawing_unit, "m")
            len_m_factor, _ = convert_value(1.0, drawing_unit, "m")
            area_sqm = round(raw_area * (len_m_factor ** 2), 3)

            # Find label inside polygon bounding box
            pad = max(dx, dy) * 0.05
            matched_texts = [
                t for x, y, t, _ in text_items if (min_x - pad) <= x <= (max_x + pad) and (min_y - pad) <= y <= (max_y + pad)
            ]
            label = " | ".join(matched_texts) if matched_texts else f"{layer} #{poly_idx}"
            low_label = label.lower()

            cat = _category_for_layer(layer)
            if cat is None:
                if any(k in low_label for k in ("corridor", "passage", "lobby")):
                    cat = "corridors"
                elif any(k in low_label for k in ("stair", "staircase")):
                    cat = "stairs"
                else:
                    cat = "rooms"

            loc = f"DXF Layer {layer} @ ({min_x:.1f}, {min_y:.1f})"
            hints = _parse_text_hints(label)

            if cat == "corridors":
                cfacts: dict[str, FactValue] = {
                    "clear_width_m": FactValue(value=width_m, unit="m", source="dxf", location=loc, confidence=0.9),
                    "travel_distance_m": FactValue(
                        value=round(hints["travel"][0], 3) if "travel" in hints else length_m,
                        unit="m",
                        source="dxf",
                        location=loc,
                        confidence=0.9,
                    ),
                }
                if "dead_end" in hints:
                    de_m, _ = convert_value(hints["dead_end"][0], hints["dead_end"][1], "m")
                    cfacts["dead_end_length_m"] = FactValue(value=de_m, unit="m", source="dxf", location=loc, confidence=0.9)
                if "clear_height" in hints:
                    ch_m, _ = convert_value(hints["clear_height"][0], hints["clear_height"][1], "m")
                    cfacts["clear_height_m"] = FactValue(value=ch_m, unit="m", source="dxf", location=loc, confidence=0.9)
                corridors.append(CorridorFact(entity_id=f"DXF-C-{poly_idx}", label=label, type="corridor", location=loc, facts=cfacts))

            elif cat == "stairs":
                s_type = "external" if "external" in low_label else "internal"
                sfacts: dict[str, FactValue] = {
                    "clear_width_m": FactValue(value=width_m, unit="m", source="dxf", location=loc, confidence=0.9),
                }
                if "tread" in hints:
                    tr_mm, _ = convert_value(hints["tread"][0], hints["tread"][1], "mm")
                    sfacts["tread_mm"] = FactValue(value=tr_mm, unit="mm", source="dxf", location=loc, confidence=0.9)
                if "riser" in hints:
                    ri_mm, _ = convert_value(hints["riser"][0], hints["riser"][1], "mm")
                    sfacts["riser_mm"] = FactValue(value=ri_mm, unit="mm", source="dxf", location=loc, confidence=0.9)
                if "clear_height" in hints:
                    hd_m, _ = convert_value(hints["clear_height"][0], hints["clear_height"][1], "m")
                    sfacts["headroom_m"] = FactValue(value=hd_m, unit="m", source="dxf", location=loc, confidence=0.9)
                stairs.append(StairFact(entity_id=f"DXF-ST-{poly_idx}", label=label, type=s_type, location=loc, facts=sfacts))

            else:
                r_type = "habitable"
                if any(k in low_label for k in ("toilet", "wc", "bath", "shaft", "duct", "store", "utility")):
                    r_type = "service"
                elif "basement" in low_label:
                    r_type = "basement"
                rfacts: dict[str, FactValue] = {
                    "area_sqm": FactValue(value=area_sqm, unit="sqm", source="dxf", location=loc, confidence=0.95),
                    "min_width_m": FactValue(value=width_m, unit="m", source="dxf", location=loc, confidence=0.95),
                }
                if "clear_height" in hints:
                    ch_m, _ = convert_value(hints["clear_height"][0], hints["clear_height"][1], "m")
                    rfacts["clear_height_m"] = FactValue(value=ch_m, unit="m", source="dxf", location=loc, confidence=0.9)
                rooms.append(RoomFact(entity_id=f"DXF-R-{poly_idx}", label=label, type=r_type, location=loc, facts=rfacts))

        elif dxftype == "INSERT":
            bname = str(ent.dxf.name or "BLOCK")
            cat = _category_for_layer(layer)
            if cat is None:
                blow = bname.lower()
                if "door" in blow or "exit" in blow:
                    cat = "doors"
                elif "stair" in blow:
                    cat = "stairs"
                elif "win" in blow:
                    cat = "windows"

            attrib_map: dict[str, str] = {}
            for att in getattr(ent, "attribs", []):
                tag = str(att.dxf.tag or "").strip().lower()
                attrib_map[tag] = str(att.dxf.text or "").strip()

            pt = ent.dxf.insert
            loc = f"DXF INSERT {bname} on {layer} @ ({pt.x:.1f}, {pt.y:.1f})"

            if cat == "doors":
                dfacts: dict[str, FactValue] = {}
                raw_w = attrib_map.get("width") or attrib_map.get("clear_width") or attrib_map.get("clear_width_m")
                if raw_w:
                    w_val = float(re.sub(r"[^0-9.]", "", raw_w))
                    w_unit = "mm" if w_val > 20 else drawing_unit
                    w_m, _ = convert_value(w_val, w_unit, "m")
                    dfacts["clear_width_m"] = FactValue(value=w_m, unit="m", source="dxf", location=loc, confidence=0.9)
                elif abs(float(ent.dxf.xscale or 1.0)) != 1.0:
                    w_m, _ = convert_value(abs(float(ent.dxf.xscale)), drawing_unit, "m")
                    dfacts["clear_width_m"] = FactValue(value=w_m, unit="m", source="dxf", location=loc, confidence=0.8)

                raw_h = attrib_map.get("height") or attrib_map.get("clear_height")
                if raw_h:
                    h_val = float(re.sub(r"[^0-9.]", "", raw_h))
                    h_unit = "mm" if h_val > 20 else drawing_unit
                    h_m, _ = convert_value(h_val, h_unit, "m")
                    dfacts["clear_height_m"] = FactValue(value=h_m, unit="m", source="dxf", location=loc, confidence=0.9)

                raw_fr = attrib_map.get("fire_rating") or attrib_map.get("fire_rating_min")
                if raw_fr:
                    dfacts["fire_rating_min"] = FactValue(
                        value=float(re.sub(r"[^0-9.]", "", raw_fr)), unit="min", source="dxf", location=loc, confidence=0.9
                    )
                if "swing" in attrib_map or "outward" in bname.lower():
                    swing_val = attrib_map.get("swing", "outward").lower() in ("outward", "yes", "true", "1")
                    dfacts["swing_outward"] = FactValue(value=swing_val, unit="bool", source="dxf", location=loc, confidence=0.9)

                d_type = "fire_exit" if "fire" in (bname + layer).lower() else ("exit" if "exit" in (bname + layer + attrib_map.get("type", "")).lower() else "internal")
                doors.append(DoorFact(entity_id=f"DXF-D-{len(doors)+1}", label=attrib_map.get("label") or bname, type=d_type, location=loc, facts=dfacts))

            elif cat == "windows":
                wfacts: dict[str, FactValue] = {}
                raw_area = attrib_map.get("area") or attrib_map.get("area_sqm")
                if raw_area:
                    wfacts["area_sqm"] = FactValue(value=float(re.sub(r"[^0-9.]", "", raw_area)), unit="sqm", source="dxf", location=loc, confidence=0.9)
                windows.append(WindowFact(entity_id=f"DXF-W-{len(windows)+1}", label=bname, type="window", location=loc, facts=wfacts))

    if not rooms and not doors and not stairs and not corridors and not windows:
        raise ParserError(
            f"No closed room/corridor/stair polylines or door/window blocks could be extracted from '{filename}'.",
            hint="Use Inspect & Map to bind your CAD layers to Rooms, Doors, Stairs, or Corridors.",
        )

    exit_doors = [d for d in doors if d.type in ("exit", "fire_exit")]
    if exit_doors:
        building_facts["exit_count"] = FactValue(
            value=len(exit_doors),
            unit="count",
            source="dxf_derived",
            location="DXF exit door inserts",
            confidence=0.9,
        )

    if attrs.is_high_rise is None and attrs.building_height_m is not None:
        attrs.is_high_rise = attrs.building_height_m > 15.0

    final_name = (project_name or filename.rsplit(".", 1)[0]).strip()
    return ProjectFacts(
        project_name=final_name,
        file_name=filename,
        file_type="dxf",
        attributes=attrs,
        rooms=rooms,
        doors=doors,
        stairs=stairs,
        corridors=corridors,
        windows=windows,
        building_totals=BuildingTotalsFact(facts=building_facts),
        warnings=warnings,
        parse_metadata={"insunits": insunits_raw, "drawing_unit": drawing_unit, "area_unit": area_unit},
    )
