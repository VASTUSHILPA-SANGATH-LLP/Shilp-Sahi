"""SQLite + YAML persistence store for compliance rules with human-approval enforcement."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import re
import sqlite3
from typing import Any
import uuid

import yaml

from .models import (
    AppliesIfCondition,
    RuleApproveRequest,
    RuleCreateRequest,
    RuleDisableRequest,
    RuleModel,
    RuleSource,
    RuleTarget,
    RuleUpdateRequest,
    RuleVersionRecord,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_source(raw: dict[str, Any] | None) -> RuleSource:
    raw = dict(raw or {})
    source_type = raw.get("type") or raw.get("source_type") or "NBC_2026"
    clause_id = raw.get("clause_id") or raw.get("clause")
    return RuleSource(
        type=source_type,
        part=raw.get("part"),
        clause_id=clause_id,
        page=raw.get("page"),
        quote=raw.get("quote"),
        has_table=bool(raw.get("has_table", False)),
        has_figure=bool(raw.get("has_figure", False)),
    )


def _normalize_target(raw: dict[str, Any] | None) -> RuleTarget:
    raw = dict(raw or {})
    entity_type = raw.get("entity_type") or raw.get("entity") or "building"
    flt = raw.get("filter")
    if not isinstance(flt, dict):
        flt = {}
    return RuleTarget(entity_type=entity_type, filter=flt)


def _normalize_applies_if(raw: list[Any] | None) -> list[AppliesIfCondition]:
    out: list[AppliesIfCondition] = []
    for item in raw or []:
        if isinstance(item, AppliesIfCondition):
            out.append(item)
        elif isinstance(item, dict) and item.get("attribute"):
            out.append(
                AppliesIfCondition(
                    attribute=str(item["attribute"]),
                    operator=item.get("operator", "=="),
                    value=item.get("value"),
                )
            )
    return out


def row_to_rule(row: sqlite3.Row) -> RuleModel:
    """Convert a SQLite row from `rules` into a validated RuleModel."""
    source = _normalize_source(json.loads(row["source_json"]))
    applies_if = _normalize_applies_if(json.loads(row["applies_if_json"] or "[]"))
    target = _normalize_target(json.loads(row["target_json"]))
    threshold = json.loads(row["threshold_json"]) if row["threshold_json"] is not None else None
    return RuleModel(
        rule_id=row["rule_id"],
        title=row["title"],
        source=source,
        applies_if=applies_if,
        target=target,
        parameter=row["parameter"],
        operator=row["operator"],
        threshold=threshold,
        unit=row["unit"],
        severity=row["severity"],
        check_type=row["check_type"],
        needs_human_review=bool(row["needs_human_review"]),
        status=row["status"],
        approved_by=row["approved_by"],
        approved_at=row["approved_at"],
        notes=row["notes"] or "",
        version=int(row["version"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _record_version(
    conn: sqlite3.Connection,
    rule: RuleModel,
    changed_by: str,
    change_note: str,
) -> None:
    conn.execute(
        """
        INSERT INTO rule_versions (rule_id, version, rule_json, changed_by, changed_at, change_note)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            rule.rule_id,
            rule.version,
            rule.model_dump_json(),
            changed_by or "system",
            utc_now_iso(),
            change_note,
        ),
    )


def list_rules(
    conn: sqlite3.Connection,
    status: str | None = None,
    source_type: str | None = None,
    search: str | None = None,
    needs_review_only: bool = False,
) -> list[RuleModel]:
    sql = "SELECT * FROM rules WHERE 1=1"
    params: list[Any] = []
    if status:
        sql += " AND status = ?"
        params.append(status.upper())
    if needs_review_only:
        sql += " AND needs_human_review = 1"
    if search:
        like = f"%{search.strip()}%"
        sql += " AND (rule_id LIKE ? OR title LIKE ? OR parameter LIKE ? OR notes LIKE ? OR source_json LIKE ?)"
        params.extend([like, like, like, like, like])
    sql += " ORDER BY CASE status WHEN 'APPROVED' THEN 0 WHEN 'DRAFT' THEN 1 ELSE 2 END, rule_id ASC"
    rows = conn.execute(sql, params).fetchall()
    rules = [row_to_rule(r) for r in rows]
    if source_type:
        wanted = source_type.upper()
        rules = [r for r in rules if r.source.type.upper() == wanted]
    return rules


