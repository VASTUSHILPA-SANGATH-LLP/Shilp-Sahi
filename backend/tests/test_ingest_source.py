from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from app.config import find_default_pdf
from app.ingest import service as ingest_service
from app.ingest.service import ingest_pdf, render_page_image, search_clauses
from app.main import app


PDF_AVAILABLE = Path(find_default_pdf()).is_file()


@pytest.mark.skipif(not PDF_AVAILABLE, reason="Source NBC PDF not present")
def test_sliced_pdf_ingest_and_search(tmp_path: Path):
    db_file = tmp_path / "test_nbc.db"

    # 1. Sliced ingest (Part F Life Safety: p2766-2784)
    summary = ingest_pdf(
        db_path=db_file,
        page_range=(2766, 2784),
        extract_tables=True,
        max_workers=1,
    )
    assert summary["status"] == "completed"
    assert summary["page_count"] == 19
    assert summary["clause_count"] > 15
    assert summary["table_count"] >= 1

    # 2. Exact clause lookup < 200 ms
    res_clause = search_clauses("4.4.2.4.3.2", db_path=db_file)
    assert res_clause["elapsed_ms"] < 200
    assert any(r["clause_no"].startswith("4.4.2.4.3.2") for r in res_clause["results"])

    # 3. Keyword FTS5 search < 200 ms
    res_kw = search_clauses("staircase handrail", db_path=db_file)
    assert res_kw["elapsed_ms"] < 200
    assert len(res_kw["results"]) > 0

    # 4. Punctuation / special chars never crash FTS5
    res_punct = search_clauses('1/12 "dead-end" >= 1000', db_path=db_file)
    assert "results" in res_punct

    # 5. On-demand PNG render
    png_path = render_page_image(2766, dpi=100, cache_dir=tmp_path / "pages")
    assert png_path.is_file()
    assert png_path.stat().st_size > 5000


@pytest.mark.skipif(not PDF_AVAILABLE, reason="Source NBC PDF not present")
def test_source_api_endpoints_with_sliced_db(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "api_test.db"
    cache_dir = tmp_path / "cache"
    ingest_pdf(db_path=db_file, page_range=(2774, 2779), extract_tables=True, max_workers=1)

    # Patch DB_PATH and CACHE_DIR in db.database and ingest.service
    from app.db import database as db_mod
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)
    monkeypatch.setattr(ingest_service, "CACHE_DIR", cache_dir)

    with TestClient(app) as client:
        st = client.get("/api/ingest/status")
        assert st.status_code == 200
        assert st.json()["meta"]["page_count"] == 6

        sr = client.get("/api/source/search", params={"q": "staircase"})
        assert sr.status_code == 200
        payload = sr.json()
        assert payload["elapsed_ms"] < 200
        assert len(payload["results"]) > 0

        pg = client.get("/api/source/page/2778")
        assert pg.status_code == 200
        assert pg.json()["page"]["page_num"] == 2778

        img = client.get("/api/source/page/2778/image?dpi=100")
        assert img.status_code == 200
        assert img.headers["content-type"] == "image/png"

        # Create draft rule from clause
        first = payload["results"][0]
        dr = client.post(
            "/api/source/create-rule-draft",
            json={
                "clause_id": first["id"],
                "clause_no": first["clause_no"],
                "heading": first["heading"],
                "text": first["text"],
                "page_num": first["page_num"],
                "volume": first["volume"],
                "part": first["part"],
                "section": first["section"],
            },
        )
        assert dr.status_code == 200
        assert dr.json()["status"] == "DRAFT"
