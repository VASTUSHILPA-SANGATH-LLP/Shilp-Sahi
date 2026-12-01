"""API endpoints for deterministic rule management, YAML export/import, and human approval."""

from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import Response

from ..db.database import db_session
from ..rules.drafter import build_draft_rule_from_clause
from ..rules.models import (
    RuleApproveRequest,
    RuleCreateRequest,
    RuleDisableRequest,
    RuleSource,
    RuleTarget,
    RuleUpdateRequest,
)
from ..rules.seeder import seed_draft_rules
from ..rules.store import (
    approve_rule,
    create_rule,
    disable_rule,
    export_rules_yaml,
    get_rule,
    get_rule_versions,
    import_rules_yaml,
    list_rules,
    update_rule,
)

router = APIRouter(prefix="/api/rules", tags=["rules"])


@router.get("")
def get_rules_endpoint(
    status: str | None = Query(None),
    source_type: str | None = Query(None),
    search: str | None = Query(None),
    needs_review_only: bool = Query(False),
):
    with db_session() as conn:
        rules = list_rules(
            conn,
            status=status,
            source_type=source_type,
            search=search,
            needs_review_only=needs_review_only,
        )
        all_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM rules GROUP BY status").fetchall()
    counts = {r["status"]: r["cnt"] for r in all_rows}
    return {
        "total": len(rules),
        "counts_by_status": counts,
        "rules": [r.model_dump(mode="json") for r in rules],
    }


@router.post("/seed")
def seed_rules_endpoint():
    with db_session() as conn:
        result = seed_draft_rules(conn)
    return result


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
    return created.model_dump(mode="json")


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


@router.get("/{rule_id}")
def get_rule_endpoint(rule_id: str):
    with db_session() as conn:
        rule = get_rule(conn, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail=f"Rule '{rule_id}' not found.")
    return rule.model_dump(mode="json")


@router.post("", status_code=201)
def create_rule_endpoint(req: RuleCreateRequest):
    try:
        with db_session() as conn:
            created = create_rule(conn, req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return created.model_dump(mode="json")


@router.put("/{rule_id}")
def update_rule_endpoint(rule_id: str, req: RuleUpdateRequest):
    try:
        with db_session() as conn:
            updated = update_rule(conn, rule_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return updated.model_dump(mode="json")


@router.post("/{rule_id}/approve")
def approve_rule_endpoint(rule_id: str, req: RuleApproveRequest):
    try:
        with db_session() as conn:
            approved = approve_rule(conn, rule_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return approved.model_dump(mode="json")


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
