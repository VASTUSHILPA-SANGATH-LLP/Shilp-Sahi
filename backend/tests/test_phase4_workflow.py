from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.db import database as db_mod
from app.db.database import db_session, init_db
from app.main import app
from app.rules.seed_rules import seed_guideline_packs_and_rules


def _make_fake_archicad_connection():
    """Build a lightweight fake ACConnection matching archicad_bim.py calls."""
    prop_names = [
        SimpleNamespace(type="BuiltIn", nonLocalizedName="Zone_ZoneName"),
        SimpleNamespace(type="BuiltIn", nonLocalizedName="Zone_MeasuredArea"),
        SimpleNamespace(type="BuiltIn", nonLocalizedName="General_Width"),
        SimpleNamespace(type="BuiltIn", nonLocalizedName="General_Height"),
        SimpleNamespace(type="BuiltIn", nonLocalizedName="Stair_Width"),
        SimpleNamespace(type="BuiltIn", nonLocalizedName="IdAndCategories_LibraryPartName"),
    ]

    elements_by_type = {
        "Zone": [
            SimpleNamespace(elementId=SimpleNamespace(guid="z-1")),
            SimpleNamespace(elementId=SimpleNamespace(guid="z-2")),
        ],
        "Door": [
            SimpleNamespace(elementId=SimpleNamespace(guid="d-1")),  # exterior exit >= 0.9
            SimpleNamespace(elementId=SimpleNamespace(guid="d-2")),  # exterior exit >= 0.9
            SimpleNamespace(elementId=SimpleNamespace(guid="d-3")),  # interior toilet door 0.67
        ],
        "Window": [
            SimpleNamespace(elementId=SimpleNamespace(guid="w-1")),
        ],
        "Stair": [
            SimpleNamespace(elementId=SimpleNamespace(guid="s-1")),
            SimpleNamespace(elementId=SimpleNamespace(guid="s-2")),
        ],
        "Object": [
            SimpleNamespace(elementId=SimpleNamespace(guid="o-1")),
            SimpleNamespace(elementId=SimpleNamespace(guid="o-2")),
            SimpleNamespace(elementId=SimpleNamespace(guid="o-3")),
        ],
        "Wall": [
            SimpleNamespace(elementId=SimpleNamespace(guid="wl-1")),
            SimpleNamespace(elementId=SimpleNamespace(guid="wl-2")),
        ],
        "Slab": [
            SimpleNamespace(elementId=SimpleNamespace(guid="sl-1")),
        ],
        "Roof": [],
    }

    prop_values_by_guid = {
        "z-1": {"Zone_ZoneName": "Bedroom 1", "Zone_MeasuredArea": 14.5},
        "z-2": {"Zone_ZoneName": "Toilet", "Zone_MeasuredArea": 3.2},
        "d-1": {"General_Width": 1.2, "General_Height": 2.1},
        "d-2": {"General_Width": 1.0, "General_Height": 2.1},
        "d-3": {"General_Width": 0.67, "General_Height": 2.1},
        "w-1": {"General_Width": 0.6, "General_Height": 1.2},
        "s-1": {"Stair_Width": 1.5},
        "s-2": {"Stair_Width": 1.5},
        "o-1": {"IdAndCategories_LibraryPartName": "WC Wall Hung"},
        "o-2": {"IdAndCategories_LibraryPartName": "Wash Basin Counter"},
        "o-3": {"IdAndCategories_LibraryPartName": "WC Floor Mounted"},
    }

    bboxes_by_guid = {
        "wl-1": SimpleNamespace(xMin=0.0, xMax=10.0, yMin=0.0, yMax=8.0, zMin=0.0, zMax=9.225),
        "wl-2": SimpleNamespace(xMin=0.0, xMax=10.0, yMin=0.0, yMax=8.0, zMin=0.0, zMax=3.3),
        "sl-1": SimpleNamespace(xMin=0.0, xMax=10.0, yMin=0.0, yMax=8.0, zMin=0.0, zMax=0.15),
        "d-1": SimpleNamespace(xMin=-0.2, xMax=1.0, yMin=0.0, yMax=0.2, zMin=0.0, zMax=2.1),
        "d-2": SimpleNamespace(xMin=9.8, xMax=10.2, yMin=3.0, yMax=4.0, zMin=0.0, zMax=2.1),
        "d-3": SimpleNamespace(xMin=4.0, xMax=4.7, yMin=4.0, yMax=4.2, zMin=0.0, zMax=2.1),
    }

    class FakeCommands:
        def GetAllPropertyNames(self):
            return prop_names

        def GetElementsByType(self, elem_type):
            return elements_by_type.get(elem_type, [])

        def GetPropertyIds(self, props):
            return [p.nonLocalizedName for p in props]

        def GetPropertyValuesOfElements(self, elems, pids):
            out = []
            for el in elems:
                guid = el.elementId.guid
                vals = []
                for pid in pids:
                    v = prop_values_by_guid.get(guid, {}).get(pid)
                    vals.append(SimpleNamespace(propertyValue=SimpleNamespace(value=v)))
                out.append(SimpleNamespace(propertyValues=vals))
            return out

        def Get3DBoundingBoxes(self, elems):
            out = []
            for el in elems:
                guid = getattr(el, "guid", None) or el.elementId.guid
                bb = bboxes_by_guid.get(guid)
                out.append(SimpleNamespace(boundingBox3D=bb) if bb else SimpleNamespace())
            return out

    return SimpleNamespace(commands=FakeCommands())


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

    import archicad

    monkeypatch.setattr(archicad.ACConnection, "connect", classmethod(lambda cls, port=None: _make_fake_archicad_connection()))

    with TestClient(app) as client:
        # 1. Guideline packs default & manual rule creation (subtractive default rules already approved)
        packs_resp = client.get("/api/rules/packs")
        assert packs_resp.status_code == 200
        packs = {p["id"]: p for p in packs_resp.json()["packs"]}
        assert packs["national_nbc_2026"]["is_default"] is True
        assert packs["state_gujarat_cgdcr"]["is_default"] is False
        assert packs["national_nbc_2026"]["approved_rules"] == 4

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
                "title": "Firm minimum window width",
                "parameter_key": "window_min_width_m",
                "operator": ">=",
                "threshold_min": 0.9,
                "unit": "m",
                "severity": "Major",
                "remediation_note": "Widen window to 0.90 m per firm standard.",
            },
        )
        assert manual_resp.status_code == 201
        manual_id = manual_resp.json()["rule_id"]
        assert manual_resp.json()["status"] == "DRAFT"

        # 2. Live Archicad BIM extraction
        extract_resp = client.post(
            "/api/checks/extract-bim",
            json={
                "project_name": "Guest House BIM",
                "selected_packs": ["national_nbc_2026", "state_gujarat_cgdcr", "custom_firm_rules"],
            },
        )
        assert extract_resp.status_code == 200, extract_resp.text
        parsed = extract_resp.json()
        assert parsed["project_name"] == "Guest House BIM"
        assert parsed["drawing_no"] == "BIM-MODEL"
        assert parsed["bim_summary"]["zone_count"] == 2
        assert parsed["bim_summary"]["total_door_count"] == 3
        assert parsed["bim_summary"]["wc_count"] == 2

        params = parsed["parameters"]
        assert params["staircase_width_m"]["value"] == 1.5
        assert params["stair_count"]["value"] == 2
        assert params["exit_count"]["value"] == 2
        assert params["door_min_width_m"]["value"] == 0.67
        assert params["window_min_width_m"]["value"] == 0.6
        assert params["wc_count"]["value"] == 2
        assert params["wash_basin_count"]["value"] == 1
        assert params["habitable_room_area_sqm"]["value"] == 14.5
        assert params["building_height_m"]["value"] == 9.225

        # 3. Subtractive model: approved rules run, unapproved DRAFT rule stays excluded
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

        # Approve manual rule and revoke one state rule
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
        assert run_data["summary_counts"]["FAIL"] >= 1
        assert run_data["issues_flagged"] >= 1

        issue_codes = [f["issue_code"] for f in run_data["findings"] if f["status"] == "FAIL"]
        assert issue_codes[0] == "ISS-001"
        assert "GJ_CGDCR_WINDOW_WIDTH_MIN" not in {f["rule_id"] for f in run_data["findings"]}

        # 4. BIM-only run has no PDF (404), but Excel export works cleanly
        pdf_dl = client.get(f"/api/reports/{run_id}/pdf")
        assert pdf_dl.status_code == 404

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
        assert ws.max_row >= 5


