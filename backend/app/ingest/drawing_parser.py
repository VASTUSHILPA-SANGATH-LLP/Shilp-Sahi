"""Deterministic DWG/DXF and PDF drawing parser with line reconstruction and bbox tracking."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
from typing import Any

import ezdxf
import fitz

from ..parsers.dxf_parser import find_oda_converter

CANONICAL_PARAMETERS: list[dict[str, str]] = [
    {"key": "parapet_height_m", "label": "Parapet Height", "unit": "m"},
    {"key": "building_height_m", "label": "Building Height", "unit": "m"},
    {"key": "floor_to_floor_height_m", "label": "Floor-to-Floor Height", "unit": "m"},
    {"key": "staircase_width_m", "label": "Staircase Clear Width", "unit": "m"},
    {"key": "corridor_width_m", "label": "Corridor Clear Width", "unit": "m"},
    {"key": "max_travel_distance_m", "label": "Max Travel Distance", "unit": "m"},
    {"key": "exit_count", "label": "Number of Exits", "unit": "count"},
    {"key": "window_min_width_m", "label": "Minimum Window Width", "unit": "m"},
    {"key": "habitable_room_area_sqm", "label": "Min Habitable Room Area", "unit": "sqm"},
    {"key": "wc_count", "label": "Water Closet (WC) Count", "unit": "count"},
    {"key": "wash_basin_count", "label": "Wash Basin Count", "unit": "count"},
]

PAPER_SIZES_PT: list[tuple[str, float, float]] = [
    ("A4", 595.0, 842.0),
    ("A3", 842.0, 1191.0),
    ("A2", 1191.0, 1684.0),
    ("A1", 1684.0, 2384.0),
    ("A0", 2384.0, 3370.0),
]

_ELEV_RE = re.compile(r"([+-]?\d+\.\d{2,3})")
_DIM_PAIR_RE = re.compile(r"(\d{3,4})\s*[xX×]\s*(\d{3,4})")
_FLOOR_NUM_RE = re.compile(r"\b(\d+)(?:st|nd|rd|th)?\s*floor\s*(?:ffl|ufl)?", re.I)


def detect_sheet_size(width_pt: float, height_pt: float) -> str:
    short_s = min(width_pt, height_pt)
    long_s = max(width_pt, height_pt)
    for name, pw, ph in PAPER_SIZES_PT:
        if abs(short_s - pw) <= 35.0 and abs(long_s - ph) <= 35.0:
            return name
    return f"Custom ({round(width_pt)}x{round(height_pt)}pt)"


def reconstruct_pdf_lines(page: fitz.Page) -> list[dict[str, Any]]:
    """Group horizontally adjacent PDF spans on the same baseline into clean reconstructed lines."""
    raw_dict = page.get_text("dict")
    spans: list[dict[str, Any]] = []
    for block in raw_dict.get("blocks", []):
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            for sp in line.get("spans", []):
                txt = re.sub(r"(?<=\d)[\u2009\u00a0\u202f](?=\d)", "", str(sp.get("text") or "")).strip()
                bbox = sp.get("bbox")
                if not txt or not bbox or len(bbox) != 4:
                    continue
                spans.append({"text": txt, "bbox": [float(v) for v in bbox]})

    spans.sort(key=lambda s: (round(s["bbox"][1], 1), s["bbox"][0]))

    reconstructed: list[dict[str, Any]] = []
    for sp in spans:
        x0, y0, x1, y1 = sp["bbox"]
        placed = False
        for grp in reversed(reconstructed[-25:]):
            gx0, gy0, gx1, gy1 = grp["bbox"]
            if abs(y0 - gy0) <= 3.5 and -4.0 <= (x0 - gx1) <= 18.0:
                grp["text"] = f"{grp['text']} {sp['text']}".strip()
                grp["bbox"] = [min(gx0, x0), min(gy0, y0), max(gx1, x1), max(gy1, y1)]
                placed = True
                break
        if not placed:
            reconstructed.append({"text": sp["text"], "bbox": [x0, y0, x1, y1]})
    return reconstructed


def _union_bbox(b1: list[float] | None, b2: list[float] | None) -> list[float] | None:
    if not b1:
        return b2
    if not b2:
        return b1
    return [
        round(min(b1[0], b2[0]), 2),
        round(min(b1[1], b2[1]), 2),
        round(max(b1[2], b2[2]), 2),
        round(max(b1[3], b2[3]), 2),
    ]


def _extract_title_block(lines: list[dict[str, Any]], pw: float, ph: float) -> dict[str, Any]:
    tb_lines = [
        ln for ln in lines if ln["bbox"][0] > pw * 0.55 and ln["bbox"][1] > ph * 0.55
    ]
    joined = "\n".join(ln["text"] for ln in tb_lines)
    drawing_no = ""
    sheet_title = ""
    project_name = ""

    # 1. Explicit colon-delimited labels
    m_dwg = re.search(r"(?:^|\n)\s*(?:drawing\s*no\.?|dwg\.?\s*no\.?)\s*:\s*([A-Za-z0-9.\-_/]+)", joined, re.I)
    if m_dwg and m_dwg.group(1).lower() not in ("title", "project", "scale", "date"):
        drawing_no = m_dwg.group(1).strip()
    if not drawing_no:
        # Prefer hyphenated drawing codes like TA-HB-A2.1 before short sheet codes like A3.1
        for pat in (r"[A-Z]{2,4}(?:-[A-Z0-9]{1,6}){1,3}", r"A\d+(?:\.\d+)?"):
            for ln in tb_lines:
                t = ln["text"].strip()
                if re.fullmatch(pat, t):
                    drawing_no = t
                    break
            if drawing_no:
                break

    m_title = re.search(r"(?:^|\n)\s*(?:sheet\s*title|title)\s*:\s*([^\n]{3,80})", joined, re.I)
    if m_title and not re.match(r"^(drawing|project|scale|date)", m_title.group(1).strip(), re.I):
        sheet_title = m_title.group(1).strip()
    if not sheet_title:
        for ln in tb_lines:
            t = ln["text"].strip()
            if any(k in t.lower() for k in ("floor plan", "elevation", "section", "site plan", "master plan")) and len(t) <= 60:
                sheet_title = t
                break

    m_proj = re.search(r"(?:^|\n)\s*project\s*:\s*([^\n]{3,80})", joined, re.I)
    if m_proj and not re.match(r"^(title|drawing|scale|date|s-\d+)", m_proj.group(1).strip(), re.I):
        project_name = m_proj.group(1).strip()
    if not project_name:
        for ln in tb_lines:
            t = ln["text"].strip()
            if any(k in t.lower() for k in ("township", "tower", "hostel", "apartment", "hospital", "school", "building", "complex")) and len(t) <= 70:
                project_name = t
                break

    all_low = "\n".join(ln["text"] for ln in lines).lower()
    suggested_packs = ["national_nbc_2026"]
    if "gujarat" in all_low or "cgdcr" in all_low:
        suggested_packs.append("state_gujarat_cgdcr")
    if "maharashtra" in all_low or "mumbai" in all_low or "pune" in all_low or "udcpr" in all_low:
        suggested_packs.append("state_maharashtra_udcpr")
    if "madhya pradesh" in all_low or "bhopal" in all_low or "indore" in all_low or "anuppur" in all_low:
        suggested_packs.append("state_mp_bvr")

    return {
        "drawing_no": drawing_no,
        "sheet_title": sheet_title,
        "project_name": project_name,
        "suggested_packs": suggested_packs,
    }


def _parse_pdf_pages(pdf_path: Path) -> dict[str, Any]:
    doc = fitz.open(str(pdf_path))
    try:
        page_count = len(doc)
        first_page = doc[0]
        sheet_size = detect_sheet_size(first_page.rect.width, first_page.rect.height)

        all_lines: list[dict[str, Any]] = []
        parapet_candidates: list[tuple[float, int, list[float], str]] = []
        terrace_candidates: list[tuple[float, int, list[float], str]] = []
        ground_candidates: list[tuple[float, int, list[float], str]] = []
        floor_markers: list[tuple[int, float, int, list[float], str]] = []
        window_widths: list[tuple[float, int, list[float], str]] = []
        corridor_widths: list[tuple[float, int, list[float], str]] = []
        stair_widths: list[tuple[float, int, list[float], str]] = []
        room_areas: list[tuple[float, int, list[float], str]] = []

        title_meta: dict[str, Any] = {
            "drawing_no": "",
            "sheet_title": "",
            "project_name": "",
            "suggested_packs": ["national_nbc_2026"],
        }

        for pno, page in enumerate(doc, start=1):
            pw, ph = page.rect.width, page.rect.height
            lines = reconstruct_pdf_lines(page)
            for ln in lines:
                ln["page_number"] = pno
            all_lines.extend(lines)

            if pno == 1:
                title_meta = _extract_title_block(lines, pw, ph)

            in_window_sched = False
            win_sched_y0 = 0.0
            for idx, ln in enumerate(lines):
                txt = ln["text"]
                low = txt.lower()
                bbox = ln["bbox"]

                # Check adjacent line if level number sits on next/previous line
                m_el = _ELEV_RE.search(txt)
                combined_bbox = bbox
                combined_txt = txt
                if not m_el and idx + 1 < len(lines):
                    nxt = lines[idx + 1]
                    if abs(nxt["bbox"][1] - bbox[1]) <= 16.0 and abs(nxt["bbox"][0] - bbox[0]) <= 140.0:
                        m_nxt = _ELEV_RE.search(nxt["text"])
                        if m_nxt:
                            m_el = m_nxt
                            combined_bbox = _union_bbox(bbox, nxt["bbox"]) or bbox
                            combined_txt = f"{txt} {nxt['text']}"

                if "parapet" in low and ("ufl" in low or "top" in low or m_el):
                    if m_el:
                        parapet_candidates.append((float(m_el.group(1)), pno, combined_bbox, combined_txt))
                elif ("terrace floor" in low or "terracefloor" in low or ("terrace" in low and "ufl" in low)) and m_el:
                    terrace_candidates.append((float(m_el.group(1)), pno, combined_bbox, combined_txt))
                elif ("ground floor" in low or "plinth" in low) and ("ffl" in low or "ufl" in low) and m_el:
                    ground_candidates.append((float(m_el.group(1)), pno, combined_bbox, combined_txt))
                else:
                    m_fl = _FLOOR_NUM_RE.search(low)
                    if m_fl and m_el:
                        floor_markers.append((int(m_fl.group(1)), float(m_el.group(1)), pno, combined_bbox, combined_txt))

                # Corridor / Passage width ("2100 WIDE PASSAGE" or "2000 WIDE" above "PASSAGE")
                m_wide_inline = re.search(r"(\d{3,4})\s*(?:mm)?\s*wide\s*(?:passage|corridor)", low)
                if m_wide_inline:
                    w_raw = float(m_wide_inline.group(1))
                    w_m = round(w_raw / 1000.0, 3) if w_raw >= 300 else round(w_raw, 3)
                    corridor_widths.append((w_m, pno, bbox, f"Passage/Corridor ({txt})"))
                elif re.search(r"\b(\d{3,4})\s*(?:mm)?\s*wide\b", low):
                    for other in lines:
                        if other is ln:
                            continue
                        if ("passage" in other["text"].lower() or "corridor" in other["text"].lower()) and 0 <= (other["bbox"][1] - bbox[1]) <= 20.0 and abs(other["bbox"][0] - bbox[0]) <= 80.0:
                            w_raw = float(re.search(r"\b(\d{3,4})\s*(?:mm)?\s*wide\b", low).group(1))
                            w_m = round(w_raw / 1000.0, 3) if w_raw >= 300 else round(w_raw, 3)
                            u_box = _union_bbox(bbox, other["bbox"]) or bbox
                            corridor_widths.append((w_m, pno, u_box, f"Passage ({txt} {other['text']})"))
                            break

                # Staircase clear width when explicitly annotated
                m_stair_w = re.search(r"(\d{3,4})\s*(?:mm)?\s*wide\s*(?:stair|staircase|flight)", low)
                if m_stair_w:
                    w_raw = float(m_stair_w.group(1))
                    w_m = round(w_raw / 1000.0, 3) if w_raw >= 300 else round(w_raw, 3)
                    stair_widths.append((w_m, pno, bbox, f"Stair ({txt})"))

                # Habitable room dimension pairs near ROOM / BEDROOM / LIVING / HALL / DINING labels
                for dm in _DIM_PAIR_RE.finditer(txt):
                    w1 = float(dm.group(1))
                    w2 = float(dm.group(2))
                    if w1 >= 1500 and w2 >= 1500:
                        nearby_texts = [
                            other["text"].lower()
                            for other in lines
                            if abs(other["bbox"][1] - bbox[1]) <= 55.0 and abs(other["bbox"][0] - bbox[0]) <= 120.0
                        ]
                        near_blob = " ".join(nearby_texts)
                        if any(k in near_blob for k in ("room", "bedroom", "living", "hall", "dining", "hostel")) and not any(
                            ex in near_blob for ex in ("toilet", "wc", "bath", "balcony", "shaft", "lobby", "schedule", "entrance")
                        ):
                            area_sqm = round((w1 / 1000.0) * (w2 / 1000.0), 2)
                            room_areas.append((area_sqm, pno, bbox, f"Habitable Room ({dm.group(0)})"))

                if "window schedule" in low:
                    in_window_sched = True
                    win_sched_y0 = bbox[1]
                elif "door schedule" in low or "shaft schedule" in low or "curtain wall schedule" in low:
                    in_window_sched = False
                elif in_window_sched and bbox[1] > win_sched_y0 + 220.0:
                    in_window_sched = False

                if in_window_sched:
                    m_win_row = re.match(r"^(W\d+[A-Za-z]?)\s+(\d{3,4})\b", txt, re.I)
                    if m_win_row:
                        w_raw = float(m_win_row.group(2))
                        w_m = round(w_raw / 1000.0, 3) if w_raw >= 300 else round(w_raw, 3)
                        window_widths.append((w_m, pno, bbox, f"Window Schedule {m_win_row.group(1)} ({m_win_row.group(2)} mm)"))
                    else:
                        for dm in _DIM_PAIR_RE.finditer(txt):
                            w_raw = float(dm.group(1))
                            w_m = round(w_raw / 1000.0, 3) if w_raw >= 300 else round(w_raw, 3)
                            window_widths.append((w_m, pno, bbox, f"Window Schedule ({dm.group(0)})"))
                elif "window" in low and _DIM_PAIR_RE.search(txt):
                    for dm in _DIM_PAIR_RE.finditer(txt):
                        w_raw = float(dm.group(1))
                        w_m = round(w_raw / 1000.0, 3) if w_raw >= 300 else round(w_raw, 3)
                        window_widths.append((w_m, pno, bbox, f"Window ({dm.group(0)})"))

        params: dict[str, dict[str, Any]] = {}

        if parapet_candidates and terrace_candidates:
            p_val, p_pg, p_box, p_lbl = parapet_candidates[0]
            t_val, t_pg, t_box, t_lbl = terrace_candidates[0]
            parapet_h = round(p_val - t_val, 3)
            box = _union_bbox(p_box, t_box) if p_pg == t_pg else p_box
            params["parapet_height_m"] = {
                "value": parapet_h,
                "unit": "m",
                "source": "PDF Level",
                "page_number": p_pg,
                "bbox": box,
                "location_label": f"Parapet Top UFL ({p_val:+.3f}) / Terrace Floor UFL ({t_val:+.3f})",
            }

        if terrace_candidates:
            t_val, t_pg, t_box, t_lbl = terrace_candidates[0]
            if ground_candidates:
                g_val, g_pg, g_box, _ = ground_candidates[0]
                src_tag = "PDF Level"
                loc_lbl = f"Terrace Floor UFL ({t_val:+.3f}) / Ground Floor FFL ({g_val:+.3f})"
            else:
                g_val = 0.0
                src_tag = "Inferred"
                loc_lbl = f"Terrace Floor UFL ({t_val:+.3f}) / Ground FFL (0.000 inferred)"
            params["building_height_m"] = {
                "value": round(t_val - g_val, 3),
                "unit": "m",
                "source": src_tag,
                "page_number": t_pg,
                "bbox": t_box,
                "location_label": loc_lbl,
            }

        if len(floor_markers) >= 2:
            floor_markers.sort(key=lambda x: x[0])
            diffs: list[tuple[float, int, list[float], str]] = []
            for i in range(len(floor_markers) - 1):
                f1, v1, p1, b1, _ = floor_markers[i]
                f2, v2, p2, b2, _ = floor_markers[i + 1]
                if f2 > f1:
                    step_h = round((v2 - v1) / (f2 - f1), 3)
                    if 1.8 <= step_h <= 6.5:
                        u_box = _union_bbox(b1, b2) if p1 == p2 else b1
                        diffs.append((step_h, p1, u_box, f"Floor {f1} ({v1:+.3f}) to Floor {f2} ({v2:+.3f})"))
            if diffs:
                val, pg, box, lbl = diffs[0]
                params["floor_to_floor_height_m"] = {
                    "value": val,
                    "unit": "m",
                    "source": "PDF Level",
                    "page_number": pg,
                    "bbox": box,
                    "location_label": lbl,
                }

        if window_widths:
            min_w = min(window_widths, key=lambda x: x[0])
            params["window_min_width_m"] = {
                "value": min_w[0],
                "unit": "m",
                "source": "PDF Schedule",
                "page_number": min_w[1],
                "bbox": min_w[2],
                "location_label": min_w[3],
            }

        if corridor_widths:
            min_c = min(corridor_widths, key=lambda x: x[0])
            params["corridor_width_m"] = {
                "value": min_c[0],
                "unit": "m",
                "source": "PDF Plan",
                "page_number": min_c[1],
                "bbox": min_c[2],
                "location_label": min_c[3],
            }

        if stair_widths:
            min_s = min(stair_widths, key=lambda x: x[0])
            params["staircase_width_m"] = {
                "value": min_s[0],
                "unit": "m",
                "source": "PDF Plan",
                "page_number": min_s[1],
                "bbox": min_s[2],
                "location_label": min_s[3],
            }

        if room_areas:
            min_r = min(room_areas, key=lambda x: x[0])
            params["habitable_room_area_sqm"] = {
                "value": min_r[0],
                "unit": "sqm",
                "source": "PDF Plan",
                "page_number": min_r[1],
                "bbox": min_r[2],
                "location_label": min_r[3],
            }

        return {
            "page_count": page_count,
            "sheet_size": sheet_size,
            "title_meta": title_meta,
            "lines": all_lines,
            "params": params,
        }
    finally:
        doc.close()


def _parse_dxf_file(dxf_path: Path) -> dict[str, Any]:
    doc = ezdxf.readfile(str(dxf_path))
    texts: list[tuple[str, str]] = []
    for ent in doc.modelspace():
        dxftype = ent.dxftype()
        layer = str(ent.dxf.layer or "0")
        if dxftype == "TEXT":
            txt = (ent.dxf.text or "").strip()
            if txt:
                texts.append((layer, txt))
        elif dxftype == "MTEXT":
            txt = re.sub(r"\\[A-Za-z][^;]*;", " ", ent.text or "").replace("{", "").replace("}", "").strip()
            if txt:
                texts.append((layer, txt))
        elif dxftype == "INSERT":
            for att in getattr(ent, "attribs", []):
                txt = (att.dxf.text or "").strip()
                if txt:
                    texts.append((layer, txt))

    parapet_vals: list[float] = []
    terrace_vals: list[float] = []
    floor_vals: list[tuple[int, float]] = []
    for layer, txt in texts:
        low = txt.lower()
        m_el = _ELEV_RE.search(txt)
        if not m_el:
            continue
        val = float(m_el.group(1))
        if "parapet" in low:
            parapet_vals.append(val)
        elif "terrace" in low:
            terrace_vals.append(val)
        else:
            mf = _FLOOR_NUM_RE.search(low)
            if mf:
                floor_vals.append((int(mf.group(1)), val))

    params: dict[str, dict[str, Any]] = {}
    if parapet_vals and terrace_vals:
        params["parapet_height_m"] = {
            "value": round(parapet_vals[0] - terrace_vals[0], 3),
            "unit": "m",
            "source": "DWG Layer",
            "page_number": 1,
            "bbox": None,
            "location_label": f"Parapet ({parapet_vals[0]:+.3f}) / Terrace ({terrace_vals[0]:+.3f})",
        }
    if len(floor_vals) >= 2:
        floor_vals.sort(key=lambda x: x[0])
        f1, v1 = floor_vals[0]
        f2, v2 = floor_vals[1]
        if f2 > f1:
            params["floor_to_floor_height_m"] = {
                "value": round((v2 - v1) / (f2 - f1), 3),
                "unit": "m",
                "source": "DWG Layer",
                "page_number": 1,
                "bbox": None,
                "location_label": f"Floor {f1} ({v1:+.3f}) to Floor {f2} ({v2:+.3f})",
            }
    return {"params": params, "texts": texts}


def _render_dxf_to_reference_pdf(dxf_path: Path, out_pdf: Path) -> None:
    """Render DXF modelspace linework and text onto a clean A3 landscape reference PDF via PyMuPDF."""
    doc = ezdxf.readfile(str(dxf_path))
    msp = doc.modelspace()
    pts: list[tuple[float, float]] = []
    lines: list[tuple[tuple[float, float], tuple[float, float]]] = []
    texts: list[tuple[float, float, str]] = []

    for ent in msp:
        t = ent.dxftype()
        if t == "LINE":
            p1 = (float(ent.dxf.start.x), float(ent.dxf.start.y))
            p2 = (float(ent.dxf.end.x), float(ent.dxf.end.y))
            pts.extend([p1, p2])
            lines.append((p1, p2))
        elif t == "LWPOLYLINE":
            p_list = [(float(p[0]), float(p[1])) for p in ent.get_points("xy")]
            pts.extend(p_list)
            for i in range(len(p_list) - 1):
                lines.append((p_list[i], p_list[i + 1]))
            if ent.closed and len(p_list) >= 3:
                lines.append((p_list[-1], p_list[0]))
        elif t == "TEXT":
            pt = (float(ent.dxf.insert.x), float(ent.dxf.insert.y))
            pts.append(pt)
            texts.append((pt[0], pt[1], (ent.dxf.text or "").strip()))

    pdf_doc = fitz.open()
    pw, ph = 1191.0, 842.0  # A3 landscape
    page = pdf_doc.new_page(width=pw, height=ph)

    if pts:
        min_x = min(p[0] for p in pts)
        max_x = max(p[0] for p in pts)
        min_y = min(p[1] for p in pts)
        max_y = max(p[1] for p in pts)
        span_x = max(max_x - min_x, 1.0)
        span_y = max(max_y - min_y, 1.0)
        margin = 60.0
        scale = min((pw - 2 * margin) / span_x, (ph - 2 * margin) / span_y)

        def _tx(x: float, y: float) -> fitz.Point:
            px = margin + (x - min_x) * scale
            py = ph - margin - (y - min_y) * scale
            return fitz.Point(px, py)

        for p1, p2 in lines:
            page.draw_line(_tx(*p1), _tx(*p2), color=(0.25, 0.25, 0.25), width=0.6)
        for tx, ty, txt in texts:
            if txt:
                page.insert_text(_tx(tx, ty), txt, fontsize=8, color=(0.1, 0.1, 0.1))
    else:
        page.insert_text((60, 80), f"Reference sheet from {dxf_path.name}", fontsize=12)

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf_doc.save(str(out_pdf))
    pdf_doc.close()


def parse_drawing_upload(
    staging_dir: Path,
    pdf_bytes: bytes | None,
    pdf_filename: str | None,
    dwg_bytes: bytes | None,
    dwg_filename: str | None,
    oda_converter_path: str | None = None,
) -> dict[str, Any]:
    """Parse uploaded PDF, DWG/DXF, or both, returning merged parameters + PDF bounding boxes."""
    staging_dir.mkdir(parents=True, exist_ok=True)
    working_pdf_path: Path | None = None
    pdf_result: dict[str, Any] | None = None
    dxf_result: dict[str, Any] | None = None
    oda_status = "not_needed"

    if pdf_bytes and pdf_filename:
        working_pdf_path = staging_dir / Path(pdf_filename).name
        working_pdf_path.write_bytes(pdf_bytes)
        pdf_result = _parse_pdf_pages(working_pdf_path)

    if dwg_bytes and dwg_filename:
        cad_path = staging_dir / Path(dwg_filename).name
        cad_path.write_bytes(dwg_bytes)
        ext = cad_path.suffix.lower()
        dxf_path: Path | None = None

        if ext == ".dxf":
            dxf_path = cad_path
            oda_status = "native_dxf"
        elif ext == ".dwg":
            exe = find_oda_converter(oda_converter_path)
            if not exe:
                oda_status = "not_configured"
            else:
                dxf_dir = staging_dir / "dxf"
                dxf_dir.mkdir(parents=True, exist_ok=True)
                cmd = [exe, str(staging_dir), str(dxf_dir), "ACAD2018", "DXF", "0", "1"]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
                converted = list(dxf_dir.glob("*.dxf"))
                if proc.returncode == 0 and converted:
                    dxf_path = converted[0]
                    oda_status = "converted"
                else:
                    oda_status = "conversion_failed"

        if dxf_path and dxf_path.is_file():
            dxf_result = _parse_dxf_file(dxf_path)
            if working_pdf_path is None:
                working_pdf_path = staging_dir / "reference_from_dxf.pdf"
                _render_dxf_to_reference_pdf(dxf_path, working_pdf_path)
                pdf_result = _parse_pdf_pages(working_pdf_path)

    merged_params: dict[str, dict[str, Any]] = {}
    pdf_params = pdf_result["params"] if pdf_result else {}
    dxf_params = dxf_result["params"] if dxf_result else {}

    for pdef in CANONICAL_PARAMETERS:
        key = pdef["key"]
        if key in dxf_params and key in pdf_params:
            merged = dict(dxf_params[key])
            merged["bbox"] = pdf_params[key].get("bbox")
            merged["page_number"] = pdf_params[key].get("page_number", 1)
            merged["location_label"] = pdf_params[key].get("location_label") or merged.get("location_label", "")
            merged_params[key] = merged
        elif key in pdf_params:
            merged_params[key] = dict(pdf_params[key])
        elif key in dxf_params:
            merged_params[key] = dict(dxf_params[key])
        else:
            merged_params[key] = {
                "value": None,
                "unit": pdef["unit"],
                "source": "Not on Sheet",
                "page_number": 1,
                "bbox": None,
                "location_label": "",
            }
        merged_params[key]["label"] = pdef["label"]
        merged_params[key]["unit"] = merged_params[key].get("unit") or pdef["unit"]

    title_meta = pdf_result["title_meta"] if pdf_result else {
        "drawing_no": "",
        "sheet_title": "",
        "project_name": "",
        "suggested_packs": ["national_nbc_2026"],
    }
    fallback_name = (pdf_filename or dwg_filename or "Untitled Drawing").rsplit(".", 1)[0]

    return {
        "project_name": title_meta.get("project_name") or fallback_name,
        "drawing_no": title_meta.get("drawing_no") or "",
        "sheet_title": title_meta.get("sheet_title") or "",
        "suggested_packs": title_meta.get("suggested_packs") or ["national_nbc_2026"],
        "page_count": pdf_result["page_count"] if pdf_result else 1,
        "sheet_size": pdf_result["sheet_size"] if pdf_result else "A3",
        "oda_status": oda_status,
        "working_pdf_path": str(working_pdf_path) if working_pdf_path else "",
        "parameters": merged_params,
    }
