from pathlib import Path
from fastapi.testclient import TestClient

from app.db import database as db_mod
from app.db.database import init_db
from app.main import app


def test_health_endpoint():
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "ingested" in data
        assert "rules_total" in data
        assert "rules_approved" in data


def test_frontend_shell_served():
    with TestClient(app) as client:
        resp = client.get("/")
        assert resp.status_code == 200
        assert "NBC 2026 Compliance Checker" in resp.text
        assert "/static/css/styles.css" in resp.text
        assert "/static/js/app.js" in resp.text

        css_resp = client.get("/static/css/styles.css")
        assert css_resp.status_code == 200
        assert ".hl-clause { fill: none;" in css_resp.text
        assert ".hl-table { fill: none;" in css_resp.text
        assert ".hl-figure { fill: none;" in css_resp.text
        assert ".prose-placeholder" in css_resp.text
        assert "background-color: var(--c-sunken);" in css_resp.text
        assert "hl-tag-bg" not in css_resp.text

        sv_resp = client.get("/static/js/source_viewer.js")
        assert sv_resp.status_code == 200
        assert "<text " not in sv_resp.text
        assert "hl-tag-bg" not in sv_resp.text

        js_resp = client.get("/static/js/app.js")
        assert js_resp.status_code == 200
        for label in ["Source viewer", "New check", "Results", "Rule library", "Formulas", "Notepad", "Reports", "Settings", "Help"]:
            assert label in js_resp.text

        assert client.get("/static/js/labels.js").status_code == 200
        assert client.get("/static/js/settings.js").status_code == 200
        help_resp = client.get("/static/js/help.js")
        assert help_resp.status_code == 200
        assert "Missing data" in help_resp.text
        assert "Not applicable" in help_resp.text
        assert "white-backed tags" not in help_resp.text

        chk = client.get("/api/checklist")
        assert chk.status_code == 200
        cdata = chk.json()
        assert cdata["total"] == 23
        assert cdata["internal_count"] == 13
        assert cdata["external_count"] == 10
        assert "completed_count" in cdata


def test_checklist_status_and_oda_test_endpoint(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "ui_features.db"
    init_db(db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr("app.api.settings.find_oda_converter", lambda _p="": None)

    with TestClient(app) as client:
        upd = client.put("/api/checklist/INT-01/status", json={"assessment_status": "PASS"})
        assert upd.status_code == 200
        assert upd.json()["assessment_status"] == "PASS"

        chk = client.get("/api/checklist")
        assert chk.status_code == 200
        assert chk.json()["completed_count"] == 1

        oda = client.post("/api/settings/test-oda", json={"oda_converter_path": "C:/nonexistent/ODAFileConverter.exe"})
        assert oda.status_code == 200
        assert oda.json()["found"] is False