def test_archicad_bim_priority_rules_evaluate_immediately(tmp_path: Path, monkeypatch):
    """Live BIM extraction evaluates pre-approved priority NBC rules immediately."""
    db_file = tmp_path / "pkg_test.db"
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir()
    init_db(db_file)
    with db_session(db_file) as conn:
        seed_guideline_packs_and_rules(conn)

    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr("app.api.checks.UPLOADS_DIR", uploads_dir)

    import archicad

    monkeypatch.setattr(archicad.ACConnection, "connect", classmethod(lambda cls, port=None: _make_fake_archicad_connection()))

    with TestClient(app) as client:
        resp = client.post(
            "/api/checks/extract-bim",
            json={"project_name": "Guest House", "selected_packs": ["national_nbc_2026"]},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        mp = data["master_parameters"]
        assert mp["staircase_width_m"]["value"] == 1.5
        assert mp["wc_count"]["value"] == 2
        assert mp["exit_count"]["value"] == 2
        assert mp["stair_count"]["value"] == 2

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
        assert by_rule["NBC_NAT_STAIR_WIDTH_MIN"] == "PASS"
        assert by_rule["NBC_NAT_EXIT_COUNT_MIN"] == "PASS"
        assert by_rule["NBC_NAT_WC_COUNT_MIN"] == "PASS"
