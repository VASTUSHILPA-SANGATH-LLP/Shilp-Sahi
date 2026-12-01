from fastapi.testclient import TestClient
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

        js_resp = client.get("/static/js/app.js")
        assert js_resp.status_code == 200
        for label in ["Source Viewer", "Checklist", "New Check", "Results", "Rule Library", "Reports", "Settings", "Help"]:
            assert label in js_resp.text

        chk = client.get("/api/checklist")
        assert chk.status_code == 200
        cdata = chk.json()
        assert cdata["total"] == 23
        assert cdata["internal_count"] == 13
        assert cdata["external_count"] == 10
