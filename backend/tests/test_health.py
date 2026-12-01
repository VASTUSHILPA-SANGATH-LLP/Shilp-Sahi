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
        for label in ["New Check", "Results", "Rule Library", "Source Viewer", "Reports", "Settings"]:
            assert label in js_resp.text
