"""Folder Extraction Sandbox: walk a whole tender folder and dump EVERYTHING to JSON.

Run from nbc-checker/ with one command:
    .venv\\Scripts\\python.exe folder_sandbox.py

What it does
- You give it a folder (type the path, or pick the folder in the browser).
- It walks every sub-folder, finds every PDF / DWG / DXF, and extracts all it can:
    PDF : text spans with fonts and boxes, vector-drawing statistics, images, links,
          annotations, title-block hints (drawing number, scale, dates).
    DWG/DXF (DWG goes through ODA File Converter): layers, every text, real dimension
          measurements, blocks and attributes, closed polylines (rooms) with areas,
          arcs, circles, hatches, per-layer extents. "Deep" mode adds every line and vertex.
- It writes one JSON per drawing (same folder structure), plus:
    manifest.json        one record per file (status, errors, counts)
    catalog.json         sheets grouped by building, DWG paired with PDF, views per sheet
    all_text.jsonl       every piece of text from every file (one JSON per line), searchable
    full_dump.json       combined single JSON with manifest, catalog, and all extracted files
    TENDER_OVERVIEW.md   factual per-package inventory, DWG counts, schedules, keyword census
- Everything stays on this computer. Nothing is sent anywhere.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import uuid
import webbrowser
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import ezdxf
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

try:  # newer PyMuPDF
    import pymupdf as fitz  # type: ignore
except Exception:  # older PyMuPDF
    import fitz  # type: ignore

ROOT_DIR = Path(__file__).resolve().parent
OUT_ROOT = ROOT_DIR / "data" / "outputs" / "folder_dumps"
DB_PATH = ROOT_DIR / "data" / "nbc_checker.db"
HOST, PORT = "127.0.0.1", 8011
SCAN_EXT = {".pdf", ".dwg", ".dxf"}

MASTER_TEMPLATE: dict[str, Any] = {
    "staircase_width_m": None,
    "corridor_width_m": None,
    "stair_count": None,
    "exit_count": None,
    "wc_count": None,
    "wash_basin_count": None,
    "habitable_room_area_sqm": None,
    "habitable_room_name": None,
    "max_travel_distance_m": None,
    "levels": {},
    "floor_to_floor_height_m": {},
    "parapet_height_m": None,
    "building_height_m": None,
    "door_min_width_m": None,
    "window_min_width_m": None,
    "access_road_width_m": None,
    "buffer_setback_m": None,
    "parking_ecs_total": None,
}

app = FastAPI(title="Folder Extraction Sandbox")
JOBS: dict[str, dict[str, Any]] = {}

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
_SPACES = dict.fromkeys(map(ord, "\u2009\u00a0\u202f\u2002\u2003\u2004\u2005\u2006\u200a\u200b"), " ")


def clean(text: Any) -> str:
    """Normalise thin/non-breaking spaces and collapse whitespace."""
    return " ".join(str(text).translate(_SPACES).split())


def r(v: Any, n: int = 3) -> float:
    return round(float(v), n)


def hexcolor(c: Any) -> str | None:
    if not c:
        return None
    try:
        return "#%02x%02x%02x" % tuple(int(round(float(x) * 255)) & 0xFF for x in c[:3])
    except Exception:
        return None


JUNK_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}


def is_junk_path(path: Path) -> bool:
    """Return True for macOS/Windows metadata junk files and __MACOSX folders."""
    if any(part == "__MACOSX" for part in path.parts):
        return True
    name = path.name
    return name.startswith("._") or name.lower() in JUNK_NAMES


def _valid_exe(path: Path | None) -> Path | None:
    return path if (path is not None and path.is_file() and path.suffix.lower() == ".exe") else None


def resolve_lnk(lnk_path: Path) -> Path | None:
    """Resolve a Windows .lnk shortcut via PowerShell WScript.Shell TargetPath."""
    if os.name != "nt" or not lnk_path.is_file():
        return None
    escaped = str(lnk_path).replace("'", "''")
    cmd = [
        "powershell", "-NoProfile", "-Command",
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{escaped}'); if($s.TargetPath){{$s.TargetPath}}",
    ]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10, check=False, creationflags=flags)
        target = (proc.stdout or "").strip()
        return Path(target) if target else None
    except Exception:
        return None


def find_oda(override: str | None = None) -> tuple[str | None, str]:
    ignored_note = ""
    if override and override.strip():
        raw = override.strip().strip('"')
        cand = Path(raw)
        if cand.suffix.lower() == ".lnk" and cand.is_file():
            resolved = resolve_lnk(cand)
            if resolved is not None:
                cand = resolved
        valid = _valid_exe(cand)
        if valid:
            return str(valid), f"Using specified ODA path: {valid}"
        ignored_note = f"Ignored invalid/non-exe ODA path ({raw}). "

    cands: list[Path] = []
    if DB_PATH.is_file():
        try:
            conn = sqlite3.connect(str(DB_PATH))
            row = conn.execute("SELECT value FROM app_settings WHERE key='oda_converter_path'").fetchone()
            conn.close()
            if row and row[0]:
                cands.append(Path(str(row[0]).strip().strip('"')))
        except Exception:
            pass
    for name in ("ODAFileConverter", "ODAFileConverter.exe"):
        hit = shutil.which(name)
        if hit:
            cands.append(Path(hit))
    for base in (Path(r"C:\Program Files\ODA"), Path(r"C:\Program Files (x86)\ODA")):
        if base.exists():
            cands.extend(base.rglob("ODAFileConverter.exe"))
    for c in cands:
        valid = _valid_exe(c)
        if valid:
            return str(valid), f"{ignored_note}Auto-detected ODA path: {valid}"
    return None, f"{ignored_note}ODAFileConverter.exe not found in Program Files."


def dwg_to_dxf(dwg: Path, workdir: Path, oda: str) -> Path:
    in_dir, out_dir = workdir / "in", workdir / "out"
    in_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(dwg, in_dir / dwg.name)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    proc = subprocess.run(
        [oda, str(in_dir), str(out_dir), "ACAD2018", "DXF", "0", "1"],
        capture_output=True, text=True, timeout=240, check=False, creationflags=flags,
    )
    found = list(out_dir.glob("*.dxf"))
    if not found:
        raise RuntimeError(f"ODA conversion produced no DXF (exit {proc.returncode}): {proc.stderr.strip()[:300]}")
    return found[0]


# ----------------------------------------------------------------------------
# PDF extraction
# ----------------------------------------------------------------------------
_DRAWNO = re.compile(r"\b[A-Z]{1,4}-[A-Z]{1,4}-[A-Z]?\d+(?:\.\d+)*\b")
_SCALE = re.compile(r"\b1\s*:\s*\d{1,5}\b")
_DATE = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b")
_TITLEWORDS = re.compile(r"\b(PLAN|ELEVATION|SECTION|DETAIL|SCHEDULE|LAYOUT)\b")


def extract_pdf(path: Path, deep: bool) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    doc = fitz.open(str(path))
    texts: list[dict[str, Any]] = []
    try:
        pages: list[dict[str, Any]] = []
        all_text: list[str] = []
        for pno, page in enumerate(doc, start=1):
            spans, lines = [], []
            for block in page.get_text("dict").get("blocks", []):
                if block.get("type", 0) != 0:
                    continue
                for line in block.get("lines", []):
                    parts = []
                    for sp in line.get("spans", []):
                        raw = sp.get("text", "")
                        item = {
                            "text": raw,
                            "font": sp.get("font", ""),
                            "size": r(sp.get("size") or 0, 2),
                            "color": "#%06x" % (int(sp.get("color") or 0) & 0xFFFFFF),
                            "bbox": [r(v, 2) for v in (sp.get("bbox") or [0, 0, 0, 0])],
                        }
                        if clean(raw) != raw:
                            item["text_clean"] = clean(raw)
                        spans.append(item)
                        parts.append(raw)
                    ltxt = clean(" ".join(parts))
                    if ltxt:
                        lines.append(ltxt)
                        texts.append({"src": "pdf", "page": pno, "text": ltxt,
                                      "bbox": [r(v, 2) for v in (line.get("bbox") or [0, 0, 0, 0])]})
            all_text.extend(lines)

            drawings = page.get_drawings()
            kinds, stroke, fill, widths = Counter(), Counter(), Counter(), Counter()
            raw_paths = []
            for d in drawings:
                its = Counter(it[0] for it in d.get("items", []))
                kinds.update(its)
                stroke[hexcolor(d.get("color"))] += 1
                fill[hexcolor(d.get("fill"))] += 1
                widths[round(d.get("width") or 0, 2)] += 1
                if deep:
                    rect = d.get("rect")
                    raw_paths.append({
                        "rect": [r(rect.x0, 2), r(rect.y0, 2), r(rect.x1, 2), r(rect.y1, 2)] if rect else None,
                        "type": d.get("type"), "color": hexcolor(d.get("color")),
                        "fill": hexcolor(d.get("fill")), "width": round(d.get("width") or 0, 2),
                        "closed": bool(d.get("closePath")), "items": dict(its),
                    })

            try:
                images = [{"xref": i.get("xref"), "width": i.get("width"), "height": i.get("height"),
                           "bbox": [r(v, 2) for v in i.get("bbox", [])]} for i in page.get_image_info(xrefs=True)]
            except Exception:
                images = [{"xref": i[0]} for i in page.get_images()]
            annots = []
            try:
                for a in page.annots() or []:
                    annots.append({"type": a.type[1], "rect": [r(v, 2) for v in a.rect], "content": a.info.get("content", "")})
            except Exception:
                pass
            links = []
            try:
                for l in page.get_links():
                    links.append({"kind": l.get("kind"), "page": l.get("page"), "uri": l.get("uri"),
                                  "rect": [r(v, 2) for v in l["from"]]})
            except Exception:
                pass

            pages.append({
                "page": pno, "width_pt": r(page.rect.width, 2), "height_pt": r(page.rect.height, 2),
                "rotation": page.rotation, "span_count": len(spans), "line_count": len(lines),
                "fonts": sorted({f[3] for f in page.get_fonts()}),
                "spans": spans,
                "drawings": {"count": len(drawings), "by_item_type": dict(kinds),
                             "stroke_colors": {str(k): v for k, v in stroke.most_common(12)},
                             "fill_colors": {str(k): v for k, v in fill.most_common(12)},
                             "line_widths": {str(k): v for k, v in sorted(widths.items())[:20]},
                             **({"paths": raw_paths} if deep else {})},
                "images": images, "annotations": annots, "links": links,
            })

        blob = "\n".join(all_text)
        hints = {
            "drawing_numbers": sorted(set(_DRAWNO.findall(blob))),
            "scales": sorted(set(re.sub(r"\s", "", s) for s in _SCALE.findall(blob))),
            "dates": sorted(set(_DATE.findall(blob))),
            "title_candidates": [t for t in dict.fromkeys(all_text) if _TITLEWORDS.search(t.upper()) and len(t) < 60][:12],
        }
        data = {"metadata": {k: v for k, v in (doc.metadata or {}).items() if v},
                "page_count": len(doc), "is_encrypted": doc.is_encrypted,
                "hints": hints, "pages": pages}
        return data, texts
    finally:
        doc.close()


# ----------------------------------------------------------------------------
# DXF extraction
# ----------------------------------------------------------------------------
def ent_points(e: Any) -> list[tuple[float, float]]:
    t = e.dxftype()
    try:
        if t == "LINE":
            return [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
        if t == "LWPOLYLINE":
            return [(p[0], p[1]) for p in e.get_points("xy")]
        if t in ("CIRCLE", "ARC"):
            c, rad = e.dxf.center, e.dxf.radius
            return [(c.x - rad, c.y - rad), (c.x + rad, c.y + rad)]
        if t in ("TEXT", "MTEXT", "INSERT", "POINT"):
            p = e.dxf.insert if t != "POINT" else e.dxf.location
            return [(p.x, p.y)]
        if t == "POLYLINE":
            return [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
    except Exception:
        pass
    return []


def shoelace(pts: list[tuple[float, float]]) -> float:
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def extract_dxf(path: Path, deep: bool) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        doc = ezdxf.readfile(str(path))
    except Exception:
        from ezdxf import recover
        doc, _ = recover.readfile(str(path))
    msp = doc.modelspace()
    texts: list[dict[str, Any]] = []
    per_layer: dict[str, Counter] = defaultdict(Counter)
    layer_box: dict[str, list[float]] = {}
    type_counts: Counter = Counter()
    out: dict[str, list] = {k: [] for k in
        ("text", "dimensions", "inserts", "polylines", "circles", "arcs", "hatches", "points")}
    lines: list = []
    block_counts: Counter = Counter()
    section_horizontal_lines: list[dict[str, Any]] = []
    stair_line_lengths: Counter = Counter()
    corridor_line_lengths: Counter = Counter()
    wall_points: list[list[float]] = []
    arch_points: list[list[float]] = []
    stair_points: list[list[float]] = []
    site_road_widths: list[float] = []
    site_buffer_dists: list[float] = []
    site_parking_blocks = 0
    errors: Counter = Counter()

    for e in msp:
        t = e.dxftype()
        type_counts[t] += 1
        layer = str(e.dxf.get("layer", "0") or "0")
        per_layer[layer][t] += 1
        for x, y in ent_points(e):
            b = layer_box.setdefault(layer, [x, y, x, y])
            b[0], b[1], b[2], b[3] = min(b[0], x), min(b[1], y), max(b[2], x), max(b[3], y)
        try:
            if t in ("TEXT", "MTEXT"):
                p = e.dxf.insert
                raw = e.plain_text() if t == "MTEXT" else (e.dxf.text or "")
                item = {"type": t, "layer": layer, "text": clean(raw), "raw": raw if clean(raw) != raw else None,
                        "xy": [r(p.x), r(p.y)],
                        "height": r(e.dxf.get("char_height" if t == "MTEXT" else "height", 0) or 0, 2),
                        "rotation": r(e.dxf.get("rotation", 0) or 0, 1)}
                if item["raw"] is None:
                    del item["raw"]
                out["text"].append(item)
                if item["text"]:
                    texts.append({"src": "dwg", "layer": layer, "text": item["text"], "xy": item["xy"]})
            elif t == "DIMENSION":
                try:
                    meas = r(e.get_measurement())
                except Exception:
                    am = e.dxf.get("actual_measurement", -1)
                    meas = r(am) if am is not None and am >= 0 else None
                override = clean(e.dxf.get("text", "") or "")
                low_lyr = layer.lower()
                if meas is not None:
                    meas_m = round(float(meas) / 1000.0 if float(meas) > 25.0 else float(meas), 3)
                    if "road" in low_lyr and 3.0 <= meas_m <= 60.0:
                        site_road_widths.append(meas_m)
                    elif ("buffer" in low_lyr or "setback" in low_lyr) and 0.5 <= meas_m <= 50.0:
                        site_buffer_dists.append(meas_m)
                out["dimensions"].append({
                    "layer": layer, "dimtype": int(e.dxf.get("dimtype", 0) or 0) & 7,
                    "measurement": meas,
                    "text_override": None if override in ("", "<>") else override,
                    "style": e.dxf.get("dimstyle", ""),
                    "defpoint": [r(e.dxf.defpoint.x), r(e.dxf.defpoint.y)] if e.dxf.hasattr("defpoint") else None,
                })
            elif t == "INSERT":
                p = e.dxf.insert
                bname = str(e.dxf.name or "")
                block_counts[bname] += 1
                if "parking" in layer.lower() or any(k in bname.upper() for k in ("CAR", "PARK", "ECS")):
                    site_parking_blocks += 1
                attribs = {str(getattr(a.dxf, "tag", "")): clean(getattr(a.dxf, "text", "") or "") for a in e.attribs}
                out["inserts"].append({
                    "block": bname, "layer": layer, "xy": [r(p.x), r(p.y)],
                    "rotation": r(e.dxf.get("rotation", 0) or 0, 1),
                    "scale": [r(e.dxf.get("xscale", 1) or 1, 4), r(e.dxf.get("yscale", 1) or 1, 4)],
                    "attributes": attribs,
                })
                for tag, val in attribs.items():
                    if val:
                        texts.append({"src": "dwg", "layer": layer, "text": f"{tag}={val}", "xy": [r(p.x), r(p.y)]})
            elif t == "LWPOLYLINE":
                pts3 = list(e.get_points("xyb"))
                pts = [(p[0], p[1]) for p in pts3]
                closed = bool(e.closed)
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                length = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
                if closed and len(pts) > 2:
                    length += math.dist(pts[-1], pts[0])
                item = {"layer": layer, "closed": closed, "vertices_n": len(pts),
                        "bbox": [r(min(xs)), r(min(ys)), r(max(xs)), r(max(ys))] if pts else None,
                        "area": r(shoelace(pts)) if closed and len(pts) > 2 else None,
                        "length": r(length), "has_bulge": any(abs(p[2]) > 1e-9 for p in pts3)}
                low_lyr = layer.lower()
                is_wall_lyr = any(k in low_lyr for k in ("wall", "ext", "curt", "glaz", "cw", "mullion"))
                for px, py in pts:
                    arch_points.append([r(px), r(py)])
                    if is_wall_lyr:
                        wall_points.append([r(px), r(py)])
                    if "stair" in low_lyr:
                        stair_points.append([r(px), r(py)])
                for i in range(len(pts) - (0 if closed else 1)):
                    p1 = pts[i]
                    p2 = pts[(i + 1) % len(pts)]
                    if abs(p1[1] - p2[1]) <= 1.0:
                        hlen = abs(p2[0] - p1[0])
                        if hlen >= 3000.0:
                            section_horizontal_lines.append({
                                "y": r(p1[1]), "length": r(hlen), "layer": layer,
                                "x_min": r(min(p1[0], p2[0])), "x_max": r(max(p1[0], p2[0])),
                            })
                if deep:
                    item["vertices"] = [[r(p[0]), r(p[1]), r(p[2], 4)] for p in pts3]
                out["polylines"].append(item)
            elif t == "POLYLINE":
                pts = ent_points(e)
                closed = bool(e.is_closed)
                out["polylines"].append({"layer": layer, "closed": closed, "vertices_n": len(pts),
                                         "area": r(shoelace(pts)) if closed and len(pts) > 2 else None,
                                         **({"vertices": [[r(x), r(y)] for x, y in pts]} if deep else {})})
            elif t == "CIRCLE":
                c = e.dxf.center
                out["circles"].append({"layer": layer, "center": [r(c.x), r(c.y)], "radius": r(e.dxf.get("radius", 0) or 0)})
            elif t == "ARC":
                c = e.dxf.center
                out["arcs"].append({"layer": layer, "center": [r(c.x), r(c.y)], "radius": r(e.dxf.get("radius", 0) or 0),
                                    "start_angle": r(e.dxf.get("start_angle", 0) or 0, 2),
                                    "end_angle": r(e.dxf.get("end_angle", 0) or 0, 2)})
            elif t == "HATCH":
                bbox = None
                try:
                    pts = []
                    for path_ in e.paths:
                        if hasattr(path_, "vertices"):
                            pts += [(v[0], v[1]) for v in path_.vertices]
                    if pts:
                        bbox = [r(min(p[0] for p in pts)), r(min(p[1] for p in pts)),
                                r(max(p[0] for p in pts)), r(max(p[1] for p in pts))]
                except Exception:
                    pass
                out["hatches"].append({"layer": layer, "pattern": e.dxf.pattern_name, "solid": bool(e.dxf.solid_fill),
                                       "paths": len(e.paths), "bbox": bbox})
            elif t == "POINT":
                p = e.dxf.location
                out["points"].append({"layer": layer, "xy": [r(p.x), r(p.y)]})
            elif t == "LINE":
                sx, sy = float(e.dxf.start.x), float(e.dxf.start.y)
                ex, ey = float(e.dxf.end.x), float(e.dxf.end.y)
                seg_len = math.hypot(ex - sx, ey - sy)
                if abs(sy - ey) <= 1.0 and seg_len >= 3000.0:
                    section_horizontal_lines.append({
                        "y": r(sy), "length": r(seg_len), "layer": layer,
                        "x_min": r(min(sx, ex)), "x_max": r(max(sx, ex)),
                    })
                low_lyr = layer.lower()
                arch_points.append([r(sx), r(sy)])
                arch_points.append([r(ex), r(ey)])
                if any(k in low_lyr for k in ("wall", "ext", "curt", "glaz", "cw", "mullion")):
                    wall_points.append([r(sx), r(sy)])
                    wall_points.append([r(ex), r(ey)])
                if "stair" in low_lyr:
                    stair_points.append([r(sx), r(sy)])
                    stair_points.append([r(ex), r(ey)])
                if "stair" in low_lyr and 750.0 <= seg_len <= 4500.0:
                    stair_line_lengths[int(round(seg_len))] += 1
                if any(k in low_lyr for k in ("pasg", "cor", "pass")) and 750.0 <= seg_len <= 5000.0:
                    corridor_line_lengths[int(round(seg_len))] += 1
                if "road" in low_lyr and 3000.0 <= seg_len <= 40000.0:
                    site_road_widths.append(round(seg_len / 1000.0, 3))
                elif ("buffer" in low_lyr or "setback" in low_lyr) and 1000.0 <= seg_len <= 40000.0:
                    site_buffer_dists.append(round(seg_len / 1000.0, 3))
                if deep:
                    lines.append({"layer": layer, "start": [r(sx), r(sy)], "end": [r(ex), r(ey)]})
        except Exception as exc:  # one bad entity must not stop the file
            errors[f"{t}: {type(exc).__name__}"] += 1

    block_texts: dict[str, list[str]] = {}
    for blk in doc.blocks:
        if blk.name.startswith("*"):
            continue
        b_strings: list[str] = []
        for bent in blk:
            bt = bent.dxftype()
            if bt == "MTEXT":
                txt = clean(bent.plain_text() if hasattr(bent, "plain_text") else (bent.dxf.text or ""))
            elif bt in ("TEXT", "ATTRIB", "ATTDEF"):
                txt = clean(getattr(bent.dxf, "text", "") or "")
            else:
                txt = ""
            if txt:
                b_strings.append(txt)
        if b_strings:
            block_texts[blk.name] = list(dict.fromkeys(b_strings))

    stair_dominant_width_m: float | None = None
    if stair_line_lengths:
        top_len_mm, top_freq = stair_line_lengths.most_common(1)[0]
        if top_freq >= 2:
            stair_dominant_width_m = round(top_len_mm / 1000.0, 3)

    corridor_dominant_width_m: float | None = None
    if corridor_line_lengths:
        top_clen_mm, top_cfreq = corridor_line_lengths.most_common(1)[0]
        if top_cfreq >= 2:
            corridor_dominant_width_m = round(top_clen_mm / 1000.0, 3)

    layers = []
    for lay in doc.layers:
        n = lay.dxf.name
        layers.append({"name": n, "color": lay.dxf.get("color"), "linetype": lay.dxf.get("linetype"),
                       "on": lay.is_on(), "frozen": lay.is_frozen(), "locked": lay.is_locked(),
                       "entities": dict(per_layer.get(n, {})),
                       "extents": [r(v) for v in layer_box[n]] if n in layer_box else None})
    hdr = doc.header
    ext_min = hdr.get("$EXTMIN") or (0, 0, 0)
    ext_max = hdr.get("$EXTMAX") or (0, 0, 0)
    data: dict[str, Any] = {
        "dxf_version": doc.dxfversion, "acad_version": hdr.get("$ACADVER"),
        "insunits": int(hdr.get("$INSUNITS", 0) or 0), "measurement": hdr.get("$MEASUREMENT"),
        "extents_min": [r(v) for v in ext_min[:2]],
        "extents_max": [r(v) for v in ext_max[:2]],
        "layouts": list(doc.layouts.names()),
        "blocks_defined": [{"name": b.name, "entities": len(b)} for b in doc.blocks if not b.name.startswith("*")],
        "anonymous_blocks": sum(1 for b in doc.blocks if b.name.startswith("*")),
        "block_counts": dict(block_counts.most_common()),
        "block_texts": block_texts,
        "section_horizontal_lines": sorted(section_horizontal_lines, key=lambda x: x["y"]),
        "wall_points": wall_points,
        "arch_points": arch_points,
        "stair_points": stair_points,
        "stair_line_lengths": {str(k): v for k, v in stair_line_lengths.most_common(10)},
        "stair_dominant_width_m": stair_dominant_width_m,
        "corridor_dominant_width_m": corridor_dominant_width_m,
        "site_metrics": {
            "access_road_width_m": min(site_road_widths) if site_road_widths else None,
            "buffer_setback_m": min(site_buffer_dists) if site_buffer_dists else None,
            "parking_ecs_total": site_parking_blocks if site_parking_blocks > 0 else None,
        },
        "entity_type_counts": dict(type_counts.most_common()),
        "layers": layers,
        "summary": {"text": len(out["text"]), "dimensions": len(out["dimensions"]),
                    "inserts": len(out["inserts"]), "closed_polylines": sum(1 for p in out["polylines"] if p.get("closed")),
                    "arcs": len(out["arcs"]), "circles": len(out["circles"]), "hatches": len(out["hatches"])},
        "dimension_overrides": [d for d in out["dimensions"] if d["text_override"]],
        **out,
    }
    if deep:
        data["lines"] = lines
    if errors:
        data["entity_errors"] = dict(errors)
    return data, texts


extract_cad = extract_dxf


# ----------------------------------------------------------------------------
# folder walking, classification, catalog
# ----------------------------------------------------------------------------
PKG_RE = re.compile(r"^\s*(\d{1,2})\s*[-\u2013.]\s*(.+?)\s*$")
SHEET_RE = re.compile(r"A\d+(?:\.\d+)+\b", re.I)

_FLOOR_VIEW_RE = re.compile(
    r"\b(?:(?:LOWER|UPPER)\s+GROUND|GROUND|FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|"
    r"\d+(?:ST|ND|RD|TH)|TYPICAL|TERRACE|ROOF|STILT|MEZZANINE|PODIUM|BASEMENT(?:\s*\d+)?|PARKING|FOUNDATION|PLINTH)"
    r"(?:\s*(?:&|AND|/)\s*(?:GROUND|FIRST|SECOND|THIRD|FOURTH|FIFTH|\d+(?:ST|ND|RD|TH)|TYPICAL|TERRACE|ROOF|BASEMENT(?:\s*\d+)?))*"
    r"\s+FLOOR\s+PLAN\b|\b(?:TERRACE|ROOF)\s+PLAN\b",
    re.I,
)
_ELEV_VIEW_RE = re.compile(
    r"\bELEVATION\s*(?:[-:]\s*)?(?:\d{1,3}|[A-Z])\b|"
    r"\b(?:FRONT|REAR|BACK|LEFT|RIGHT|SIDE|NORTH|SOUTH|EAST|WEST|NORTH[- ]?EAST|NORTH[- ]?WEST|SOUTH[- ]?EAST|SOUTH[- ]?WEST)\s+ELEVATION\b",
    re.I,
)
_SECT_VIEW_RE = re.compile(
    r"\bSECTION\s*(?:[-:]\s*)?(?:\d{1,3}|[A-Z]{1,2}\s*-\s*[A-Z]{1,2}|[A-Z]{2})\b|"
    r"\b(?:CROSS|LONGITUDINAL)\s+SECTION\b",
    re.I,
)
_SCHEDULE_RE = re.compile(
    r"\b(?:[A-Z][A-Z0-9/& -]{1,32}\s+SCH?EDULE|SCH?EDULE\s+OF\s+[A-Z][A-Z0-9/& -]{1,32})\b",
    re.I,
)
CENSUS_KEYWORDS: tuple[str, ...] = (
    "STAIR", "STAIRCASE", "LIFT", "EXIT", "FIRE", "TOILET", "WC", "URINAL",
    "BASIN", "CORRIDOR", "PASSAGE", "LOBBY", "RAMP", "REFUGE", "FIRE DOOR",
)
_CENSUS_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (kw, re.compile(r"\b" + (r"FIRE\s+DOOR" if kw == "FIRE DOOR" else re.escape(kw)) + r"\b", re.I))
    for kw in CENSUS_KEYWORDS
]


def _norm_title(raw: str) -> str:
    words = []
    for tok in clean(raw).split():
        if tok.isdigit() or re.fullmatch(r"[A-Za-z](?:-[A-Za-z])+", tok) or len(tok) == 1:
            words.append(tok.upper())
        else:
            words.append(tok.capitalize())
    return " ".join(words)


def extract_views(texts: list[dict[str, Any]]) -> list[str]:
    seen: dict[str, str] = {}
    for item in texts:
        t = clean(item.get("text", ""))
        if not t or len(t) > 100:
            continue
        for pat in (_FLOOR_VIEW_RE, _ELEV_VIEW_RE, _SECT_VIEW_RE):
            for m in pat.finditer(t):
                v = _norm_title(m.group(0))
                k = v.lower()
                if k not in seen:
                    seen[k] = v
    return list(seen.values())


def extract_schedules(texts: list[dict[str, Any]]) -> list[str]:
    seen: dict[str, str] = {}
    skip_words = (" ARE ", " SHALL ", " IN SCHEDULE", " AS PER ", " REFER ")
    for item in texts:
        t = clean(item.get("text", ""))
        if not t or len(t) > 70 or any(sw in f" {t.upper()} " for sw in skip_words):
            continue
        for m in _SCHEDULE_RE.finditer(t):
            s = _norm_title(m.group(0))
            k = s.lower()
            if k not in seen:
                seen[k] = s
    return list(seen.values())


def count_keywords(texts: list[dict[str, Any]]) -> dict[str, int]:
    blob = "\n".join(clean(t.get("text", "")) for t in texts if t.get("text"))
    return {kw: len(pat.findall(blob)) for kw, pat in _CENSUS_PATTERNS}


def pkg_label(package_no: str | None, package: str | None) -> str:
    if package_no and package:
        return f"{package_no} {package}"
    return package or "(no package folder)"


_FLOOR_NAME_KEYS = ("plan", "lvl", "level", "ground", "floor", "roof", "terrace", "basement")
_ELEV_NAME_KEYS = ("elev", "front", "rear", "side", "facade")
_SECT_NAME_KEYS = ("sec", "section")


def _classify_name(name: str) -> str | None:
    low = name.lower()
    if any(k in low for k in _ELEV_NAME_KEYS):
        return "elevations"
    if any(k in low for k in _SECT_NAME_KEYS):
        return "sections"
    if any(k in low for k in _FLOOR_NAME_KEYS):
        return "floor_plans"
    return None


def classify(rel: Path, root_name: str) -> dict[str, Any]:
    parts = [root_name] + list(rel.parts[:-1])
    package_no = package = category = fmt = None
    pkg_index = None
    for i, p in enumerate(parts):
        m = PKG_RE.match(p)
        if m and package is None:
            package_no, package, pkg_index = m.group(1), m.group(2), i
    if package is None:
        package = root_name
        pkg_index = 0
    for i, p in enumerate(parts):
        if i == pkg_index:
            continue
        u = p.upper()
        cat = _classify_name(p)
        if cat:
            category = cat
        if u in ("DWG", "DWGS", "CAD"):
            fmt = "dwg"
        elif u in ("PDF", "PDFS"):
            fmt = "pdf"
    stem = rel.stem
    stem_cat = _classify_name(stem)
    if stem_cat:
        category = stem_cat
    m = SHEET_RE.search(stem)
    return {"package_no": package_no, "package": package, "category": category, "folder_format": fmt,
            "sheet_no": m.group(0).upper() if m else None,
            "pair_key": re.sub(r"[^a-z0-9]+", "", stem.lower())}


# ----------------------------------------------------------------------------
# universal sheet parameter extraction & project-wide aggregation
# ----------------------------------------------------------------------------
_UNIV_WC_RE = re.compile(r"(?:WC|W\.C\.|EWC|WATER\s+CLOSET|TOILET|URINAL|BATH)", re.I)
_UNIV_EXIT_RE = re.compile(r"\b(EXIT|ENTRANCE|ENTRY|MAIN DOOR|FIRE DOOR)\b", re.I)
_UNIV_STAIR_RE = re.compile(r"\b(UP|DN|STAIR|STAIRS|STAIRCASE|TREAD|RISER)\b", re.I)
_ROOM_DIM_RE = re.compile(
    r"([A-Za-z\s&]+)(?:\\n|\n)\s*(\d+(?:\.\d+)?)\s*(?:mm|m)?\s*[xX\*]\s*(\d+(?:\.\d+)?)\s*(?:mm|m)?",
)
_WIDE_RE = re.compile(r"(\d{3,4})\s*(?:MM)?\s*WIDE", re.I)
_WIDTH_EQ_RE = re.compile(r"WIDTH\s*(?:-|:|=)?\s*(\d{3,4})", re.I)
_LEVEL_NUM_RE = re.compile(r"[+-]?\d{1,2}\.\d{2,3}")
_LEVEL_KEYS = ("FGL", "FFL", "UFL", "BOS", "TERRACE", "PARAPET", "MUMTY", "BEAM", "LVL", "TOP", "ROOF", "GROUND")
_TRAVEL_RE = re.compile(r"\bTRAVEL\s+DIST(?:ANCE)?[^\d\n]{0,20}(\d+(?:\.\d+)?)\s*(MM|M)?\b", re.I)
_ECS_TEXT_RE = re.compile(r"\b(\d+)\s*(?:ECS|CAR\s*PARKING|PARKING\s*SPACES?)\b", re.I)

_NON_HABITABLE_KEYWORDS: tuple[str, ...] = (
    "TOILET", "BATH", "WC", "PANTRY", "KITCHENETTE", "WIW", "WARDROBE",
    "STORE", "CLOSET", "JANITOR", "SHAFT", "LIFT", "STAIR", "ELECTRICAL",
    "FOYER", "ENTRANCE", "PASSAGE", "CORRIDOR", "BALCONY", "CUT OUT",
    "CUTOUT", "SUNK", "HANDWASH",
)

_CORRIDOR_EXPLICIT_PATS = (
    re.compile(r"(\d{3,4})\s*(?:MM)?\s*(?:WIDE)?\s*(?:PASSAGE|CORRIDOR)", re.I),
    re.compile(r"\b(?:PASSAGE|CORRIDOR)[^\d\n]{0,25}?(\d{3,4})\b", re.I),
)


def _strip_cad_fmt(raw: str) -> str:
    s = str(raw or "")
    s = re.sub(r"\\P|\\n|\\t|\r|\n", " ", s)
    s = re.sub(r"\\[A-Za-z][^;]*;", " ", s)
    s = s.replace("{", " ").replace("}", " ")
    return clean(s)


def _norm_level_key(raw_label: str, existing: dict[str, float], fallback_idx: int) -> str:
    cleaned = re.sub(r"[+-]?\d{1,2}\.\d{2,3}", "", raw_label)
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", cleaned.upper()).strip("_")
    key = cleaned or f"LVL_{fallback_idx}"
    if key in existing:
        n = 2
        while f"{key}_{n}" in existing:
            n += 1
        key = f"{key}_{n}"
    return key


_BLOCK_WC_RE = re.compile(r"(?:WC|TOILET|EWC|URINAL|CLOSET)", re.I)
_BLOCK_BASIN_RE = re.compile(r"(?:BASIN|SINK|WASH)", re.I)
_BLOCK_EXIT_RE = re.compile(r"(?:DOOR|ENTRANCE|EXIT)", re.I)
_BALCONY_OR_SHAFT_DOOR_RE = re.compile(r"(?:BALCONY|BAL\b|TERRACE|DECK|SHAFT|SERVICE|WC|TOILET|DUCT|^SD\d*)", re.I)
_DOOR_BLOCK_HINT_RE = re.compile(r"(?:DOOR|^D\d|^SD\d|^MD)", re.I)
_WIN_BLOCK_HINT_RE = re.compile(r"(?:WIN|^W\d|^V\d|VENT)", re.I)
_DIM_PAIR_MM_RE = re.compile(r"\b(\d{3,4})\s*[xX\*]\s*(\d{3,4})\b")
_SINGLE_MM_RE = re.compile(r"\b(\d{3,4})\s*(?:MM)?\b", re.I)


def _split_x_clusters(xs: list[float], gap: float = 10000.0) -> list[tuple[float, float]]:
    if not xs:
        return []
    sxs = sorted(xs)
    clusters: list[tuple[float, float]] = []
    start = prev = sxs[0]
    for x in sxs[1:]:
        if x - prev > gap:
            clusters.append((start, prev))
            start = x
        prev = x
    clusters.append((start, prev))
    return clusters


def _pick_ground_cluster(
    clusters: list[tuple[float, float]],
    text_items: list[dict[str, Any]],
) -> tuple[float, float] | None:
    if not clusters:
        return None
    if len(clusters) == 1:
        return clusters[0]
    for cmin, cmax in clusters:
        for t in text_items:
            txy = t.get("xy")
            if not (isinstance(txy, (list, tuple)) and len(txy) >= 2):
                continue
            if cmin - 2000.0 <= float(txy[0]) <= cmax + 2000.0:
                up = clean(t.get("text") or "").upper()
                if any(k in up for k in ("GROUND FLOOR", "GF PLAN", "STILT")):
                    return (cmin, cmax)
    return clusters[0]


def _cluster_points_count(pts: list[tuple[float, float]], radius: float = 5000.0) -> int:
    if not pts:
        return 0
    n = len(pts)
    visited = [False] * n
    clusters = 0
    r2 = radius * radius
    for i in range(n):
        if visited[i]:
            continue
        clusters += 1
        stack = [i]
        visited[i] = True
        while stack:
            cur = stack.pop()
            cx, cy = pts[cur]
            for j in range(n):
                if not visited[j]:
                    dx = pts[j][0] - cx
                    dy = pts[j][1] - cy
                    if dx * dx + dy * dy <= r2:
                        visited[j] = True
                        stack.append(j)
    return clusters


def _parse_schedule_rows(
    text_items: list[dict[str, Any]],
    block_texts: dict[str, list[str]],
    inserts: list[dict[str, Any]],
) -> tuple[float | None, float | None]:
    """Group text items by Y-row (<=400 DXF / <=4 PDF) to read Door/Window Schedule widths (>=600mm)."""
    is_pdf = any(t.get("is_pdf") for t in text_items)
    dy_tol = 4.0 if is_pdf else 400.0
    positioned = [
        t for t in text_items
        if isinstance(t.get("xy"), (list, tuple)) and len(t["xy"]) >= 2 and _strip_cad_fmt(t.get("raw") or t.get("text") or "")
    ]
    positioned.sort(key=lambda t: (float(t["xy"][1]) if is_pdf else -float(t["xy"][1]), float(t["xy"][0])))

    rows: list[list[tuple[float, str]]] = []
    row_ys: list[float] = []
    for t in positioned:
        x = float(t["xy"][0])
        y = float(t["xy"][1])
        txt = _strip_cad_fmt(t.get("raw") or t.get("text") or "")
        if rows and abs(y - row_ys[-1]) <= dy_tol:
            rows[-1].append((x, txt))
        else:
            rows.append([(x, txt)])
            row_ys.append(y)

    for row in rows:
        row.sort(key=lambda c: c[0])

    door_widths: list[float] = []
    window_widths: list[float] = []
    mode: str | None = None
    width_col_x: float | None = None
    ignore_col_xs: list[float] = []

    ignore_hdr_words = ("SILL", "LINTEL", "HEIGHT", "HT", "QTY", "QUANTITY", "NOS", "REMARK", "TYPE", "MARK", "NAME", "TAG")

    for row in rows:
        joined = " ".join(c[1] for c in row).upper()
        if "DOOR" in joined and ("SCHEDULE" in joined or "SHEDULE" in joined):
            mode = "door"
            width_col_x = None
            ignore_col_xs = []
            continue
        if "WINDOW" in joined and ("SCHEDULE" in joined or "SHEDULE" in joined):
            mode = "window"
            width_col_x = None
            ignore_col_xs = []
            continue
        if "SHAFT" in joined and ("SCHEDULE" in joined or "SHEDULE" in joined):
            mode = None
            continue

        if any(w in joined for w in ("WIDTH", "SILL", "LINTEL", "HEIGHT", "QTY")):
            w_xs = [cx for cx, ct in row if "WIDTH" in ct.upper()]
            if w_xs:
                width_col_x = w_xs[0]
            ignore_col_xs = [cx for cx, ct in row if any(iw in ct.upper() for iw in ignore_hdr_words) and "WIDTH" not in ct.upper()]
            continue

        row_mode = mode
        if re.search(r"\b(?:SD|MD|D)\d+\b", joined):
            row_mode = "door"
        elif re.search(r"\b(?:W|V)\d+\b", joined) and "DOOR" not in joined:
            row_mode = "window"
        if row_mode is None:
            continue

        x_tol = 40.0 if is_pdf else 800.0
        for cx, ct in row:
            cu = ct.upper()
            if any(iw in cu for iw in ("SILL", "LINTEL", "HT", "HEIGHT", "QTY", "NOS")):
                continue
            if ignore_col_xs and any(abs(cx - ix) <= x_tol and (width_col_x is None or abs(cx - width_col_x) > abs(cx - ix)) for ix in ignore_col_xs):
                continue

            m_pair = _DIM_PAIR_MM_RE.search(ct)
            if m_pair:
                w_m = round(float(m_pair.group(1)) / 1000.0, 3)
                if row_mode == "door" and 0.6 <= w_m <= 3.0:
                    door_widths.append(w_m)
                elif row_mode == "window" and 0.6 <= w_m <= 4.0:
                    window_widths.append(w_m)
                continue

            if width_col_x is None or abs(cx - width_col_x) <= x_tol:
                for m_num in re.finditer(r"\b(\d{3,4})\b", ct):
                    val = float(m_num.group(1))
                    if val >= 600.0:
                        w_m = round(val / 1000.0, 3)
                        if row_mode == "door" and 0.6 <= w_m <= 3.0:
                            door_widths.append(w_m)
                        elif row_mode == "window" and 0.6 <= w_m <= 4.0:
                            window_widths.append(w_m)

    if not door_widths or not window_widths:
        combined_block_tags: dict[str, list[str]] = {k: list(v) for k, v in block_texts.items()}
        for ins in inserts:
            bn = str(ins.get("block") or "")
            attrs = [f"{k}={v}" for k, v in (ins.get("attributes") or {}).items() if v]
            if bn and attrs:
                combined_block_tags.setdefault(bn, []).extend(attrs)
        for bname, strings in combined_block_tags.items():
            joined_b = " ".join(strings)
            is_door = bool(_DOOR_BLOCK_HINT_RE.search(bname) or re.search(r"\b(?:D\d+|SD\d+|MD\d*|DOOR)\b", joined_b, re.I))
            is_win = bool(_WIN_BLOCK_HINT_RE.search(bname) or re.search(r"\b(?:W\d+|V\d+|VENT|WINDOW)\b", joined_b, re.I))
            if not (is_door or is_win):
                continue
            for s in strings:
                if any(iw in s.upper() for iw in ("SILL", "LINTEL", "HEIGHT", "QTY")):
                    continue
                m_pair = _DIM_PAIR_MM_RE.search(s)
                if m_pair:
                    w_m = round(float(m_pair.group(1)) / 1000.0, 3)
                    if is_door and not door_widths and 0.6 <= w_m <= 3.0:
                        door_widths.append(w_m)
                    if is_win and not window_widths and 0.6 <= w_m <= 4.0:
                        window_widths.append(w_m)
                    continue
                for m_num in _SINGLE_MM_RE.finditer(s):
                    w_m = round(float(m_num.group(1)) / 1000.0, 3)
                    if is_door and not door_widths and 0.6 <= w_m <= 2.4:
                        door_widths.append(w_m)
                    if is_win and not window_widths and 0.6 <= w_m <= 3.6:
                        window_widths.append(w_m)

    door_sorted = sorted(door_widths)
    win_sorted = sorted(window_widths)
    return (door_sorted[0] if door_sorted else None), (win_sorted[0] if win_sorted else None)


def extract_sheet_parameters(cad_data: dict[str, Any], category: str | None) -> dict[str, Any]:
    """Extract universal architectural parameters using CAD blocks, geometry, and schedule rows."""
    params: dict[str, Any] = {}
    text_items = cad_data.get("text") or []
    inserts = cad_data.get("inserts") or []
    dimensions = cad_data.get("dimensions") or []
    block_texts = cad_data.get("block_texts") or {}
    section_hlines = cad_data.get("section_horizontal_lines") or []
    wall_pts = cad_data.get("wall_points") or cad_data.get("arch_points") or []
    stair_pts = cad_data.get("stair_points") or []

    block_counts: dict[str, int] = dict(cad_data.get("block_counts") or {})
    if not block_counts and inserts:
        bc: Counter = Counter()
        for ins in inserts:
            bn = str(ins.get("block") or "")
            if bn:
                bc[bn] += 1
        block_counts = dict(bc)

    if category == "floor_plans":
        # 1. Fixture counts via Block INSERTS (with text fallback for PDF-only)
        wc_count = sum(cnt for bname, cnt in block_counts.items() if _BLOCK_WC_RE.search(bname))
        if wc_count == 0:
            for t in text_items:
                txt = clean(t.get("text") or "")
                if txt and len(txt) <= 80 and _UNIV_WC_RE.search(txt):
                    wc_count += len(_UNIV_WC_RE.findall(txt))
        if wc_count > 0:
            params["wc_count"] = wc_count

        wash_basin_count = sum(cnt for bname, cnt in block_counts.items() if _BLOCK_BASIN_RE.search(bname))
        if wash_basin_count == 0:
            for t in text_items:
                txt = clean(t.get("text") or "")
                if txt and len(txt) <= 80 and _BLOCK_BASIN_RE.search(txt):
                    wash_basin_count += len(_BLOCK_BASIN_RE.findall(txt))
        if wash_basin_count > 0:
            params["wash_basin_count"] = wash_basin_count

        # 2. Exterior Perimeter Exit Detection (split side-by-side floor plans by X-gap > 10,000 mm)
        env_xs = [float(pt[0]) for pt in wall_pts]
        if not env_xs:
            env_xs = [float(ins["xy"][0]) for ins in inserts if isinstance(ins.get("xy"), (list, tuple)) and len(ins["xy"]) >= 2]
        x_clusters = _split_x_clusters(env_xs, gap=10000.0)
        gf_cluster = _pick_ground_cluster(x_clusters, text_items)

        exit_count = 0
        if gf_cluster is not None and wall_pts:
            cmin_x, cmax_x = gf_cluster
            c_pts = [(float(pt[0]), float(pt[1])) for pt in wall_pts if cmin_x - 500.0 <= float(pt[0]) <= cmax_x + 500.0]
            if c_pts:
                min_x = min(p[0] for p in c_pts)
                max_x = max(p[0] for p in c_pts)
                min_y = min(p[1] for p in c_pts)
                max_y = max(p[1] for p in c_pts)

                balcony_pts = [
                    (float(t["xy"][0]), float(t["xy"][1]))
                    for t in text_items
                    if "BALCONY" in clean(t.get("text") or "").upper()
                    and isinstance(t.get("xy"), (list, tuple)) and len(t["xy"]) >= 2
                ]
                counted_xy: list[tuple[float, float]] = []
                for ins in inserts:
                    bname = str(ins.get("block") or "")
                    blayer = str(ins.get("layer") or "")
                    if not _BLOCK_EXIT_RE.search(bname):
                        continue
                    if _BALCONY_OR_SHAFT_DOOR_RE.search(bname) or "BALCONY" in blayer.upper():
                        continue
                    pxy = ins.get("xy")
                    if not (isinstance(pxy, (list, tuple)) and len(pxy) >= 2):
                        continue
                    dx, dy = float(pxy[0]), float(pxy[1])
                    if any(math.hypot(dx - bx, dy - by) <= 2500.0 for bx, by in balcony_pts):
                        continue
                    if not (min_x - 1200.0 <= dx <= max_x + 1200.0 and min_y - 1200.0 <= dy <= max_y + 1200.0):
                        continue
                    near_perim = (
                        abs(dx - min_x) <= 1200.0 or abs(dx - max_x) <= 1200.0
                        or abs(dy - min_y) <= 1200.0 or abs(dy - max_y) <= 1200.0
                    )
                    if not near_perim:
                        continue
                    # Strictly exclude any door whose width is < 900 mm
                    tag_str = " ".join([bname, *block_texts.get(bname, []), *(str(v) for v in (ins.get("attributes") or {}).values())])
                    m_w = re.search(r"\b(\d{3,4})\b", tag_str)
                    if m_w and int(m_w.group(1)) < 900:
                        continue
                    exit_count += 1
                    counted_xy.append((dx, dy))

                # Also check curtain-wall / entrance text openings on perimeter if not already counted
                for t in text_items:
                    txt = clean(t.get("text") or "")
                    if not txt or len(txt) > 50 or not re.search(r"\b(MAIN DOOR|ENTRANCE|EXIT|FIRE EXIT)\b", txt, re.I):
                        continue
                    txy = t.get("xy")
                    if not (isinstance(txy, (list, tuple)) and len(txy) >= 2):
                        continue
                    tx, ty = float(txy[0]), float(txy[1])
                    near_perim = (
                        abs(tx - min_x) <= 1200.0 or abs(tx - max_x) <= 1200.0
                        or abs(ty - min_y) <= 1200.0 or abs(ty - max_y) <= 1200.0
                    )
                    if near_perim and not any(math.hypot(tx - cx, ty - cy) <= 1500.0 for cx, cy in counted_xy):
                        exit_count += 1
                        counted_xy.append((tx, ty))

        if exit_count == 0 and not wall_pts:
            for t in text_items:
                txt = clean(t.get("text") or "")
                if txt and len(txt) <= 80:
                    exit_count += len(_UNIV_EXIT_RE.findall(txt))
        if exit_count > 0:
            params["exit_count"] = exit_count

        # 3. Per-Floor Stair Grouping (cluster within 5,000 mm on primary floor)
        primary_stair_pts: list[tuple[float, float]] = []
        if gf_cluster is not None:
            cmin_x, cmax_x = gf_cluster
            for sp in stair_pts:
                if cmin_x - 500.0 <= float(sp[0]) <= cmax_x + 500.0:
                    primary_stair_pts.append((float(sp[0]), float(sp[1])))
            for t in text_items:
                txt = clean(t.get("text") or "")
                if txt and len(txt) <= 60 and _UNIV_STAIR_RE.search(txt):
                    txy = t.get("xy")
                    if isinstance(txy, (list, tuple)) and len(txy) >= 2:
                        if cmin_x - 500.0 <= float(txy[0]) <= cmax_x + 500.0:
                            primary_stair_pts.append((float(txy[0]), float(txy[1])))
            if primary_stair_pts:
                params["stair_count"] = _cluster_points_count(primary_stair_pts, radius=5000.0)
        if "stair_count" not in params:
            stair_hits = sum(
                len(_UNIV_STAIR_RE.findall(clean(t.get("text") or "")))
                for t in text_items
                if len(clean(t.get("text") or "")) <= 80
            )
            if stair_hits > 0:
                params["stair_count"] = 1 if stair_pts else stair_hits

        # 4. Habitable Room Exclusion Filter & Formatting
        room_candidates: list[tuple[float, str]] = []
        for t in text_items:
            raw_txt = str(t.get("raw") or t.get("text") or "")
            for m in _ROOM_DIM_RE.finditer(raw_txt):
                rname = clean(m.group(1))
                if not rname or len(rname) < 2:
                    continue
                ru = rname.upper()
                if any(nk in ru for nk in _NON_HABITABLE_KEYWORDS):
                    continue
                try:
                    l_val = float(m.group(2))
                    w_val = float(m.group(3))
                except ValueError:
                    continue
                if l_val > 100 or w_val > 100:
                    area = (l_val * w_val) / 1_000_000.0
                else:
                    area = l_val * w_val
                if area >= 5.0:
                    l_str = str(int(l_val)) if l_val.is_integer() else f"{l_val:g}"
                    w_str = str(int(w_val)) if w_val.is_integer() else f"{w_val:g}"
                    fmt_name = f"{rname.title()} ({l_str} x {w_str})"
                    room_candidates.append((round(area, 2), fmt_name))
        if room_candidates:
            min_area, min_room = min(room_candidates, key=lambda x: x[0])
            params["habitable_room_area_sqm"] = {"value": min_area, "room_name": min_room}

    # 5. Door & Window Schedule Row Parsing
    d_min, w_min = _parse_schedule_rows(text_items, block_texts, inserts)
    if d_min is not None:
        params["door_min_width_m"] = d_min
    if w_min is not None:
        params["window_min_width_m"] = w_min

    # 6. Aggressive Corridor Width Matching (halt geometry fallback when text found) & Staircase Width
    corridor_text_widths: list[float] = []
    stair_text_widths: list[float] = []
    for idx, t in enumerate(text_items):
        txt = _strip_cad_fmt(t.get("raw") or t.get("text") or "")
        up = txt.upper()
        for cpat in _CORRIDOR_EXPLICIT_PATS:
            for m in cpat.finditer(txt):
                val_m = round(float(m.group(1)) / 1000.0, 3)
                if 0.75 <= val_m <= 8.0:
                    corridor_text_widths.append(val_m)

        near_ctx = up
        if idx > 0:
            near_ctx += " " + _strip_cad_fmt(text_items[idx - 1].get("raw") or text_items[idx - 1].get("text") or "").upper()
        if idx + 1 < len(text_items):
            near_ctx += " " + _strip_cad_fmt(text_items[idx + 1].get("raw") or text_items[idx + 1].get("text") or "").upper()

        has_cor = any(w in near_ctx for w in ("PASSAGE", "CORRIDOR", "LOBBY"))
        has_stair = "STAIR" in near_ctx
        if not (has_cor or has_stair):
            continue

        for m in list(_WIDE_RE.finditer(txt)) + list(_WIDTH_EQ_RE.finditer(txt)):
            val_m = round(float(m.group(1)) / 1000.0, 3)
            if 0.75 <= val_m <= 5.0:
                if "STAIR" in up or (has_stair and not any(w in up for w in ("PASSAGE", "CORRIDOR", "LOBBY"))):
                    stair_text_widths.append(val_m)
                elif any(w in up for w in ("PASSAGE", "CORRIDOR", "LOBBY")) or (has_cor and "STAIR" not in up):
                    corridor_text_widths.append(val_m)

    corridor_geom_widths: list[float] = []
    stair_geom_widths: list[float] = []
    dims_by_layer: dict[str, list[float]] = defaultdict(list)
    for dim in dimensions:
        meas = dim.get("measurement")
        if meas is None:
            continue
        try:
            mv = float(meas)
        except (TypeError, ValueError):
            continue
        val_m = round(mv / 1000.0 if mv > 20.0 else mv, 3)
        if 1.0 <= val_m <= 4.0:
            dims_by_layer[str(dim.get("layer") or "0").lower()].append(val_m)

    for lyr, vals in dims_by_layer.items():
        if any(k in lyr for k in ("stair", "str")):
            stair_geom_widths.extend(vals)
        elif not corridor_text_widths and any(k in lyr for k in ("pasg", "cor", "pass", "wd", "fire")):
            corridor_geom_widths.extend(vals)

    if not stair_geom_widths and cad_data.get("stair_dominant_width_m") is not None:
        dom_w = float(cad_data["stair_dominant_width_m"])
        if 0.75 <= dom_w <= 4.5:
            stair_geom_widths.append(round(dom_w, 3))
    if not corridor_text_widths and not corridor_geom_widths and cad_data.get("corridor_dominant_width_m") is not None:
        dom_cw = float(cad_data["corridor_dominant_width_m"])
        if 0.75 <= dom_cw <= 5.0:
            corridor_geom_widths.append(round(dom_cw, 3))

    if corridor_text_widths:
        params["corridor_width_m"] = min(corridor_text_widths)
    elif corridor_geom_widths:
        params["corridor_width_m"] = min(corridor_geom_widths)

    if stair_text_widths:
        params["staircase_width_m"] = min(stair_text_widths)
    elif stair_geom_widths:
        params["staircase_width_m"] = min(stair_geom_widths)

    # Site / Key Plan metrics (ROAD, PARKING, BUFFER layers + text)
    site_m = cad_data.get("site_metrics") or {}
    if site_m.get("access_road_width_m") is not None:
        params["access_road_width_m"] = float(site_m["access_road_width_m"])
    if site_m.get("buffer_setback_m") is not None:
        params["buffer_setback_m"] = float(site_m["buffer_setback_m"])
    if site_m.get("parking_ecs_total") is not None:
        params["parking_ecs_total"] = int(site_m["parking_ecs_total"])

    for t in text_items:
        txt = clean(t.get("text") or "")
        m_trv = _TRAVEL_RE.search(txt)
        if m_trv:
            u = (m_trv.group(2) or "").lower()
            v = float(m_trv.group(1))
            v_m = round(v / 1000.0 if (u == "mm" or v >= 100.0) else v, 3)
            if 1.0 <= v_m <= 100.0:
                params["max_travel_distance_m"] = max(params.get("max_travel_distance_m") or 0.0, v_m)
        if "parking_ecs_total" not in params:
            m_ecs = _ECS_TEXT_RE.search(txt)
            if m_ecs:
                params["parking_ecs_total"] = int(m_ecs.group(1))

    # 7. Section Level & Parapet Detection (Sections / Elevations)
    if category in ("elevations", "sections"):
        raw_levels: list[tuple[str, float]] = []
        seen_lvls: set[tuple[str, float]] = set()
        for idx, t in enumerate(text_items):
            txt = clean(t.get("text") or "")
            ctx = txt.upper()
            if idx > 0:
                ctx = clean(text_items[idx - 1].get("text") or "").upper() + " " + ctx
            if idx + 1 < len(text_items):
                ctx = ctx + " " + clean(text_items[idx + 1].get("text") or "").upper()
            if not any(k in ctx for k in _LEVEL_KEYS):
                continue
            for m in _LEVEL_NUM_RE.finditer(txt):
                elev = round(float(m.group(0)), 3)
                k = (txt.lower(), elev)
                if k not in seen_lvls:
                    seen_lvls.add(k)
                    raw_levels.append((txt, elev))

        if category == "sections" and section_hlines:
            matched_ys: list[dict[str, Any]] = []
            for hline in section_hlines:
                hy = float(hline["y"])
                nearest_lbl = None
                nearest_elev = None
                best_dist = 1500.0
                for t in text_items:
                    txt = clean(t.get("text") or "")
                    up_t = txt.upper()
                    m_num = _LEVEL_NUM_RE.search(txt)
                    txy = t.get("xy")
                    if m_num and isinstance(txy, (list, tuple)) and len(txy) >= 2 and any(k in up_t for k in _LEVEL_KEYS):
                        dist_y = abs(float(txy[1]) - hy)
                        if dist_y <= best_dist:
                            best_dist = dist_y
                            nearest_lbl = txt
                            nearest_elev = round(float(m_num.group(0)), 3)
                matched_ys.append({
                    "y_mm": hy,
                    "y_m": round(hy / 1000.0, 3),
                    "matched_text": nearest_lbl,
                    "matched_elev_m": nearest_elev,
                })
                if nearest_lbl and nearest_elev is not None:
                    k = (nearest_lbl.lower(), nearest_elev)
                    if k not in seen_lvls:
                        seen_lvls.add(k)
                        raw_levels.append((nearest_lbl, nearest_elev))

            labeled_ys = [h for h in matched_ys if h["matched_text"] and h["matched_elev_m"] is not None]
            if labeled_ys:
                ground_y = 0.0
                for h in labeled_ys:
                    if "FFL" in h["matched_text"].upper() and abs(h["matched_elev_m"]) <= 0.1:
                        ground_y = h["y_m"]
                        break

                top_labeled_y = max(h["y_m"] for h in labeled_ys)
                bldg_h = round(top_labeled_y - ground_y, 3)
                if 2.0 <= bldg_h <= 150.0:
                    params["building_height_m"] = bldg_h

                terrace_matches = [
                    h["y_m"] for h in matched_ys
                    if h["matched_text"] and any(k in h["matched_text"].upper() for k in ("TERRACE", "ROOF"))
                ]
                parapet_matches = [
                    h["y_m"] for h in matched_ys
                    if h["matched_text"] and "PARAPET" in h["matched_text"].upper()
                ]
                if parapet_matches and terrace_matches:
                    p_diffs = [
                        round(p_y - t_y, 3)
                        for p_y in parapet_matches
                        for t_y in terrace_matches
                        if 0.3 <= (p_y - t_y) <= 1.5
                    ]
                    if p_diffs:
                        params["parapet_height_m"] = min(p_diffs)
                elif terrace_matches:
                    t_y_mm = max(terrace_matches) * 1000.0
                    wall_slab_ys = [
                        float(hl["y"]) for hl in section_hlines
                        if any(k in str(hl.get("layer") or "").lower() for k in ("wall", "slab", "parapet", "para", "arch", "struc", "sec"))
                    ] or [float(hl["y"]) for hl in section_hlines]
                    para_candidates = [
                        round((ly - t_y_mm) / 1000.0, 3)
                        for ly in wall_slab_ys
                        if 900.0 <= (ly - t_y_mm) <= 1500.0
                    ]
                    if para_candidates:
                        params["parapet_height_m"] = para_candidates[-1]

        if raw_levels:
            raw_levels.sort(key=lambda x: x[1])
            levels_dict: dict[str, float] = {}
            for idx_l, (lbl, elev) in enumerate(raw_levels, start=1):
                lkey = _norm_level_key(lbl, levels_dict, idx_l)
                levels_dict[lkey] = elev
            params["levels"] = levels_dict

            parapet_elevs = [ev for lk, ev in levels_dict.items() if "PARAPET" in lk]
            terrace_elevs = [ev for lk, ev in levels_dict.items() if any(k in lk for k in ("TERRACE", "ROOF"))]
            if "parapet_height_m" not in params and parapet_elevs and terrace_elevs:
                diffs = [
                    round(p_e - t_e, 3)
                    for p_e in parapet_elevs
                    for t_e in terrace_elevs
                    if 0.3 <= (p_e - t_e) <= 1.5
                ]
                if diffs:
                    params["parapet_height_m"] = min(diffs)
            if "parapet_height_m" not in params and terrace_elevs and section_hlines:
                t_y_mm = max(terrace_elevs) * 1000.0
                wall_slab_ys = [
                    float(hl["y"]) for hl in section_hlines
                    if any(k in str(hl.get("layer") or "").lower() for k in ("wall", "slab", "parapet", "para", "arch", "struc", "sec"))
                ] or [float(hl["y"]) for hl in section_hlines]
                para_candidates = [
                    round((ly - t_y_mm) / 1000.0, 3)
                    for ly in wall_slab_ys
                    if 900.0 <= (ly - t_y_mm) <= 1500.0
                ]
                if para_candidates:
                    params["parapet_height_m"] = para_candidates[-1]

            if "building_height_m" not in params:
                high_elevs = [ev for lk, ev in levels_dict.items() if any(k in lk for k in ("PARAPET", "TERRACE", "ROOF", "MUMTY", "TOP"))]
                if high_elevs:
                    max_e = round(max(high_elevs) - 0.0, 3)
                    if 2.0 <= max_e <= 150.0:
                        params["building_height_m"] = max_e

            floor_pairs = [
                (lk, ev)
                for lk, ev in sorted(levels_dict.items(), key=lambda x: x[1])
                if not any(skip in lk for skip in ("PARAPET", "MUMTY", "TOP", "FGL"))
            ]
            f2f_dict: dict[str, float] = {}
            for i in range(len(floor_pairs) - 1):
                k1, e1 = floor_pairs[i]
                k2, e2 = floor_pairs[i + 1]
                diff = round(e2 - e1, 3)
                if 2.0 <= diff <= 6.0:
                    f2f_dict[f"{k1}_to_{k2}"] = diff
            if f2f_dict:
                params["floor_to_floor_height_m"] = f2f_dict

    return params


def _pdf_to_cad_like(pdf_data: dict[str, Any]) -> dict[str, Any]:
    """Adapt PDF spans/lines into extract_sheet_parameters input when a sheet is PDF-only."""
    text_items: list[dict[str, Any]] = []
    for pg in pdf_data.get("pages") or []:
        for sp in pg.get("spans") or []:
            txt = sp.get("text") or ""
            bbox = sp.get("bbox") or [0.0, 0.0, 0.0, 0.0]
            if txt.strip():
                text_items.append({
                    "text": txt,
                    "raw": txt,
                    "xy": [round((bbox[0] + bbox[2]) / 2.0, 2), round((bbox[1] + bbox[3]) / 2.0, 2)],
                    "is_pdf": True,
                })
    return {"text": text_items, "inserts": [], "dimensions": [], "block_counts": {}, "block_texts": {}}


def aggregate_master_project_data(sheet_extractions: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """Merge extracted per-sheet parameters strictly into MASTER_TEMPLATE keys."""
    master: dict[str, Any] = {k: (dict(v) if isinstance(v, dict) else v) for k, v in MASTER_TEMPLATE.items()}
    param_sheets: dict[str, list[str]] = {k: [] for k in MASTER_TEMPLATE}

    # Cumulative floor-plan counts (stair_count uses max across floor_plans so multi-storey stairs don't multiply)
    for key in ("wc_count", "wash_basin_count", "exit_count"):
        total = 0
        for item in sheet_extractions:
            if item.get("category") != "floor_plans":
                continue
            val = item["params"].get(key)
            if isinstance(val, (int, float)) and val > 0:
                total += int(val)
                sname = item["sheet_no"]
                if sname not in param_sheets[key]:
                    param_sheets[key].append(sname)
        master[key] = total if total > 0 else None

    stair_vals: list[int] = []
    for item in sheet_extractions:
        if item.get("category") != "floor_plans":
            continue
        val = item["params"].get("stair_count")
        if isinstance(val, (int, float)) and val > 0:
            stair_vals.append(int(val))
            sname = item["sheet_no"]
            if sname not in param_sheets["stair_count"]:
                param_sheets["stair_count"].append(sname)
    master["stair_count"] = max(stair_vals) if stair_vals else None

    # habitable_room_area_sqm & habitable_room_name: smallest area >= 5.0 across floor_plans
    room_hits: list[tuple[float, str, str]] = []
    for item in sheet_extractions:
        if item.get("category") != "floor_plans":
            continue
        rinfo = item["params"].get("habitable_room_area_sqm")
        if isinstance(rinfo, dict) and rinfo.get("value") is not None:
            room_hits.append((float(rinfo["value"]), str(rinfo.get("room_name") or ""), item["sheet_no"]))
    if room_hits:
        min_a, rname, min_sheet = min(room_hits, key=lambda x: x[0])
        master["habitable_room_area_sqm"] = min_a
        master["habitable_room_name"] = rname
        param_sheets["habitable_room_area_sqm"] = [min_sheet]
        param_sheets["habitable_room_name"] = [min_sheet]

    # Scalar dimensions / heights / site metrics
    for key, agg_fn in (
        ("staircase_width_m", min),
        ("corridor_width_m", min),
        ("max_travel_distance_m", max),
        ("parapet_height_m", min),
        ("building_height_m", max),
        ("door_min_width_m", min),
        ("window_min_width_m", min),
        ("access_road_width_m", min),
        ("buffer_setback_m", min),
        ("parking_ecs_total", max),
    ):
        vals: list[float] = []
        for item in sheet_extractions:
            val = item["params"].get(key)
            if isinstance(val, (int, float)):
                vals.append(float(val))
                sname = item["sheet_no"]
                if sname not in param_sheets[key]:
                    param_sheets[key].append(sname)
        if vals:
            res = agg_fn(vals)
            master[key] = int(res) if key == "parking_ecs_total" else round(res, 3)

    # Dict fields: levels & floor_to_floor_height_m
    merged_levels: dict[str, float] = {}
    merged_f2f: dict[str, float] = {}
    for item in sheet_extractions:
        sname = item["sheet_no"]
        lvls = item["params"].get("levels")
        if isinstance(lvls, dict) and lvls:
            if sname not in param_sheets["levels"]:
                param_sheets["levels"].append(sname)
            for lk, lv in lvls.items():
                merged_levels.setdefault(lk, float(lv))
        f2f = item["params"].get("floor_to_floor_height_m")
        if isinstance(f2f, dict) and f2f:
            if sname not in param_sheets["floor_to_floor_height_m"]:
                param_sheets["floor_to_floor_height_m"].append(sname)
            for fk, fv in f2f.items():
                merged_f2f.setdefault(fk, float(fv))

    master["levels"] = dict(sorted(merged_levels.items(), key=lambda x: x[1]))
    master["floor_to_floor_height_m"] = merged_f2f

    # Strictly enforce MASTER_TEMPLATE keys only
    strict_master = {k: master[k] for k in MASTER_TEMPLATE}
    return strict_master, param_sheets


def discover(root: Path) -> list[Path]:
    out_resolved = OUT_ROOT.resolve()
    files: list[Path] = []
    for dp, dns, fs in os.walk(root):
        dpath = Path(dp).resolve()
        dns[:] = [d for d in dns if d != "__MACOSX" and (dpath / d) != out_resolved]
        for f in fs:
            p = Path(dp) / f
            if not is_junk_path(p):
                files.append(p)
    return sorted(files, key=lambda p: str(p).lower())


def summarize(kind: str, data: dict[str, Any]) -> str:
    if kind == "pdf":
        sp = sum(p["span_count"] for p in data["pages"])
        dr = sum(p["drawings"]["count"] for p in data["pages"])
        return f"{data['page_count']} page(s), {sp} text spans, {dr} vector paths"
    s = data["summary"]
    return (f"{len(data['layers'])} layers, {s['text']} texts, {s['dimensions']} dims, "
            f"{s['closed_polylines']} closed polylines, {s['inserts']} blocks")


def write_tender_overview(out_dir: Path, root: Path, by_pkg: dict[str, list[dict[str, Any]]],
                          details: dict[tuple, dict[str, Any]], oda_msg: str,
                          master_project_data: dict[str, Any] | None = None,
                          param_sheets: dict[str, list[str]] | None = None) -> None:
    lines: list[str] = [
        "# TENDER OVERVIEW",
        "",
        f"- Scanned Folder: `{root}`",
        f"- Generated At: {datetime.now().isoformat(timespec='seconds')}",
        f"- ODA Status: {oda_msg}",
        "",
    ]

    for pname, plist in by_pkg.items():
        lines.append(f"## Package: {pname}")
        lines.append("")

        lines.append("### Sheets Present and Missing")
        lines.append("")
        for cat_key, cat_title in (
            ("floor_plans", "Floor Plans"),
            ("elevations", "Elevations"),
            ("sections", "Sections"),
            (None, "Other / Uncategorized"),
        ):
            cat_sheets = [s for s in plist if s.get("category") == cat_key]
            if cat_key is None and not cat_sheets:
                continue
            lines.append(f"#### {cat_title}")
            if not cat_sheets:
                lines.append("- None (0 sheets found; both DWG and PDF missing)")
                lines.append("")
                continue
            dwg_present = sum(1 for s in cat_sheets if s.get("dwg"))
            dwg_missing = len(cat_sheets) - dwg_present
            pdf_present = sum(1 for s in cat_sheets if s.get("pdf"))
            pdf_missing = len(cat_sheets) - pdf_present
            lines.append(
                f"- Count: {len(cat_sheets)} sheet(s) | DWG present: {dwg_present}, DWG missing: {dwg_missing} | "
                f"PDF present: {pdf_present}, PDF missing: {pdf_missing}"
            )
            lines.append("")
            lines.append("| Sheet | Title | DWG | PDF | Drawing Numbers | Scale | Views |")
            lines.append("|---|---|---|---|---|---|---|")
            for s in cat_sheets:
                d = details[s["_key"]]
                lines.append(
                    f"| {s.get('sheet_no') or '-'} | {s.get('title_from_file') or '-'} | "
                    f"{'Present (`' + s['dwg'] + '`)' if s.get('dwg') else 'MISSING'} | "
                    f"{'Present (`' + s['pdf'] + '`)' if s.get('pdf') else 'MISSING'} | "
                    f"{', '.join(d['drawing_numbers']) or '-'} | "
                    f"{', '.join(d['scales']) or '-'} | "
                    f"{', '.join(s.get('views') or []) or '-'} |"
                )
            lines.append("")

        lines.append("### DWG Counts")
        lines.append("")
        dwg_rows = [row for s in plist for row in details[s["_key"]]["dwg_rows"]]
        if not dwg_rows:
            lines.append("- No DWG/DXF extracted in this package.")
        else:
            lines.append("| DWG/DXF File | Closed Polylines | Text Items | Dimensions | Layers |")
            lines.append("|---|---:|---:|---:|---:|")
            for row in dwg_rows:
                lines.append(
                    f"| `{row['file']}` | {row['closed_polylines']} | {row['text']} | "
                    f"{row['dimensions']} | {row['layers']} |"
                )
        lines.append("")

        lines.append("### Schedules by Sheet")
        lines.append("")
        lines.append("| Sheet | Schedules |")
        lines.append("|---|---|")
        for s in plist:
            d = details[s["_key"]]
            label = s.get("sheet_no") or s.get("title_from_file") or "-"
            lines.append(f"| {label} ({s.get('title_from_file')}) | {', '.join(d['schedules']) or '-'} |")
        lines.append("")

        lines.append("### Keyword Census per Sheet")
        lines.append("")
        lines.append("| Sheet | " + " | ".join(CENSUS_KEYWORDS) + " |")
        lines.append("|---|" + "|".join("---:" for _ in CENSUS_KEYWORDS) + "|")
        for s in plist:
            d = details[s["_key"]]
            kc = count_keywords(d["texts"])
            label = f"{s.get('sheet_no') or '-'} ({s.get('title_from_file')})"
            lines.append("| " + label + " | " + " | ".join(str(kc[kw]) for kw in CENSUS_KEYWORDS) + " |")
        lines.append("")

    if master_project_data:
        lines.append("## Extracted Building Parameters (Aggregated)")
        lines.append("")
        lines.append("| Parameter | Value | Sheets |")
        lines.append("|---|---|---|")
        ps_map = param_sheets or {}
        for pkey, val in master_project_data.items():
            if isinstance(val, dict):
                val_str = ", ".join(f"{dk}: {dv}" for dk, dv in val.items()) if val else "-"
            elif val is None:
                val_str = "-"
            else:
                val_str = str(val)
            sheets_str = ", ".join(ps_map.get(pkey) or []) or "-"
            lines.append(f"| `{pkey}` | {val_str} | {sheets_str} |")
        lines.append("")

    (out_dir / "TENDER_OVERVIEW.md").write_text("\n".join(lines), encoding="utf-8")


def run_job(job_id: str, root: Path, deep: bool, oda_override: str | None, cleanup: Path | None) -> None:
    job = JOBS[job_id]
    out_dir: Path = job["out_dir"]
    try:
        files = discover(root)
        job["total"] = len(files)
        oda, oda_msg = find_oda(oda_override)
        job["oda"], job["oda_message"] = oda, oda_msg
        manifest: list[dict[str, Any]] = []
        sheets: dict[tuple, dict[str, Any]] = {}
        details: dict[tuple, dict[str, Any]] = {}
        text_path = out_dir / "all_text.jsonl"
        text_count = 0
        with text_path.open("w", encoding="utf-8") as tf:
            for idx, path in enumerate(files):
                rel = path.relative_to(root)
                ext = path.suffix.lower()
                kind = {".pdf": "pdf", ".dwg": "dwg", ".dxf": "dwg"}.get(ext, "other")
                cls = classify(rel, root.name)
                rec: dict[str, Any] = {"index": idx, "path": str(rel).replace("\\", "/"), "kind": kind,
                                       "size_kb": round(path.stat().st_size / 1024, 1), "status": "skipped",
                                       "summary": "", "error": None, "seconds": 0.0, **cls}
                job["current"] = rec["path"]
                t0 = time.time()
                data, texts = None, []
                if kind != "other":
                    try:
                        if ext == ".pdf":
                            data, texts = extract_pdf(path, deep)
                        elif ext == ".dxf":
                            data, texts = extract_dxf(path, deep)
                        else:
                            if not oda:
                                raise RuntimeError(oda_msg)
                            with tempfile.TemporaryDirectory() as tmp:
                                dxf = dwg_to_dxf(path, Path(tmp), oda)
                                data, texts = extract_dxf(dxf, deep)
                        rec["status"], rec["summary"] = "ok", summarize(kind, data)
                    except Exception as exc:
                        rec["status"], rec["error"] = "error", f"{type(exc).__name__}: {exc}"
                        job["errors"] += 1
                rec["seconds"] = round(time.time() - t0, 2)
                if data is not None:
                    jp = out_dir / "files" / (rec["path"] + ".json")
                    jp.parent.mkdir(parents=True, exist_ok=True)
                    jp.write_text(json.dumps({"file": rec["path"], "kind": kind, "classification": cls,
                                              "deep": deep, "extracted_at": datetime.now().isoformat(timespec="seconds"),
                                              "data": data}, ensure_ascii=False, indent=1), encoding="utf-8")
                    rec["json"] = str(jp.relative_to(out_dir)).replace("\\", "/")
                    for t in texts:
                        tf.write(json.dumps({"file": rec["path"], **t}, ensure_ascii=False) + "\n")
                    text_count += len(texts)
                    job["texts"] = text_count
                manifest.append(rec)
                if kind != "other":
                    key = (cls["package_no"], cls["package"], cls["category"], cls["pair_key"])
                    sh = sheets.setdefault(key, {"package_no": cls["package_no"], "package": cls["package"],
                                                 "category": cls["category"], "sheet_no": cls["sheet_no"],
                                                 "title_from_file": path.stem, "dwg": None, "pdf": None, "views": []})
                    d = details.setdefault(key, {"texts": [], "drawing_numbers": [], "scales": [],
                                                 "schedules": [], "dwg_rows": [], "cad_data": None, "pdf_data": None})
                    sh["dwg" if kind == "dwg" else "pdf"] = rec["path"]
                    d["texts"].extend(texts)
                    for v in extract_views(texts):
                        if v.lower() not in {x.lower() for x in sh["views"]}:
                            sh["views"].append(v)
                    for sc in extract_schedules(texts):
                        if sc.lower() not in {x.lower() for x in d["schedules"]}:
                            d["schedules"].append(sc)
                    blob = "\n".join(clean(t.get("text", "")) for t in texts)
                    for dn in _DRAWNO.findall(blob):
                        if dn not in d["drawing_numbers"]:
                            d["drawing_numbers"].append(dn)
                    for scl in (re.sub(r"\s", "", s) for s in _SCALE.findall(blob)):
                        if scl not in d["scales"]:
                            d["scales"].append(scl)
                    if kind == "pdf" and data:
                        sh["pdf_hints"] = data["hints"]
                        d["pdf_data"] = data
                    if kind == "dwg" and data:
                        sh["dwg_summary"] = data["summary"]
                        d["cad_data"] = data
                        sm = data["summary"]
                        d["dwg_rows"].append({
                            "file": rec["path"],
                            "closed_polylines": sm["closed_polylines"],
                            "text": sm["text"],
                            "dimensions": sm["dimensions"],
                            "layers": len(data["layers"]),
                        })
                job["done"] = idx + 1
        for key, sh in sheets.items():
            sh["status"] = "paired" if sh["dwg"] and sh["pdf"] else ("dwg_only" if sh["dwg"] else "pdf_only")
            sh["_key"] = key
        by_pkg: dict[str, list[dict[str, Any]]] = {}
        for sh in sheets.values():
            by_pkg.setdefault(pkg_label(sh["package_no"], sh["package"]), []).append(sh)

        sheet_extractions: list[dict[str, Any]] = []
        for key, sh in sheets.items():
            d = details[key]
            src_data = d.get("cad_data") or (_pdf_to_cad_like(d["pdf_data"]) if d.get("pdf_data") else None)
            if src_data is None:
                continue
            sheet_label = sh.get("sheet_no") or sh.get("title_from_file") or "unknown"
            sheet_extractions.append({
                "sheet_no": sheet_label,
                "category": sh.get("category"),
                "params": extract_sheet_parameters(src_data, sh.get("category")),
            })
        master_project_data, param_sheets = aggregate_master_project_data(sheet_extractions)
        (out_dir / "master_project_data.json").write_text(
            json.dumps(master_project_data, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        write_tender_overview(out_dir, root, by_pkg, details, oda_msg,
                              master_project_data=master_project_data, param_sheets=param_sheets)

        for sh in sheets.values():
            sh.pop("_key", None)

        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
        (out_dir / "catalog.json").write_text(json.dumps(by_pkg, indent=1, ensure_ascii=False), encoding="utf-8")

        with (out_dir / "full_dump.json").open("w", encoding="utf-8") as ff:
            ff.write('{\n  "manifest": ')
            ff.write(json.dumps(manifest, indent=1, ensure_ascii=False))
            ff.write(',\n  "catalog": ')
            ff.write(json.dumps(by_pkg, indent=1, ensure_ascii=False))
            ff.write(',\n  "files": [\n')
            first_file = True
            for rec in manifest:
                if rec.get("json"):
                    if not first_file:
                        ff.write(",\n")
                    ff.write((out_dir / rec["json"]).read_text(encoding="utf-8"))
                    first_file = False
            ff.write("\n  ]\n}\n")

        job["manifest"], job["state"] = manifest, "done"
    except Exception as exc:
        job["state"], job["fatal"] = "failed", f"{type(exc).__name__}: {exc}"
    finally:
        job["finished"] = datetime.now().isoformat(timespec="seconds")
        if cleanup:
            shutil.rmtree(cleanup, ignore_errors=True)


def new_job(root: Path, deep: bool, oda: str | None, cleanup: Path | None = None) -> str:
    job_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]
    out_dir = OUT_ROOT / f"{job_id}_{re.sub(r'[^A-Za-z0-9._-]+', '_', root.name)[:40]}"
    out_dir.mkdir(parents=True, exist_ok=True)
    JOBS[job_id] = {"id": job_id, "state": "running", "root": str(root), "out_dir": out_dir, "deep": deep,
                    "total": 0, "done": 0, "errors": 0, "texts": 0, "current": "", "manifest": [],
                    "oda": None, "oda_message": ""}
    threading.Thread(target=run_job, args=(job_id, root, deep, oda, cleanup), daemon=True).start()
    return job_id


# ----------------------------------------------------------------------------
# API
# ----------------------------------------------------------------------------
def trim(obj: Any, limit: int, q: str) -> Any:
    """Shrink big lists for display; optional text filter."""
    if isinstance(obj, dict):
        return {k: trim(v, limit, q) for k, v in obj.items()}
    if isinstance(obj, list):
        items = obj
        if q and items and isinstance(items[0], (dict, str)):
            items = [i for i in items if q in json.dumps(i, ensure_ascii=False).lower()]
        shown = [trim(i, limit, q) for i in items[:limit]]
        if len(items) > limit:
            shown.append({"_note": f"{len(items) - limit} more items not shown ({len(items)} total). Use the filter or download the JSON."})
        elif q and len(items) != len(obj):
            shown.append({"_note": f"filter kept {len(items)} of {len(obj)} items"})
        return shown
    return obj


def get_job(job_id: str) -> dict[str, Any]:
    if job_id not in JOBS:
        raise HTTPException(404, "Unknown job")
    return JOBS[job_id]


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(HTML)


@app.post("/api/scan_path")
async def scan_path(request: Request) -> dict[str, Any]:
    body = await request.json()
    raw_path = str(body.get("path", "")).strip().strip('"')
    if not raw_path:
        raise HTTPException(400, "Enter a folder path first.")
    root = Path(raw_path)
    if not root.is_dir():
        raise HTTPException(400, f"Folder not found: {root}")
    return {"job": new_job(root, bool(body.get("deep")), body.get("oda_path") or None)}


@app.post("/api/scan_upload")
async def scan_upload(request: Request) -> dict[str, Any]:
    form = await request.form(max_files=20000, max_fields=20000)
    files, paths = form.getlist("files"), form.getlist("paths")
    if not files or len(files) != len(paths):
        raise HTTPException(400, "No files received.")
    tmp = Path(tempfile.mkdtemp(prefix="folder_upload_"))
    top = None
    for up, rel in zip(files, paths):
        relp = Path(str(rel).replace("\\", "/"))
        if (not relp.parts or relp.is_absolute() or relp.drive
                or any(part in ("..", "") for part in relp.parts) or is_junk_path(relp)):
            await up.close()
            continue
        top = top or relp.parts[0]
        dest = tmp / relp
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            with dest.open("wb") as fh:
                shutil.copyfileobj(up.file, fh)
        finally:
            await up.close()
    root = tmp / top if top else tmp
    return {"job": new_job(root, form.get("deep") == "1", form.get("oda_path") or None, cleanup=tmp)}


@app.get("/api/status/{job_id}")
def status(job_id: str) -> dict[str, Any]:
    j = get_job(job_id)
    return {k: j.get(k) for k in ("id", "state", "root", "total", "done", "errors", "texts", "current", "oda", "oda_message", "fatal", "finished")} | {
        "out_dir": str(j["out_dir"]), "manifest": j["manifest"] if j["state"] != "running" else []}


@app.get("/api/file/{job_id}")
def file_json(job_id: str, i: int, q: str = "", limit: int = 200) -> Any:
    j = get_job(job_id)
    rec = next((m for m in j["manifest"] if m["index"] == i), None)
    if not rec or not rec.get("json"):
        raise HTTPException(404, "No JSON for this file" + (f" ({rec['error']})" if rec and rec.get("error") else ""))
    data = json.loads((j["out_dir"] / rec["json"]).read_text(encoding="utf-8"))
    return trim(data, max(10, min(limit, 5000)), q.strip().lower())


@app.get("/api/file_raw/{job_id}")
def file_json_raw(job_id: str, i: int) -> FileResponse:
    j = get_job(job_id)
    rec = next((m for m in j["manifest"] if m["index"] == i), None)
    if not rec or not rec.get("json"):
        raise HTTPException(404, "No JSON for this file")
    p = j["out_dir"] / rec["json"]
    if not p.is_file():
        raise HTTPException(404, "File JSON not found")
    return FileResponse(p, filename=p.name, media_type="application/json")


@app.get("/api/search/{job_id}")
def search(job_id: str, q: str, limit: int = 300) -> dict[str, Any]:
    j = get_job(job_id)
    ql, hits, total = q.strip().lower(), [], 0
    p = j["out_dir"] / "all_text.jsonl"
    if ql and p.is_file():
        with p.open(encoding="utf-8") as fh:
            for line in fh:
                if ql in line.lower():
                    total += 1
                    if len(hits) < limit:
                        hits.append(json.loads(line))
    return {"total": total, "hits": hits}


@app.get("/api/download/{job_id}/{name}")
def download(job_id: str, name: str) -> FileResponse:
    if name not in ("manifest.json", "catalog.json", "all_text.jsonl", "full_dump.json", "TENDER_OVERVIEW.md", "master_project_data.json"):
        raise HTTPException(404)
    p = get_job(job_id)["out_dir"] / name
    if not p.is_file():
        raise HTTPException(404, "Not ready yet")
    mtype = "text/markdown" if name.endswith(".md") else "application/json"
    return FileResponse(p, filename=name, media_type=mtype)


HTML = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><title>Folder Extraction Sandbox</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#f6f7f9;--card:#fff;--bd:#d7dce3;--tx:#1c2430;--mu:#5b6574;--ac:#1d4ed8}
*{box-sizing:border-box}body{margin:0;padding:18px;font:14px system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--tx)}
.wrap{max-width:1250px;margin:0 auto}.card{background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:16px;margin-bottom:12px}
h1{font-size:20px;margin:0 0 4px}.sub{color:var(--mu);margin:0 0 12px;font-size:13px}
input[type=text],input[type=search]{padding:8px 10px;border:1px solid var(--bd);border-radius:6px;font-size:13px;width:100%}
button{background:var(--ac);color:#fff;border:0;border-radius:6px;padding:8px 14px;font-weight:600;cursor:pointer;font-size:13px}
button.s{background:#eef2f7;color:var(--tx);border:1px solid var(--bd)}button:disabled{opacity:.55;cursor:wait}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px}.grow{flex:1;min-width:260px}
.bar{height:10px;background:#e5e9f0;border-radius:6px;overflow:hidden}.bar>div{height:100%;background:var(--ac);width:0}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;margin:10px 0}
.stat{background:#f8fafc;border:1px solid var(--bd);border-radius:6px;padding:8px 10px}.k{font-size:11px;text-transform:uppercase;color:var(--mu)}.v{font-size:18px;font-weight:700}
table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{padding:6px 8px;border-bottom:1px solid #eef0f4;text-align:left;vertical-align:top}
tr.f{cursor:pointer}tr.f:hover{background:#f1f5fb}tr.sel{background:#e8f0fe}tr.g td{background:#f3f4f7;font-weight:700}
.tag{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11px;font-weight:700}.pdf{background:#fee2e2;color:#991b1b}.dwg{background:#dbeafe;color:#1e40af}.other{background:#eee;color:#555}
.ok{color:#15803d}.error{color:#b91c1c}.skipped{color:#888}
pre{margin:0;padding:12px;background:#0f172a;color:#e2e8f0;border-radius:6px;overflow:auto;max-height:62vh;font:12px/1.45 ui-monospace,Consolas,monospace}
.cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px}@media(max-width:1000px){.cols{grid-template-columns:1fr}}
.hit{font-size:12px;padding:4px 0;border-bottom:1px solid #eef0f4}.hit b{color:var(--ac)}
</style></head><body><div class="wrap">
<div class="card"><h1>Folder Extraction Sandbox</h1>
<p class="sub">Give it a tender folder. It walks every sub-folder and dumps everything it can read from every PDF, DWG and DXF into JSON. All work stays on this computer.</p>
<label><b>Option 1: folder path on this computer</b></label>
<div class="row"><input class="grow" id="path" type="text" placeholder="D:\Sangath Intenship\Project 1\2026.10.30 TENDER"><button id="go1">Scan folder</button></div>
<label style="display:block;margin-top:12px"><b>Option 2: pick a folder in the browser</b></label>
<div class="row"><input id="pick" type="file" webkitdirectory multiple><button id="go2">Upload and scan</button></div>
<div class="row"><label><input type="checkbox" id="deep"> Deep mode (every line, every vertex, every vector path: large files)</label>
<input class="grow" id="oda" type="text" placeholder="Optional: full path to ODAFileConverter.exe or .lnk shortcut"></div>
<div class="row"><div class="grow bar"><div id="prog"></div></div><span id="msg" class="sub">Ready.</span></div>
<div id="odamsg" class="sub" style="margin:6px 0 0"></div></div>
<div id="stats" class="stats"></div>
<div class="card" id="dl" style="display:none"><div class="row" style="margin:0"><b>Saved to:</b> <code id="outdir"></code>
<a id="a5" download="TENDER_OVERVIEW.md"><button>TENDER_OVERVIEW.md</button></a>
<a id="a6" download="master_project_data.json"><button>master_project_data.json</button></a>
<a id="a4" download="full_dump.json"><button class="s">full_dump.json</button></a>
<a id="a1" download="manifest.json"><button class="s">manifest.json</button></a>
<a id="a2" download="catalog.json"><button class="s">catalog.json</button></a>
<a id="a3" download="all_text.jsonl"><button class="s">all_text.jsonl</button></a></div></div>
<div class="card" id="mastercard" style="display:none"><div class="row" style="margin:0 0 8px;justify-content:space-between"><div><b>Master Output (<code>master_project_data.json</code>)</b> <span class="sub">Strict schema ready to copy</span></div><button id="copymaster" type="button">Copy Master JSON</button></div><pre id="masterout" style="max-height:42vh">{}</pre></div>
<div class="cols"><div class="card"><div class="row" style="margin-top:0"><input class="grow" id="q" type="search" placeholder="Search ALL text in ALL files (e.g. WC, STAIR, EXIT, D1, 1500)"><button class="s" id="sb">Search</button></div>
<div id="hits" style="margin-top:8px;max-height:30vh;overflow:auto"></div></div>
<div class="card" style="overflow:auto;max-height:38vh"><b>Catalog</b> <span class="sub">(DWG paired with PDF)</span><pre id="cat" style="max-height:30vh">Nothing yet.</pre></div></div>
<div class="cols"><div class="card" style="overflow:auto;max-height:70vh"><b>Files</b><table id="files"><tbody></tbody></table></div>
<div class="card"><div class="row" style="margin:0 0 8px"><b id="ft">Click a file</b><input class="grow" id="ff" type="search" placeholder="Filter this file's JSON (text, layer, font, ID...)"><a id="dlfile" style="display:none" download><button class="s" type="button">Full File JSON</button></a></div><pre id="out">{}</pre></div></div>
</div><script>
const $=id=>document.getElementById(id);let job=null,timer=null,sel=null;
const esc=s=>String(s??"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
async function start(res){const j=await res.json();if(!res.ok){$("msg").textContent=j.detail||"Failed";return}job=j.job;$("dl").style.display="none";$("mastercard").style.display="none";$("dlfile").style.display="none";$("odamsg").textContent="";poll();clearInterval(timer);timer=setInterval(poll,1000)}
$("go1").onclick=async()=>{$("msg").textContent="Starting...";start(await fetch("/api/scan_path",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({path:$("path").value,deep:$("deep").checked,oda_path:$("oda").value})}))};
$("go2").onclick=async()=>{const fl=[...$("pick").files];if(!fl.length){$("msg").textContent="Pick a folder first.";return}
const fd=new FormData();fl.forEach(f=>{fd.append("files",f,f.name);fd.append("paths",f.webkitRelativePath||f.name)});fd.append("deep",$("deep").checked?"1":"0");fd.append("oda_path",$("oda").value);
$("msg").textContent="Uploading "+fl.length+" files...";start(await fetch("/api/scan_upload",{method:"POST",body:fd}))};
async function poll(){const s=await (await fetch("/api/status/"+job)).json();const pct=s.total?Math.round(100*s.done/s.total):0;$("prog").style.width=pct+"%";
$("msg").textContent=s.state==="running"?`${s.done}/${s.total}  ${s.current}`:(s.state==="failed"?"Failed: "+s.fatal:"Done "+s.finished);
if(s.oda_message){$("odamsg").textContent=s.oda_message}
$("stats").innerHTML=[["Files",s.total],["Done",s.done],["Errors",s.errors],["Text items",s.texts],["ODA",s.oda?"found":"not found"]].map(([k,v])=>`<div class="stat"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div></div>`).join("");
if(s.state!=="running"){clearInterval(timer);if(s.state==="done"){$("dl").style.display="block";$("mastercard").style.display="block";$("outdir").textContent=s.out_dir;["manifest.json","catalog.json","all_text.jsonl","full_dump.json","TENDER_OVERVIEW.md","master_project_data.json"].forEach((n,i)=>$("a"+(i+1)).href=`/api/download/${job}/${n}`);
render(s.manifest);fetch(`/api/download/${job}/master_project_data.json`).then(r=>r.ok?r.text():"").then(t=>{$("masterout").textContent=t||"{}"});fetch(`/api/download/${job}/catalog.json`).then(r=>r.ok?r.text():"").then(t=>$("cat").textContent=t.slice(0,60000)||"")}}}
$("copymaster").onclick=async()=>{await navigator.clipboard.writeText($("masterout").textContent);$("copymaster").textContent="Copied!";setTimeout(()=>$("copymaster").textContent="Copy Master JSON",1500)};
function render(m){let h="",last=null;m.forEach(r=>{const g=r.package_no&&r.package?`${r.package_no} ${r.package}`:(r.package||"(no package folder)");if(g!==last){h+=`<tr class="g"><td colspan="3">${esc(g)}</td></tr>`;last=g}
h+=`<tr class="f" data-i="${r.index}" data-p="${esc(r.path)}"><td><span class="tag ${esc(r.kind)}">${esc(r.kind)}</span> ${esc(r.path.split("/").slice(-1)[0])}<div class="sub">${esc(r.path)}</div></td><td class="${esc(r.status)}">${esc(r.status)}${r.error?`<div class="sub">${esc(r.error)}</div>`:""}</td><td>${esc(r.summary||"")}</td></tr>`});
$("files").querySelector("tbody").innerHTML=h;$("files").querySelectorAll("tr.f").forEach(tr=>tr.onclick=()=>{sel=+tr.dataset.i;document.querySelectorAll("tr.sel").forEach(x=>x.classList.remove("sel"));tr.classList.add("sel");$("ft").textContent=tr.dataset.p;$("dlfile").href=`/api/file_raw/${job}?i=${sel}`;$("dlfile").style.display="inline-block";load()})}
async function load(){if(sel===null)return;const r=await fetch(`/api/file/${job}?i=${sel}&q=${encodeURIComponent($("ff").value)}`);const j=await r.json();$("out").textContent=r.ok?JSON.stringify(j,null,2):(j.detail||"No data")}
$("ff").oninput=()=>{clearTimeout(window._t);window._t=setTimeout(load,250)};
$("sb").onclick=async()=>{if(!job||!$("q").value)return;const j=await (await fetch(`/api/search/${job}?q=${encodeURIComponent($("q").value)}`)).json();
$("hits").innerHTML=`<div class="sub">${j.total} matches (showing ${j.hits.length})</div>`+j.hits.map(h=>`<div class="hit"><b>${esc(h.text)}</b> &nbsp; ${esc(h.file)} &middot; ${h.src==="pdf"?"page "+esc(h.page):"layer "+esc(h.layer)}</div>`).join("")};
$("q").addEventListener("keydown",e=>{if(e.key==="Enter")$("sb").click()});
</script></body></html>"""


if __name__ == "__main__":
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    url = f"http://{HOST}:{PORT}/"
    print(f"Folder Extraction Sandbox running at {url}")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
