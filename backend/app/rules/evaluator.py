"""Deterministic Phase 4 multi-guideline evaluator for drawing parameters."""

from __future__ import annotations

import json
import math
import sqlite3
from typing import Any
import uuid

from .national_registry import evaluate_national_rules


def _format_required_text(operator: str, t_min: float | None, t_max: float | None, unit: str) -> str:
    if operator == "between" and t_min is not None and t_max is not None:
        return f"{t_min:g} {unit} - {t_max:g} {unit}".strip()
    if t_min is not None:
        return f"{operator} {t_min:g} {unit}".strip()
    return f"{operator} (verify threshold)"


_SITE_ONLY_PARAMS = {
    "access_road_width_m",
    "road_turning_radius_m",
    "fire_truck_clearance_m",
    "inter_building_distance_m",
    "buffer_setback_m",
    "front_setback_m",
    "parking_ecs_total",
    "car_parking_count",
    "two_wheeler_parking_count",
    "percolation_pit_count",
    "dense_landscape_area_sqm",
    "far_ratio",
    "plot_area_sqm",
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


def _compute_sanitary_requirements(
    occ_norm: str,
    male_pop: int,
    female_pop: int,
) -> dict[str, tuple[int, str]]:
    """Return required (wc_min, urinal_min, basin_min) with NBC SP 7 basis text."""
    total = male_pop + female_pop
    if "business" in occ_norm or "mercantile" in occ_norm or "office" in occ_norm:
        m_wc = max(1, math.ceil(male_pop / 25)) if male_pop > 0 else 0
        f_wc = max(1, math.ceil(female_pop / 15)) if female_pop > 0 else 0
        urinals = 0 if male_pop <= 6 else (1 if male_pop <= 20 else (2 if male_pop <= 45 else math.ceil(male_pop / 25)))
        basins = max(1, math.ceil(total / 25))
        basis = f"Office/Business ({male_pop}M + {female_pop}F)"
    elif any(k in occ_norm for k in ("educational", "institutional", "assembly")):
        m_wc = max(1, math.ceil(male_pop / 40)) if male_pop > 0 else 0
        f_wc = max(1, math.ceil(female_pop / 25)) if female_pop > 0 else 0
        urinals = max(1, math.ceil(male_pop / 25)) if male_pop > 6 else 0
        basins = max(1, math.ceil(total / 40))
        basis = f"Public/Institutional ({male_pop}M + {female_pop}F)"
    else:
        wc_req = max(1, math.ceil(total / 4))
        m_wc, f_wc = math.ceil(wc_req / 2), math.floor(wc_req / 2)
        urinals = 0
        basins = max(1, math.ceil(total / 6))
        basis = f"Residential ({male_pop}M + {female_pop}F)"
    return {
        "wc_count": (m_wc + f_wc, f">= {m_wc + f_wc} ({m_wc}M + {f_wc}F, {basis})"),
        "urinal_count": (urinals, f">= {urinals} ({basis})"),
        "wash_basin_count": (basins, f">= {basins} ({basis})"),
    }


def _check_value_passes(val: float, operator: str, t_min: float | None, t_max: float | None) -> bool:
    eps = 1e-6
    if operator == ">=" and t_min is not None:
        return val + eps >= float(t_min)
    if operator == ">" and t_min is not None:
        return val > float(t_min) + eps
    if operator == "<=" and t_min is not None:
        return val - eps <= float(t_min)
    if operator == "<" and t_min is not None:
        return val < float(t_min) - eps
    if operator == "==" and t_min is not None:
        return abs(val - float(t_min)) <= 1e-4
    if operator == "between" and t_min is not None and t_max is not None:
        return (float(t_min) - eps) <= val <= (float(t_max) + eps)
    return False


def evaluate_drawing_run(
    conn: sqlite3.Connection,
    run_id: str,
    selected_packs: list[str],
    occupancy_group: str,
    extracted_params: dict[str, Any],
    sheet_type: str | None = None,
) -> dict[str, Any]:
    """Evaluate all active rules in selected_packs deterministically (no Draft/Approved gate)."""
    if not selected_packs:
        selected_packs = ["national_nbc_2026"]

    findings: list[dict[str, Any]] = []
    issue_seq = 0
    counts = {
        "PASS": 0,
        "FAIL": 0,
        "REVIEW_REQUIRED": 0,
        "INSUFFICIENT_DATA": 0,
        "NOT_APPLICABLE": 0,
    }
    building_profile: dict[str, Any] = {}
    coverage_summary: dict[str, Any] = {}

    if "national_nbc_2026" in selected_packs:
        nat_res = evaluate_national_rules(
            run_id=run_id,
            occupancy_group=occupancy_group,
            extracted_params=extracted_params,
        )
        findings.extend(nat_res["findings"])
        for k, v in nat_res["summary_counts"].items():
            counts[k] = counts.get(k, 0) + v
        issue_seq = nat_res["issues_flagged"]
        building_profile = nat_res["building_profile"]
        coverage_summary = nat_res["coverage_summary"]

    other_packs = [p for p in selected_packs if p != "national_nbc_2026"]
    if not other_packs:
        return {
            "findings": findings,
            "summary_counts": counts,
            "total_rules_evaluated": len(findings),
            "issues_flagged": issue_seq,
            "building_profile": building_profile,
            "coverage_summary": coverage_summary,
        }

    placeholders = ",".join("?" for _ in other_packs)
    sql = f"""
        SELECT r.*, p.name AS pack_name
        FROM rules r
        JOIN guideline_packs p ON p.id = r.pack_id
        WHERE r.pack_id IN ({placeholders})
          AND (r.threshold_min IS NOT NULL OR (r.threshold_json IS NOT NULL AND r.threshold_json != 'null'))
        ORDER BY p.is_default DESC, r.pack_id ASC, r.rule_code ASC
    """
    rule_rows = conn.execute(sql, other_packs).fetchall()

    # Check if building_height_m is available for height applicability bounds
    bh_entry = _as_param_dict(extracted_params.get("building_height_m"))
    bh_raw = bh_entry.get("value")
    try:
        building_height_m = float(bh_raw) if bh_raw is not None and bh_raw != "" else None
    except (TypeError, ValueError):
        building_height_m = None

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
        bbox = param_data.get("bbox") or param_data.get("element_box")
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
                passed = _check_value_passes(measured_num, operator, t_min, t_max)

                if passed:
                    status = "PASS"
                    issue_code = None
                else:
                    status = "FAIL"
                    issue_seq += 1
                    issue_code = f"ISS-{issue_seq:03d}"

        bbox_out = dict(bbox) if isinstance(bbox, dict) else ({} if param_data.get("items") else bbox)
        raw_cands = []
        if isinstance(bbox_out, dict):
            raw_cands = bbox_out.pop("candidates", None) or param_data.get("items") or []
        if isinstance(bbox_out, dict) and isinstance(raw_cands, list) and raw_cands:
            is_count_param = param_key.endswith("_count") or unit.lower() == "count"
            diag_items: list[dict[str, Any]] = []
            failing_guids: list[str] = []
            failing_eids: list[str] = []
            for c in raw_cands:
                if not isinstance(c, dict):
                    continue
                item_copy = {
                    "guid": str(c.get("guid") or ""),
                    "eid": str(c.get("eid") or ""),
                    "story": str(c.get("story") or ""),
                    "val": c.get("val"),
                    "unit": str(c.get("unit") or unit or ""),
                    "detail": str(c.get("detail") or ""),
                    "origin": str(c.get("origin") or "bim"),
                }
                if not is_count_param and item_copy["val"] is not None:
                    try:
                        c_val = float(item_copy["val"])
                        item_ok = _check_value_passes(c_val, operator, t_min, t_max)
                        item_copy["status"] = "PASS" if item_ok else "FAIL"
                        if not item_ok and item_copy["guid"] and item_copy["guid"] not in failing_guids:
                            failing_guids.append(item_copy["guid"])
                            if item_copy["eid"]:
                                failing_eids.append(item_copy["eid"])
                    except (TypeError, ValueError):
                        item_copy["status"] = "INFO"
                else:
                    item_copy["status"] = "INFO"
                diag_items.append(item_copy)

            # Put FAIL items first so the architect sees offending elements immediately
            diag_items.sort(key=lambda x: (0 if x.get("status") == "FAIL" else (1 if x.get("status") == "PASS" else 2)))
            bbox_out["items"] = diag_items[:250]
            all_guids = list(dict.fromkeys(it["guid"] for it in diag_items if it.get("guid")))
            if all_guids:
                bbox_out["all_guids"] = all_guids
            if failing_guids:
                bbox_out["failing_guids"] = failing_guids
                bbox_out["failing_eids"] = failing_eids
                if len(failing_guids) > 1:
                    preview_ids = ", ".join(failing_eids[:4]) + ("..." if len(failing_eids) > 4 else "")
                    suffix = f"{len(failing_guids)} elements fail" + (f" ({preview_ids})" if preview_ids else "")
                    location_label = f"{location_label} · {suffix}" if location_label else suffix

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
                "bbox_json": json.dumps(bbox_out) if bbox_out else None,
                "location_label": location_label,
                "remediation_note": remediation,
                "reviewer_signoff_note": None,
            }
        )

    # Population-based NBC SP 7 Sanitary Fixture Checks (when Male/Female population is provided)
    male_raw = _as_param_dict(extracted_params.get("male_population")).get("value")
    female_raw = _as_param_dict(extracted_params.get("female_population")).get("value")
    try:
        male_pop = int(float(male_raw)) if male_raw not in (None, "") else 0
    except (TypeError, ValueError):
        male_pop = 0
    try:
        female_pop = int(float(female_raw)) if female_raw not in (None, "") else 0
    except (TypeError, ValueError):
        female_pop = 0

    if male_pop > 0 or female_pop > 0:
        san_reqs = _compute_sanitary_requirements(occ_norm, male_pop, female_pop)
        san_meta = [
            ("wc_count", "NBC-SAN-WC", "Population-based WC fixture requirement (Male + Female)"),
            ("urinal_count", "NBC-SAN-URINAL", "Population-based Male Urinal requirement"),
            ("wash_basin_count", "NBC-SAN-BASIN", "Population-based Wash Basin requirement"),
        ]
        for pkey, rcode, rtitle in san_meta:
            req_cnt, req_desc = san_reqs[pkey]
            if req_cnt == 0 and pkey == "urinal_count":
                continue
            pdata = _as_param_dict(extracted_params.get(pkey))
            raw_c = pdata.get("value")
            try:
                meas_c = float(raw_c) if raw_c not in (None, "") else None
            except (TypeError, ValueError):
                meas_c = None
            if meas_c is None:
                st = "INSUFFICIENT_DATA"
                iss = None
                mr = "NOT_DRAWN"
            elif meas_c >= req_cnt:
                st = "PASS"
                iss = None
                mr = None
            else:
                st = "FAIL"
                issue_seq += 1
                iss = f"ISS-{issue_seq:03d}"
                mr = None
            san_items = pdata.get("items") or (pdata.get("element_box") or {}).get("candidates") or []
            san_bbox_out = {"items": [{**it, "status": "INFO"} for it in san_items[:250]]} if san_items else None
            counts[st] += 1
            findings.append(
                {
                    "id": f"FND-{uuid.uuid4().hex[:10].upper()}",
                    "run_id": run_id,
                    "issue_code": iss,
                    "rule_id": rcode,
                    "pack_name": "National - NBC 2026 (SP 7)",
                    "rule_code": rcode,
                    "rule_title": rtitle,
                    "severity": "Major",
                    "status": st,
                    "missing_reason": mr,
                    "clause_id": "Part 9 / Sec 1",
                    "source_page": None,
                    "measured_value": meas_c,
                    "required_text": req_desc,
                    "unit": "count",
                    "page_number": 1,
                    "bbox_json": json.dumps(san_bbox_out) if san_bbox_out else None,
                    "location_label": pdata.get("location_label") or "Plumbing Objects in BIM",
                    "remediation_note": f"Provide at least {req_cnt} {pkey.replace('_count', '').replace('_', ' ')} fixtures for {male_pop}M / {female_pop}F.",
                    "reviewer_signoff_note": None,
                }
            )

    return {
        "findings": findings,
        "summary_counts": counts,
        "total_rules_evaluated": len(findings),
        "issues_flagged": issue_seq,
        "building_profile": building_profile,
        "coverage_summary": coverage_summary,
    }
