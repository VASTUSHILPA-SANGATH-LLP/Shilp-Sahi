from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
import fitz
from openpyxl import load_workbook

from app import config as cfg_mod
from app.db import database as db_mod
from app.db.database import db_session, init_db
from app.main import app
from app.rules.seed_rules import seed_guideline_packs_and_rules


def _build_elevation_test_pdf(out_path: Path) -> bytes:
    """Create a synthetic A3 vector PDF mimicking AutoCAD split-span elevation & schedule text."""
    doc = fitz.open()
    page = doc.new_page(width=1191.0, height=842.0)  # A3 landscape

    # Elevation level markers (testing line reconstruction & parapet/floor-to-floor deltas)
    page.insert_text((180, 140), "Parapet Top UFL", fontsize=9)
    page.insert_text((260, 140), "+30.675", fontsize=9)
    page.insert_text((180, 185), "Terrace Floor UFL", fontsize=9)
    page.insert_text((265, 185), "+29.625", fontsize=9)

    page.insert_text((180, 320), "4th Floor FFL", fontsize=9)
    page.insert_text((250, 320), "+13.200", fontsize=9)
    page.insert_text((180, 390), "3rd Floor FFL", fontsize=9)
    page.insert_text((250, 390), "+9.900", fontsize=9)

    # Window Schedule (600 x 900 mm -> 0.6 m)
    page.insert_text((520, 220), "Window Schedule", fontsize=10)
    page.insert_text((520, 240), "W1", fontsize=9)
    page.insert_text((545, 240), "600 x 900", fontsize=9)

    # Title block in lower-right quadrant (>55% width, >60% height)
    page.insert_text((760, 660), "Project: Elevation Test Tower", fontsize=9)
    page.insert_text((760, 680), "Drawing No.: A3.1", fontsize=9)
    page.insert_text((760, 700), "Title: Elevation 01 - Gujarat", fontsize=9)

    buf = doc.tobytes()
    out_path.write_bytes(buf)
    doc.close()
    return buf


