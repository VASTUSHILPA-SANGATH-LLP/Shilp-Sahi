from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable
import fitz

from ..config import CACHE_DIR, TOC_PATH, ensure_dirs, find_default_pdf
from ..db.database import db_session, init_db
from ..logging_config import logger
from .extractor import (
    build_page_metadata_map,
    build_toc_sections,
    extract_page_chunk,
    normalize_for_fts,
    parse_clauses_and_regions,
)


def compute_file_hash(file_path: str | Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def _chunk_list(items: list[int], chunk_size: int) -> list[list[int]]:
    return [items[i : i + chunk_size] for i in range(0, len(items), chunk_size)]


def ingest_pdf(
    pdf_path: str | Path | None = None,
    db_path: Path | None = None,
    page_range: tuple[int, int] | None = None,
    force: bool = False,
    max_workers: int | None = None,
    progress_cb: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Ingest NBC PDF into SQLite (pages, sections, clean prose clauses, FTS5, and table/figure bboxes).

    Table cell contents are intentionally NOT extracted or stored.
    Caches by PDF SHA-256 hash when ingesting the full document unless force=True.
    """
    ensure_dirs()
    init_db(db_path)

    resolved_pdf = str(Path(pdf_path or find_default_pdf()).resolve())
    if not Path(resolved_pdf).is_file():
        raise FileNotFoundError(f"Source PDF not found: {resolved_pdf}")

    t0 = time.perf_counter()
    file_hash = compute_file_hash(resolved_pdf)

    if not force and page_range is None:
        with db_session(db_path) as conn:
            existing = conn.execute("SELECT * FROM ingest_meta WHERE id = 1").fetchone()
            if existing and existing["file_hash"] == file_hash:
                logger.info("Skipping PDF ingestion: file hash unchanged")
                result = {
                    "status": "cached",
                    "pdf_path": resolved_pdf,
                    "file_hash": file_hash,
                    "page_count": existing["page_count"],
                    "clause_count": existing["clause_count"],
                    "table_region_count": existing["table_region_count"],
                    "figure_region_count": existing["figure_region_count"],
                    "clauses_with_visual_count": existing["clauses_with_visual_count"],
                    "duration_sec": 0.0,
                }
                if progress_cb:
                    progress_cb({**result, "percent": 100, "phase": "Already indexed (cached)"})
                return result

    doc = fitz.open(resolved_pdf)
    try:
        total_pdf_pages = doc.page_count
        raw_toc = doc.get_toc(simple=True)
    finally:
        doc.close()

    if page_range:
        start_p = max(1, page_range[0])
        end_p = min(total_pdf_pages, page_range[1])
    else:
        start_p, end_p = 1, total_pdf_pages

    target_pages = list(range(start_p, end_p + 1))
    sections = build_toc_sections(raw_toc, total_pdf_pages)
    page_meta = build_page_metadata_map(sections, total_pdf_pages)

    if page_range is None:
        TOC_PATH.write_text(
            json.dumps(
                {
                    "pdf_path": resolved_pdf,
                    "page_count": total_pdf_pages,
                    "toc_count": len(sections),
                    "entries": sections,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    workers = max_workers or min(max(os.cpu_count() or 4, 2), 12)
    if len(target_pages) <= 30:
        workers = 1

    def report(phase: str, percent: int, **extra: Any) -> None:
        if progress_cb:
            progress_cb({"phase": phase, "percent": percent, **extra})

    report("Detecting table/figure regions & extracting clean prose...", 5, total_pages=len(target_pages))

    extracted_pages: list[dict[str, Any]] = []
    if workers == 1:
        extracted_pages = extract_page_chunk((resolved_pdf, target_pages))
    else:
        chunk_sz = max(25, len(target_pages) // (workers * 3))
        chunks = _chunk_list(target_pages, chunk_sz)
        done_pages = 0
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(extract_page_chunk, (resolved_pdf, c)) for c in chunks]
            for fut in as_completed(futs):
                res = fut.result()
                extracted_pages.extend(res)
                done_pages += len(res)
                pct = 5 + int(75 * done_pages / max(1, len(target_pages)))
                report(
                    "Extracting prose & region bboxes...",
                    pct,
                    pages_done=done_pages,
                    total_pages=len(target_pages),
                )

    extracted_pages.sort(key=lambda r: r["page_num"])

    report("Linking clauses, regions, and building FTS5 index...", 85)
    clauses, linked_regions = parse_clauses_and_regions(extracted_pages, page_meta)

    table_region_count = sum(1 for r in linked_regions if r["region_type"] == "table")
    figure_region_count = sum(1 for r in linked_regions if r["region_type"] == "figure")
    clauses_with_visual_count = sum(1 for c in clauses if c["has_table"] or c["has_figure"])

    with db_session(db_path) as conn:
        conn.execute("DELETE FROM page_regions")
        conn.execute("DELETE FROM clauses")
        conn.execute("DELETE FROM clauses_fts")
        conn.execute("DELETE FROM pages")
        conn.execute("DELETE FROM sections")
        conn.execute("DELETE FROM ingest_meta")

        conn.executemany(
            """
            INSERT INTO sections (toc_id, level, title, volume, part, section, start_page, end_page)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    s["toc_id"],
                    s["level"],
                    s["title"],
                    s["volume"],
                    s["part"],
                    s["section"],
                    s["start_page"],
                    s["end_page"],
                )
                for s in sections
                if page_range is None or (s["end_page"] >= start_p and s["start_page"] <= end_p)
            ],
        )

        conn.executemany(
            """
            INSERT INTO pages (
                page_num, page_width, page_height, volume, part, section,
                text, char_count, has_images, has_tables, has_figures, needs_visual_review
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    p["page_num"],
                    p["page_width"],
                    p["page_height"],
                    page_meta.get(p["page_num"], ("", "", "", ""))[0],
                    page_meta.get(p["page_num"], ("", "", "", ""))[1],
                    page_meta.get(p["page_num"], ("", "", "", ""))[2],
                    p["text"],
                    p["char_count"],
                    p["has_images"],
                    p["has_tables"],
                    p["has_figures"],
                    p["needs_visual_review"],
                )
                for p in extracted_pages
            ],
        )

        # Insert clauses sequentially or via executemany then map rowids for FTS5 and page_regions
        clause_ids: list[int] = []
        for c in clauses:
            cur = conn.execute(
                """
                INSERT INTO clauses (
                    clause_no, heading, text, page_num, volume, part, section, section_path,
                    bbox_json, has_table, has_figure, parse_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    c["clause_no"],
                    c["heading"],
                    c["text"],
                    c["page_num"],
                    c["volume"],
                    c["part"],
                    c["section"],
                    c["section_path"],
                    json.dumps(c["bboxes"]),
                    c["has_table"],
                    c["has_figure"],
                    c.get("parse_notes", ""),
                ),
            )
            clause_ids.append(int(cur.lastrowid))

        conn.executemany(
            "INSERT INTO clauses_fts (rowid, clause_no, heading, text, section_path) VALUES (?, ?, ?, ?, ?)",
            [
                (
                    cid,
                    c["clause_no"],
                    normalize_for_fts(c["heading"]),
                    normalize_for_fts(c["text"]),
                    normalize_for_fts(c["section_path"]),
                )
                for cid, c in zip(clause_ids, clauses)
            ],
        )

        if linked_regions:
            conn.executemany(
                """
                INSERT INTO page_regions (
                    page_num, page_width, page_height, region_type, bbox_json, caption, clause_no, clause_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r["page_num"],
                        r["page_width"],
                        r["page_height"],
                        r["region_type"],
                        json.dumps(r["bbox"]),
                        r["caption"],
                        r["clause_no"],
                        clause_ids[r["clause_index"]] if r["clause_index"] is not None else None,
                    )
                    for r in linked_regions
                ],
            )

        duration = round(time.perf_counter() - t0, 2)
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO ingest_meta (
                id, pdf_path, file_hash, page_count, clause_count,
                table_region_count, figure_region_count, clauses_with_visual_count,
                ingested_at, duration_sec
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                resolved_pdf,
                file_hash,
                len(extracted_pages),
                len(clauses),
                table_region_count,
                figure_region_count,
                clauses_with_visual_count,
                now_iso,
                duration,
            ),
        )

    summary = {
        "status": "completed",
        "pdf_path": resolved_pdf,
        "file_hash": file_hash,
        "page_count": len(extracted_pages),
        "clause_count": len(clauses),
        "table_region_count": table_region_count,
        "figure_region_count": figure_region_count,
        "clauses_with_visual_count": clauses_with_visual_count,
        "duration_sec": duration,
    }
    logger.info("PDF ingestion completed", extra={"extra_data": summary})
    report("Ingestion complete", 100, **summary)
    return summary


def _build_fts_match(raw_query: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9]+", normalize_for_fts(raw_query))
    if not tokens:
        return ""
    parts = [f'"{t}"' for t in tokens[:-1]]
    last = tokens[-1]
    parts.append(f'"{last}"*' if len(last) >= 3 else f'"{last}"')
    return " AND ".join(parts)


def _format_clause_row(row: Any, snippet_override: str | None = None) -> dict[str, Any]:
    item = dict(row)
    item["bboxes"] = json.loads(item.pop("bbox_json", "[]") or "[]")
    item["has_table"] = bool(item.get("has_table"))
    item["has_figure"] = bool(item.get("has_figure"))
    if snippet_override is not None:
        item["snippet"] = snippet_override
    return item


def search_clauses(
    query: str,
    part: str | None = None,
    only_visual: bool = False,
    limit: int = 30,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Search indexed clauses via exact clause_no + FTS5 BM25 ranking, or list visual-flagged clauses."""
    t0 = time.perf_counter()
    q = query.strip()
    if not q and not only_visual and not part:
        return {"query": q, "elapsed_ms": 0.0, "results": []}

    results: list[dict[str, Any]] = []
    seen_ids: set[int] = set()

    with db_session(db_path) as conn:
        if not q:
            sql = """
                SELECT id, clause_no, heading, substr(text, 1, 320) AS snippet, text, page_num,
                       volume, part, section, section_path, bbox_json, has_table, has_figure, parse_notes
                FROM clauses
                WHERE 1=1
            """
            params: list[Any] = []
            if part:
                sql += " AND part LIKE ?"
                params.append(f"%{part}%")
            if only_visual:
                sql += " AND (has_table = 1 OR has_figure = 1)"
            sql += " ORDER BY page_num, id LIMIT ?"
            params.append(limit)
            for row in conn.execute(sql, params).fetchall():
                results.append(_format_clause_row(row))
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
            return {"query": q, "elapsed_ms": elapsed_ms, "results": results}

        if re.match(r"^(?:\d+(?:\.\d+)*|[A-Z]-\d+(?:\.\d+)*)$", q, re.I):
            sql = """
                SELECT id, clause_no, heading, substr(text, 1, 320) AS snippet, text, page_num,
                       volume, part, section, section_path, bbox_json, has_table, has_figure, parse_notes
                FROM clauses
                WHERE (clause_no = ? OR clause_no LIKE ?)
            """
            params = [q, f"{q}.%"]
            if part:
                sql += " AND part LIKE ?"
                params.append(f"%{part}%")
            if only_visual:
                sql += " AND (has_table = 1 OR has_figure = 1)"
            sql += " ORDER BY LENGTH(clause_no), page_num LIMIT ?"
            params.append(limit)
            for row in conn.execute(sql, params).fetchall():
                seen_ids.add(row["id"])
                results.append(_format_clause_row(row))

        fts_expr = _build_fts_match(q)
        if fts_expr and len(results) < limit:
            remaining = limit - len(results)
            sql_fts = """
                SELECT c.id, c.clause_no, c.heading,
                       snippet(clauses_fts, 2, '<mark>', '</mark>', '...', 28) AS snippet,
                       c.text, c.page_num, c.volume, c.part, c.section, c.section_path,
                       c.bbox_json, c.has_table, c.has_figure, c.parse_notes,
                       bm25(clauses_fts, 4.0, 2.5, 1.0, 0.5) AS rank
                FROM clauses_fts
                JOIN clauses c ON c.id = clauses_fts.rowid
                WHERE clauses_fts MATCH ?
            """
            params_fts: list[Any] = [fts_expr]
            if part:
                sql_fts += " AND c.part LIKE ?"
                params_fts.append(f"%{part}%")
            if only_visual:
                sql_fts += " AND (c.has_table = 1 OR c.has_figure = 1)"
            sql_fts += " ORDER BY rank LIMIT ?"
            params_fts.append(remaining + len(seen_ids))

            for row in conn.execute(sql_fts, params_fts).fetchall():
                if row["id"] in seen_ids:
                    continue
                seen_ids.add(row["id"])
                item = _format_clause_row(row)
                item.pop("rank", None)
                results.append(item)
                if len(results) >= limit:
                    break

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {"query": q, "elapsed_ms": elapsed_ms, "results": results}


def get_clause_detail(clause_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, clause_no, heading, text, page_num, volume, part, section, section_path,
                   bbox_json, has_table, has_figure, parse_notes
            FROM clauses WHERE id = ?
            """,
            (clause_id,),
        ).fetchone()
        if not row:
            return None
        clause = _format_clause_row(row)
        regions = conn.execute(
            """
            SELECT id, page_num, page_width, page_height, region_type, bbox_json, caption, clause_no, clause_id
            FROM page_regions
            WHERE clause_id = ? OR page_num = ?
            ORDER BY page_num, id
            """,
            (clause_id, clause["page_num"]),
        ).fetchall()
        clause["regions"] = [
            {
                **dict(r),
                "bbox": json.loads(r["bbox_json"] or "[]"),
            }
            for r in regions
        ]
        for reg in clause["regions"]:
            reg.pop("bbox_json", None)
        return clause


def render_page_image(
    page_num: int,
    pdf_path: str | Path | None = None,
    dpi: int = 150,
    cache_dir: Path | None = None,
) -> Path:
    """Render a PDF page to PNG on demand and cache on disk."""
    target_cache = cache_dir or CACHE_DIR
    target_cache.mkdir(parents=True, exist_ok=True)
    out_path = target_cache / f"page_{page_num}_{dpi}.png"
    if out_path.is_file():
        return out_path

    resolved = str(Path(pdf_path or find_default_pdf()).resolve())
    doc = fitz.open(resolved)
    try:
        if page_num < 1 or page_num > doc.page_count:
            raise ValueError(f"Page {page_num} out of range (1..{doc.page_count})")
        page = doc[page_num - 1]
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        pix.save(str(out_path))
    finally:
        doc.close()
    return out_path


class IngestManager:
    """Thread-safe background ingestion state tracker."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state: dict[str, Any] = {
            "running": False,
            "phase": "Idle",
            "percent": 0,
            "error": None,
            "result": None,
        }

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._state)

    def start(self, pdf_path: str | None = None, force: bool = False) -> dict[str, Any]:
        with self._lock:
            if self._state["running"]:
                return {"started": False, "message": "Ingestion already in progress", **self._state}
            self._state = {
                "running": True,
                "phase": "Starting PDF ingestion...",
                "percent": 1,
                "error": None,
                "result": None,
            }

        def _worker():
            try:
                def on_prog(info: dict[str, Any]):
                    with self._lock:
                        self._state.update({
                            "phase": info.get("phase", self._state["phase"]),
                            "percent": info.get("percent", self._state["percent"]),
                        })

                res = ingest_pdf(pdf_path=pdf_path, force=force, progress_cb=on_prog)
                with self._lock:
                    self._state.update({
                        "running": False,
                        "phase": "Completed" if res["status"] != "cached" else "Already indexed (cached)",
                        "percent": 100,
                        "result": res,
                    })
            except Exception as exc:
                logger.exception("Background PDF ingestion failed")
                with self._lock:
                    self._state.update({
                        "running": False,
                        "phase": "Failed",
                        "error": str(exc),
                    })

        threading.Thread(target=_worker, daemon=True).start()
        return {"started": True, **self.get_status()}


ingest_manager = IngestManager()
