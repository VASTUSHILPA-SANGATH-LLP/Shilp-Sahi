"""Deterministic Phase 4 multi-guideline evaluator for drawing parameters."""

from __future__ import annotations

import json
import sqlite3
from typing import Any
import uuid


def _format_required_text(operator: str, t_min: float | None, t_max: float | None, unit: str) -> str:
    if operator == "between" and t_min is not None and t_max is not None:
        return f"{t_min:g} {unit} - {t_max:g} {unit}".strip()
    if t_min is not None:
        return f"{operator} {t_min:g} {unit}".strip()
    return f"{operator} (verify threshold)"


_SITE_ONLY_PARAMS = {
    "access_road_width_m",
    "buffer_setback_m",
    "parking_ecs_total",
    "percolation_pit_count",
    "fire_water_tank_litres",
    "domestic_water_tank_litres",
}
_ELEVATION_SECTION_PARAMS = {
    "parapet_height_m",
    "building_height_m",
    "floor_to_floor_height_m",
}
_MEASURABLE_PLAN_PARAMS = {"max_travel_distance_m", "staircase_width_m", "corridor_width_m"}
_DRAWN_PLAN_PARAMS = {"exit_count", "wc_count", "wash_basin_count"}


def _infer_missing_reason(param_key: str, sheet_type: str | None, param_data: dict[str, Any]) -> str:
    st = (sheet_type or "").strip().lower()
    if st == "floor_plan" and (param_key in _SITE_ONLY_PARAMS or param_key in _ELEVATION_SECTION_PARAMS):
        return "NOT_EXPECTED_ON_SHEET"
    if st in ("master_plan", "road_section") and param_key not in _SITE_ONLY_PARAMS:
        return "NOT_EXPECTED_ON_SHEET"
    if param_key in _MEASURABLE_PLAN_PARAMS:
        return "NEEDS_MEASURING"
    if param_key in _DRAWN_PLAN_PARAMS:
        return "NOT_DRAWN"
    src = str(param_data.get("source") or "").lower()
    if "schedule" in src or "pdf" in src:
        return "COULD_NOT_READ"
    return "NEEDS_INPUT"


def _as_param_dict(entry: Any) -> dict[str, Any]:
    if isinstance(entry, dict):
        return entry
    if entry is None or entry == "":
        return {}
    return {"value": entry}


