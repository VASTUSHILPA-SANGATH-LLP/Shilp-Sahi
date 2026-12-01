"""Export a full annotated NBC 2026 PDF with border-only table and figure overlays."""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path

import fitz
from tqdm import tqdm

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import DATA_DIR, DB_PATH, find_default_pdf  # noqa: E402

FIGURE_COLOR = (0.02, 0.59, 0.41)  # #059669 green
TABLE_COLOR = (0.85, 0.47, 0.02)   # #d97706 orange
DASH_SPEC = "[5 3] 0"


def load_regions_and_pdf_path(db_path: Path) -> tuple[str, dict[int, list[tuple[str, list[float]]]]]:
    if not db_path.is_file():
        raise FileNotFoundError(f"Database not found: {db_path}. Run PDF ingestion first.")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        meta = conn.execute("SELECT pdf_path FROM ingest_meta WHERE id = 1").fetchone()
        pdf_path = meta["pdf_path"] if meta and Path(meta["pdf_path"]).is_file() else find_default_pdf()

        regions_by_page: dict[int, list[tuple[str, list[float]]]] = defaultdict(list)
        rows = conn.execute(
            "SELECT page_num, region_type, bbox_json FROM page_regions ORDER BY page_num, id"
        ).fetchall()
        for row in rows:
            bbox = json.loads(row["bbox_json"] or "[]")
            if len(bbox) == 4:
                regions_by_page[int(row["page_num"])].append((row["region_type"], bbox))
    finally:
        conn.close()

    return pdf_path, regions_by_page


def export_annotated_pdf(
    db_path: Path = DB_PATH,
    output_path: Path = DATA_DIR / "outputs" / "annotated_nbc_full.pdf",
) -> dict[str, object]:
    t0 = time.perf_counter()
    pdf_path, regions_by_page = load_regions_and_pdf_path(db_path)

    if not Path(pdf_path).is_file():
        raise FileNotFoundError(f"Source PDF not found: {pdf_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(pdf_path)
    total_pages = doc.page_count
    boxes_drawn = 0
    table_boxes = 0
    figure_boxes = 0

    try:
        for p_idx in tqdm(range(total_pages), desc="Annotating PDF pages", unit="page"):
            page_num = p_idx + 1
            page_regs = regions_by_page.get(page_num)
            if not page_regs:
                continue

            page = doc[p_idx]
            shape = page.new_shape()
            for region_type, bbox in page_regs:
                rect = fitz.Rect(bbox)
                color = FIGURE_COLOR if region_type == "figure" else TABLE_COLOR
                shape.draw_rect(rect)
                shape.finish(color=color, fill=None, width=1.5, dashes=DASH_SPEC)
                boxes_drawn += 1
                if region_type == "figure":
                    figure_boxes += 1
                else:
                    table_boxes += 1
            shape.commit(overlay=True)

        doc.save(str(output_path), deflate=True)
    finally:
        doc.close()

    elapsed_sec = round(time.perf_counter() - t0, 2)
    size_bytes = output_path.stat().st_size
    size_mb = round(size_bytes / (1024 * 1024), 2)

    return {
        "output_path": str(output_path),
        "pages": total_pages,
        "boxes_drawn": boxes_drawn,
        "table_boxes": table_boxes,
        "figure_boxes": figure_boxes,
        "size_bytes": size_bytes,
        "size_mb": size_mb,
        "elapsed_sec": elapsed_sec,
    }


def main() -> None:
    result = export_annotated_pdf()
    print(
        f"DONE: time={result['elapsed_sec']}s | size={result['size_mb']} MB ({result['size_bytes']} bytes) "
        f"| boxes={result['boxes_drawn']} (tables={result['table_boxes']}, figures={result['figure_boxes']}) "
        f"| output={result['output_path']}"
    )


if __name__ == "__main__":
    main()
