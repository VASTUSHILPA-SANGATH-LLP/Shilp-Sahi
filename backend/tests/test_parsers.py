from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from app.config import SAMPLES_DIR
from app.db import database as db_mod
from app.db.database import db_session, init_db
from app.main import app
from app.parsers.dxf_parser import parse_dxf
from app.parsers.excel_parser import generate_template_bytes, inspect_excel, parse_excel
from app.parsers.pdf_parser import PDF_MAX_CONFIDENCE, parse_pdf_drawing
from app.parsers.units import ParserError
from app.rules.models import RuleApproveRequest, RuleCreateRequest, RuleSource, RuleTarget
from app.rules.store import approve_rule, create_rule


def _seed_approved_test_rules(db_file: Path) -> None:
    """Create and approve deterministic rules ONLY inside an isolated temporary test DB."""
    specs = [
        ("T_STAIR_W", "Min stair width", "stair", {}, "clear_width_m", ">=", 1.5, "m"),
        ("T_TREAD", "Min tread", "stair", {}, "tread_mm", ">=", 300, "mm"),
        ("T_RISER", "Max riser", "stair", {}, "riser_mm", "<=", 150, "mm"),
        ("T_CORR_W", "Min corridor width", "corridor", {}, "clear_width_m", ">=", 1.5, "m"),
        ("T_TRAVEL", "Max travel distance", "corridor", {}, "travel_distance_m", "<=", 30.0, "m"),
        ("T_DOOR_W", "Min exit door width", "door", {"type": "exit"}, "clear_width_m", ">=", 1.0, "m"),
        ("T_ROOM_A", "Min habitable room area", "room", {"type": "habitable"}, "area_sqm", ">=", 9.5, "sqm"),
        ("T_FAR", "Max local FAR", "building", {}, "far_achieved", "<=", 2.5, "ratio"),
    ]
    with db_session(db_file) as conn:
        for rid, title, etype, flt, param, op, thresh, unit in specs:
            create_rule(
                conn,
                RuleCreateRequest(
                    rule_id=rid,
                    title=title,
                    source=RuleSource(type="NBC_2026", clause_id="TEST"),
                    target=RuleTarget(entity_type=etype, filter=flt),
                    parameter=param,
                    operator=op,
                    unit=unit,
                ),
            )
            approve_rule(
                conn,
                rid,
                RuleApproveRequest(approved_by="test_suite", threshold=thresh, unit=unit),
            )