def test_phase4_and_5_end_to_end_workflow(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "phase4_workflow.db"
    uploads_dir = tmp_path / "uploads"
    reports_dir = tmp_path / "reports"
    uploads_dir.mkdir()
    reports_dir.mkdir()

    init_db(db_file)
    with db_session(db_file) as conn:
        seed_guideline_packs_and_rules(conn)

    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr("app.api.checks.UPLOADS_DIR", uploads_dir)
    monkeypatch.setattr("app.reports.exporter.REPORTS_DIR", reports_dir)

    from app.ingest import drawing_parser as dp_mod

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        dp_mod,
        "_call_gemini_vision",
        lambda api_key, model_name, prompt, image_b64: {
            "project_name": "Elevation Test Tower",
            "drawing_no": "A3.1",
            "sheet_title": "Elevation 01 - Gujarat",
            "suggested_packs": ["national_nbc_2026", "state_gujarat_cgdcr"],
            "parameters": {
                "parapet_height_m": {"value": 1.05, "text_block_id": "B-1", "location_label": "Parapet Top UFL (+30.675)"},
                "floor_to_floor_height_m": {"value": 3.3, "text_block_id": "B-3", "location_label": "4th Floor (+13.200) to 3rd Floor (+9.900)"},
                "window_min_width_m": {"value": 0.6, "text_block_id": "B-6", "location_label": "Window Schedule W1 (600 x 900)"},
            },
        },
    )

    pdf_path = tmp_path / "A3.1_Elevation_01.pdf"
    pdf_bytes = _build_elevation_test_pdf(pdf_path)

    with TestClient(app) as client:
        # 1. Guideline packs default & manual rule creation (subtractive default rules already approved)
        packs_resp = client.get("/api/rules/packs")
        assert packs_resp.status_code == 200
        packs = {p["id"]: p for p in packs_resp.json()["packs"]}
        assert packs["national_nbc_2026"]["is_default"] is True
        assert packs["state_gujarat_cgdcr"]["is_default"] is False
        assert packs["national_nbc_2026"]["approved_rules"] == 4

        # Senior architect explicitly approves National & Gujarat rules before running checks
        seed_approve = client.post(
            "/api/rules/bulk-approve",
            json={
                "rule_ids": [
                    "NBC_NAT_PARAPET_MIN",
                    "NBC_NAT_FLOOR_HEIGHT_MIN",
                    "NBC_NAT_HIGHRISE_HEIGHT_CAP",
                    "NBC_NAT_STAIR_WIDTH_MIN",
                    "NBC_NAT_CORRIDOR_WIDTH_MIN",
                    "NBC_NAT_TRAVEL_DIST_MAX",
                    "NBC_NAT_ACCESS_ROAD_MIN",
                    "GJ_CGDCR_PARAPET_MIN",
                    "GJ_CGDCR_FLOOR_HEIGHT_MIN",
                    "GJ_CGDCR_WINDOW_WIDTH_MIN",
                ],
                "approved_by": "Principal Architect",
            },
        )
        assert seed_approve.status_code == 200

        manual_resp = client.post(
            "/api/rules",
            json={
                "pack_id": "custom_firm_rules",
                "rule_code": "FIRM-001",
                "title": "Firm minimum parapet height",
                "parameter_key": "parapet_height_m",
                "operator": ">=",
                "threshold_min": 1.25,
                "unit": "m",
                "severity": "Major",
                "remediation_note": "Raise parapet to 1.25 m per firm standard.",
            },
        )
        assert manual_resp.status_code == 201
        manual_id = manual_resp.json()["rule_id"]
        assert manual_resp.json()["status"] == "DRAFT"

        # 2. Elevation & schedule extraction + bbox tracking
        parse_resp = client.post(
            "/api/checks/parse-upload",
            files={"pdf_file": ("A3.1_Elevation_01.pdf", pdf_bytes, "application/pdf")},
        )
        assert parse_resp.status_code == 200
        parsed = parse_resp.json()
        assert parsed["drawing_no"] == "A3.1"
        assert "state_gujarat_cgdcr" in parsed["suggested_packs"]

        params = parsed["parameters"]
        assert params["parapet_height_m"]["value"] == 1.05
        assert len(params["parapet_height_m"]["bbox"]) == 4
        assert params["floor_to_floor_height_m"]["value"] == 3.3
        assert len(params["floor_to_floor_height_m"]["bbox"]) == 4
        assert params["window_min_width_m"]["value"] == 0.6
        assert len(params["window_min_width_m"]["bbox"]) == 4

        # 3. Subtractive model: default baseline rules run immediately, while unapproved manual DRAFT rule stays excluded
        baseline_run = client.post(
            "/api/checks/run",
            json={
                "staging_id": parsed["staging_id"],
                "project_name": parsed["project_name"],
                "drawing_no": parsed["drawing_no"],
                "sheet_title": parsed["sheet_title"],
                "occupancy_group": "Residential",
                "selected_packs": ["national_nbc_2026", "state_gujarat_cgdcr", "custom_firm_rules"],
                "parameters": params,
            },
        )
        assert baseline_run.status_code == 200
        assert baseline_run.json()["total_rules_evaluated"] >= 9
        assert manual_id not in {f["rule_id"] for f in baseline_run.json()["findings"]}

        # Approve manual rule and revoke one state rule (verifying subtractive removal)
        bulk = client.post(
            "/api/rules/bulk-approve",
            json={"rule_ids": [manual_id], "approved_by": "Principal Architect"},
        )
        assert bulk.status_code == 200
        assert manual_id in bulk.json()["approved"]

        rev = client.post("/api/rules/GJ_CGDCR_WINDOW_WIDTH_MIN/revoke")
        assert rev.status_code == 200
        assert rev.json()["status"] == "DRAFT"

        active_run = client.post(
            "/api/checks/run",
            json={
                "staging_id": parsed["staging_id"],
                "project_name": parsed["project_name"],
                "drawing_no": parsed["drawing_no"],
                "sheet_title": parsed["sheet_title"],
                "occupancy_group": "Residential",
                "selected_packs": ["national_nbc_2026", "state_gujarat_cgdcr", "custom_firm_rules"],
                "parameters": params,
            },
        )
        assert active_run.status_code == 200
        run_data = active_run.json()
        run_id = run_data["run_id"]
        assert run_data["summary_counts"]["PASS"] >= 2
        assert run_data["summary_counts"]["FAIL"] >= 2
        assert run_data["issues_flagged"] >= 2

        issue_codes = [f["issue_code"] for f in run_data["findings"] if f["status"] == "FAIL"]
        assert issue_codes[0] == "ISS-001"
        assert "GJ_CGDCR_WINDOW_WIDTH_MIN" not in {f["rule_id"] for f in run_data["findings"]}

        # 4. Annotated PDF generation & Excel export structure
        pdf_dl = client.get(f"/api/reports/{run_id}/pdf")
        assert pdf_dl.status_code == 200
        assert pdf_dl.headers["content-type"] == "application/pdf"
        out_doc = fitz.open(stream=pdf_dl.content, filetype="pdf")
        try:
            assert len(out_doc) == 1
            assert round(out_doc[0].rect.width) == 1191
            assert round(out_doc[0].rect.height) == 842
            p1_text = out_doc[0].get_text("text")
            assert "ISS-001" in p1_text
            assert "ISS-002" in p1_text
            assert "NBC 2026 Checker" in p1_text
        finally:
            out_doc.close()

        xlsx_dl = client.get(f"/api/reports/{run_id}/excel")
        assert xlsx_dl.status_code == 200
        wb = load_workbook(BytesIO(xlsx_dl.content))
        assert wb.sheetnames == ["Summary", "Issues & Findings"]
        ws = wb["Issues & Findings"]
        headers = [ws.cell(row=1, column=i).value for i in range(1, 14)]
        assert headers == [
            "Issue ID",
            "Status",
            "Severity",
            "Guideline Pack",
            "Rule Code",
            "Rule Title",
            "Sheet / Page",
            "Location / Element",
            "Measured Value",
            "Required Threshold",
            "Unit",
            "Recommended Remediation",
            "Reviewer Sign-Off",
        ]
        assert ws.max_row >= 5  # 1 header + evaluated rules


