import hashlib
import io
from pathlib import Path

import fitz
import openpyxl
from fastapi.testclient import TestClient

from app.api import debug as debug_api
from app.main import app


SAMPLE_PDF = Path(__file__).resolve().parents[2] / "samples" / "A1_1_Master_Plan.pdf"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def test_master_plan_vertical_slice(tmp_path: Path, monkeypatch):
    assert SAMPLE_PDF.exists(), f"Missing sample PDF: {SAMPLE_PDF}"
    before_hash = _sha256(SAMPLE_PDF)

    monkeypatch.setattr(debug_api, "OUTPUTS_DIR", tmp_path / "outputs")

    with TestClient(app) as client:
        with SAMPLE_PDF.open("rb") as f:
            resp = client.post(
                "/api/debug/analyze",
                files={"file": ("A1_1_Master_Plan.pdf", f, "application/pdf")},
            )
        assert resp.status_code == 200, resp.text
        data = resp.json()

        counts = data["counts_by_type"]
        print(f"\n[SLICE] duration_ms={data['duration_ms']} counts_by_type={counts}")
        print(f"[SLICE] parking_total_cars={data['parking_total_cars']} not_recognised_count={len(data['not_recognised'])}")
        print(f"[SLICE] sample_not_recognised={[x['source_text'] for x in data['not_recognised'][:12]]}")
        print(f"[SLICE] legend_only={data['legend_only_tags']} plan_only={data['plan_only_tags']}")
        print(f"[SLICE] findings={[(f['finding_no'], f['status'], f['checklist_item']) for f in data['findings']]}")

        # Fact types extracted on master plan
        assert counts.get("ROOM", 0) == 103
        assert counts.get("ROAD", 0) == 9
        assert counts.get("PASSAGE", 0) == 5
        assert counts.get("STAIR", 0) == 1
        assert counts.get("LIFT", 0) == 3
        assert counts.get("PARKING", 0) == 7
        assert counts.get("LEVEL", 0) == 28
        assert counts.get("TITLE_BLOCK", 0) == 10

        assert data["parking_total_cars"] == 241
        assert len(data["not_recognised"]) > 0

        findings = data["findings"]
        assert len(findings) >= 5
        located = [f for f in findings if f.get("bbox")]
        assert len(located) == len(findings)

        # Verify all 5 master-plan checks are represented
        road_findings = [f for f in findings if "width of road" in f["checklist_item"].lower()]
        assert len(road_findings) == 9
        assert all(f["status"] == "REVIEW_REQUIRED" for f in road_findings)
        assert all(f["status_label"] == "Check manually" for f in road_findings)
        assert all("no approved rule yet" in f["what_missing"].lower() for f in road_findings)

        parking_2w = [f for f in findings if "two-wheeler parking provision" in f["checklist_item"].lower()]
        assert len(parking_2w) == 1
        assert parking_2w[0]["status"] == "INSUFFICIENT_DATA"
        assert parking_2w[0]["missing_reason"] == "NOT_DRAWN"

        legend_vs_plan = [f for f in findings if "legend numbers" in f["checklist_item"].lower()]
        assert len(legend_vs_plan) == 1
        assert legend_vs_plan[0]["status"] == "REVIEW_REQUIRED"

        fire_tender = [f for f in findings if "turning radius" in f["checklist_item"].lower()]
        assert len(fire_tender) == 1
        assert fire_tender[0]["status"] == "REVIEW_REQUIRED"

        ugwt = [f for f in findings if "water tank" in f["checklist_item"].lower()]
        assert len(ugwt) == 1
        assert ugwt[0]["status"] == "INSUFFICIENT_DATA"
        assert ugwt[0]["page_number_nbc"] == 2823

        # Page 1 PNG renders
        img_resp = client.get(data["image_url"])
        assert img_resp.status_code == 200
        assert img_resp.headers["content-type"].startswith("image/png")

        # Marked PDF opens and has one annotation per located finding
        pdf_resp = client.get(data["pdf_download_url"])
        assert pdf_resp.status_code == 200
        doc = fitz.open(stream=pdf_resp.content, filetype="pdf")
        assert doc.page_count == 1
        annots = list(doc[0].annots() or [])
        assert len(annots) == len(located)
        doc.close()

        # Excel workbook opens and has expected columns & rows
        xlsx_resp = client.get(data["excel_download_url"])
        assert xlsx_resp.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.content))
        assert "Findings" in wb.sheetnames
        ws = wb["Findings"]
        headers = [ws.cell(row=1, column=c).value for c in range(1, 8)]
        assert headers == ["Finding #", "Status", "Checklist Item", "Source (Clause & Page)", "What Was Found", "What Is Missing", "Location"]
        assert ws.max_row == 1 + len(findings)

        # Static Parser Debug view script is served
        js_resp = client.get("/static/js/parser_debug.js")
        assert js_resp.status_code == 200
        assert "createParserDebugView" in js_resp.text

    after_hash = _sha256(SAMPLE_PDF)
    assert after_hash == before_hash, "Original sample PDF was modified!"


def test_a2_1_floor_plan_no_site_findings(tmp_path: Path, monkeypatch):
    a21_pdf = Path(__file__).resolve().parents[2] / "samples" / "A2_1_Ground_Floor_Plan.pdf"
    assert a21_pdf.exists(), f"Missing A2.1 sample PDF: {a21_pdf}"
    monkeypatch.setattr(debug_api, "OUTPUTS_DIR", tmp_path / "outputs")

    with TestClient(app) as client:
        with a21_pdf.open("rb") as f:
            pr = client.post("/api/debug/prefill", files={"file": ("A2_1_Ground_Floor_Plan.pdf", f, "application/pdf")})
        assert pr.status_code == 200, pr.text
        meta = pr.json()
        assert meta["sheet_type"] == "floor_plan"
        assert meta["package_building"] == "06 - Kitchen and Dining"
        assert meta["floor_or_level"] == "Ground Floor"
        assert meta["occupants_prefill"] == 106

        with a21_pdf.open("rb") as f:
            resp = client.post(
                "/api/debug/analyze",
                files={"file": ("A2_1_Ground_Floor_Plan.pdf", f, "application/pdf")},
                data={"sheet_type": "floor_plan", "occupancy_group": "Group D - Assembly", "occupants": "106"},
            )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        print(f"\n[A2.1] sheet_type={data['sheet_type']} counts={data['counts_by_type']}")
        print(f"[A2.1] findings={[(x['finding_no'], x['status_label'], x['checklist_item'], x['source_ref']) for x in data['findings']]}")

        assert data["sheet_type"] == "floor_plan"
        for fnd in data["findings"]:
            item_low = fnd["checklist_item"].lower()
            assert "road" not in item_low
            assert "parking" not in item_low
            assert "ugwt" not in item_low
            assert "water tank" not in item_low
            assert "percolation" not in item_low
            assert "buffer" not in item_low
            assert fnd["status_label"]
            assert fnd["source_ref"]
