"""API endpoints for the Parser Debug vertical slice (facts, unclassified text, and red-line outputs)."""

from __future__ import annotations

import json
from pathlib import Path
import uuid

import fitz
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response

from ..config import DATA_DIR
from ..ingest.master_plan_slice import extract_master_plan_slice
from ..reports.exporter import export_slice_annotated_pdf, export_slice_excel

router = APIRouter(prefix="/api/debug", tags=["debug"])

OUTPUTS_DIR = DATA_DIR / "outputs"


@router.post("/analyze")
async def analyze_debug_pdf(file: UploadFile = File(...)):
    filename = Path(file.filename or "drawing.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a .pdf drawing.")
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")

    run_id = f"DBG-{uuid.uuid4().hex[:8].upper()}"
    run_dir = OUTPUTS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    # Save an isolated copy of the uploaded PDF (original on disk is never modified)
    copy_pdf = run_dir / f"source_{filename}"
    copy_pdf.write_bytes(raw)

    try:
        slice_res = extract_master_plan_slice(copy_pdf)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse PDF '{filename}': {exc}") from exc

    marked_pdf_path = export_slice_annotated_pdf(copy_pdf, run_id, slice_res["findings"], run_dir)
    excel_path = export_slice_excel(run_id, filename, slice_res["findings"], run_dir)

    meta = {
        "run_id": run_id,
        "filename": filename,
        "source_pdf": str(copy_pdf),
        "marked_pdf": str(marked_pdf_path),
        "excel_path": str(excel_path),
    }
    (run_dir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")

    return {
        "run_id": run_id,
        "filename": filename,
        "page_width": slice_res["page_width"],
        "page_height": slice_res["page_height"],
        "facts": slice_res["facts"],
        "counts_by_type": slice_res["counts_by_type"],
        "not_recognised": slice_res["not_recognised"],
        "findings": slice_res["findings"],
        "parking_total_cars": slice_res["parking_total_cars"],
        "legend_only_tags": slice_res["legend_only_tags"],
        "plan_only_tags": slice_res["plan_only_tags"],
        "duration_ms": slice_res["duration_ms"],
        "image_url": f"/api/debug/{run_id}/page/1/image?dpi=120",
        "pdf_download_url": f"/api/debug/{run_id}/pdf",
        "excel_download_url": f"/api/debug/{run_id}/excel",
    }


def _load_run_meta(run_id: str) -> dict:
    meta_file = OUTPUTS_DIR / run_id / "meta.json"
    if not meta_file.is_file():
        raise HTTPException(status_code=404, detail=f"Debug run '{run_id}' not found.")
    return json.loads(meta_file.read_text(encoding="utf-8"))


@router.get("/{run_id}/page/{page_num}/image")
def get_debug_page_image(run_id: str, page_num: int, dpi: int = Query(120, ge=72, le=200)):
    meta = _load_run_meta(run_id)
    src_pdf = Path(meta["source_pdf"])
    if not src_pdf.is_file():
        raise HTTPException(status_code=404, detail="Source PDF copy missing.")
    doc = fitz.open(str(src_pdf))
    try:
        idx = max(0, min(len(doc) - 1, page_num - 1))
        pix = doc[idx].get_pixmap(dpi=dpi, alpha=False)
        return Response(content=pix.tobytes("png"), media_type="image/png")
    finally:
        doc.close()


@router.get("/{run_id}/pdf")
def download_debug_marked_pdf(run_id: str):
    meta = _load_run_meta(run_id)
    marked = Path(meta["marked_pdf"])
    if not marked.is_file():
        raise HTTPException(status_code=404, detail="Marked PDF not found.")
    return FileResponse(path=str(marked), media_type="application/pdf", filename=marked.name)


@router.get("/{run_id}/excel")
def download_debug_excel(run_id: str):
    meta = _load_run_meta(run_id)
    xlsx = Path(meta["excel_path"])
    if not xlsx.is_file():
        raise HTTPException(status_code=404, detail="Excel file not found.")
    return FileResponse(
        path=str(xlsx),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=xlsx.name,
    )
