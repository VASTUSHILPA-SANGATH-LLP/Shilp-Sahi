"""Standalone single-command FastAPI + HTML sandbox to inspect raw PyMuPDF & ezdxf output.

Run with one command from nbc-checker/:
    .venv\\Scripts\\python.exe debug_sandbox.py
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import threading
from typing import Any
import webbrowser

import ezdxf
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
import fitz
import uvicorn

ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_LOG_PATH = ROOT_DIR / "data" / "outputs" / "extraction_debug_log.json"
DB_PATH = ROOT_DIR / "data" / "nbc_checker.db"
HOST = "127.0.0.1"
PORT = 8010

app = FastAPI(title="Raw Vector Extraction Sandbox", version="1.0.0")

HTML_UI = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Raw Vector Extraction Sandbox</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f6f7f9;
      --card: #ffffff;
      --border: #d7dce3;
      --text: #1c2430;
      --muted: #5b6574;
      --accent: #1d4ed8;
      --accent-hover: #1e40af;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 20px;
      font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
    }
    .wrap { max-width: 1180px; margin: 0 auto; }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 18px;
      margin-bottom: 14px;
    }
    h1 { margin: 0 0 4px; font-size: 20px; }
    .sub { margin: 0 0 16px; color: var(--muted); font-size: 13px; }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 14px;
      margin-bottom: 14px;
    }
    label { display: block; font-size: 13px; font-weight: 600; margin-bottom: 6px; }
    input[type="file"], input[type="search"] {
      width: 100%;
      padding: 8px 10px;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: #fafbfc;
      font-size: 13px;
    }
    .row {
      display: flex;
      gap: 10px;
      align-items: center;
      flex-wrap: wrap;
    }
    button {
      background: var(--accent);
      color: #fff;
      border: none;
      border-radius: 6px;
      padding: 9px 16px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    button.secondary {
      background: #eef2f7;
      color: var(--text);
      border: 1px solid var(--border);
    }
    button:hover:not(:disabled) { background: var(--accent-hover); }
    button.secondary:hover:not(:disabled) { background: #e2e8f0; }
    button:disabled { opacity: 0.6; cursor: wait; }
    .status { font-size: 13px; color: var(--muted); }
    .summary {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 10px;
      margin-bottom: 12px;
    }
    .stat {
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 10px 12px;
    }
    .stat-k { font-size: 11px; text-transform: uppercase; color: var(--muted); }
    .stat-v { font-size: 18px; font-weight: 700; margin-top: 2px; }
    .toolbar {
      display: flex;
      gap: 10px;
      align-items: center;
      margin-bottom: 10px;
      flex-wrap: wrap;
    }
    .toolbar input[type="search"] { flex: 1; min-width: 220px; }
    pre {
      margin: 0;
      padding: 14px;
      background: #0f172a;
      color: #e2e8f0;
      border-radius: 6px;
      overflow: auto;
      max-height: 68vh;
      font-size: 12px;
      line-height: 1.45;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h1>Raw Extraction Sandbox (Standalone)</h1>
      <p class="sub">
        Drop a PDF and/or DWG/DXF to dump everything PyMuPDF and ezdxf can extract right now.
        Also saves to <code>data/outputs/extraction_debug_log.json</code>.
      </p>

      <form id="extract-form">
        <div class="grid">
          <div>
            <label for="pdf_file">PDF Drawing (PyMuPDF)</label>
            <input id="pdf_file" name="pdf_file" type="file" accept=".pdf" />
          </div>
          <div>
            <label for="dwg_file">CAD Drawing .dwg / .dxf (ODA + ezdxf)</label>
            <input id="dwg_file" name="dwg_file" type="file" accept=".dwg,.dxf" />
          </div>
        </div>
        <div class="row">
          <button id="submit-btn" type="submit">Extract Everything</button>
          <button id="copy-btn" type="button" class="secondary" disabled>Copy JSON</button>
          <button id="dl-btn" type="button" class="secondary" disabled>Download JSON</button>
          <span id="status-text" class="status">Ready.</span>
        </div>
      </form>
    </div>

    <div id="summary-bar" class="summary" style="display:none;"></div>

    <div class="card">
      <div class="toolbar">
        <input id="filter-input" type="search" placeholder="Filter extracted text spans / CAD entities / blocks (e.g. GYM, WIDTH, DOOR, D1)..." />
        <button id="clear-filter" type="button" class="secondary">Reset View</button>
      </div>
      <pre id="json-output">{ "status": "Select one or both files and click Extract Everything." }</pre>
    </div>
  </div>

  <script>
    const form = document.getElementById("extract-form");
    const submitBtn = document.getElementById("submit-btn");
    const copyBtn = document.getElementById("copy-btn");
    const dlBtn = document.getElementById("dl-btn");
    const statusText = document.getElementById("status-text");
    const summaryBar = document.getElementById("summary-bar");
    const filterInput = document.getElementById("filter-input");
    const clearFilter = document.getElementById("clear-filter");
    const outputEl = document.getElementById("json-output");

    let lastData = null;

    function renderOutput() {
      if (!lastData) return;
      const q = filterInput.value.trim().toLowerCase();
      if (!q) {
        outputEl.textContent = JSON.stringify(lastData, null, 2);
        return;
      }
      const filtered = { log_file: lastData.log_file, filter: q };
      if (lastData.pdf) {
        const spans = (lastData.pdf.spans || []).filter(s =>
          (s.text || "").toLowerCase().includes(q) || (s.font || "").toLowerCase().includes(q)
        );
        filtered.pdf = { ...lastData.pdf, matching_spans: spans.length, spans };
      }
      if (lastData.cad) {
        if (lastData.cad.error) {
          filtered.cad = lastData.cad;
        } else {
          const texts = (lastData.cad.text_entities || []).filter(t =>
            (t.text || "").toLowerCase().includes(q) || (t.layer || "").toLowerCase().includes(q)
          );
          const dims = (lastData.cad.dimension_entities || []).filter(d =>
            (d.text || "").toLowerCase().includes(q) || (d.layer || "").toLowerCase().includes(q)
          );
          const blocks = Object.fromEntries(
            Object.entries(lastData.cad.block_counts || {}).filter(([k]) => k.toLowerCase().includes(q))
          );
          filtered.cad = {
            ...lastData.cad,
            matching_text_entities: texts.length,
            text_entities: texts,
            dimension_entities: dims,
            block_counts: blocks,
          };
        }
      }
      outputEl.textContent = JSON.stringify(filtered, null, 2);
    }

    function renderSummary(data) {
      const cards = [];
      if (data.pdf) {
        cards.push(["PDF Pages", data.pdf.page_count]);
        cards.push(["PDF Spans", data.pdf.span_count]);
      }
      if (data.cad) {
        if (data.cad.error) {
          cards.push(["CAD Status", "Error"]);
        } else {
          cards.push(["CAD Texts", data.cad.text_entities_count]);
          cards.push(["CAD Dimensions", data.cad.dimension_count || 0]);
          cards.push(["CAD Block Inserts", data.cad.insert_total || 0]);
        }
      }
      if (!cards.length) {
        summaryBar.style.display = "none";
        return;
      }
      summaryBar.innerHTML = cards.map(([k, v]) =>
        `<div class="stat"><div class="stat-k">${k}</div><div class="stat-v">${v}</div></div>`
      ).join("");
      summaryBar.style.display = "grid";
    }

    filterInput.addEventListener("input", renderOutput);
    clearFilter.addEventListener("click", () => {
      filterInput.value = "";
      renderOutput();
    });

    copyBtn.addEventListener("click", async () => {
      if (!lastData) return;
      await navigator.clipboard.writeText(outputEl.textContent);
      statusText.textContent = "Copied visible JSON to clipboard.";
    });

    dlBtn.addEventListener("click", () => {
      if (!lastData) return;
      const blob = new Blob([JSON.stringify(lastData, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "extraction_debug_log.json";
      a.click();
      URL.revokeObjectURL(url);
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const pdfFile = document.getElementById("pdf_file").files[0];
      const dwgFile = document.getElementById("dwg_file").files[0];
      if (!pdfFile && !dwgFile) {
        statusText.textContent = "Pick at least one PDF or DWG/DXF file.";
        return;
      }

      const fd = new FormData();
      if (pdfFile) fd.append("pdf_file", pdfFile);
      if (dwgFile) fd.append("dwg_file", dwgFile);

      submitBtn.disabled = true;
      statusText.textContent = "Extracting...";
      try {
        const res = await fetch("/extract", { method: "POST", body: fd });
        const payload = await res.json();
        lastData = payload;
        renderSummary(payload);
        renderOutput();
        copyBtn.disabled = !res.ok;
        dlBtn.disabled = !res.ok;
        statusText.textContent = res.ok
          ? `Done. Saved to ${payload.log_file}`
          : `Error (${res.status}): ${payload.detail || "Extraction failed"}`;
      } catch (err) {
        statusText.textContent = `Request failed: ${err.message}`;
      } finally {
        submitBtn.disabled = false;
      }
    });
  </script>
</body>
</html>
"""