def test_multi_file_package_aggregation_and_priority_rules(tmp_path: Path, monkeypatch):
    """Multi-sheet PDF+DXF upload merges master_parameters with sheet_name and evaluates pre-approved NBC rules."""
    import ezdxf
    from fastapi.testclient import TestClient
    from app.db import database as db_mod
    from app.db.database import init_db, db_session
    from app.main import app
    from app.rules.seed_rules import seed_guideline_packs_and_rules

    db_file = tmp_path / "pkg_test.db"
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir()
    init_db(db_file)
    with db_session(db_file) as conn:
        seed_guideline_packs_and_rules(conn)

    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr("app.api.checks.UPLOADS_DIR", uploads_dir)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    # Sheet 1 PDF: Ground Floor Plan (corridor width + 2 WC labels + UP/DN stair markers)
    pdf1 = fitz.open()
    p1 = pdf1.new_page(width=842, height=595)
    p1.insert_text((72, 120), "2100 WIDE PASSAGE", fontsize=12)
    p1.insert_text((72, 180), "WC", fontsize=12)
    p1.insert_text((140, 180), "EWC", fontsize=12)
    p1.insert_text((300, 220), "UP", fontsize=12)
    p1.insert_text((300, 250), "DN", fontsize=12)
    pdf1_bytes = pdf1.tobytes()
    pdf1.close()

    # Sheet 2 PDF: Staircase Section / First Floor (staircase width + EXIT markers)
    pdf2 = fitz.open()
    p2 = pdf2.new_page(width=842, height=595)
    p2.insert_text((90, 140), "STAIRCASE 1500 WIDE", fontsize=12)
    p2.insert_text((90, 200), "EXIT", fontsize=12)
    p2.insert_text((260, 200), "MAIN DOOR", fontsize=12)
    pdf2_bytes = pdf2.tobytes()
    pdf2.close()

    # Paired DXF: also confirms WC blocks & STAIR text
    dxf_doc = ezdxf.new("R2018")
    dxf_doc.blocks.new(name="TOILET_WC_BLK")
    msp = dxf_doc.modelspace()
    msp.add_blockref("TOILET_WC_BLK", (10, 10))
    msp.add_text("STAIRCASE WIDTH - 1500", dxfattribs={"height": 2.5, "insert": (20, 40)})
    dxf_path = tmp_path / "A4_1_Section.dxf"
    dxf_doc.saveas(dxf_path)

    with TestClient(app) as client:
        resp = client.post(
            "/api/checks/parse-upload",
            files=[
                ("pdf_files", ("A2.1 Ground Floor Plan.pdf", pdf1_bytes, "application/pdf")),
                ("pdf_files", ("A2.2 First Floor Plan.pdf", pdf2_bytes, "application/pdf")),
                ("dwg_files", ("A4_1_Section.dxf", dxf_path.read_bytes(), "application/octet-stream")),
            ],
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        mp = data["master_parameters"]

        assert mp["corridor_width_m"]["value"] == 2.1
        assert mp["corridor_width_m"]["sheet_name"] == "A2.1 Ground Floor Plan"
        assert len(mp["corridor_width_m"]["bbox"]) == 4

        assert mp["staircase_width_m"]["value"] == 1.5
        assert "A2.2 First Floor Plan" in mp["staircase_width_m"]["sheet_name"]
        assert len(mp["staircase_width_m"]["bbox"]) == 4

        assert mp["wc_count"]["value"] == 3  # 2 from A2.1 PDF + 1 block from A4_1_Section DXF
        assert mp["exit_count"]["value"] == 2
        assert mp["stair_count"]["value"] == 2  # UP + DN on A2.1
        assert data["page_count"] == 3  # 2 PDFs + 1 rendered DXF sheet

        # Priority NBC rules evaluate immediately without any manual approval API call
        run_resp = client.post(
            "/api/checks/run",
            json={
                "staging_id": data["staging_id"],
                "project_name": data["project_name"],
                "drawing_no": data["drawing_no"],
                "sheet_title": data["sheet_title"],
                "occupancy_group": "Residential",
                "selected_packs": ["national_nbc_2026"],
                "parameters": mp,
            },
        )
        assert run_resp.status_code == 200, run_resp.text
        run_data = run_resp.json()
        by_rule = {f["rule_id"]: f["status"] for f in run_data["findings"]}
        assert by_rule["NBC_NAT_CORRIDOR_WIDTH_MIN"] == "PASS"
        assert by_rule["NBC_NAT_STAIR_WIDTH_MIN"] == "PASS"
        assert by_rule["NBC_NAT_EXIT_COUNT_MIN"] == "PASS"
        assert by_rule["NBC_NAT_WC_COUNT_MIN"] == "PASS"

        # Verify whole-folder recursive scan endpoint (/api/checks/parse-folder) skips junk files
        pkg_dir = tmp_path / "GUEST HOUSE"
        (pkg_dir / "A2 FLOOR PLANS" / "PDF").mkdir(parents=True)
        (pkg_dir / "A2 FLOOR PLANS" / "DWG").mkdir(parents=True)
        (pkg_dir / "__MACOSX").mkdir(parents=True)
        (pkg_dir / "A2 FLOOR PLANS" / "PDF" / "A2.1 Ground Floor Plan.pdf").write_bytes(pdf1_bytes)
        (pkg_dir / "A2 FLOOR PLANS" / "PDF" / "._A2.1 Ground Floor Plan.pdf").write_bytes(b"junk")
        (pkg_dir / "A2 FLOOR PLANS" / "DWG" / "A4_1_Section.dxf").write_bytes(dxf_path.read_bytes())
        (pkg_dir / "__MACOSX" / "A2.2.pdf").write_bytes(pdf2_bytes)
        (pkg_dir / "Thumbs.db").write_bytes(b"thumb")

        folder_resp = client.post(
            "/api/checks/parse-folder",
            json={"folder_path": str(pkg_dir), "selected_packs": ["national_nbc_2026"]},
        )
        assert folder_resp.status_code == 200, folder_resp.text
        fdata = folder_resp.json()
        assert fdata["files_uploaded"]["pdf_filenames"] == ["A2.1 Ground Floor Plan.pdf"]
        assert fdata["files_uploaded"]["dwg_filenames"] == ["A4_1_Section.dxf"]
        assert fdata["master_parameters"]["corridor_width_m"]["value"] == 2.1
        assert fdata["master_parameters"]["staircase_width_m"]["value"] == 1.5
        assert fdata["master_parameters"]["wc_count"]["value"] == 3
