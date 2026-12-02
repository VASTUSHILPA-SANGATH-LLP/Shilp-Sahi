"""Seeds multi-guideline pack rules across National, Gujarat, Maharashtra, MP, and Firm packs.

Priority National NBC baseline rules (`wc_count`, `exit_count`, `staircase_width_m`,
`corridor_width_m`) are seeded as `APPROVED` so building-package runs evaluate immediately;
other seeded rules start as `DRAFT` with `needs_human_review=1`.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


MULTI_PACK_DRAFT_RULES: list[dict[str, Any]] = [
    # National - NBC 2026 (SP 7)
    {
        "rule_id": "NBC_NAT_PARAPET_MIN",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-F-4.2.17",
        "title": "Minimum terrace parapet wall height",
        "source_type": "nbc_clause",
        "clause_id": "4.2.17",
        "source_page": 2768,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "parapet_height_m",
        "operator": ">=",
        "threshold_min": 1.05,
        "threshold_max": None,
        "unit": "m",
        "severity": "Critical",
        "visual_table_required": 0,
        "remediation_note": "Raise terrace parapet wall height to at least 1.05 m above finished terrace floor level (UFL).",
    },
    {
        "rule_id": "NBC_NAT_FLOOR_HEIGHT_MIN",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-D1-4.2",
        "title": "Minimum habitable floor-to-floor height",
        "source_type": "nbc_clause",
        "clause_id": "4.2",
        "source_page": 1569,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "floor_to_floor_height_m",
        "operator": ">=",
        "threshold_min": 2.75,
        "threshold_max": None,
        "unit": "m",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Increase typical floor-to-floor height to at least 2.75 m for habitable clearance.",
    },
    {
        "rule_id": "NBC_NAT_HIGHRISE_HEIGHT_CAP",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-F-3.4.1",
        "title": "Building height threshold check (mid-rise cap)",
        "source_type": "nbc_clause",
        "clause_id": "3.4.1",
        "source_page": 2750,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "building_height_m",
        "operator": "<=",
        "threshold_min": 30.0,
        "threshold_max": None,
        "unit": "m",
        "severity": "Critical",
        "visual_table_required": 0,
        "remediation_note": "Verify fire-fighting category if total building height exceeds 30.0 m above ground FFL.",
    },
    {
        "rule_id": "NBC_NAT_STAIR_WIDTH_MIN",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-F-4.4.2.4.3.1",
        "title": "Minimum internal staircase clear width",
        "source_type": "nbc_clause",
        "clause_id": "4.4.2.4.3.1",
        "source_page": 2777,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "staircase_width_m",
        "operator": ">=",
        "threshold_min": 1.25,
        "threshold_max": None,
        "unit": "m",
        "severity": "Critical",
        "visual_table_required": 0,
        "remediation_note": "Widen staircase flight to at least 1.25 m clear between handrails/walls.",
    },
    {
        "rule_id": "NBC_NAT_CORRIDOR_WIDTH_MIN",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-F-4.4.2.4.2",
        "title": "Minimum exit corridor clear width",
        "source_type": "nbc_clause",
        "clause_id": "4.4.2.4.2",
        "source_page": 2777,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "corridor_width_m",
        "operator": ">=",
        "threshold_min": 1.20,
        "threshold_max": None,
        "unit": "m",
        "severity": "Critical",
        "visual_table_required": 0,
        "remediation_note": "Increase exit corridor width to at least 1.20 m unobstructed.",
    },
    {
        "rule_id": "NBC_NAT_EXIT_COUNT_MIN",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-F-4.4.2.3",
        "title": "Minimum number of independent exits",
        "source_type": "nbc_clause",
        "clause_id": "4.4.2.3",
        "source_page": 2773,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "exit_count",
        "operator": ">=",
        "threshold_min": 2,
        "threshold_max": None,
        "unit": "count",
        "severity": "Critical",
        "visual_table_required": 0,
        "remediation_note": "Provide at least 2 remote exits per floor / building per NBC Part IV Clause 4.4.2.3.",
    },
    {
        "rule_id": "NBC_NAT_WC_COUNT_MIN",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-IX-5.2",
        "title": "Minimum water closet (WC) sanitary fixtures",
        "source_type": "nbc_clause",
        "clause_id": "5.2",
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "wc_count",
        "operator": ">=",
        "threshold_min": 1,
        "threshold_max": None,
        "unit": "count",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Provide at least 1 compliant water closet (WC) per NBC sanitary requirements.",
    },
    {
        "rule_id": "NBC_NAT_TRAVEL_DIST_MAX",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-F-4.4.2.2",
        "title": "Maximum travel distance to nearest exit",
        "source_type": "nbc_clause",
        "clause_id": "4.4.2.2",
        "source_page": 2772,
        "occupancy_filter": "Residential",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "max_travel_distance_m",
        "operator": "<=",
        "threshold_min": 22.5,
        "threshold_max": None,
        "unit": "m",
        "severity": "Critical",
        "visual_table_required": 0,
        "remediation_note": "Add an intermediate exit staircase or relocate exit door so travel distance is <= 22.5 m.",
    },
    # Gujarat - CGDCR
    {
        "rule_id": "GJ_CGDCR_PARAPET_MIN",
        "pack_id": "state_gujarat_cgdcr",
        "rule_code": "GJ-CGDCR-14.2",
        "title": "Gujarat CGDCR minimum parapet wall height",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "parapet_height_m",
        "operator": ">=",
        "threshold_min": 1.15,
        "threshold_max": None,
        "unit": "m",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Increase parapet height to >= 1.15 m as required under Gujarat CGDCR.",
    },
    {
        "rule_id": "GJ_CGDCR_FLOOR_HEIGHT_MIN",
        "pack_id": "state_gujarat_cgdcr",
        "rule_code": "GJ-CGDCR-15.1",
        "title": "Gujarat CGDCR minimum habitable floor height",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "floor_to_floor_height_m",
        "operator": ">=",
        "threshold_min": 2.90,
        "threshold_max": None,
        "unit": "m",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Increase floor-to-floor height to at least 2.90 m per Gujarat CGDCR.",
    },
    {
        "rule_id": "GJ_CGDCR_WINDOW_WIDTH_MIN",
        "pack_id": "state_gujarat_cgdcr",
        "rule_code": "GJ-CGDCR-16.4",
        "title": "Gujarat CGDCR minimum habitable window opening width",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "window_min_width_m",
        "operator": ">=",
        "threshold_min": 0.90,
        "threshold_max": None,
        "unit": "m",
        "severity": "Minor",
        "visual_table_required": 0,
        "remediation_note": "Widen narrow habitable room windows in Window Schedule to >= 0.90 m (900 mm).",
    },
    # Maharashtra - UDCPR
    {
        "rule_id": "MH_UDCPR_PARAPET_MIN",
        "pack_id": "state_maharashtra_udcpr",
        "rule_code": "MH-UDCPR-9.22",
        "title": "Maharashtra UDCPR minimum terrace parapet height",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "parapet_height_m",
        "operator": ">=",
        "threshold_min": 1.20,
        "threshold_max": None,
        "unit": "m",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Raise terrace parapet height to >= 1.20 m per Maharashtra UDCPR safety norms.",
    },
    {
        "rule_id": "MH_UDCPR_STAIR_WIDTH_MIN",
        "pack_id": "state_maharashtra_udcpr",
        "rule_code": "MH-UDCPR-9.10",
        "title": "Maharashtra UDCPR minimum multi-storey residential stair width",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "Residential",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "staircase_width_m",
        "operator": ">=",
        "threshold_min": 1.20,
        "threshold_max": None,
        "unit": "m",
        "severity": "Critical",
        "visual_table_required": 0,
        "remediation_note": "Ensure residential multi-storey staircase clear width is >= 1.20 m.",
    },
    # Madhya Pradesh - Bhumi Vikas Rules
    {
        "rule_id": "MP_BVR_PARAPET_MIN",
        "pack_id": "state_mp_bvr",
        "rule_code": "MP-BVR-42.1",
        "title": "MP Bhumi Vikas minimum terrace parapet height",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "parapet_height_m",
        "operator": ">=",
        "threshold_min": 1.05,
        "threshold_max": None,
        "unit": "m",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Provide minimum 1.05 m parapet wall around accessible terrace per MP Bhumi Vikas Rules.",
    },
    {
        "rule_id": "MP_BVR_FLOOR_HEIGHT_MIN",
        "pack_id": "state_mp_bvr",
        "rule_code": "MP-BVR-46.2",
        "title": "MP Bhumi Vikas minimum clear storey height",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "floor_to_floor_height_m",
        "operator": ">=",
        "threshold_min": 2.80,
        "threshold_max": None,
        "unit": "m",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Maintain floor-to-floor height >= 2.80 m per MP Bhumi Vikas Rules.",
    },
    {
        "rule_id": "NBC_NAT_ACCESS_ROAD_MIN",
        "pack_id": "national_nbc_2026",
        "rule_code": "NBC-F-3.2.2",
        "title": "Minimum fire tender access road clear width",
        "source_type": "nbc_clause",
        "clause_id": "3.2.2",
        "source_page": 2749,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "access_road_width_m",
        "operator": ">=",
        "threshold_min": 6.0,
        "threshold_max": None,
        "unit": "m",
        "severity": "Critical",
        "visual_table_required": 0,
        "remediation_note": "Widen internal fire-tender access road to at least 6.0 m unobstructed.",
    },
    {
        "rule_id": "MP_BVR_ACCESS_ROAD_MIN",
        "pack_id": "state_mp_bvr",
        "rule_code": "MP-BVR-37.2",
        "title": "MP Bhumi Vikas minimum internal access road width",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "access_road_width_m",
        "operator": ">=",
        "threshold_min": 7.5,
        "threshold_max": None,
        "unit": "m",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Widen internal site road to >= 7.5 m or verify local relaxation under MP Bhumi Vikas Rules.",
    },
    {
        "rule_id": "MP_BVR_BUFFER_MIN",
        "pack_id": "state_mp_bvr",
        "rule_code": "MP-BVR-58.1",
        "title": "Minimum site perimeter open buffer / setback",
        "source_type": "state_seed",
        "clause_id": None,
        "source_page": None,
        "occupancy_filter": "ALL",
        "min_height_m": None,
        "max_height_m": None,
        "parameter_key": "buffer_setback_m",
        "operator": ">=",
        "threshold_min": 9.0,
        "threshold_max": None,
        "unit": "m",
        "severity": "Major",
        "visual_table_required": 0,
        "remediation_note": "Maintain at least 9.0 m open perimeter buffer along plant/site boundary.",
    },
]


PRIORITY_APPROVED_RULE_IDS: set[str] = {
    "NBC_NAT_STAIR_WIDTH_MIN",
    "NBC_NAT_CORRIDOR_WIDTH_MIN",
    "NBC_NAT_EXIT_COUNT_MIN",
    "NBC_NAT_WC_COUNT_MIN",
}


def seed_guideline_packs_and_rules(conn: sqlite3.Connection) -> dict[str, int]:
    """Idempotently seed multi-pack rules; auto-approve the 4 NBC priority baseline rules."""
    now = _utc_now_iso()
    created = 0
    skipped = 0

    for spec in MULTI_PACK_DRAFT_RULES:
        rid = spec["rule_id"]
        is_priority = rid in PRIORITY_APPROVED_RULE_IDS
        existing = conn.execute("SELECT status, approved_by FROM rules WHERE rule_id = ?", (rid,)).fetchone()
        if existing:
            if is_priority and existing["status"] == "DRAFT" and existing["approved_by"] is None:
                conn.execute(
                    """
                    UPDATE rules
                    SET needs_human_review = 0, status = 'APPROVED',
                        approved_by = 'System (NBC Priority Baseline)', approved_at = ?, updated_at = ?
                    WHERE rule_id = ?
                    """,
                    (now, now, rid),
                )
            skipped += 1
            continue

        source_obj = {
            "type": "NBC_2026" if spec["pack_id"] == "national_nbc_2026" else ("FIRM_STANDARD" if spec["pack_id"] == "custom_firm_rules" else "LOCAL_RULES"),
            "part": "",
            "clause_id": spec.get("clause_id") or spec["rule_code"],
            "page": spec.get("source_page"),
            "has_table": bool(spec.get("visual_table_required")),
            "has_figure": False,
        }
        target_obj = {"entity_type": "building", "filter": {}}
        threshold_val = (
            [spec["threshold_min"], spec["threshold_max"]]
            if spec["operator"] == "between" and spec.get("threshold_max") is not None
            else spec.get("threshold_min")
        )

        needs_review = 0 if is_priority else 1
        status_val = "APPROVED" if is_priority else "DRAFT"
        approved_by = "System (NBC Priority Baseline)" if is_priority else None
        approved_at = now if is_priority else None
        notes_val = (
            f"Pre-approved NBC priority baseline rule ({spec['rule_code']})."
            if is_priority
            else f"Seeded draft rule from {spec['rule_code']} (requires senior architect verification and approval)."
        )

        conn.execute(
            """
            INSERT INTO rules (
                rule_id, title, source_json, applies_if_json, target_json,
                parameter, operator, threshold_json, unit, severity, check_type,
                needs_human_review, status, approved_by, approved_at, notes,
                version, created_at, updated_at,
                pack_id, rule_code, source_type, clause_id, source_page,
                occupancy_filter, min_height_m, max_height_m,
                threshold_min, threshold_max, visual_table_required, remediation_note
            ) VALUES (?, ?, ?, '[]', ?, ?, ?, ?, ?, ?, 'numeric', ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rid,
                spec["title"],
                json.dumps(source_obj),
                json.dumps(target_obj),
                spec["parameter_key"],
                spec["operator"],
                json.dumps(threshold_val) if threshold_val is not None else None,
                spec["unit"],
                spec["severity"],
                needs_review,
                status_val,
                approved_by,
                approved_at,
                notes_val,
                now,
                now,
                spec["pack_id"],
                spec["rule_code"],
                spec["source_type"],
                spec.get("clause_id"),
                spec.get("source_page"),
                spec["occupancy_filter"],
                spec.get("min_height_m"),
                spec.get("max_height_m"),
                spec.get("threshold_min"),
                spec.get("threshold_max"),
                int(spec.get("visual_table_required", 0)),
                spec["remediation_note"],
            ),
        )
        created += 1

    return {"created": created, "skipped": skipped, "total_specs": len(MULTI_PACK_DRAFT_RULES)}
