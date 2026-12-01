"""Standalone end-to-end audit script running A1.1 Master Plan PDF+DWG through the pipeline."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import fitz
from openpyxl import load_workbook

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.db.database import db_session, init_db
from backend.app.ingest.drawing_parser import parse_drawing_upload
from backend.app.reports.exporter import export_run_annotated_pdf, export_run_excel
from backend.app.rules.evaluator import evaluate_drawing_run
from backend.app.rules.seed_rules import seed_guideline_packs_and_rules

PDF_PATH = Path(r"D:\Sangath Intenship\Project 1\2026.10.30 TENDER\01 - MASTER PLAN\A1.1 Master Plan.pdf")
DWG_PATH = Path(r"D:\Sangath Intenship\Project 1\2026.10.30 TENDER\01 - MASTER PLAN\A1.1 Master Plan.dwg")
AUDIT_DIR = REPO_ROOT / "data" / "outputs" / "master_plan_audit"


def main() -> None:
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    db_path = AUDIT_DIR / "audit.db"
    db_path.unlink(missing_ok=True)

    init_db(db_path)
    selected_packs = ["national_nbc_2026", "state_mp_bvr", "state_gujarat_cgdcr"]

    with db_session(db_path) as conn:
        seed_guideline_packs_and_rules(conn)
        conn.execute(
            """
            UPDATE rules
            SET status = 'APPROVED', approved_by = 'Audit Script', needs_human_review = 0
            WHERE pack_id IN ('national_nbc_2026', 'state_mp_bvr', 'state_gujarat_cgdcr')
            """
        )

        parsed = parse_drawing_upload(
            staging_dir=AUDIT_DIR / "staging",
            pdf_bytes=PDF_PATH.read_bytes(),
            pdf_filename=PDF_PATH.name,
            dwg_bytes=DWG_PATH.read_bytes(),
            dwg_filename=DWG_PATH.name,
        )

        run_id = "RUN-AUDIT-MP-001"
        eval_res = evaluate_drawing_run(
            conn=conn,
            run_id=run_id,
            selected_packs=selected_packs,
            occupancy_group="Residential",
            extracted_params=parsed["parameters"],
        )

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
                parsed["project_name"],
                PDF_PATH.name,
                "pdf+dwg",
                json.dumps({"occupancy_group": "Residential"}),
                json.dumps(parsed["parameters"]),
                json.dumps({"summary": eval_res["summary_counts"]}),
                "2026-12-01T16:00:00Z",
                parsed["sheet_title"],
                parsed["drawing_no"],
                json.dumps(selected_packs),
                PDF_PATH.name,
                DWG_PATH.name,
                parsed["working_pdf_path"],
                json.dumps(parsed["parameters"]),
                json.dumps(eval_res["summary_counts"]),
            ),
        )

        for f in eval_res["findings"]:
            conn.execute(
                """
                INSERT INTO check_findings (
                    id, run_id, issue_code, rule_id, pack_name, rule_code, rule_title,
                    severity, status, measured_value, required_text, unit,
                    page_number, bbox_json, location_label, remediation_note, reviewer_signoff_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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

        excel_path = export_run_excel(conn, run_id, AUDIT_DIR)
        pdf_out_path = export_run_annotated_pdf(conn, run_id, AUDIT_DIR)

    print("=== PARSED METADATA ===")
    print(
        json.dumps(
            {
                "oda_status": parsed["oda_status"],
                "project_name": parsed["project_name"],
                "drawing_no": parsed["drawing_no"],
                "sheet_title": parsed["sheet_title"],
                "sheet_size": parsed["sheet_size"],
                "page_count": parsed["page_count"],
                "suggested_packs": parsed["suggested_packs"],
            },
            indent=2,
        )
    )

    print("\n=== EXTRACTED PARAMETERS ===")
    print(json.dumps(parsed["parameters"], indent=2))

    print("\n=== EVALUATION COUNTS ===")
    print(json.dumps(eval_res["summary_counts"], indent=2))

    print(f"\n=== GENERATED EXCEL ({excel_path}) ===")
    wb = load_workbook(excel_path)
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        print(f"-- Sheet: {sheet_name} ({ws.max_row} rows) --")
        for r in range(1, ws.max_row + 1):
            row_vals = [ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
            print(f"Row {r}: {row_vals}")

    print(f"\n=== GENERATED ANNOTATED PDF ({pdf_out_path}) ===")
    doc = fitz.open(str(pdf_out_path))
    try:
        p0 = doc[0]
        print(f"Page 1 rect: {p0.rect}")
        added_lines = [
            ln
            for ln in p0.get_text("text").splitlines()
            if any(tok in ln for tok in ("NBC 2026 Checker", "Packs:", "Total Issues Flagged", "ISS-"))
        ]
        print("Stamp / Issue Tag Text:", added_lines)
        print("Total drawings on annotated Page 1:", len(p0.get_drawings()))
    finally:
        doc.close()


if __name__ == "__main__":
    main()
