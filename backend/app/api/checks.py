"""API endpoints for inspecting CAD/Excel/PDF files, running compliance checks, and reviewing findings."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

from fastapi import APIRouter, Body, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from ..db.database import db_session
from ..engine.evaluator import evaluate_project
from ..parsers.dxf_parser import convert_dwg_to_dxf, inspect_dxf, parse_dxf
from ..parsers.excel_parser import generate_template_bytes, inspect_excel, parse_excel
from ..parsers.models import FindingReviewRequest, ProjectFacts
from ..parsers.pdf_parser import inspect_pdf_drawing, parse_pdf_drawing
from ..parsers.units import ParserError
from ..rules.store import list_rules

router = APIRouter(prefix="/api/checks", tags=["checks"])


def _get_setting(conn, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def _parse_uploaded_file(
    file_bytes: bytes,
    filename: str,
    project_name: str | None = None,
    mapping: dict[str, Any] | None = None,
    unit_override: str | None = None,
    oda_path: str | None = None,
) -> ProjectFacts:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext in ("xlsx", "xlsm"):
        return parse_excel(file_bytes, filename, project_name=project_name, mapping=mapping)
    if ext == "dxf":
        return parse_dxf(file_bytes, filename, project_name=project_name, mapping=mapping, unit_override=unit_override)
    if ext == "dwg":
        dxf_bytes = convert_dwg_to_dxf(file_bytes, filename, oda_path=oda_path)
        facts = parse_dxf(dxf_bytes, f"{filename}.dxf", project_name=project_name, mapping=mapping, unit_override=unit_override)
        facts.file_name = filename
        facts.file_type = "dwg"
        return facts
    if ext == "pdf":
        return parse_pdf_drawing(file_bytes, filename, project_name=project_name)
    raise ParserError(
        f"Unsupported file type '.{ext or 'unknown'}'.",
        hint="Supported inputs: .xlsx / .xlsm (Excel), .dxf / .dwg (CAD), or vector .pdf (beta).",
    )


@router.get("/template")
def download_excel_template():
    data = generate_template_bytes()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="Input template.xlsx"'},
    )


@router.get("/mapping-templates")
def list_mapping_templates():
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, name, file_type, mapping_json, created_at FROM mapping_templates ORDER BY id DESC"
        ).fetchall()
    return {
        "templates": [
            {
                "id": r["id"],
                "name": r["name"],
                "file_type": r["file_type"],
                "mapping": json.loads(r["mapping_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    }


@router.post("/mapping-templates", status_code=201)
def save_mapping_template(payload: dict[str, Any] = Body(...)):
    name = str(payload.get("name") or "").strip()
    file_type = str(payload.get("file_type") or "xlsx").strip().lower()
    mapping = payload.get("mapping")
    if not name or not isinstance(mapping, dict):
        raise HTTPException(status_code=400, detail="Template 'name' and 'mapping' dict are required.")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO mapping_templates (name, file_type, mapping_json, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET file_type = excluded.file_type, mapping_json = excluded.mapping_json
            """,
            (name, file_type, json.dumps(mapping), now),
        )
    return {"name": name, "file_type": file_type, "mapping": mapping, "created_at": now}


@router.post("/inspect")
async def inspect_upload_endpoint(file: UploadFile = File(...)):
    filename = file.filename or "upload"
    raw = await file.read()
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    with db_session() as conn:
        oda_path = _get_setting(conn, "oda_converter_path", "")

    try:
        if ext in ("xlsx", "xlsm"):
            return inspect_excel(raw, filename)
        if ext == "dxf":
            return inspect_dxf(raw, filename)
        if ext == "dwg":
            dxf_bytes = convert_dwg_to_dxf(raw, filename, oda_path=oda_path)
            info = inspect_dxf(dxf_bytes, f"{filename}.dxf")
            info["file_name"] = filename
            info["file_type"] = "dwg"
            return info
        if ext == "pdf":
            return inspect_pdf_drawing(raw, filename)
        raise ParserError(
            f"Unsupported file type '.{ext or 'unknown'}'.",
            hint="Upload .xlsx, .dxf, .dwg, or vector .pdf.",
        )
    except ParserError as exc:
        raise HTTPException(status_code=400, detail={"error": exc.message, "hint": exc.hint}) from exc