def find_oda_converter() -> str | None:
    """Locate ODAFileConverter.exe from app_settings (if present), PATH, or Program Files."""
    candidates: list[Path] = []
    if DB_PATH.is_file():
        try:
            conn = sqlite3.connect(str(DB_PATH))
            row = conn.execute("SELECT value FROM app_settings WHERE key = 'oda_converter_path'").fetchone()
            conn.close()
            if row and row[0]:
                candidates.append(Path(str(row[0]).strip()))
        except Exception:
            pass

    for exe_name in ("ODAFileConverter", "ODAFileConverter.exe"):
        hit = shutil.which(exe_name)
        if hit:
            candidates.append(Path(hit))

    for root in (Path(r"C:\Program Files\ODA"), Path(r"C:\Program Files (x86)\ODA")):
        if root.exists():
            candidates.extend(root.rglob("ODAFileConverter.exe"))

    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def convert_dwg_to_dxf_bytes(dwg_bytes: bytes, filename: str) -> bytes:
    """Convert .dwg bytes to .dxf bytes via ODAFileConverter.exe."""
    exe = find_oda_converter()
    if not exe:
        raise RuntimeError(
            "ODA File Converter not found on PATH or C:\\Program Files\\ODA. "
            "Install ODA File Converter or upload a .dxf file directly."
        )
    with tempfile.TemporaryDirectory() as tmp:
        in_dir = Path(tmp) / "in"
        out_dir = Path(tmp) / "out"
        in_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)
        in_file = in_dir / Path(filename).name
        in_file.write_bytes(dwg_bytes)
        cmd = [exe, str(in_dir), str(out_dir), "ACAD2018", "DXF", "0", "1"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        dxf_files = list(out_dir.glob("*.dxf"))
        if proc.returncode != 0 or not dxf_files:
            raise RuntimeError(f"ODA conversion failed (exit {proc.returncode}): {proc.stderr.strip()}")
        return dxf_files[0].read_bytes()


def extract_pdf(pdf_bytes: bytes, filename: str) -> dict[str, Any]:
    """Extract every span (text, font, size, bbox) plus basic page vector summary via PyMuPDF."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        spans: list[dict[str, Any]] = []
        pages_meta: list[dict[str, Any]] = []
        for page_num, page in enumerate(doc, start=1):
            page_dict = page.get_text("dict")
            page_span_count = 0
            for block in page_dict.get("blocks", []):
                if block.get("type", 0) != 0:
                    continue
                for line in block.get("lines", []):
                    for sp in line.get("spans", []):
                        bbox = sp.get("bbox") or [0.0, 0.0, 0.0, 0.0]
                        spans.append(
                            {
                                "page": page_num,
                                "text": sp.get("text", ""),
                                "font": sp.get("font", ""),
                                "size": round(float(sp.get("size") or 0.0), 2),
                                "bbox": [round(float(v), 2) for v in bbox[:4]],
                            }
                        )
                        page_span_count += 1
            pages_meta.append(
                {
                    "page": page_num,
                    "width_pt": round(float(page.rect.width), 2),
                    "height_pt": round(float(page.rect.height), 2),
                    "span_count": page_span_count,
                    "vector_drawings_count": len(page.get_drawings()),
                    "embedded_images_count": len(page.get_images()),
                }
            )
        return {
            "filename": filename,
            "page_count": len(doc),
            "pages": pages_meta,
            "span_count": len(spans),
            "spans": spans,
        }
    finally:
        doc.close()


def extract_cad(cad_bytes: bytes, filename: str) -> dict[str, Any]:
    """Convert .dwg via ODA (if needed) and extract TEXT, MTEXT, DIMENSION, and INSERT block counts."""
    ext = Path(filename).suffix.lower()
    if ext == ".dwg":
        dxf_bytes = convert_dwg_to_dxf_bytes(cad_bytes, filename)
    elif ext == ".dxf":
        dxf_bytes = cad_bytes
    else:
        raise RuntimeError(f"Unsupported CAD format '{ext}'. Expected .dwg or .dxf.")

    with tempfile.TemporaryDirectory() as tmp:
        dxf_path = Path(tmp) / "drawing.dxf"
        dxf_path.write_bytes(dxf_bytes)
        doc = ezdxf.readfile(str(dxf_path))

    msp = doc.modelspace()
    text_entities: list[dict[str, Any]] = []
    dimension_entities: list[dict[str, Any]] = []
    block_counts: Counter[str] = Counter()
    entity_type_counts: Counter[str] = Counter()

    for ent in msp:
        etype = ent.dxftype()
        entity_type_counts[etype] += 1
        layer = str(getattr(ent.dxf, "layer", "") or "")
        if etype == "TEXT":
            ins = getattr(ent.dxf, "insert", None)
            text_entities.append(
                {
                    "text": str(getattr(ent.dxf, "text", "") or ""),
                    "layer": layer,
                    "type": "TEXT",
                    "insert_point": [round(float(ins.x), 3), round(float(ins.y), 3)] if ins else [0.0, 0.0],
                }
            )
        elif etype == "MTEXT":
            ins = getattr(ent.dxf, "insert", None)
            plain = ent.plain_text() if hasattr(ent, "plain_text") else str(getattr(ent, "text", "") or "")
            text_entities.append(
                {
                    "text": plain,
                    "layer": layer,
                    "type": "MTEXT",
                    "insert_point": [round(float(ins.x), 3), round(float(ins.y), 3)] if ins else [0.0, 0.0],
                }
            )
        elif etype == "DIMENSION":
            meas = getattr(ent.dxf, "actual_measurement", None)
            dimension_entities.append(
                {
                    "text": str(getattr(ent.dxf, "text", "") or ""),
                    "measurement": round(float(meas), 3) if meas is not None else None,
                    "layer": layer,
                }
            )
        elif etype == "INSERT":
            block_counts[str(getattr(ent.dxf, "name", "") or "<unnamed>")] += 1

    return {
        "filename": filename,
        "insunits": int(doc.header.get("$INSUNITS", 0)),
        "layers": sorted(layer.dxf.name for layer in doc.layers),
        "entity_type_counts": dict(sorted(entity_type_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "text_entities_count": len(text_entities),
        "text_entities": text_entities,
        "dimension_count": len(dimension_entities),
        "dimension_entities": dimension_entities,
        "insert_total": sum(block_counts.values()),
        "block_counts": dict(sorted(block_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
    }


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(content=HTML_UI)


@app.post("/extract")
async def extract_endpoint(
    pdf_file: UploadFile | None = File(default=None),
    dwg_file: UploadFile | None = File(default=None),
) -> dict[str, Any]:
    pdf_bytes = await pdf_file.read() if pdf_file and pdf_file.filename else b""
    dwg_bytes = await dwg_file.read() if dwg_file and dwg_file.filename else b""
    if not pdf_bytes and not dwg_bytes:
        raise HTTPException(status_code=400, detail="Upload at least one PDF or DWG/DXF file.")

    payload: dict[str, Any] = {
        "log_file": str(OUTPUT_LOG_PATH),
        "pdf": None,
        "cad": None,
    }

    if pdf_bytes and pdf_file and pdf_file.filename:
        try:
            payload["pdf"] = extract_pdf(pdf_bytes, Path(pdf_file.filename).name)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"PDF extraction failed: {exc}") from exc

    if dwg_bytes and dwg_file and dwg_file.filename:
        try:
            payload["cad"] = extract_cad(dwg_bytes, Path(dwg_file.filename).name)
        except Exception as exc:
            if payload["pdf"] is None:
                raise HTTPException(status_code=400, detail=f"CAD extraction failed: {exc}") from exc
            payload["cad"] = {"filename": Path(dwg_file.filename).name, "error": str(exc)}

    OUTPUT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_LOG_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


if __name__ == "__main__":
    url = f"http://{HOST}:{PORT}/"
    print(f"Raw Extraction Sandbox running at {url}")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
