"""API endpoints for listing completed runs and downloading Excel / annotated PDF deliverables."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

import fitz
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response

from ..config import REPORTS_DIR, UPLOADS_DIR
from ..db.database import db_session
from ..reports.exporter import export_run_annotated_pdf, export_run_excel

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/runs")
def list_report_runs():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT run_id, project_name, drawing_no, sheet_title, file_name,
                   pdf_filename, dwg_filename, working_pdf_path,
                   selected_packs_json, summary_counts_json, summary_json, created_at
            FROM check_runs
            ORDER BY created_at DESC
            LIMIT 100
            """
        ).fetchall()
        pack_map = {
            r["id"]: r["name"]
            for r in conn.execute("SELECT id, name FROM guideline_packs").fetchall()
        }

    runs = []
    for r in rows:
        counts = json.loads(r["summary_counts_json"] or "{}")
        if not counts:
            meta = json.loads(r["summary_json"] or "{}")
            counts = meta.get("summary", meta)
        pack_ids = json.loads(r["selected_packs_json"] or "[]")
        runs.append(
            {
                "run_id": r["run_id"],
                "project_name": r["project_name"],
                "drawing_no": r["drawing_no"] or "",
                "sheet_title": r["sheet_title"] or "",
                "file_name": r["file_name"],
                "pdf_filename": r["pdf_filename"],
                "dwg_filename": r["dwg_filename"],
                "has_pdf": bool((r["working_pdf_path"] and Path(r["working_pdf_path"]).is_file()) or "Archicad" in (r["file_name"] or "")),
                "selected_packs": [pack_map.get(pid, pid) for pid in pack_ids],
                "summary_counts": counts,
                "created_at": r["created_at"],
            }
        )
    return {"runs": runs}


@router.delete("/runs/{run_id}")
def delete_report_run(run_id: str):
    with db_session() as conn:
        row = conn.execute("SELECT run_id FROM check_runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Check run '{run_id}' not found.")
        conn.execute("DELETE FROM check_findings WHERE run_id = ?", (run_id,))
        conn.execute("DELETE FROM findings WHERE run_id = ?", (run_id,))
        conn.execute("DELETE FROM check_runs WHERE run_id = ?", (run_id,))
    shutil.rmtree(REPORTS_DIR / run_id, ignore_errors=True)
    return {"deleted": run_id}


@router.delete("/runs")
def clear_all_report_runs():
    with db_session() as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM check_runs").fetchone()[0]
        conn.execute("DELETE FROM check_findings")
        conn.execute("DELETE FROM findings")
        conn.execute("DELETE FROM check_runs")
    for p in REPORTS_DIR.glob("RUN-*"):
        shutil.rmtree(p, ignore_errors=True)
    for p in UPLOADS_DIR.glob("STG-*"):
        shutil.rmtree(p, ignore_errors=True)
    return {"deleted_count": cnt}


@router.get("/{run_id}/excel")
def download_run_excel(run_id: str):
    with db_session() as conn:
        try:
            out_path = export_run_excel(conn, run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(
        path=str(out_path),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=out_path.name,
    )


@router.get("/{run_id}/pdf")
def download_run_annotated_pdf(run_id: str):
    with db_session() as conn:
        try:
            out_path = export_run_annotated_pdf(conn, run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(
        path=str(out_path),
        media_type="application/pdf",
        filename=out_path.name,
    )


@router.get("/{run_id}/page/{page_num}/image")
def render_run_annotated_page_image(run_id: str, page_num: int, dpi: int = Query(150, ge=72, le=240)):
    with db_session() as conn:
        try:
            out_path = export_run_annotated_pdf(conn, run_id)
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    doc = fitz.open(str(out_path))
    try:
        idx = max(0, min(len(doc) - 1, page_num - 1))
        page = doc[idx]
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        png_bytes = pix.tobytes("png")
        return Response(
            content=png_bytes,
            media_type="image/png",
            headers={
                "X-Page-Width": str(page.rect.width),
                "X-Page-Height": str(page.rect.height),
            },
        )
    finally:
        doc.close()