def test_excel_template_and_sample_runs_under_10s(tmp_path: Path, monkeypatch):
    tpl_bytes = generate_template_bytes()
    insp = inspect_excel(tpl_bytes, "Input template.xlsx")
    assert len(insp["sheets"]) == 6
    facts_tpl = parse_excel(tpl_bytes, "Input template.xlsx")
    assert len(facts_tpl.rooms) == 1
    assert facts_tpl.building_totals.facts["exit_count"].value == 2

    db_file = tmp_path / "checks_excel.db"
    init_db(db_file)
    _seed_approved_test_rules(db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    comp_path = SAMPLES_DIR / "sample_compliant.xlsx"
    viol_path = SAMPLES_DIR / "sample_violations.xlsx"
    assert comp_path.is_file() and viol_path.is_file()

    with TestClient(app) as client:
        dl = client.get("/api/checks/template")
        assert dl.status_code == 200
        assert "Input template.xlsx" in dl.headers.get("content-disposition", "")

        with comp_path.open("rb") as f:
            r_comp = client.post("/api/checks/run", files={"file": ("sample_compliant.xlsx", f, "application/octet-stream")})
        assert r_comp.status_code == 200
        d_comp = r_comp.json()
        assert d_comp["duration_ms"] < 10000
        assert d_comp["summary"]["fail"] == 0
        assert d_comp["summary"]["pass"] >= 8

        with viol_path.open("rb") as f:
            r_viol = client.post("/api/checks/run", files={"file": ("sample_violations.xlsx", f, "application/octet-stream")})
        assert r_viol.status_code == 200
        d_viol = r_viol.json()
        assert d_viol["duration_ms"] < 10000
        failed_ids = {x["rule_id"] for x in d_viol["findings"] if x["status"] == "FAIL"}
        assert {"T_STAIR_W", "T_TREAD", "T_RISER", "T_CORR_W", "T_TRAVEL", "T_DOOR_W", "T_ROOM_A", "T_FAR"}.issubset(failed_ids)

        # Human finding review endpoint persists decision
        first_finding_id = d_viol["findings"][0]["id"]
        rev = client.post(
            f"/api/checks/findings/{first_finding_id}/review",
            json={"review_decision": "ACCEPTED", "reviewer_note": "Confirmed violation", "reviewed_by": "senior_arch"},
        )
        assert rev.status_code == 200
        assert rev.json()["review_decision"] == "ACCEPTED"

        runs = client.get("/api/checks/runs").json()["runs"]
        assert len(runs) == 2


def test_dxf_samples_parsing_and_run_under_60s(tmp_path: Path, monkeypatch):
    comp_dxf = SAMPLES_DIR / "sample_compliant.dxf"
    viol_dxf = SAMPLES_DIR / "sample_violations.dxf"
    assert comp_dxf.is_file() and viol_dxf.is_file()

    facts_comp = parse_dxf(comp_dxf.read_bytes(), "sample_compliant.dxf")
    assert facts_comp.rooms[0].facts["area_sqm"].value == pytest.approx(20.0, rel=1e-3)
    assert facts_comp.doors[0].facts["clear_width_m"].value == pytest.approx(1.2, rel=1e-3)

    db_file = tmp_path / "checks_dxf.db"
    init_db(db_file)
    _seed_approved_test_rules(db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    with TestClient(app) as client:
        with viol_dxf.open("rb") as f:
            r_viol = client.post("/api/checks/run", files={"file": ("sample_violations.dxf", f, "application/octet-stream")})
        assert r_viol.status_code == 200
        d_viol = r_viol.json()
        assert d_viol["duration_ms"] < 60000
        failed_ids = {x["rule_id"] for x in d_viol["findings"] if x["status"] == "FAIL"}
        assert {"T_STAIR_W", "T_CORR_W", "T_TRAVEL", "T_DOOR_W", "T_ROOM_A"}.issubset(failed_ids)


def test_dwg_missing_oda_and_corrupted_upload_errors(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "errors.db"
    init_db(db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr("app.parsers.dxf_parser.shutil.which", lambda _: None)

    with TestClient(app) as client:
        # Missing ODA File Converter -> clean HTTP 400
        dwg_resp = client.post(
            "/api/checks/inspect",
            files={"file": ("A1_Master_Plan.dwg", b"AC1032dummybytes", "application/octet-stream")},
        )
        assert dwg_resp.status_code == 400
        detail = dwg_resp.json()["detail"]
        assert "ODA File Converter" in detail["error"]

        # Corrupted xlsx -> clean HTTP 400
        bad_xlsx = client.post(
            "/api/checks/run",
            files={"file": ("broken.xlsx", b"not-a-zip-workbook", "application/octet-stream")},
        )
        assert bad_xlsx.status_code == 400

        # Unsupported extension -> clean HTTP 400
        bad_ext = client.post(
            "/api/checks/run",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert bad_ext.status_code == 400

    with pytest.raises(ParserError):
        parse_excel(b"", "empty.xlsx")


def test_vector_pdf_beta_confidence_cap_routes_to_review_required(tmp_path: Path, monkeypatch):
    pdf_path = SAMPLES_DIR / "sample_vector_beta.pdf"
    assert pdf_path.is_file()

    facts = parse_pdf_drawing(pdf_path.read_bytes(), "sample_vector_beta.pdf")
    all_fact_values = [
        fv
        for col in (facts.rooms, facts.corridors, facts.stairs, facts.doors, [facts.building_totals])
        for item in col
        for fv in item.facts.values()
    ]
    assert len(all_fact_values) >= 4
    assert all(fv.confidence <= PDF_MAX_CONFIDENCE for fv in all_fact_values)

    db_file = tmp_path / "checks_pdf.db"
    init_db(db_file)
    _seed_approved_test_rules(db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    with TestClient(app) as client:
        with pdf_path.open("rb") as f:
            resp = client.post("/api/checks/run", files={"file": ("sample_vector_beta.pdf", f, "application/pdf")})
        assert resp.status_code == 200
        data = resp.json()
        assert data["summary"]["pass"] == 0
        assert data["summary"]["fail"] == 0
        assert data["summary"]["review_required"] >= 4
