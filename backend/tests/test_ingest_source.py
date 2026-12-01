from pathlib import Path
import re
from fastapi.testclient import TestClient
import pytest

from app.config import find_default_pdf
from app.db import database as db_mod
from app.db.database import db_session
from app.ingest import service as ingest_service
from app.ingest.service import ingest_pdf, render_page_image, search_clauses
from app.main import app
from app.rules.drafter import build_draft_rule_from_clause


PDF_AVAILABLE = Path(find_default_pdf()).is_file()
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(
    r"(?<!\d)(?:25[0-5]|2[0-4]\d|1\d\d|[5-9]\d)\.(?:\d{1,3}\.){2}\d{1,3}(?!\.\d)"
)


@pytest.mark.skipif(not PDF_AVAILABLE, reason="Source NBC PDF not present")
def test_table_clause_excludes_cell_text_and_sanitizes_watermark(tmp_path: Path):
    db_file = tmp_path / "test_table.db"
    summary = ingest_pdf(db_path=db_file, page_range=(2589, 2592), max_workers=1)
    assert summary["status"] == "completed"
    assert summary["table_region_count"] >= 1

    with db_session(db_file) as conn:
        # 1. Clause 4.2.5.1 owns Table 1 Office Buildings on p2591
        row = conn.execute("SELECT * FROM clauses WHERE clause_no = '4.2.5.1'").fetchone()
        assert row is not None
        assert row["has_table"] == 1
        assert "[Table: see page image]" in row["text"]
        # Table cell contents must NOT leak into clause prose
        assert "1 for 7 to 20" not in row["text"]
        assert "1 per 25" not in row["text"]
        assert "Executive rooms and conference" not in row["text"]

        # 2. Licence header, emails, and IP-like strings must be completely absent
        all_pages = conn.execute("SELECT text FROM pages").fetchall()
        all_clauses = conn.execute("SELECT heading, text FROM clauses").fetchall()
        for r in all_pages:
            assert "Free Standard provided by BIS" not in r["text"]
            assert not EMAIL_RE.search(r["text"])
            assert not IPV4_RE.search(r["text"])
        for c in all_clauses:
            combined = f"{c['heading']} {c['text']}"
            assert "Free Standard provided by BIS" not in combined
            assert not EMAIL_RE.search(combined)
            assert not IPV4_RE.search(combined)


@pytest.mark.skipif(not PDF_AVAILABLE, reason="Source NBC PDF not present")
def test_figure_caption_excluded_and_clause_flagged(tmp_path: Path):
    db_file = tmp_path / "test_figure.db"
    summary = ingest_pdf(db_path=db_file, page_range=(2766, 2768), max_workers=1)
    assert summary["status"] == "completed"
    assert summary["figure_region_count"] >= 1

    with db_session(db_file) as conn:
        # Page 2767 stair figures must have ZERO false-positive table regions
        p2767_tables = conn.execute("SELECT COUNT(*) FROM page_regions WHERE page_num = 2767 AND region_type = 'table'").fetchone()[0]
        p2767_figs = conn.execute("SELECT COUNT(*) FROM page_regions WHERE page_num = 2767 AND region_type = 'figure'").fetchone()[0]
        assert p2767_tables == 0
        assert p2767_figs >= 1

        row = conn.execute("SELECT * FROM clauses WHERE clause_no = '4.2.12'").fetchone()
        assert row is not None
        assert row["has_figure"] == 1
        assert row["has_table"] == 0
        assert "[Figure: see page image]" in row["text"]
        assert "FIG. 7" not in row["text"]
        assert "7A MINIMUM REQUIRED" not in row["text"]
        assert "7B MINIMUM REQUIRED" not in row["text"]


