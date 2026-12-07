"""API endpoints for inspecting CAD/Excel/PDF files, running compliance checks, and reviewing findings."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any
import uuid

from fastapi import APIRouter, Body, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response

from ..config import UPLOADS_DIR
from ..db.database import db_session
from ..engine.evaluator import evaluate_project
from ..ingest.archicad_bim import clear_archicad_highlight, deselect_archicad_elements, extract_from_live_archicad, highlight_archicad_element
from ..parsers.dxf_parser import convert_dwg_to_dxf, inspect_dxf, parse_dxf
from ..parsers.excel_parser import generate_template_bytes, inspect_excel, parse_excel
from ..parsers.models import FindingReviewRequest, ProjectFacts
from ..parsers.pdf_parser import inspect_pdf_drawing, parse_pdf_drawing
from ..parsers.units import ParserError
from ..rules.evaluator import evaluate_drawing_run
from ..rules.national_registry import build_building_profile, get_grouped_architect_inputs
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


@router.post("/extract-bim")
async def extract_bim_endpoint(payload: dict[str, Any] = Body(default_factory=dict)):
    packs = payload.get("selected_packs")
    if not isinstance(packs, list) or not packs:
        packs = ["national_nbc_2026"]
    project_name = str(payload.get("project_name") or "").strip() or None

    try:
        parsed = extract_from_live_archicad(project_name_override=project_name)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    staging_id = f"STG-{uuid.uuid4().hex[:10].upper()}"
    staging_dir = UPLOADS_DIR / staging_id
    staging_dir.mkdir(parents=True, exist_ok=True)
    meta_to_save = {
        "staging_id": staging_id,
        "pdf_filename": None,
        "dwg_filename": None,
        "working_pdf_path": "",
        "selected_packs": packs,
        "bim_summary": parsed.get("bim_summary"),
        "bim_plan_geometry": parsed.get("bim_plan_geometry"),
    }
    (staging_dir / "staging_meta.json").write_text(json.dumps(meta_to_save), encoding="utf-8")

    mparams = parsed.get("master_parameters") or parsed.get("parameters") or {}
    occ = parsed.get("suggested_occupancy") or "Residential"
    b_profile = build_building_profile(occ, mparams).to_dict()
    grouped_inputs = get_grouped_architect_inputs(occ, mparams)

    return {
        "staging_id": staging_id,
        "pdf_filename": None,
        "dwg_filename": None,
        "selected_packs": packs,
        "building_profile": b_profile,
        "grouped_inputs": grouped_inputs,
        **parsed,
    }


@router.post("/preview-inputs")
async def preview_grouped_inputs(payload: dict[str, Any] = Body(default_factory=dict)):
    occ = str(payload.get("occupancy_group") or "Residential")
    params = payload.get("parameters") or {}
    return {
        "building_profile": build_building_profile(occ, params).to_dict(),
        "grouped_inputs": get_grouped_architect_inputs(occ, params),
    }


@router.post("/archicad/highlight")
async def highlight_archicad_endpoint(payload: dict[str, Any] = Body(default_factory=dict)):
    guid = str(payload.get("guid") or "").strip() or None
    raw_guids = payload.get("guids")
    guids = [str(g).strip() for g in raw_guids if str(g or "").strip()] if isinstance(raw_guids, list) else []
    element_id = str(payload.get("element_id") or "").strip() or None
    if not guid and not guids and not element_id:
        raise HTTPException(status_code=400, detail="Provide either guid(s) or element_id.")
    return highlight_archicad_element(guid=guid, element_id=element_id, guids=guids or None)


@router.post("/archicad/deselect")
async def deselect_archicad_endpoint(payload: dict[str, Any] = Body(default_factory=dict)):
    raw_guids = payload.get("guids")
    guids = [str(g).strip() for g in raw_guids if str(g or "").strip()] if isinstance(raw_guids, list) else None
    return deselect_archicad_elements(guids=guids or None)


@router.post("/archicad/clear-highlight")
async def clear_archicad_highlight_endpoint():
    return clear_archicad_highlight()


@router.post("/run")
async def run_compliance_check_endpoint(request: Request):
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        payload = await request.json()
        return _run_phase4_staged_check(payload)

    form = await request.form()
    file = form.get("file")
    if file is None or not hasattr(file, "read"):
        raise HTTPException(status_code=400, detail="Missing uploaded file.")
    filename = getattr(file, "filename", None) or "upload"
    raw = await file.read()
    project_name = form.get("project_name")
    mapping_json = form.get("mapping_json")
    attributes_json = form.get("attributes_json")
    unit_override = form.get("unit_override")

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


def _run_phase4_staged_check(payload: dict[str, Any]) -> dict[str, Any]:
    staging_id = str(payload.get("staging_id") or "").strip()
    staging_meta: dict[str, Any] = {}
    if staging_id:
        meta_file = UPLOADS_DIR / staging_id / "staging_meta.json"
        if meta_file.is_file():
            staging_meta = json.loads(meta_file.read_text(encoding="utf-8"))

    project_name = str(payload.get("project_name") or "Untitled Drawing").strip()
    drawing_no = str(payload.get("drawing_no") or "").strip()
    sheet_title = str(payload.get("sheet_title") or "").strip()
    occupancy_group = str(payload.get("occupancy_group") or "Not sure: ask senior").strip()
    sheet_type = str(payload.get("sheet_type") or "").strip() or None
    ai_findings_raw = payload.get("ai_findings") or []
    selected_packs = payload.get("selected_packs") or staging_meta.get("selected_packs") or ["national_nbc_2026"]
    if "national_nbc_2026" not in selected_packs and not payload.get("allow_no_national"):
        pass
    parameters = payload.get("parameters") or {}
    working_pdf_path = str(payload.get("working_pdf_path") or staging_meta.get("working_pdf_path") or "")
    pdf_filename = payload.get("pdf_filename") or staging_meta.get("pdf_filename")
    dwg_filename = payload.get("dwg_filename") or staging_meta.get("dwg_filename")
    bim_summary = payload.get("bim_summary") or staging_meta.get("bim_summary")
    bim_plan_geometry = payload.get("bim_plan_geometry") or staging_meta.get("bim_plan_geometry")
    male_pop = payload.get("male_population")
    female_pop = payload.get("female_population")

    now = datetime.now(timezone.utc)
    run_id = f"RUN-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    created_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    with db_session() as conn:
        eval_res = evaluate_drawing_run(
            conn=conn,
            run_id=run_id,
            selected_packs=selected_packs,
            occupancy_group=occupancy_group,
            extracted_params=parameters,
            sheet_type=sheet_type,
        )
        # Merge AI Vision compliance findings so architects see sheet-specific issues immediately
        if isinstance(ai_findings_raw, list) and ai_findings_raw:
            seq = eval_res["issues_flagged"]
            for idx, af in enumerate(ai_findings_raw, start=1):
                if not isinstance(af, dict) or not af.get("title"):
                    continue
                raw_st = str(af.get("status") or "REVIEW_REQUIRED").upper()
                if raw_st not in ("PASS", "FAIL", "REVIEW_REQUIRED", "INSUFFICIENT_DATA", "NOT_APPLICABLE"):
                    raw_st = "REVIEW_REQUIRED"
                # Never allow AI alone to stamp PASS without an approved rule unless verified; route AI flags clearly
                iss_code = None
                if raw_st in ("FAIL", "REVIEW_REQUIRED"):
                    seq += 1
                    iss_code = f"ISS-{seq:03d}"
                eval_res["summary_counts"][raw_st] = eval_res["summary_counts"].get(raw_st, 0) + 1
                eval_res["findings"].append(
                    {
                        "id": f"FND-{uuid.uuid4().hex[:10].upper()}",
                        "run_id": run_id,
                        "issue_code": iss_code,
                        "rule_id": f"AI-VISION-{idx:02d}",
                        "pack_name": "AI Vision Review (Verify)",
                        "rule_code": f"AI-{idx:02d}",
                        "rule_title": str(af.get("title")),
                        "severity": "Major",
                        "status": raw_st,
                        "missing_reason": af.get("missing_reason"),
                        "clause_id": af.get("clause_id"),
                        "source_page": af.get("source_page"),
                        "measured_value": None,
                        "required_text": str(af.get("required") or af.get("measured") or "Verify against SP 7 2026"),
                        "unit": "",
                        "page_number": 1,
                        "bbox_json": None,
                        "location_label": str(af.get("location") or "Drawing Sheet (AI Vision)"),
                        "remediation_note": str(af.get("note") or af.get("measured") or ""),
                        "reviewer_signoff_note": None,
                    }
                )
            eval_res["issues_flagged"] = seq
        conn.execute(
            """
            INSERT INTO check_runs (
                run_id, project_name, file_name, file_type,
                project_attrs_json, facts_json, summary_json,
                report_path, duration_ms, created_at,
                sheet_title, drawing_no, selected_packs_json,
                pdf_filename, dwg_filename, working_pdf_path,
                extracted_params_json, summary_counts_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                project_name,
                pdf_filename or dwg_filename or "Archicad Live BIM",
                "pdf+dwg" if (pdf_filename and dwg_filename) else ("pdf" if pdf_filename else ("dwg" if dwg_filename else "archicad_bim")),
                json.dumps(
                    {
                        "occupancy_group": occupancy_group,
                        "male_population": male_pop,
                        "female_population": female_pop,
                        "bim_summary": bim_summary,
                        "bim_plan_geometry": bim_plan_geometry,
                    }
                ),
                json.dumps(parameters),
                json.dumps({
                    "summary": eval_res["summary_counts"],
                    "building_profile": eval_res.get("building_profile") or {},
                    "coverage_summary": eval_res.get("coverage_summary") or {},
                }),
                created_at,
                sheet_title,
                drawing_no,
                json.dumps(selected_packs),
                pdf_filename,
                dwg_filename,
                working_pdf_path,
                json.dumps(parameters),
                json.dumps(eval_res["summary_counts"]),
            ),
        )
        for f in eval_res["findings"]:
            conn.execute(
                """
                INSERT INTO check_findings (
                    id, run_id, issue_code, rule_id, pack_name, rule_code, rule_title,
                    severity, status, missing_reason, clause_id, source_page,
                    measured_value, required_text, unit,
                    page_number, bbox_json, location_label, remediation_note, reviewer_signoff_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f["id"],
                    f["run_id"],
                    f["issue_code"],
                    f["rule_id"],
                    f["pack_name"],
                    f["rule_code"],
                    f["rule_title"],
                    f["severity"],
                    f["status"],
                    f.get("missing_reason"),
                    f.get("clause_id"),
                    f.get("source_page"),
                    f["measured_value"],
                    f["required_text"],
                    f["unit"],
                    f["page_number"],
                    f["bbox_json"],
                    f["location_label"],
                    f["remediation_note"],
                    f["reviewer_signoff_note"],
                ),
            )

    return {
        "run_id": run_id,
        "project_name": project_name,
        "drawing_no": drawing_no,
        "sheet_title": sheet_title,
        "selected_packs": selected_packs,
        "pdf_filename": pdf_filename,
        "dwg_filename": dwg_filename,
        "working_pdf_path": working_pdf_path,
        "summary_counts": eval_res["summary_counts"],
        "total_rules_evaluated": eval_res["total_rules_evaluated"],
        "issues_flagged": eval_res["issues_flagged"],
        "building_profile": eval_res.get("building_profile") or {},
        "coverage_summary": eval_res.get("coverage_summary") or {},
        "findings": eval_res["findings"],
        "created_at": created_at,
    }


@router.get("/runs")
def list_check_runs():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT run_id, project_name, file_name, file_type, summary_json,
                   duration_ms, created_at, sheet_title, drawing_no,
                   selected_packs_json, pdf_filename, dwg_filename,
                   working_pdf_path, summary_counts_json
            FROM check_runs ORDER BY created_at DESC LIMIT 100
            """
        ).fetchall()
    items = []
    for r in rows:
        meta = json.loads(r["summary_json"] or "{}")
        summary = meta["summary"] if "summary" in meta else meta
        counts = json.loads(r["summary_counts_json"] or "{}") or summary
        items.append(
            {
                "run_id": r["run_id"],
                "project_name": r["project_name"],
                "file_name": r["file_name"],
                "file_type": r["file_type"],
                "drawing_no": r["drawing_no"] or "",
                "sheet_title": r["sheet_title"] or "",
                "selected_packs": json.loads(r["selected_packs_json"] or "[]"),
                "pdf_filename": r["pdf_filename"],
                "dwg_filename": r["dwg_filename"],
                "has_working_pdf": bool(r["working_pdf_path"] and Path(r["working_pdf_path"]).is_file()),
                "summary": summary,
                "summary_counts": counts,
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
        cf_rows = conn.execute(
            "SELECT * FROM check_findings WHERE run_id = ? ORDER BY CASE WHEN issue_code IS NULL THEN 1 ELSE 0 END, issue_code ASC, rule_code ASC",
            (run_id,),
        ).fetchall()
        finding_rows = cf_rows if cf_rows else conn.execute(
            "SELECT * FROM findings WHERE run_id = ? ORDER BY id ASC",
            (run_id,),
        ).fetchall()
    meta = json.loads(run_row["summary_json"] or "{}")
    counts = json.loads(run_row["summary_counts_json"] or "{}") or meta.get("summary", meta)
    return {
        "run_id": run_row["run_id"],
        "project_name": run_row["project_name"],
        "file_name": run_row["file_name"],
        "file_type": run_row["file_type"],
        "drawing_no": run_row["drawing_no"] or "",
        "sheet_title": run_row["sheet_title"] or "",
        "selected_packs": json.loads(run_row["selected_packs_json"] or "[]"),
        "pdf_filename": run_row["pdf_filename"],
        "dwg_filename": run_row["dwg_filename"],
        "working_pdf_path": run_row["working_pdf_path"] or "",
        "attributes": json.loads(run_row["project_attrs_json"] or "{}"),
        "summary": meta.get("summary", meta),
        "summary_counts": counts,
        "building_profile": meta.get("building_profile") or {},
        "coverage_summary": meta.get("coverage_summary") or {},
        "rule_coverage": meta.get("rule_coverage", []),
        "warnings": meta.get("warnings", []),
        "duration_ms": run_row["duration_ms"],
        "created_at": run_row["created_at"],
        "findings": [dict(fr) for fr in finding_rows],
    }


@router.post("/findings/{finding_id}/signoff")
def signoff_check_finding(finding_id: str, payload: dict[str, Any] = Body(...)):
    note = str(payload.get("reviewer_signoff_note") or "").strip()
    new_status = payload.get("status")
    with db_session() as conn:
        row = conn.execute("SELECT * FROM check_findings WHERE id = ?", (finding_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Finding '{finding_id}' not found.")
        eff_status = str(new_status or row["status"]).upper()
        if eff_status not in ("PASS", "FAIL", "REVIEW_REQUIRED", "INSUFFICIENT_DATA", "NOT_APPLICABLE"):
            eff_status = row["status"]
        conn.execute(
            "UPDATE check_findings SET reviewer_signoff_note = ?, status = ? WHERE id = ?",
            (note, eff_status, finding_id),
        )
        run_id = row["run_id"]
        all_st = conn.execute("SELECT status FROM check_findings WHERE run_id = ?", (run_id,)).fetchall()
        new_counts = {
            "PASS": 0,
            "FAIL": 0,
            "REVIEW_REQUIRED": 0,
            "INSUFFICIENT_DATA": 0,
            "NOT_APPLICABLE": 0,
        }
        for sr in all_st:
            k = sr["status"]
            if k in new_counts:
                new_counts[k] += 1
        conn.execute(
            "UPDATE check_runs SET summary_counts_json = ?, summary_json = ? WHERE run_id = ?",
            (json.dumps(new_counts), json.dumps({"summary": new_counts}), run_id),
        )
        updated = conn.execute("SELECT * FROM check_findings WHERE id = ?", (finding_id,)).fetchone()
    return dict(updated)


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
