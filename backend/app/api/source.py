from datetime import datetime, timezone
import json
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..db.database import db_session
from ..ingest.service import get_clause_detail, render_page_image, search_clauses
from ..rules.drafter import build_draft_rule_from_clause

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
    has_table: bool = False
    has_figure: bool = False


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
    q: str = Query(default="", max_length=200),
    part: str | None = Query(default=None),
    only_visual: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
):
    return search_clauses(query=q, part=part or None, only_visual=only_visual, limit=limit)


@router.get("/clause/{clause_id}")
def get_clause_by_id(clause_id: int):
    clause = get_clause_detail(clause_id)
    if not clause:
        raise HTTPException(status_code=404, detail=f"Clause {clause_id} not found.")
    return clause


@router.get("/page/{page_num}")
def get_page_detail(page_num: int, only_visual: bool = Query(default=False)):
    with db_session() as conn:
        page_row = conn.execute(
            """
            SELECT page_num, page_width, page_height, volume, part, section, text,
                   char_count, has_images, has_tables, has_figures, needs_visual_review
            FROM pages WHERE page_num = ?
            """,
            (page_num,),
        ).fetchone()
        clause_sql = """
            SELECT id, clause_no, heading, text, page_num, volume, part, section, section_path,
                   bbox_json, has_table, has_figure, parse_notes
            FROM clauses WHERE page_num = ?
        """
        if only_visual:
            clause_sql += " AND (has_table = 1 OR has_figure = 1)"
        clause_sql += " ORDER BY id"
        clauses = conn.execute(clause_sql, (page_num,)).fetchall()
        regions = conn.execute(
            """
            SELECT id, page_num, page_width, page_height, region_type, bbox_json, caption, clause_no, clause_id
            FROM page_regions WHERE page_num = ? ORDER BY id
            """,
            (page_num,),
        ).fetchall()
        meta = conn.execute("SELECT page_count FROM ingest_meta WHERE id = 1").fetchone()

    if not page_row:
        raise HTTPException(status_code=404, detail=f"Page {page_num} is not indexed yet.")

    parsed_clauses = []
    for c in clauses:
        item = dict(c)
        item["bboxes"] = json.loads(item.pop("bbox_json") or "[]")
        item["has_table"] = bool(item["has_table"])
        item["has_figure"] = bool(item["has_figure"])
        parsed_clauses.append(item)

    parsed_regions = []
    for r in regions:
        item = dict(r)
        item["bbox"] = json.loads(item.pop("bbox_json") or "[]")
        parsed_regions.append(item)

    return {
        "page": dict(page_row),
        "total_pages": meta["page_count"] if meta else None,
        "clauses": parsed_clauses,
        "regions": parsed_regions,
    }


@router.get("/page/{page_num}/image")
def get_page_image(page_num: int, dpi: int = Query(default=150, ge=72, le=250)):
    try:
        img_path = render_page_image(page_num=page_num, dpi=dpi)
        return FileResponse(str(img_path), media_type="image/png")
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/create-rule-draft")
def create_rule_draft_from_clause(req: CreateRuleDraftRequest):
    """Create a DRAFT rule anchored to a clause and PDF page with threshold=NULL until verified."""
    now = datetime.now(timezone.utc).isoformat()
    clause_payload = req.model_dump()
    if req.clause_id:
        stored = get_clause_detail(req.clause_id)
        if stored:
            clause_payload["has_table"] = stored["has_table"]
            clause_payload["has_figure"] = stored["has_figure"]
            clause_payload["text"] = stored["text"]

    draft = build_draft_rule_from_clause(clause_payload)

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO rules (
                rule_id, title, source_json, applies_if_json, target_json,
                parameter, operator, threshold_json, unit, severity, check_type,
                needs_human_review, status, notes, version, created_at, updated_at
            ) VALUES (?, ?, ?, '[]', ?, ?, ?, NULL, NULL, ?, ?, 1, 'DRAFT', ?, 1, ?, ?)
            """,
            (
                draft["rule_id"],
                draft["title"],
                json.dumps(draft["source"], ensure_ascii=False),
                json.dumps(draft["target"], ensure_ascii=False),
                draft["parameter"],
                draft["operator"],
                draft["severity"],
                draft["check_type"],
                draft["notes"],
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
                draft["rule_id"],
                json.dumps(draft, ensure_ascii=False),
                now,
            ),
        )

    return {
        "rule_id": draft["rule_id"],
        "status": "DRAFT",
        "threshold": None,
        "title": draft["title"],
        "source": draft["source"],
        "notes": draft["notes"],
        "message": f"Created DRAFT rule {draft['rule_id']} from Clause {req.clause_no} (p. {req.page_num}).",
    }
