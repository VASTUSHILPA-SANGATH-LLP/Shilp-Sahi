"""Isolated vector-data extraction debug sandbox for PyMuPDF and ezdxf."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import tempfile
from typing import Any

import ezdxf
import fitz
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ..config import DATA_DIR, FRONTEND_DIR
from ..db.database import db_session
from ..parsers.dxf_parser import convert_dwg_to_dxf
from ..parsers.units import ParserError

router = APIRouter(tags=["debug-extraction"])

DEBUG_LOG_PATH = DATA_DIR / "outputs" / "extraction_debug_log.json"


def _get_oda_setting() -> str:
    try:
        with db_session() as conn:
            row = conn.execute(
                "SELECT value FROM app_settings WHERE key = 'oda_converter_path'"
            ).fetchone()
            return str(row["value"]).strip() if row and row["value"] else ""
    except Exception:
        return ""


def _extract_pdf_spans(pdf_bytes: bytes, filename: str) -> dict[str, Any]:
    """Iterate pages with PyMuPDF page.get_text('dict') and extract every text span."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        spans: list[dict[str, Any]] = []
        for page_num, page in enumerate(doc, start=1):
            page_dict = page.get_text("dict")
            for block in page_dict.get("blocks", []):
                if block.get("type", 0) != 0:
                    continue
                for line in block.get("lines", []):
                    for sp in line.get("spans", []):
                        bbox = sp.get("bbox") or [0.0, 0.0, 0.0, 0.0]
                        spans.append(
                            {
                                "page": page_num,
                                "text": sp.get("text", ""),
                                "font": sp.get("font", ""),
                                "size": round(float(sp.get("size") or 0.0), 2),
                                "bbox": [round(float(v), 2) for v in bbox[:4]],
                            }
                        )
        return {
            "filename": filename,
            "page_count": len(doc),
            "span_count": len(spans),
            "spans": spans,
        }
    finally:
        doc.close()


def _extract_cad_entities(cad_bytes: bytes, filename: str, oda_path: str | None = None) -> dict[str, Any]:
    """Convert .dwg via ODA (if needed), open with ezdxf, and extract TEXT/MTEXT/INSERT counts."""
    ext = Path(filename).suffix.lower()
    if ext == ".dwg":
        dxf_bytes = convert_dwg_to_dxf(cad_bytes, filename, oda_path=oda_path)
    elif ext == ".dxf":
        dxf_bytes = cad_bytes
    else:
        raise ParserError(f"Unsupported CAD extension '{ext}'. Upload a .dwg or .dxf file.")

    with tempfile.TemporaryDirectory() as tmp_dir:
        dxf_path = Path(tmp_dir) / "drawing.dxf"
        dxf_path.write_bytes(dxf_bytes)
        doc = ezdxf.readfile(str(dxf_path))

    msp = doc.modelspace()
    text_entities: list[dict[str, Any]] = []
    block_counts: Counter[str] = Counter()

    for ent in msp:
        etype = ent.dxftype()
        if etype == "TEXT":
            ins = getattr(ent.dxf, "insert", None)
            insert_pt = [round(float(ins.x), 3), round(float(ins.y), 3)] if ins is not None else [0.0, 0.0]
            text_entities.append(
                {
                    "text": str(getattr(ent.dxf, "text", "") or ""),
                    "layer": str(getattr(ent.dxf, "layer", "") or ""),
                    "type": "TEXT",
                    "insert_point": insert_pt,
                }
            )
        elif etype == "MTEXT":
            ins = getattr(ent.dxf, "insert", None)
            insert_pt = [round(float(ins.x), 3), round(float(ins.y), 3)] if ins is not None else [0.0, 0.0]
            plain = ent.plain_text() if hasattr(ent, "plain_text") else str(getattr(ent, "text", "") or "")
            text_entities.append(
                {
                    "text": plain,
                    "layer": str(getattr(ent.dxf, "layer", "") or ""),
                    "type": "MTEXT",
                    "insert_point": insert_pt,
                }
            )
        elif etype == "INSERT":
            block_name = str(getattr(ent.dxf, "name", "") or "<unnamed>")
            block_counts[block_name] += 1

    sorted_blocks = dict(sorted(block_counts.items(), key=lambda kv: (-kv[1], kv[0])))
    return {
        "filename": filename,
        "text_entities_count": len(text_entities),
        "text_entities": text_entities,
        "insert_total": sum(block_counts.values()),
        "block_counts": sorted_blocks,
    }


@router.get("/debug")
def serve_debug_extraction_page():
    html_path = FRONTEND_DIR / "debug_extraction.html"
    if not html_path.is_file():
        raise HTTPException(status_code=404, detail="debug_extraction.html not found.")
    return FileResponse(str(html_path))


@router.post("/api/debug/extract")
async def extract_raw_vectors(
    pdf_file: UploadFile | None = File(default=None),
    dwg_file: UploadFile | None = File(default=None),
) -> dict[str, Any]:
    pdf_bytes = await pdf_file.read() if pdf_file and pdf_file.filename else b""
    dwg_bytes = await dwg_file.read() if dwg_file and dwg_file.filename else b""

    if not pdf_bytes and not dwg_bytes:
        raise HTTPException(status_code=400, detail="Please upload at least one PDF or DWG/DXF file.")

    result: dict[str, Any] = {
        "log_file": str(DEBUG_LOG_PATH),
        "pdf": None,
        "cad": None,
    }

    if pdf_bytes and pdf_file and pdf_file.filename:
        try:
            result["pdf"] = _extract_pdf_spans(pdf_bytes, Path(pdf_file.filename).name)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"PDF extraction failed: {exc}") from exc

    if dwg_bytes and dwg_file and dwg_file.filename:
        oda_path = _get_oda_setting() or None
        try:
            result["cad"] = _extract_cad_entities(
                dwg_bytes,
                Path(dwg_file.filename).name,
                oda_path=oda_path,
            )
        except ParserError as exc:
            if result["pdf"] is None:
                raise HTTPException(status_code=400, detail=exc.message) from exc
            result["cad"] = {"filename": Path(dwg_file.filename).name, "error": exc.message}
        except Exception as exc:
            if result["pdf"] is None:
                raise HTTPException(status_code=400, detail=f"CAD extraction failed: {exc}") from exc
            result["cad"] = {"filename": Path(dwg_file.filename).name, "error": str(exc)}

    DEBUG_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEBUG_LOG_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