def evaluate_drawing_run(
    conn: sqlite3.Connection,
    run_id: str,
    selected_packs: list[str],
    occupancy_group: str,
    extracted_params: dict[str, Any],
    sheet_type: str | None = None,
) -> dict[str, Any]:
    """Evaluate all APPROVED rules in selected_packs deterministically against extracted_params."""
    if not selected_packs:
        selected_packs = ["national_nbc_2026"]

    placeholders = ",".join("?" for _ in selected_packs)
    sql = f"""
        SELECT r.*, p.name AS pack_name
        FROM rules r
        JOIN guideline_packs p ON p.id = r.pack_id
        WHERE r.pack_id IN ({placeholders}) AND r.status = 'APPROVED'
        ORDER BY p.is_default DESC, r.pack_id ASC, r.rule_code ASC
    """
    rule_rows = conn.execute(sql, selected_packs).fetchall()

    # Check if building_height_m is available for height applicability bounds
    bh_entry = _as_param_dict(extracted_params.get("building_height_m"))
    bh_raw = bh_entry.get("value")
    try:
        building_height_m = float(bh_raw) if bh_raw is not None and bh_raw != "" else None
    except (TypeError, ValueError):
        building_height_m = None

    findings: list[dict[str, Any]] = []
    issue_seq = 0
    counts = {
        "PASS": 0,
        "FAIL": 0,
        "REVIEW_REQUIRED": 0,
        "INSUFFICIENT_DATA": 0,
        "NOT_APPLICABLE": 0,
    }

    occ_norm = (occupancy_group or "Residential").strip().lower()

    for row in rule_rows:
        rule_id = row["rule_id"]
        pack_name = row["pack_name"]
        rule_code = row["rule_code"] or rule_id
        title = row["title"]
        severity = row["severity"] or "Major"
        param_key = row["parameter"]
        operator = row["operator"]
        unit = row["unit"] or ""
        t_min = row["threshold_min"]
        t_max = row["threshold_max"]
        if t_min is None and row["threshold_json"]:
            parsed_t = json.loads(row["threshold_json"])
            if isinstance(parsed_t, (list, tuple)) and len(parsed_t) == 2:
                t_min, t_max = float(parsed_t[0]), float(parsed_t[1])
            elif isinstance(parsed_t, (int, float)):
                t_min = float(parsed_t)

        req_text = _format_required_text(operator, t_min, t_max, unit)
        remediation = row["remediation_note"] or row["notes"] or ""
        param_data = _as_param_dict(extracted_params.get(param_key))
        raw_val = param_data.get("value")
        page_number = int(param_data.get("page_number") or 1)
        bbox = param_data.get("bbox")
        location_label = param_data.get("location_label") or ""

        # 1. Applicability check
        occ_filter = (row["occupancy_filter"] or "ALL").strip()
        min_h = row["min_height_m"]
        max_h = row["max_height_m"]
        applicable = True
        if occ_filter.upper() != "ALL" and occ_filter.lower() not in occ_norm:
            applicable = False
        if applicable and min_h is not None and building_height_m is not None and building_height_m < float(min_h):
            applicable = False
        if applicable and max_h is not None and building_height_m is not None and building_height_m > float(max_h):
            applicable = False

        st_norm = (sheet_type or "").strip().lower()
        if st_norm == "floor_plan" and param_key in _SITE_ONLY_PARAMS:
            applicable = False
        if st_norm == "architectural_bim" and param_key in _SITE_ONLY_PARAMS and (raw_val is None or raw_val == ""):
            applicable = False

        missing_reason: str | None = None
        if not applicable:
            status = "NOT_APPLICABLE"
            measured_num = None
            issue_code = None
        elif int(row["visual_table_required"] or 0) == 1:
            status = "REVIEW_REQUIRED"
            try:
                measured_num = float(raw_val) if raw_val not in (None, "") else None
            except (TypeError, ValueError):
                measured_num = None
            issue_seq += 1
            issue_code = f"ISS-{issue_seq:03d}"
        elif raw_val is None or raw_val == "":
            status = "INSUFFICIENT_DATA"
            missing_reason = _infer_missing_reason(param_key, sheet_type, param_data)
            measured_num = None
            issue_code = None
        else:
            try:
                measured_num = float(raw_val)
            except (TypeError, ValueError):
                measured_num = None
            if measured_num is None:
                status = "INSUFFICIENT_DATA"
                missing_reason = _infer_missing_reason(param_key, sheet_type, param_data)
                issue_code = None
            else:
                eps = 1e-6
                passed = False
                if operator == ">=" and t_min is not None:
                    passed = measured_num + eps >= float(t_min)
                elif operator == "<=" and t_min is not None:
                    passed = measured_num - eps <= float(t_min)
                elif operator == "==" and t_min is not None:
                    passed = abs(measured_num - float(t_min)) <= 1e-4
                elif operator == "between" and t_min is not None and t_max is not None:
                    passed = (float(t_min) - eps) <= measured_num <= (float(t_max) + eps)

                if passed:
                    status = "PASS"
                    issue_code = None
                else:
                    status = "FAIL"
                    issue_seq += 1
                    issue_code = f"ISS-{issue_seq:03d}"

        counts[status] += 1
        findings.append(
            {
                "id": f"FND-{uuid.uuid4().hex[:10].upper()}",
                "run_id": run_id,
                "issue_code": issue_code,
                "rule_id": rule_id,
                "pack_name": pack_name,
                "rule_code": rule_code,
                "rule_title": title,
                "severity": severity,
                "status": status,
                "missing_reason": missing_reason,
                "clause_id": row["clause_id"],
                "source_page": row["source_page"],
                "measured_value": measured_num,
                "required_text": req_text,
                "unit": unit,
                "page_number": page_number,
                "bbox_json": json.dumps(bbox) if bbox else None,
                "location_label": location_label,
                "remediation_note": remediation,
                "reviewer_signoff_note": None,
            }
        )

    return {
        "findings": findings,
        "summary_counts": counts,
        "total_rules_evaluated": len(rule_rows),
        "issues_flagged": issue_seq,
    }
