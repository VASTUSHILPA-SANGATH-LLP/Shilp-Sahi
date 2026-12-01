"""API endpoints for multi-pack deterministic rule management, approval, and YAML export/import."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import re
from typing import Any
import uuid

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import Response

from ..db.database import db_session
from ..rules.drafter import build_draft_rule_from_clause
from ..rules.models import (
    RuleCreateRequest,
    RuleDisableRequest,
    RuleSource,
    RuleTarget,
)
from ..rules.seed_rules import seed_guideline_packs_and_rules
from ..rules.seeder import seed_draft_rules
from ..rules.store import (
    create_rule,
    disable_rule,
    export_rules_yaml,
    get_rule,
    get_rule_versions,
    import_rules_yaml,
    row_to_rule,
    validate_threshold_for_operator,
)

router = APIRouter(prefix="/api/rules", tags=["rules"])


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _serialize_rule_row(row, pack_names: dict[str, str]) -> dict[str, Any]:
    model = row_to_rule(row)
    data = model.model_dump(mode="json")
    keys = set(row.keys())
    pack_id = row["pack_id"] if "pack_id" in keys and row["pack_id"] else "national_nbc_2026"
    t_min = row["threshold_min"] if "threshold_min" in keys else None
    t_max = row["threshold_max"] if "threshold_max" in keys else None
    if t_min is None and model.threshold is not None:
        if isinstance(model.threshold, (list, tuple)) and len(model.threshold) == 2:
            t_min, t_max = model.threshold[0], model.threshold[1]
        elif isinstance(model.threshold, (int, float)):
            t_min = float(model.threshold)

    data.update(
        {
            "id": model.rule_id,
            "pack_id": pack_id,
            "pack_name": pack_names.get(pack_id, pack_id),
            "rule_code": (row["rule_code"] if "rule_code" in keys and row["rule_code"] else "")
            or (model.source.clause_id or model.rule_id),
            "source_type": row["source_type"] if "source_type" in keys and row["source_type"] else "nbc_clause",
            "clause_id": (row["clause_id"] if "clause_id" in keys else None) or model.source.clause_id,
            "source_page": (row["source_page"] if "source_page" in keys else None) or model.source.page,
            "occupancy_filter": row["occupancy_filter"] if "occupancy_filter" in keys and row["occupancy_filter"] else "ALL",
            "min_height_m": row["min_height_m"] if "min_height_m" in keys else None,
            "max_height_m": row["max_height_m"] if "max_height_m" in keys else None,
            "parameter_key": model.parameter,
            "threshold_min": t_min,
            "threshold_max": t_max,
            "visual_table_required": bool(row["visual_table_required"]) if "visual_table_required" in keys else bool(model.source.has_table),
            "remediation_note": (row["remediation_note"] if "remediation_note" in keys and row["remediation_note"] else "") or model.notes,
        }
    )
    return data


def _pack_name_map(conn) -> dict[str, str]:
    rows = conn.execute("SELECT id, name FROM guideline_packs").fetchall()
    return {r["id"]: r["name"] for r in rows}


@router.get("/packs")
def get_guideline_packs():
    with db_session() as conn:
        packs = conn.execute(
            "SELECT id, name, jurisdiction, code_reference, is_default, description FROM guideline_packs ORDER BY is_default DESC, name ASC"
        ).fetchall()
        counts_rows = conn.execute(
            """
            SELECT pack_id,
                   COUNT(*) AS total,
                   SUM(CASE WHEN status = 'APPROVED' THEN 1 ELSE 0 END) AS approved,
                   SUM(CASE WHEN status = 'DRAFT' THEN 1 ELSE 0 END) AS draft
            FROM rules
            GROUP BY pack_id
            """
        ).fetchall()
    counts = {r["pack_id"]: dict(r) for r in counts_rows}
    out = []
    for p in packs:
        c = counts.get(p["id"], {})
        out.append(
            {
                "id": p["id"],
                "name": p["name"],
                "jurisdiction": p["jurisdiction"],
                "code_reference": p["code_reference"],
                "is_default": bool(p["is_default"]),
                "description": p["description"],
                "total_rules": int(c.get("total") or 0),
                "approved_rules": int(c.get("approved") or 0),
                "draft_rules": int(c.get("draft") or 0),
            }
        )
    return {"packs": out}


@router.get("")
def get_rules_endpoint(
    pack_id: str | None = Query(None),
    status: str | None = Query(None),
    source_type: str | None = Query(None),
    search: str | None = Query(None),
    q: str | None = Query(None),
    needs_review_only: bool = Query(False),
):
    term = (q if q is not None else search) or ""
    sql = "SELECT * FROM rules WHERE 1=1"
    params: list[Any] = []
    if pack_id:
        sql += " AND pack_id = ?"
        params.append(pack_id)
    if status:
        sql += " AND status = ?"
        params.append(status.upper())
    if needs_review_only:
        sql += " AND needs_human_review = 1"
    if term.strip():
        like = f"%{term.strip()}%"
        sql += " AND (rule_id LIKE ? OR rule_code LIKE ? OR title LIKE ? OR parameter LIKE ? OR notes LIKE ? OR remediation_note LIKE ?)"
        params.extend([like, like, like, like, like, like])
    sql += " ORDER BY CASE status WHEN 'APPROVED' THEN 0 WHEN 'DRAFT' THEN 1 ELSE 2 END, pack_id ASC, rule_id ASC"

    with db_session() as conn:
        pack_names = _pack_name_map(conn)
        rows = conn.execute(sql, params).fetchall()
        all_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM rules GROUP BY status").fetchall()

    rules = [_serialize_rule_row(r, pack_names) for r in rows]
    if source_type:
        wanted = source_type.upper()
        rules = [
            r
            for r in rules
            if str(r.get("source", {}).get("type", "")).upper() == wanted
            or str(r.get("source_type", "")).upper() == wanted
        ]
    counts = {r["status"]: r["cnt"] for r in all_rows}
    return {
        "total": len(rules),
        "counts_by_status": counts,
        "rules": rules,
    }


@router.post("/seed")
def seed_rules_endpoint():
    with db_session() as conn:
        res_clauses = seed_draft_rules(conn)
        res_packs = seed_guideline_packs_and_rules(conn)
    return {
        "created": res_clauses["created"],
        "skipped": res_clauses["skipped"],
        "total_specs": res_clauses["total_specs"],
        "multi_pack_created": res_packs["created"],
    }


@router.post("/draft-from-clause/{clause_id}", status_code=201)
def create_draft_from_clause_endpoint(clause_id: int):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM clauses WHERE id = ?", (clause_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Clause {clause_id} not found.")
        draft = build_draft_rule_from_clause(dict(row))
        src = draft["source"]
        req = RuleCreateRequest(
            rule_id=draft["rule_id"],
            title=draft["title"],
            source=RuleSource(
                type="NBC_2026",
                part=src.get("part") or None,
                clause_id=src.get("clause"),
                page=src.get("page"),
                has_table=bool(src.get("has_table")),
                has_figure=bool(src.get("has_figure")),
            ),
            target=RuleTarget(entity_type="building", filter={}),
            parameter=draft["parameter"],
            operator=draft["operator"] if draft["operator"] in (">=", "<=", "==", "between", "present", "count>=") else ">=",
            threshold=None,
            unit=None,
            severity=draft["severity"],
            check_type="numeric",
            needs_human_review=True,
            notes=draft["notes"],
            changed_by="clause_drafter",
        )
        created = create_rule(conn, req)
        conn.execute(
            """
            UPDATE rules
            SET pack_id = 'national_nbc_2026', rule_code = ?, source_type = 'nbc_clause',
                clause_id = ?, source_page = ?, visual_table_required = ?, remediation_note = ?
            WHERE rule_id = ?
            """,
            (
                src.get("clause") or created.rule_id,
                str(clause_id),
                src.get("page"),
                1 if (src.get("has_table") or src.get("has_figure")) else 0,
                draft["notes"],
                created.rule_id,
            ),
        )
        saved = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (created.rule_id,)).fetchone()
        return _serialize_rule_row(saved, _pack_name_map(conn))


@router.get("/export-yaml")
def export_yaml_endpoint(status: str | None = Query(None)):
    with db_session() as conn:
        yaml_text = export_rules_yaml(conn, status=status)
    return Response(
        content=yaml_text,
        media_type="application/x-yaml",
        headers={"Content-Disposition": "attachment; filename=nbc_rules_export.yaml"},
    )


@router.post("/import-yaml")
def import_yaml_endpoint(payload: dict[str, Any] = Body(...)):
    yaml_text = str(payload.get("yaml_text") or "")
    changed_by = str(payload.get("changed_by") or "yaml_import")
    if not yaml_text.strip():
        raise HTTPException(status_code=400, detail="yaml_text must not be empty.")
    try:
        with db_session() as conn:
            summary = import_rules_yaml(conn, yaml_text, changed_by=changed_by)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return summary


@router.post("/bulk-approve")
def bulk_approve_endpoint(payload: dict[str, Any] = Body(...)):
    rule_ids = payload.get("rule_ids") or []
    if not isinstance(rule_ids, list) or not rule_ids:
        raise HTTPException(status_code=400, detail="rule_ids list is required.")
    approved_by = str(payload.get("approved_by") or "").strip()

    approved: list[str] = []
    skipped: list[dict[str, str]] = []
    now = _utc_now_iso()

    with db_session() as conn:
        if not approved_by:
            row_rev = conn.execute("SELECT value FROM app_settings WHERE key = 'reviewer_name'").fetchone()
            approved_by = (row_rev["value"].strip() if row_rev and row_rev["value"].strip() else "Senior Architect")

        for rid in rule_ids:
            row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rid,)).fetchone()
            if row is None:
                skipped.append({"rule_id": str(rid), "reason": "Not found"})
                continue
            model = row_to_rule(row)
            t_min = row["threshold_min"]
            t_max = row["threshold_max"]
            eff_thresh = model.threshold
            if eff_thresh is None and t_min is not None:
                eff_thresh = [t_min, t_max] if (model.operator == "between" and t_max is not None) else t_min
            try:
                validated = validate_threshold_for_operator(model.operator, eff_thresh)
            except ValueError as exc:
                skipped.append({"rule_id": str(rid), "reason": str(exc)})
                continue

            conn.execute(
                """
                UPDATE rules
                SET threshold_json = ?, status = 'APPROVED', needs_human_review = 0,
                    approved_by = ?, approved_at = ?, version = version + 1, updated_at = ?
                WHERE rule_id = ?
                """,
                (json.dumps(validated), approved_by, now, now, rid),
            )
            approved.append(str(rid))

    return {"approved": approved, "skipped": skipped, "approved_by": approved_by}


@router.get("/{rule_id}")
def get_rule_endpoint(rule_id: str):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")
        return _serialize_rule_row(row, _pack_name_map(conn))


@router.post("", status_code=201)
def create_rule_endpoint(payload: dict[str, Any] = Body(...)):
    title = str(payload.get("title") or "").strip()
    parameter_key = str(payload.get("parameter_key") or payload.get("parameter") or "").strip()
    if not title or not parameter_key:
        raise HTTPException(status_code=400, detail="title and parameter_key are required.")

    pack_id = str(payload.get("pack_id") or "custom_firm_rules").strip()
    rule_code = str(payload.get("rule_code") or "").strip()
    source_type = str(payload.get("source_type") or ("manual" if pack_id == "custom_firm_rules" else "nbc_clause")).strip()
    clause_id = payload.get("clause_id")
    source_page = payload.get("source_page")
    occupancy_filter = str(payload.get("occupancy_filter") or "ALL").strip() or "ALL"
    min_height_m = payload.get("min_height_m")
    max_height_m = payload.get("max_height_m")
    operator = str(payload.get("operator") or ">=").strip()
    unit = payload.get("unit")
    severity = str(payload.get("severity") or "Major").strip() or "Major"
    if severity not in ("Critical", "Major", "Minor", "Advisory"):
        severity = "Major"
    visual_table_required = 1 if payload.get("visual_table_required") else 0
    remediation_note = str(payload.get("remediation_note") or payload.get("notes") or "").strip()

    t_min = payload.get("threshold_min")
    t_max = payload.get("threshold_max")
    threshold = payload.get("threshold")
    if threshold is None and t_min is not None:
        threshold = [float(t_min), float(t_max)] if (operator == "between" and t_max is not None) else float(t_min)
    elif threshold is not None and t_min is None and isinstance(threshold, (int, float)):
        t_min = float(threshold)

    raw_src = payload.get("source")
    if isinstance(raw_src, dict):
        src_obj = RuleSource(**raw_src)
    else:
        mapped_src_type = "NBC_2026" if pack_id == "national_nbc_2026" else ("FIRM_STANDARD" if pack_id == "custom_firm_rules" else "LOCAL_RULES")
        src_obj = RuleSource(
            type=mapped_src_type,
            clause_id=str(clause_id or rule_code or "") or None,
            page=int(source_page) if source_page else None,
            has_table=bool(visual_table_required),
        )

    raw_tgt = payload.get("target")
    tgt_obj = RuleTarget(**raw_tgt) if isinstance(raw_tgt, dict) else RuleTarget(entity_type="building", filter={})

    raw_rid = str(payload.get("rule_id") or "").strip()
    if not raw_rid:
        slug = re.sub(r"[^A-Za-z0-9]+", "_", rule_code or parameter_key).strip("_").upper()[:20]
        raw_rid = f"RULE_{slug}_{uuid.uuid4().hex[:6].upper()}"

    try:
        with db_session() as conn:
            req = RuleCreateRequest(
                rule_id=raw_rid,
                title=title,
                source=src_obj,
                target=tgt_obj,
                parameter=parameter_key,
                operator=operator,
                threshold=threshold,
                unit=unit,
                severity=severity,
                check_type=str(payload.get("check_type") or "numeric"),
                needs_human_review=True,
                notes=remediation_note,
                changed_by=str(payload.get("changed_by") or "architect"),
            )
            created = create_rule(conn, req)
            conn.execute(
                """
                UPDATE rules
                SET pack_id = ?, rule_code = ?, source_type = ?, clause_id = ?, source_page = ?,
                    occupancy_filter = ?, min_height_m = ?, max_height_m = ?,
                    threshold_min = ?, threshold_max = ?, visual_table_required = ?, remediation_note = ?
                WHERE rule_id = ?
                """,
                (
                    pack_id,
                    rule_code or created.rule_id,
                    source_type,
                    str(clause_id) if clause_id is not None else None,
                    int(source_page) if source_page is not None else None,
                    occupancy_filter,
                    float(min_height_m) if min_height_m not in (None, "") else None,
                    float(max_height_m) if max_height_m not in (None, "") else None,
                    float(t_min) if t_min not in (None, "") else None,
                    float(t_max) if t_max not in (None, "") else None,
                    visual_table_required,
                    remediation_note,
                    created.rule_id,
                ),
            )
            row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (created.rule_id,)).fetchone()
            return _serialize_rule_row(row, _pack_name_map(conn))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/{rule_id}")
def update_rule_endpoint(rule_id: str, payload: dict[str, Any] = Body(...)):
    now = _utc_now_iso()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")
        model = row_to_rule(row)

        title = str(payload.get("title") if payload.get("title") is not None else model.title).strip()
        parameter = str(payload.get("parameter_key") or payload.get("parameter") or model.parameter).strip()
        operator = str(payload.get("operator") or model.operator).strip()
        unit = payload["unit"] if "unit" in payload else model.unit
        severity = str(payload.get("severity") or model.severity).strip()
        pack_id = str(payload.get("pack_id") or row["pack_id"] or "national_nbc_2026").strip()
        rule_code = str(payload.get("rule_code") if payload.get("rule_code") is not None else (row["rule_code"] or model.rule_id)).strip()
        occupancy_filter = str(payload.get("occupancy_filter") or row["occupancy_filter"] or "ALL").strip()
        min_h = payload["min_height_m"] if "min_height_m" in payload else row["min_height_m"]
        max_h = payload["max_height_m"] if "max_height_m" in payload else row["max_height_m"]
        t_min = payload["threshold_min"] if "threshold_min" in payload else row["threshold_min"]
        t_max = payload["threshold_max"] if "threshold_max" in payload else row["threshold_max"]
        vis_req = int(bool(payload["visual_table_required"])) if "visual_table_required" in payload else int(row["visual_table_required"] or 0)
        rem_note = str(payload.get("remediation_note") if payload.get("remediation_note") is not None else (row["remediation_note"] or model.notes)).strip()

        threshold = model.threshold
        if "threshold" in payload:
            threshold = payload["threshold"]
        elif "threshold_min" in payload or "threshold_max" in payload:
            if t_min in (None, ""):
                threshold = None
                t_min = None
            elif operator == "between" and t_max not in (None, ""):
                threshold = [float(t_min), float(t_max)]
            else:
                threshold = float(t_min)

        conn.execute(
            """
            UPDATE rules
            SET title = ?, parameter = ?, operator = ?, threshold_json = ?, unit = ?,
                severity = ?, notes = ?, status = 'DRAFT', needs_human_review = 1,
                approved_by = NULL, approved_at = NULL, version = version + 1, updated_at = ?,
                pack_id = ?, rule_code = ?, occupancy_filter = ?, min_height_m = ?, max_height_m = ?,
                threshold_min = ?, threshold_max = ?, visual_table_required = ?, remediation_note = ?
            WHERE rule_id = ?
            """,
            (
                title,
                parameter,
                operator,
                json.dumps(threshold) if threshold is not None else None,
                unit,
                severity,
                rem_note,
                now,
                pack_id,
                rule_code,
                occupancy_filter,
                float(min_h) if min_h not in (None, "") else None,
                float(max_h) if max_h not in (None, "") else None,
                float(t_min) if t_min not in (None, "") else None,
                float(t_max) if t_max not in (None, "") else None,
                vis_req,
                rem_note,
                rule_id,
            ),
        )
        updated = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        return _serialize_rule_row(updated, _pack_name_map(conn))


@router.post("/{rule_id}/approve")
def approve_rule_endpoint(rule_id: str, payload: dict[str, Any] = Body(default={})):
    now = _utc_now_iso()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")

        model = row_to_rule(row)
        if "approved_by" in payload:
            reviewer = str(payload.get("approved_by") or "").strip()
            if not reviewer:
                raise HTTPException(status_code=400, detail="approved_by is required to approve a rule.")
        else:
            rev_row = conn.execute("SELECT value FROM app_settings WHERE key = 'reviewer_name'").fetchone()
            reviewer = rev_row["value"].strip() if rev_row and rev_row["value"].strip() else "Senior Architect"

        eff_op = str(payload.get("operator") or model.operator).strip()
        t_min = payload["threshold_min"] if "threshold_min" in payload else row["threshold_min"]
        t_max = payload["threshold_max"] if "threshold_max" in payload else row["threshold_max"]

        if "threshold" in payload:
            eff_threshold = payload["threshold"]
        elif "threshold_min" in payload or "threshold_max" in payload:
            if t_min in (None, ""):
                eff_threshold = None
            elif eff_op == "between" and t_max not in (None, ""):
                eff_threshold = [float(t_min), float(t_max)]
            else:
                eff_threshold = float(t_min)
        else:
            eff_threshold = model.threshold
            if eff_threshold is None and t_min is not None:
                eff_threshold = [float(t_min), float(t_max)] if (eff_op == "between" and t_max is not None) else float(t_min)

        try:
            validated = validate_threshold_for_operator(eff_op, eff_threshold)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        eff_unit = payload["unit"] if "unit" in payload else model.unit
        eff_notes = str(payload["notes"]).strip() if payload.get("notes") is not None else model.notes
        if isinstance(validated, (list, tuple)) and len(validated) == 2:
            t_min_store, t_max_store = float(validated[0]), float(validated[1])
        elif isinstance(validated, (int, float)):
            t_min_store, t_max_store = float(validated), t_max
        else:
            t_min_store, t_max_store = t_min, t_max

        conn.execute(
            """
            UPDATE rules
            SET operator = ?, threshold_json = ?, threshold_min = ?, threshold_max = ?,
                unit = ?, notes = ?, status = 'APPROVED', needs_human_review = 0,
                approved_by = ?, approved_at = ?, version = version + 1, updated_at = ?
            WHERE rule_id = ?
            """,
            (
                eff_op,
                json.dumps(validated),
                t_min_store,
                t_max_store,
                eff_unit,
                eff_notes,
                reviewer,
                now,
                now,
                rule_id,
            ),
        )
        updated = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        conn.execute(
            """
            INSERT INTO rule_versions (rule_id, version, rule_json, changed_by, changed_at, change_note)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (rule_id, int(updated["version"]), row_to_rule(updated).model_dump_json(), reviewer, now, "Approved rule"),
        )
        return _serialize_rule_row(updated, _pack_name_map(conn))


@router.post("/{rule_id}/revoke")
def revoke_rule_endpoint(rule_id: str):
    now = _utc_now_iso()
    with db_session() as conn:
        row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")
        conn.execute(
            """
            UPDATE rules
            SET status = 'DRAFT', needs_human_review = 1, approved_by = NULL, approved_at = NULL,
                version = version + 1, updated_at = ?
            WHERE rule_id = ?
            """,
            (now, rule_id),
        )
        updated = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
        return _serialize_rule_row(updated, _pack_name_map(conn))


@router.post("/{rule_id}/disable")
def disable_rule_endpoint(rule_id: str, req: RuleDisableRequest):
    try:
        with db_session() as conn:
            disabled = disable_rule(conn, rule_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return disabled.model_dump(mode="json")


@router.get("/{rule_id}/versions")
def get_rule_versions_endpoint(rule_id: str):
    with db_session() as conn:
        if get_rule(conn, rule_id) is None:
            raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")
        versions = get_rule_versions(conn, rule_id)
    return {"rule_id": rule_id, "versions": [v.model_dump(mode="json") for v in versions]}
