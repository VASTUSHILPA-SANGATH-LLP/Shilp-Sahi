"""Vision-Language Model (Gemini 1.5 Flash) drawing parser with Structured JSON outputs and bbox mapping."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any

import ezdxf
import fitz
import httpx

from ..db.database import db_session
from ..parsers.dxf_parser import find_oda_converter

DEFAULT_GEMINI_MODEL = "models/gemini-1.5-flash"

CANONICAL_PARAMETERS: list[dict[str, str]] = [
    {"key": "parapet_height_m", "label": "Parapet Height", "unit": "m"},
    {"key": "building_height_m", "label": "Building Height", "unit": "m"},
    {"key": "floor_to_floor_height_m", "label": "Floor-to-Floor Height", "unit": "m"},
    {"key": "staircase_width_m", "label": "Staircase Clear Width", "unit": "m"},
    {"key": "corridor_width_m", "label": "Corridor Clear Width", "unit": "m"},
    {"key": "max_travel_distance_m", "label": "Max Travel Distance", "unit": "m"},
    {"key": "exit_count", "label": "Number of Exits", "unit": "count"},
    {"key": "door_min_width_m", "label": "Minimum Door Clear Width", "unit": "m"},
    {"key": "window_min_width_m", "label": "Minimum Window Width", "unit": "m"},
    {"key": "habitable_room_area_sqm", "label": "Min Habitable Room Area", "unit": "sqm"},
    {"key": "access_road_width_m", "label": "Min Access Road Width", "unit": "m"},
    {"key": "buffer_setback_m", "label": "Perimeter Buffer / Setback", "unit": "m"},
    {"key": "parking_ecs_total", "label": "Total Parking Provided", "unit": "count"},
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

_PARAM_ENTRY_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "nullable": True,
    "properties": {
        "value": {"type": "NUMBER", "nullable": True},
        "text_block_id": {"type": "STRING", "nullable": True},
        "bbox": {"type": "ARRAY", "items": {"type": "NUMBER"}, "nullable": True},
        "location_label": {"type": "STRING", "nullable": True},
    },
}

_GEMINI_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "project_name": {"type": "STRING", "nullable": True},
        "drawing_no": {"type": "STRING", "nullable": True},
        "sheet_title": {"type": "STRING", "nullable": True},
        "suggested_packs": {"type": "ARRAY", "items": {"type": "STRING"}},
        "parameters": {
            "type": "OBJECT",
            "properties": {p["key"]: _PARAM_ENTRY_SCHEMA for p in CANONICAL_PARAMETERS},
        },
    },
    "required": ["parameters"],
}


def detect_sheet_size(width_pt: float, height_pt: float) -> str:
    short_s = min(width_pt, height_pt)
    long_s = max(width_pt, height_pt)
    for name, pw, ph in PAPER_SIZES_PT:
        if abs(short_s - pw) <= 35.0 and abs(long_s - ph) <= 35.0:
            return name
    return f"Custom ({round(width_pt)}x{round(height_pt)}pt)"


def _normalize_text(raw: str) -> str:
    txt = re.sub(r"(?<=\d)[\u2009\u00a0\u202f](?=\d)", "", raw or "")
    return re.sub(r"[\u2009\u00a0\u202f\s]+", " ", txt).strip()


def reconstruct_pdf_lines(page: fitz.Page) -> list[dict[str, Any]]:
    """Extract PDF text spans grouped by baseline with exact bounding boxes and IDs."""
    raw_dict = page.get_text("dict")
    spans: list[dict[str, Any]] = []
    for block in raw_dict.get("blocks", []):
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            for sp in line.get("spans", []):
                txt = _normalize_text(str(sp.get("text") or ""))
                bbox = sp.get("bbox")
                if not txt or not bbox or len(bbox) != 4:
                    continue
                x0, y0, x1, y1 = [float(v) for v in bbox]
                h = max(float(sp.get("size") or 0.0), abs(y1 - y0), 2.0)
                spans.append({"text": txt, "bbox": [x0, y0, x1, y1], "h": h})

    spans.sort(key=lambda s: (round(s["bbox"][1], 1), s["bbox"][0]))

    blocks: list[dict[str, Any]] = []
    for sp in spans:
        x0, y0, x1, y1 = sp["bbox"]
        sh = sp["h"]
        placed = False
        for grp in reversed(blocks[-25:]):
            gx0, gy0, gx1, gy1 = grp["bbox"]
            ref_h = max(sh, grp["h"])
            if abs(y0 - gy0) <= 0.5 * ref_h and abs(y1 - gy1) <= 0.5 * ref_h and (-0.4 * ref_h) <= (x0 - gx1) <= (0.8 * ref_h):
                grp["text"] = _normalize_text(f"{grp['text']} {sp['text']}")
                grp["bbox"] = [min(gx0, x0), min(gy0, y0), max(gx1, x1), max(gy1, y1)]
                grp["h"] = ref_h
                placed = True
                break
        if not placed:
            blocks.append({"text": sp["text"], "bbox": [x0, y0, x1, y1], "h": sh})

    for idx, blk in enumerate(blocks, start=1):
        blk["text_block_id"] = f"B-{idx}"
        blk["bbox"] = [round(v, 2) for v in blk["bbox"]]
    return blocks


def _resolve_gemini_config() -> tuple[str, str]:
    """Read Gemini API key and model from environment first, falling back to app_settings."""
    api_key = (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or ""
    ).strip()
    model = (os.environ.get("GEMINI_MODEL") or "").strip()

    if not api_key or not model:
        try:
            with db_session() as conn:
                rows = conn.execute(
                    "SELECT key, value FROM app_settings WHERE key IN ('llm_api_key', 'llm_model', 'llm_provider')"
                ).fetchall()
            cfg = {r["key"]: r["value"] for r in rows}
            if not api_key and cfg.get("llm_api_key"):
                api_key = str(cfg["llm_api_key"]).strip()
            if not model and str(cfg.get("llm_provider", "")).lower() == "gemini" and cfg.get("llm_model"):
                model = str(cfg["llm_model"]).strip()
        except Exception:
            pass

    model_name = model or DEFAULT_GEMINI_MODEL
    if not model_name.startswith("models/"):
        model_name = f"models/{model_name}"
    return api_key, model_name


def _render_page_pixmap_b64(page: fitz.Page) -> str:
    """Render a PDF page to an RGB JPEG base64 image via PyMuPDF get_pixmap()."""
    scale = min(1.8, 1600.0 / max(float(page.rect.width), float(page.rect.height), 1.0))
    scale = max(1.0, scale)
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    return base64.b64encode(pix.tobytes("jpeg", jpg_quality=84)).decode("ascii")


def _build_vision_prompt(page_num: int, text_blocks: list[dict[str, Any]]) -> str:
    param_desc = "\n".join(f"- {p['key']} ({p['label']}, unit: {p['unit']})" for p in CANONICAL_PARAMETERS)
    blocks_dump = "\n".join(
        f"{b['text_block_id']}: {json.dumps(b['text'], ensure_ascii=False)} | bbox={b['bbox']}"
        for b in text_blocks[:350]
    )
    return (
        "You are an expert architectural reviewer. Look at this drawing and the provided text blocks. "
        "Extract the required building parameters. Understand standard architectural shorthand "
        "(e.g., 'WIDTH - 1500' means a 1.5m width). Return a JSON object where each parameter has a "
        "'value' and the exact matching 'text_block_id' or bounding box coordinate so we can highlight it. "
        "If a parameter is not on the sheet, return null.\n\n"
        f"Page: {page_num}\n"
        "Also extract title-block metadata if visible: project_name, drawing_no, sheet_title, and suggested_packs "
        "(from ['national_nbc_2026', 'state_gujarat_cgdcr', 'state_maharashtra_udcpr', 'state_mp_bvr']).\n\n"
        f"Required Parameters:\n{param_desc}\n\n"
        f"Text Blocks (id: text | bbox=[x0, y0, x1, y1]):\n{blocks_dump}"
    )


def _call_gemini_vision(
    api_key: str,
    model_name: str,
    prompt: str,
    image_b64: str,
) -> dict[str, Any]:
    """Call Gemini v1beta generateContent with Vision image + Structured JSON responseSchema."""
    url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": "image/jpeg", "data": image_b64}},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
            "responseSchema": _GEMINI_RESPONSE_SCHEMA,
        },
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()

    raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(raw_text)


def _map_coordinate(
    entry: dict[str, Any],
    blocks_by_id: dict[str, dict[str, Any]],
) -> tuple[list[float] | None, str]:
    """Map AI returned text_block_id or raw bbox directly to PDF [x0, y0, x1, y1] coordinates."""
    loc_label = str(entry.get("location_label") or "").strip()
    block_id = str(entry.get("text_block_id") or "").strip()
    if block_id and block_id in blocks_by_id:
        blk = blocks_by_id[block_id]
        return list(blk["bbox"]), (loc_label or blk["text"])

    raw_bbox = entry.get("bbox")
    if isinstance(raw_bbox, (list, tuple)) and len(raw_bbox) == 4:
        try:
            coords = [round(float(v), 2) for v in raw_bbox]
            return coords, loc_label
        except (TypeError, ValueError):
            pass

    return None, loc_label


def _parse_pdf_pages(pdf_path: Path) -> dict[str, Any]:
    """Extract sheet image + text blocks per page via PyMuPDF and query Gemini Vision."""
    doc = fitz.open(str(pdf_path))
    try:
        page_count = len(doc)
        first_page = doc[0]
        sheet_size = detect_sheet_size(float(first_page.rect.width), float(first_page.rect.height))
        api_key, model_name = _resolve_gemini_config()

        params: dict[str, dict[str, Any]] = {}
        title_meta: dict[str, Any] = {
            "drawing_no": "",
            "sheet_title": "",
            "project_name": "",
            "suggested_packs": ["national_nbc_2026"],
        }
        vlm_status: dict[str, Any] = {
            "used": False,
            "model": model_name,
            "status": "missing_key" if not api_key else "ready",
            "message": "" if api_key else "Gemini API key not found in environment (GEMINI_API_KEY) or Settings.",
        }

        if not api_key:
            return {
                "page_count": page_count,
                "sheet_size": sheet_size,
                "title_meta": title_meta,
                "params": params,
                "vlm_status": vlm_status,
            }

        for pno, page in enumerate(doc, start=1):
            text_blocks = reconstruct_pdf_lines(page)
            blocks_by_id = {b["text_block_id"]: b for b in text_blocks}
            image_b64 = _render_page_pixmap_b64(page)
            prompt = _build_vision_prompt(pno, text_blocks)

            try:
                ai_json = _call_gemini_vision(api_key, model_name, prompt, image_b64)
            except Exception as exc:
                vlm_status = {
                    "used": False,
                    "model": model_name,
                    "status": "error",
                    "message": f"Gemini Vision extraction failed ({type(exc).__name__}: {str(exc)[:140]}).",
                }
                continue

            vlm_status = {
                "used": True,
                "model": model_name,
                "status": "verified",
                "message": f"Extracted via {model_name} Structured Vision JSON.",
            }

            if pno == 1:
                if ai_json.get("project_name"):
                    title_meta["project_name"] = str(ai_json["project_name"]).strip()
                if ai_json.get("drawing_no"):
                    title_meta["drawing_no"] = str(ai_json["drawing_no"]).strip()
                if ai_json.get("sheet_title"):
                    title_meta["sheet_title"] = str(ai_json["sheet_title"]).strip()
                if isinstance(ai_json.get("suggested_packs"), list) and ai_json["suggested_packs"]:
                    packs = [str(pk).strip() for pk in ai_json["suggested_packs"] if pk]
                    if "national_nbc_2026" not in packs:
                        packs.insert(0, "national_nbc_2026")
                    title_meta["suggested_packs"] = packs

            ai_params = ai_json.get("parameters") or {}
            for pdef in CANONICAL_PARAMETERS:
                key = pdef["key"]
                entry = ai_params.get(key)
                if not isinstance(entry, dict):
                    continue
                val = entry.get("value")
                if val is None or val == "":
                    continue
                try:
                    num_val = float(val)
                except (TypeError, ValueError):
                    continue

                mapped_bbox, loc_label = _map_coordinate(entry, blocks_by_id)
                if key not in params or (params[key].get("bbox") is None and mapped_bbox is not None):
                    params[key] = {
                        "value": num_val,
                        "unit": pdef["unit"],
                        "source": "Gemini Vision",
                        "page_number": pno,
                        "bbox": mapped_bbox,
                        "location_label": loc_label or f"Page {pno}",
                    }

        return {
            "page_count": page_count,
            "sheet_size": sheet_size,
            "title_meta": title_meta,
            "params": params,
            "vlm_status": vlm_status,
        }
    finally:
        doc.close()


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
    """Parse uploaded PDF or DWG/DXF using Vision-Language Structured JSON extraction."""
    staging_dir.mkdir(parents=True, exist_ok=True)
    working_pdf_path: Path | None = None
    pdf_result: dict[str, Any] | None = None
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

        if dxf_path and dxf_path.is_file() and working_pdf_path is None:
            working_pdf_path = staging_dir / "reference_from_dxf.pdf"
            _render_dxf_to_reference_pdf(dxf_path, working_pdf_path)
            pdf_result = _parse_pdf_pages(working_pdf_path)

    merged_params: dict[str, dict[str, Any]] = {}
    extracted = pdf_result["params"] if pdf_result else {}

    for pdef in CANONICAL_PARAMETERS:
        key = pdef["key"]
        if key in extracted:
            merged_params[key] = dict(extracted[key])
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
        "vlm_status": pdf_result.get("vlm_status") if pdf_result else None,
        "parameters": merged_params,
    }