def get_rule(conn: sqlite3.Connection, rule_id: str) -> RuleModel | None:
    row = conn.execute("SELECT * FROM rules WHERE rule_id = ?", (rule_id,)).fetchone()
    return row_to_rule(row) if row else None


def _insert_rule_row(conn: sqlite3.Connection, rule: RuleModel, changed_by: str, change_note: str) -> RuleModel:
    now = utc_now_iso()
    created_at = rule.created_at or now
    updated_at = rule.updated_at or now
    stored = rule.model_copy(update={"created_at": created_at, "updated_at": updated_at})
    conn.execute(
        """
        INSERT INTO rules (
            rule_id, title, source_json, applies_if_json, target_json,
            parameter, operator, threshold_json, unit, severity, check_type,
            needs_human_review, status, approved_by, approved_at, notes,
            version, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            stored.rule_id,
            stored.title,
            stored.source.model_dump_json(),
            json.dumps([c.model_dump() for c in stored.applies_if]),
            stored.target.model_dump_json(),
            stored.parameter,
            stored.operator,
            json.dumps(stored.threshold) if stored.threshold is not None else None,
            stored.unit,
            stored.severity,
            stored.check_type,
            1 if stored.needs_human_review else 0,
            stored.status,
            stored.approved_by,
            stored.approved_at,
            stored.notes,
            stored.version,
            created_at,
            updated_at,
        ),
    )
    _record_version(conn, stored, changed_by, change_note)
    return stored


def create_rule(conn: sqlite3.Connection, req: RuleCreateRequest) -> RuleModel:
    """Create a new rule. New rules always enter as DRAFT awaiting human approval."""
    if req.rule_id and req.rule_id.strip():
        rule_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", req.rule_id.strip()).upper()
    else:
        slug = re.sub(r"[^A-Za-z0-9]+", "_", req.parameter or req.title).strip("_").upper()[:24]
        rule_id = f"RULE_{slug or 'CUSTOM'}_{uuid.uuid4().hex[:6].upper()}"

    if get_rule(conn, rule_id) is not None:
        raise ValueError(f"Rule '{rule_id}' already exists.")

    model = RuleModel(
        rule_id=rule_id,
        title=req.title.strip(),
        source=req.source,
        applies_if=req.applies_if,
        target=req.target,
        parameter=req.parameter.strip(),
        operator=req.operator,
        threshold=req.threshold,
        unit=req.unit,
        severity=req.severity,
        check_type=req.check_type,
        needs_human_review=True,
        status="DRAFT",
        approved_by=None,
        approved_at=None,
        notes=req.notes.strip(),
        version=1,
    )
    return _insert_rule_row(conn, model, req.changed_by, "Created draft rule")


def update_rule(conn: sqlite3.Connection, rule_id: str, req: RuleUpdateRequest) -> RuleModel:
    """Update a rule and bump its version. Editing core criteria resets approval to DRAFT."""
    existing = get_rule(conn, rule_id)
    if existing is None:
        raise KeyError(f"Rule '{rule_id}' not found.")

    updates: dict[str, Any] = {}
    for field in (
        "title",
        "source",
        "applies_if",
        "target",
        "parameter",
        "operator",
        "unit",
        "severity",
        "check_type",
        "needs_human_review",
        "notes",
    ):
        val = getattr(req, field)
        if val is not None:
            updates[field] = val

    # Threshold explicitly sent in payload may overwrite existing value (including clearing to None)
    fields_set = req.model_fields_set
    if "threshold" in fields_set:
        updates["threshold"] = req.threshold

    core_changed = any(
        k in fields_set
        for k in ("source", "applies_if", "target", "parameter", "operator", "threshold", "unit", "check_type")
    )

    if req.status == "DISABLED":
        updates["status"] = "DISABLED"
    elif req.status == "APPROVED":
        raise ValueError("Use the approve endpoint with approved_by and non-null threshold to approve a rule.")
    elif existing.status == "APPROVED" and core_changed:
        updates["status"] = "DRAFT"
        updates["approved_by"] = None
        updates["approved_at"] = None
        updates["needs_human_review"] = True
    elif req.status == "DRAFT":
        updates["status"] = "DRAFT"
        updates["approved_by"] = None
        updates["approved_at"] = None
        updates["needs_human_review"] = True

    updates["version"] = existing.version + 1
    updates["updated_at"] = utc_now_iso()

    updated = existing.model_copy(update=updates)
    conn.execute(
        """
        UPDATE rules SET
            title = ?, source_json = ?, applies_if_json = ?, target_json = ?,
            parameter = ?, operator = ?, threshold_json = ?, unit = ?,
            severity = ?, check_type = ?, needs_human_review = ?, status = ?,
            approved_by = ?, approved_at = ?, notes = ?, version = ?, updated_at = ?
        WHERE rule_id = ?
        """,
        (
            updated.title,
            updated.source.model_dump_json(),
            json.dumps([c.model_dump() for c in updated.applies_if]),
            updated.target.model_dump_json(),
            updated.parameter,
            updated.operator,
            json.dumps(updated.threshold) if updated.threshold is not None else None,
            updated.unit,
            updated.severity,
            updated.check_type,
            1 if updated.needs_human_review else 0,
            updated.status,
            updated.approved_by,
            updated.approved_at,
            updated.notes,
            updated.version,
            updated.updated_at,
            rule_id,
        ),
    )
    _record_version(conn, updated, req.changed_by, req.change_note or "Updated rule")
    return updated


def validate_threshold_for_operator(operator: str, threshold: Any) -> Any:
    """Validate threshold shape for deterministic evaluation."""
    if threshold is None:
        raise ValueError("Cannot approve rule without a non-null threshold.")
    if isinstance(threshold, str) and not threshold.strip():
        raise ValueError("Cannot approve rule with an empty threshold string.")

    if operator == "between":
        if not isinstance(threshold, (list, tuple)) or len(threshold) != 2:
            raise ValueError("Operator 'between' requires a 2-value range [min, max].")
        try:
            low = float(threshold[0])
            high = float(threshold[1])
        except (TypeError, ValueError) as exc:
            raise ValueError("Operator 'between' bounds must be numeric.") from exc
        if low > high:
            raise ValueError("Operator 'between' minimum bound must be <= maximum bound.")
        return [low, high]

    if operator in (">=", "<=", "count>="):
        if isinstance(threshold, bool):
            raise ValueError(f"Operator '{operator}' requires a numeric threshold, not boolean.")
        try:
            return float(threshold)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Operator '{operator}' requires a numeric threshold.") from exc

    return threshold


def approve_rule(conn: sqlite3.Connection, rule_id: str, req: RuleApproveRequest) -> RuleModel:
    """Approve a rule after human verification of source clause and threshold."""
    existing = get_rule(conn, rule_id)
    if existing is None:
        raise KeyError(f"Rule '{rule_id}' not found.")

    reviewer = (req.approved_by or "").strip()
    if not reviewer:
        raise ValueError("approved_by is required to approve a rule.")

    effective_op = req.operator or existing.operator
    effective_threshold = req.threshold if "threshold" in req.model_fields_set else existing.threshold
    validated_threshold = validate_threshold_for_operator(effective_op, effective_threshold)

    effective_unit = req.unit if "unit" in req.model_fields_set else existing.unit
    effective_notes = req.notes if req.notes is not None else existing.notes
    now = utc_now_iso()

    updated = existing.model_copy(
        update={
            "operator": effective_op,
            "threshold": validated_threshold,
            "unit": effective_unit,
            "notes": effective_notes,
            "status": "APPROVED",
            "needs_human_review": False,
            "approved_by": reviewer,
            "approved_at": now,
            "version": existing.version + 1,
            "updated_at": now,
        }
    )

    conn.execute(
        """
        UPDATE rules SET
            operator = ?, threshold_json = ?, unit = ?, notes = ?,
            status = 'APPROVED', needs_human_review = 0,
            approved_by = ?, approved_at = ?, version = ?, updated_at = ?
        WHERE rule_id = ?
        """,
        (
            updated.operator,
            json.dumps(updated.threshold),
            updated.unit,
            updated.notes,
            updated.approved_by,
            updated.approved_at,
            updated.version,
            updated.updated_at,
            rule_id,
        ),
    )
    _record_version(conn, updated, reviewer, req.change_note or "Approved rule")
    return updated


def disable_rule(conn: sqlite3.Connection, rule_id: str, req: RuleDisableRequest) -> RuleModel:
    """Disable a rule so it is excluded from execution while keeping rule coverage trace."""
    existing = get_rule(conn, rule_id)
    if existing is None:
        raise KeyError(f"Rule '{rule_id}' not found.")
    now = utc_now_iso()
    updated = existing.model_copy(
        update={
            "status": "DISABLED",
            "version": existing.version + 1,
            "updated_at": now,
        }
    )
    conn.execute(
        "UPDATE rules SET status = 'DISABLED', version = ?, updated_at = ? WHERE rule_id = ?",
        (updated.version, updated.updated_at, rule_id),
    )
    _record_version(conn, updated, req.changed_by, req.change_note)
    return updated


def get_rule_versions(conn: sqlite3.Connection, rule_id: str) -> list[RuleVersionRecord]:
    rows = conn.execute(
        "SELECT * FROM rule_versions WHERE rule_id = ? ORDER BY version DESC, id DESC",
        (rule_id,),
    ).fetchall()
    return [
        RuleVersionRecord(
            id=int(r["id"]),
            rule_id=r["rule_id"],
            version=int(r["version"]),
            rule_json=json.loads(r["rule_json"]),
            changed_by=r["changed_by"],
            changed_at=r["changed_at"],
            change_note=r["change_note"],
        )
        for r in rows
    ]


def export_rules_yaml(conn: sqlite3.Connection, status: str | None = None) -> str:
    """Export rules to clean YAML for offline review and version control."""
    rules = list_rules(conn, status=status)
    payload = {"rules": [r.model_dump(mode="json") for r in rules]}
    return yaml.safe_dump(payload, sort_keys=False, allow_unicode=False)


def import_rules_yaml(
    conn: sqlite3.Connection,
    yaml_text: str,
    changed_by: str = "yaml_import",
) -> dict[str, int]:
    """Import rules from YAML. Imported rules always enter or revert to DRAFT for review."""
    data = yaml.safe_load(yaml_text) or {}
    items = data.get("rules") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("YAML must contain a 'rules' list or top-level list of rule objects.")

    inserted = 0
    updated = 0
    for item in items:
        if not isinstance(item, dict) or not item.get("rule_id"):
            continue
        source = _normalize_source(item.get("source"))
        target = _normalize_target(item.get("target"))
        applies_if = _normalize_applies_if(item.get("applies_if"))
        existing = get_rule(conn, str(item["rule_id"]))
        if existing is None:
            model = RuleModel(
                rule_id=str(item["rule_id"]),
                title=str(item.get("title") or item["rule_id"]),
                source=source,
                applies_if=applies_if,
                target=target,
                parameter=str(item.get("parameter") or "tbd_parameter"),
                operator=item.get("operator", ">="),
                threshold=item.get("threshold"),
                unit=item.get("unit"),
                severity=item.get("severity", "Major"),
                check_type=item.get("check_type", "numeric"),
                needs_human_review=True,
                status="DRAFT",
                approved_by=None,
                approved_at=None,
                notes=str(item.get("notes") or ""),
                version=1,
            )
            _insert_rule_row(conn, model, changed_by, "Imported from YAML as DRAFT")
            inserted += 1
        else:
            req = RuleUpdateRequest(
                title=item.get("title"),
                source=source,
                applies_if=applies_if,
                target=target,
                parameter=item.get("parameter"),
                operator=item.get("operator"),
                threshold=item.get("threshold"),
                unit=item.get("unit"),
                severity=item.get("severity"),
                check_type=item.get("check_type"),
                notes=item.get("notes"),
                status="DRAFT",
                changed_by=changed_by,
                change_note="Updated from YAML import (reset to DRAFT for approval)",
            )
            update_rule(conn, existing.rule_id, req)
            updated += 1
    return {"inserted": inserted, "updated": updated}
