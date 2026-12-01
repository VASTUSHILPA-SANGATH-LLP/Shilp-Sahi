from datetime import datetime, timezone
import json
import re
import uuid
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..db.database import db_session
from ..ingest.service import render_page_image, search_clauses

router = APIRouter(prefix="/api/source", tags=["source"])


class CreateRuleDraftRequest(BaseModel):
    clause_id: int | None = None
    clause_no: str
    heading: str = ""
    text: str
    page_num: int
    volume: str = ""
    part: str = ""
    section: str = ""


@router.get("/sections")
def list_sections():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, level, title, volume, part, section, start_page, end_page
            FROM sections
            WHERE level <= 3
            ORDER BY id
            """
        ).fetchall()
        parts = conn.execute(
            """
            SELECT DISTINCT part FROM clauses
            WHERE part != ''
            ORDER BY part
            """
        ).fetchall()
    return {
        "sections": [dict(r) for r in rows],
        "parts": [r["part"] for r in parts],
    }


@router.get("/search")
def search_source(
    q: str = Query(..., min_length=1, max_length=200),
    part: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
):
    return search_clauses(query=q, part=part or None, limit=limit)


@router.get("/page/{page_num}")
def get_page_detail(page_num: int):
    with db_session() as conn:
        page_row = conn.execute(
            "SELECT page_num, volume, part, section, text, char_count, has_images, needs_visual_review FROM pages WHERE page_num = ?",
            (page_num,),
        ).fetchone()
        clauses = conn.execute(
            """
            SELECT id, clause_no, heading, text, page_num, volume, part, section, section_path
            FROM clauses WHERE page_num = ? ORDER BY id
            """,
            (page_num,),
        ).fetchall()
        tables = conn.execute(
            """
            SELECT id, page_num, table_index, title, rows_json, row_count, col_count, needs_visual_review
            FROM pdf_tables WHERE page_num = ? ORDER BY table_index
            """,
            (page_num,),
        ).fetchall()
        meta = conn.execute("SELECT page_count FROM ingest_meta WHERE id = 1").fetchone()

    if not page_row:
        raise HTTPException(status_code=404, detail=f"Page {page_num} is not indexed yet.")

    parsed_tables = []
    for t in tables:
        item = dict(t)
        item["rows"] = json.loads(item.pop("rows_json") or "[]")
        parsed_tables.append(item)

    return {
        "page": dict(page_row),
        "total_pages": meta["page_count"] if meta else None,
        "clauses": [dict(c) for c in clauses],
        "tables": parsed_tables,
    }


@router.get("/page/{page_num}/image")
def get_page_image(page_num: int, dpi: int = Query(default=150, ge=72, le=250)):
    try:
        img_path = render_page_image(page_num=page_num, dpi=dpi)
        return FileResponse(str(img_path), media_type="image/png")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/create-rule-draft")
def create_rule_draft_from_clause(req: CreateRuleDraftRequest):
    """Create a DRAFT rule anchored to a specific NBC clause and PDF page (threshold null until verified)."""
    now = datetime.now(timezone.utc).isoformat()
    slug = re.sub(r"[^A-Za-z0-9]+", "_", req.clause_no).strip("_")
    rule_id = f"DRAFT_{slug}_{uuid.uuid4().hex[:6].upper()}"
    title = req.heading.strip() or f"Draft requirement from Clause {req.clause_no}"
    source_obj = {
        "source_type": "NBC_2026",
        "volume": req.volume,
        "part": req.part,
        "section": req.section,
        "clause": req.clause_no,
        "page": req.page_num,
    }
    target_obj = {"entity": "building", "filter": []}
    notes = f"Drafted from Clause {req.clause_no} (p. {req.page_num}): {req.text[:400]}"

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO rules (
                rule_id, title, source_json, applies_if_json, target_json,
                parameter, operator, threshold_json, unit, severity, check_type,
                needs_human_review, status, notes, version, created_at, updated_at
            ) VALUES (?, ?, ?, '[]', ?, 'tbd_parameter', '>=', NULL, NULL, 'Major', 'numeric', 1, 'DRAFT', ?, 1, ?, ?)
            """,
            (
                rule_id,
                title[:180],
                json.dumps(source_obj, ensure_ascii=False),
                json.dumps(target_obj, ensure_ascii=False),
                notes,
                now,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO rule_versions (rule_id, version, rule_json, changed_by, changed_at, change_note)
            VALUES (?, 1, ?, 'source_viewer', ?, 'Created draft from Source Viewer')
            """,
            (
                rule_id,
                json.dumps({"rule_id": rule_id, "title": title, "source": source_obj, "status": "DRAFT"}, ensure_ascii=False),
                now,
            ),
        )

    return {
        "rule_id": rule_id,
        "status": "DRAFT",
        "title": title,
        "source": source_obj,
        "message": f"Created DRAFT rule {rule_id} from Clause {req.clause_no} (p. {req.page_num}).",
    }