@pytest.mark.skipif(not PDF_AVAILABLE, reason="Source NBC PDF not present")
def test_real_table_page_2765_and_known_clauses_exist(tmp_path: Path):
    db_file = tmp_path / "test_known.db"
    summary = ingest_pdf(db_path=db_file, page_range=(2765, 2769), max_workers=1)
    assert summary["status"] == "completed"

    with db_session(db_file) as conn:
        p2765_tables = conn.execute("SELECT COUNT(*) FROM page_regions WHERE page_num = 2765 AND region_type = 'table'").fetchone()[0]
        assert p2765_tables == 1

        for expected_no in ["3.5.10.3", "3.5.10.4", "4.2.11", "4.2.12", "4.2.19.1"]:
            row = conn.execute("SELECT * FROM clauses WHERE clause_no = ?", (expected_no,)).fetchone()
            assert row is not None, f"Missing expected clause {expected_no}"

        c35 = conn.execute("SELECT * FROM clauses WHERE clause_no = '3.5.10.3'").fetchone()
        assert c35["has_table"] == 1
        assert c35["has_figure"] == 0


@pytest.mark.skipif(not PDF_AVAILABLE, reason="Source NBC PDF not present")
def test_clause_api_returns_bboxes_and_visual_filter(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "api_test.db"
    cache_dir = tmp_path / "cache"
    ingest_pdf(db_path=db_file, page_range=(2774, 2779), max_workers=1)

    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr(ingest_service, "CACHE_DIR", cache_dir)

    with TestClient(app) as client:
        sr = client.get("/api/source/search", params={"q": "staircase"})
        assert sr.status_code == 200
        payload = sr.json()
        assert payload["elapsed_ms"] < 200
        assert len(payload["results"]) > 0
        first = payload["results"][0]
        assert isinstance(first["bboxes"], list) and len(first["bboxes"]) >= 1
        assert len(first["bboxes"][0]["bbox"]) == 4

        cid = first["id"]
        cl = client.get(f"/api/source/clause/{cid}")
        assert cl.status_code == 200
        cl_data = cl.json()
        assert isinstance(cl_data["bboxes"], list) and len(cl_data["bboxes"]) >= 1
        assert "regions" in cl_data

        # Tables and figures only filter
        vis = client.get("/api/source/search", params={"only_visual": "true"})
        assert vis.status_code == 200
        for item in vis.json()["results"]:
            assert item["has_table"] or item["has_figure"]

        # Page endpoint + regions + image render
        pg = client.get("/api/source/page/2775")
        assert pg.status_code == 200
        assert len(pg.json()["regions"]) >= 1
        assert pg.json()["regions"][0]["region_type"] == "table"

        img = client.get("/api/source/page/2775/image?dpi=100")
        assert img.status_code == 200
        assert img.headers["content-type"] == "image/png"


def test_rule_drafting_respects_table_figure_and_prose_rules():
    visual_clause = {
        "clause_no": "4.4.2.2",
        "heading": "Arrangement of fire exits",
        "text": "Travel distance shall not exceed values in Table 4.\n\n[Table: see page image]",
        "page_num": 2775,
        "volume": "VOLUME 2",
        "part": "PART F FIRE AND LIFE SAFETY",
        "section": "PART F",
        "has_table": True,
        "has_figure": False,
    }
    draft_v = build_draft_rule_from_clause(visual_clause)
    assert draft_v["status"] == "DRAFT"
    assert draft_v["threshold"] is None
    assert draft_v["unit"] is None
    assert draft_v["notes"] == "Value is in a table or figure: enter manually from the page image."

    prose_clause = {
        "clause_no": "4.4.2.4.1",
        "heading": "Doorways",
        "text": "No exit doorway should be less than 1 000 mm in width. Doorways should be not less than 2 000 mm in height.",
        "page_num": 2774,
        "volume": "VOLUME 2",
        "part": "PART F FIRE AND LIFE SAFETY",
        "section": "PART F",
        "has_table": False,
        "has_figure": False,
    }
    draft_p = build_draft_rule_from_clause(prose_clause)
    assert draft_p["status"] == "DRAFT"
    assert draft_p["threshold"] is None
    assert draft_p["operator"] == ">="
    assert "less than" in draft_p["notes"].lower()