@router.post("/run")
async def run_compliance_check_endpoint(
    file: UploadFile = File(...),
    project_name: str | None = Form(None),
    mapping_json: str | None = Form(None),
    attributes_json: str | None = Form(None),
    unit_override: str | None = Form(None),
):
    filename = file.filename or "upload"
    raw = await file.read()

    try:
        mapping = json.loads(mapping_json) if mapping_json and mapping_json.strip() else None
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid mapping_json: {exc}") from exc

    try:
        attr_overrides = json.loads(attributes_json) if attributes_json and attributes_json.strip() else None
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid attributes_json: {exc}") from exc

    with db_session() as conn:
        oda_path = _get_setting(conn, "oda_converter_path", "")
        conf_str = _get_setting(conn, "confidence_threshold", "0.7")
        try:
            confidence_threshold = float(conf_str)
        except ValueError:
            confidence_threshold = 0.7

        try:
            facts = _parse_uploaded_file(
                raw,
                filename,
                project_name=project_name,
                mapping=mapping,
                unit_override=unit_override,
                oda_path=oda_path,
            )
        except ParserError as exc:
            raise HTTPException(status_code=400, detail={"error": exc.message, "hint": exc.hint}) from exc

        if isinstance(attr_overrides, dict):
            updated_attrs = facts.attributes.model_dump()
            for k, v in attr_overrides.items():
                if k in updated_attrs and v is not None and v != "":
                    updated_attrs[k] = v
            facts.attributes = facts.attributes.model_validate(updated_attrs)
            if facts.attributes.is_high_rise is None and facts.attributes.building_height_m is not None:
                facts.attributes.is_high_rise = facts.attributes.building_height_m > 15.0

        rules = list_rules(conn)
        result = evaluate_project(facts, rules, confidence_threshold=confidence_threshold)

        conn.execute(
            """
            INSERT INTO check_runs (
                run_id, project_name, file_name, file_type,
                project_attrs_json, facts_json, summary_json,
                report_path, duration_ms, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
            """,
            (
                result.run_id,
                result.project_name,
                result.file_name,
                result.file_type,
                result.attributes.model_dump_json(),
                facts.model_dump_json(),
                json.dumps({"summary": result.summary, "rule_coverage": [c.model_dump() for c in result.rule_coverage], "warnings": facts.warnings}),
                result.duration_ms,
                result.created_at,
            ),
        )

        persisted_findings = []
        for f in result.findings:
            cur = conn.execute(
                """
                INSERT INTO findings (
                    run_id, rule_id, rule_title, entity_type, entity_label, status,
                    severity, found_value, found_unit, required_value, required_unit,
                    source_clause, source_page, source_part, evidence_file, evidence_location,
                    confidence, message, llm_explanation, review_decision, reviewer_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.run_id,
                    f.rule_id,
                    f.rule_title,
                    f.entity_type,
                    f.entity_label,
                    f.status,
                    f.severity,
                    f.found_value,
                    f.found_unit,
                    f.required_value,
                    f.required_unit,
                    f.source_clause,
                    f.source_page,
                    f.source_part,
                    f.evidence_file,
                    f.evidence_location,
                    f.confidence,
                    f.message,
                    f.llm_explanation,
                    f.review_decision,
                    f.reviewer_note,
                ),
            )
            f.id = int(cur.lastrowid)
            persisted_findings.append(f)

        result.findings = persisted_findings

    payload = result.model_dump(mode="json")
    payload["warnings"] = facts.warnings
    payload["facts_counts"] = {
        "rooms": len(facts.rooms),
        "doors": len(facts.doors),
        "stairs": len(facts.stairs),
        "corridors": len(facts.corridors),
        "windows": len(facts.windows),
        "building_metrics": len(facts.building_totals.facts),
    }
    return payload


@router.get("/runs")
def list_check_runs():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT run_id, project_name, file_name, file_type, summary_json, duration_ms, created_at
            FROM check_runs ORDER BY created_at DESC LIMIT 100
            """
        ).fetchall()
    items = []
    for r in rows:
        meta = json.loads(r["summary_json"] or "{}")
        summary = meta["summary"] if "summary" in meta else meta
        items.append(
            {
                "run_id": r["run_id"],
                "project_name": r["project_name"],
                "file_name": r["file_name"],
                "file_type": r["file_type"],
                "summary": summary,
                "duration_ms": r["duration_ms"],
                "created_at": r["created_at"],
            }
        )
    return {"runs": items}


@router.get("/runs/{run_id}")
def get_check_run(run_id: str):
    with db_session() as conn:
        run_row = conn.execute("SELECT * FROM check_runs WHERE run_id = ?", (run_id,)).fetchone()
        if run_row is None:
            raise HTTPException(status_code=404, detail=f"Check run '{run_id}' not found.")
        finding_rows = conn.execute(
            "SELECT * FROM findings WHERE run_id = ? ORDER BY id ASC",
            (run_id,),
        ).fetchall()
    meta = json.loads(run_row["summary_json"] or "{}")
    return {
        "run_id": run_row["run_id"],
        "project_name": run_row["project_name"],
        "file_name": run_row["file_name"],
        "file_type": run_row["file_type"],
        "attributes": json.loads(run_row["project_attrs_json"] or "{}"),
        "summary": meta.get("summary", meta),
        "rule_coverage": meta.get("rule_coverage", []),
        "warnings": meta.get("warnings", []),
        "duration_ms": run_row["duration_ms"],
        "created_at": run_row["created_at"],
        "findings": [dict(fr) for fr in finding_rows],
    }


@router.post("/findings/{finding_id}/review")
def review_finding_endpoint(finding_id: int, req: FindingReviewRequest):
    reviewed_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with db_session() as conn:
        row = conn.execute("SELECT * FROM findings WHERE id = ?", (finding_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Finding {finding_id} not found.")
        conn.execute(
            """
            UPDATE findings
            SET review_decision = ?, reviewer_note = ?, reviewed_by = ?, reviewed_at = ?
            WHERE id = ?
            """,
            (req.review_decision, req.reviewer_note.strip(), req.reviewed_by.strip(), reviewed_at, finding_id),
        )
        updated = conn.execute("SELECT * FROM findings WHERE id = ?", (finding_id,)).fetchone()
    return dict(updated)
