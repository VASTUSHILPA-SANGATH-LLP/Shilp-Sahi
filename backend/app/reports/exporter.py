"""Generates formatted Excel issue workbooks and red-box annotated drawing PDFs."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sqlite3

import fitz
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..config import REPORTS_DIR


def _safe_slug(raw: str, fallback: str = "drawing") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", (raw or "").strip()).strip("_")
    return cleaned or fallback


def export_run_excel(
    conn: sqlite3.Connection,
    run_id: str,
    out_dir: Path | None = None,
) -> Path:
    """Create a styled 2-sheet Excel report (Summary + Issues & Findings)."""
    run_row = conn.execute("SELECT * FROM check_runs WHERE run_id = ?", (run_id,)).fetchone()
    if run_row is None:
        raise KeyError(f"Check run '{run_id}' not found.")

    finding_rows = conn.execute(
        """
        SELECT * FROM check_findings
        WHERE run_id = ?
        ORDER BY CASE WHEN issue_code IS NULL THEN 1 ELSE 0 END, issue_code ASC, rule_code ASC
        """,
        (run_id,),
    ).fetchall()

    selected_pack_ids = json.loads(run_row["selected_packs_json"] or "[]")
    pack_names_map = {
        r["id"]: r["name"]
        for r in conn.execute("SELECT id, name FROM guideline_packs").fetchall()
    }
    selected_pack_labels = [pack_names_map.get(pid, pid) for pid in selected_pack_ids]
    counts = json.loads(run_row["summary_counts_json"] or "{}")

    wb = Workbook()
    ws_sum = wb.active
    ws_sum.title = "Summary"

    header_fill = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    bold_font = Font(bold=True, size=10.5)
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    ws_sum.append(["NBC 2026 Compliance Check — Run Summary", ""])
    ws_sum["A1"].font = Font(bold=True, size=13, color="0F172A")
    meta_rows = [
        ("Run ID", run_row["run_id"]),
        ("Project Name", run_row["project_name"]),
        ("Drawing No.", run_row["drawing_no"] or "—"),
        ("Sheet Title", run_row["sheet_title"] or "—"),
        ("Source Files", ", ".join(x for x in (run_row["pdf_filename"], run_row["dwg_filename"]) if x) or run_row["file_name"]),
        ("Run Timestamp", run_row["created_at"]),
        ("Selected Guideline Packs", ", ".join(selected_pack_labels) or "National - NBC 2026 (SP 7)"),
    ]
    for k, v in meta_rows:
        ws_sum.append([k, v])
        ws_sum.cell(row=ws_sum.max_row, column=1).font = bold_font

    ws_sum.append(["", ""])
    ws_sum.append(["Compliance Status", "Count"])
    hdr_r = ws_sum.max_row
    for c_idx in (1, 2):
        cell = ws_sum.cell(row=hdr_r, column=c_idx)
        cell.fill = header_fill
        cell.font = header_font

    status_labels = [
        ("Pass", counts.get("PASS", 0)),
        ("Fail", counts.get("FAIL", 0)),
        ("Review Required", counts.get("REVIEW_REQUIRED", 0)),
        ("Insufficient Data", counts.get("INSUFFICIENT_DATA", 0)),
        ("Not Applicable", counts.get("NOT_APPLICABLE", 0)),
    ]
    for lbl, cnt in status_labels:
        ws_sum.append([lbl, cnt])
        for c_idx in (1, 2):
            ws_sum.cell(row=ws_sum.max_row, column=c_idx).border = thin_border

    ws_sum.column_dimensions["A"].width = 28
    ws_sum.column_dimensions["B"].width = 64

    # Sheet 2: Issues & Findings
    ws = wb.create_sheet(title="Issues & Findings")
    columns = [
        ("Issue ID", 12),
        ("Status", 18),
        ("Severity", 12),
        ("Guideline Pack", 26),
        ("Rule Code", 18),
        ("Rule Title", 34),
        ("Sheet / Page", 14),
        ("Location / Element", 34),
        ("Measured Value", 15),
        ("Required Threshold", 20),
        ("Unit", 10),
        ("Recommended Remediation", 44),
        ("Reviewer Sign-Off", 28),
    ]
    ws.append([c[0] for c in columns])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{max(1, len(finding_rows) + 1)}"

    for idx, (_, width) in enumerate(columns, start=1):
        c = ws.cell(row=1, column=idx)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.row_dimensions[1].height = 24

    fills = {
        "FAIL": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
        "REVIEW_REQUIRED": PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),
        "PASS": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"),
        "INSUFFICIENT_DATA": PatternFill(start_color="F0F9FF", end_color="F0F9FF", fill_type="solid"),
        "NOT_APPLICABLE": PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid"),
    }
    status_display = {
        "PASS": "Pass",
        "FAIL": "Fail",
        "REVIEW_REQUIRED": "Review Required",
        "INSUFFICIENT_DATA": "Insufficient Data",
        "NOT_APPLICABLE": "Not Applicable",
    }

    for row in finding_rows:
        st = row["status"]
        rem_text = "Compliant — no action required." if st == "PASS" else (row["remediation_note"] or "")
        vals = [
            row["issue_code"] or "—",
            status_display.get(st, st),
            row["severity"],
            row["pack_name"],
            row["rule_code"],
            row["rule_title"],
            f"Page {row['page_number'] or 1}",
            row["location_label"] or "—",
            row["measured_value"] if row["measured_value"] is not None else "—",
            row["required_text"],
            row["unit"] or "",
            rem_text,
            row["reviewer_signoff_note"] or "",
        ]
        ws.append(vals)
        r_idx = ws.max_row
        fill = fills.get(st)
        max_lines = 1
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.border = thin_border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if c_idx in (2, 3) and fill is not None:
                cell.fill = fill
                cell.font = bold_font
            col_w = columns[c_idx - 1][1]
            text_len = len(str(val or ""))
            max_lines = max(max_lines, math.ceil(text_len / max(col_w - 3, 8)))
        ws.row_dimensions[r_idx].height = max(20, min(90, max_lines * 14 + 6))

    target_dir = out_dir or (REPORTS_DIR / run_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    dwg_slug = _safe_slug(run_row["drawing_no"] or run_row["project_name"], "sheet")
    out_path = target_dir / f"issues_{dwg_slug}_{run_id}.xlsx"
    wb.save(out_path)
    return out_path


def export_run_annotated_pdf(
    conn: sqlite3.Connection,
    run_id: str,
    out_dir: Path | None = None,
) -> Path:
    """Draw red outline boxes and compact ISS-XXX tags onto the working drawing PDF."""
    run_row = conn.execute("SELECT * FROM check_runs WHERE run_id = ?", (run_id,)).fetchone()
    if run_row is None:
        raise KeyError(f"Check run '{run_id}' not found.")

    working_pdf = Path(run_row["working_pdf_path"] or "")
    if not working_pdf.is_file():
        raise FileNotFoundError(f"Working PDF not found for run '{run_id}'.")

    finding_rows = conn.execute(
        """
        SELECT * FROM check_findings
        WHERE run_id = ? AND status IN ('FAIL', 'REVIEW_REQUIRED')
        ORDER BY issue_code ASC
        """,
        (run_id,),
    ).fetchall()

    selected_pack_ids = json.loads(run_row["selected_packs_json"] or "[]")
    extracted_params = json.loads(run_row["extracted_params_json"] or "{}")
    param_extra_boxes: dict[str, list[list[float]]] = {}
    for p_item in extracted_params.values():
        if isinstance(p_item, dict) and p_item.get("location_label") and p_item.get("extra_bboxes"):
            param_extra_boxes[str(p_item["location_label"])] = p_item["extra_bboxes"]

    pack_names_map = {
        r["id"]: r["name"]
        for r in conn.execute("SELECT id, name FROM guideline_packs").fetchall()
    }
    pack_labels = ", ".join(pack_names_map.get(pid, pid) for pid in selected_pack_ids) or "National - NBC 2026"

    doc = fitz.open(str(working_pdf))
    try:
        red = (0.86, 0.15, 0.15)
        white = (1.0, 1.0, 1.0)
        flagged_count = len(finding_rows)

        for row in finding_rows:
            bbox_raw = row["bbox_json"]
            if not bbox_raw:
                continue
            bbox = json.loads(bbox_raw)
            if not isinstance(bbox, list) or len(bbox) != 4:
                continue

            p_idx = max(0, min(len(doc) - 1, int(row["page_number"] or 1) - 1))
            page = doc[p_idx]
            pw, ph = page.rect.width, page.rect.height
            scale = max(1.0, min(1.35, pw / 1191.0))

            pad = 2.5
            stroke_w = 0.85 * scale
            issue_code = row["issue_code"] or "ISS"

            def _draw_thin_box(box_coords: list[float], with_badge: bool) -> None:
                bx0 = max(2.0, float(box_coords[0]) - pad)
                by0 = max(2.0, float(box_coords[1]) - pad)
                bx1 = min(pw - 2.0, float(box_coords[2]) + pad)
                by1 = min(ph - 2.0, float(box_coords[3]) + pad)
                page.draw_rect(fitz.Rect(bx0, by0, bx1, by1), color=red, width=stroke_w, fill=None)
                if with_badge:
                    badge_w = 34.0 * scale
                    badge_h = 10.0 * scale
                    tx0 = max(4.0, min(pw - badge_w - 4.0, bx0))
                    ty0 = by0 - badge_h - 1.5
                    if ty0 < 4.0:
                        ty0 = min(ph - badge_h - 4.0, by1 + 1.5)
                    page.draw_rect(fitz.Rect(tx0, ty0, tx0 + badge_w, ty0 + badge_h), color=red, fill=red, width=0.4)
                    page.insert_text(
                        fitz.Point(tx0 + 2.5 * scale, ty0 + 7.5 * scale),
                        issue_code,
                        fontsize=6.2 * scale,
                        fontname="helv",
                        color=white,
                    )

            _draw_thin_box(bbox, with_badge=True)
            loc_lbl = str(row["location_label"] or "")
            for extra_b in param_extra_boxes.get(loc_lbl, []):
                if isinstance(extra_b, list) and len(extra_b) == 4:
                    _draw_thin_box(extra_b, with_badge=False)

        # Clean proportional audit stamp box on Page 1 top-left margin
        if len(doc) > 0:
            p1 = doc[0]
            scale = max(1.0, min(3.0, p1.rect.width / 1191.0))
            pack_lines = []
            cur = "Packs: "
            for token in pack_labels.split(", "):
                if len(cur) + len(token) > 54:
                    pack_lines.append(cur.rstrip(", "))
                    cur = "  " + token + ", "
                else:
                    cur += token + ", "
            if cur.strip():
                pack_lines.append(cur.rstrip(", "))

            stamp_x0 = 16.0 * scale
            stamp_y0 = 18.0 * scale
            stamp_w = 300.0 * scale
            stamp_h = (38.0 + 11.0 * len(pack_lines)) * scale
            stamp_rect = fitz.Rect(stamp_x0, stamp_y0, stamp_x0 + stamp_w, stamp_y0 + stamp_h)
            p1.draw_rect(stamp_rect, color=(0.12, 0.23, 0.37), fill=(0.97, 0.98, 1.0), width=1.0 * scale)
            p1.insert_text(
                (stamp_x0 + 6 * scale, stamp_y0 + 13 * scale),
                f"NBC 2026 Checker  |  {run_id}",
                fontsize=8.5 * scale,
                fontname="helv",
                color=(0.06, 0.09, 0.16),
            )
            for idx, pline in enumerate(pack_lines):
                p1.insert_text(
                    (stamp_x0 + 6 * scale, stamp_y0 + (25 + idx * 11) * scale),
                    pline,
                    fontsize=7.2 * scale,
                    fontname="helv",
                    color=(0.28, 0.33, 0.41),
                )
            p1.insert_text(
                (stamp_x0 + 6 * scale, stamp_y0 + (28 + len(pack_lines) * 11) * scale),
                f"Total Issues Flagged: {flagged_count}",
                fontsize=7.5 * scale,
                fontname="helv",
                color=red if flagged_count else (0.02, 0.37, 0.27),
            )

        target_dir = out_dir or (REPORTS_DIR / run_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        orig_stem = _safe_slug(Path(run_row["pdf_filename"] or run_row["file_name"] or "drawing").stem, "drawing")
        out_path = target_dir / f"annotated_{orig_stem}.pdf"
        doc.save(str(out_path))
        return out_path
    finally:
        doc.close()


def export_slice_excel(
    run_id: str,
    source_filename: str,
    findings: list[dict],
    out_dir: Path,
) -> Path:
    """Export vertical-slice findings list using the shared openpyxl styling."""
    out_dir.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Findings"

    header_fill = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    bold_font = Font(bold=True, size=10.5)
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )
    fills = {
        "FAIL": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
        "REVIEW_REQUIRED": PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),
        "INSUFFICIENT_DATA": PatternFill(start_color="F0F9FF", end_color="F0F9FF", fill_type="solid"),
        "PASS": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"),
    }

    columns = [
        ("Finding #", 12),
        ("Status", 24),
        ("Checklist Item", 36),
        ("Source (Clause & Page)", 28),
        ("What Was Found", 38),
        ("What Is Missing", 40),
        ("Location", 34),
    ]
    ws.append([c[0] for c in columns])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{max(1, len(findings) + 1)}"
    for idx, (_, w) in enumerate(columns, start=1):
        c = ws.cell(row=1, column=idx)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(idx)].width = w
    ws.row_dimensions[1].height = 24

    for f in findings:
        status_text = f.get("status_label") or f["status"]
        source_ref = f.get("source_ref") or f.get("source_tag") or "SP 7 2026"
        vals = [
            f["finding_no"],
            status_text,
            f["checklist_item"],
            source_ref,
            f["what_found"],
            f["what_missing"],
            f["location"],
        ]
        ws.append(vals)
        r_idx = ws.max_row
        fill = fills.get(f["status"])
        max_lines = 1
        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.border = thin_border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if c_idx == 2 and fill is not None:
                cell.fill = fill
                cell.font = bold_font
            col_w = columns[c_idx - 1][1]
            max_lines = max(max_lines, math.ceil(len(str(val or "")) / max(col_w - 3, 8)))
        ws.row_dimensions[r_idx].height = max(20, min(90, max_lines * 14 + 6))

    stem = _safe_slug(Path(source_filename).stem, "drawing")
    out_path = out_dir / f"findings_{stem}_{run_id}.xlsx"
    wb.save(out_path)
    return out_path


def export_slice_annotated_pdf(
    source_pdf_path: Path,
    run_id: str,
    findings: list[dict],
    out_dir: Path,
) -> Path:
    """Save a red-lined copy of the PDF with scaled boxes, F-XX labels, and PDF comments."""
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(str(source_pdf_path))
    unlocated: list[dict] = []

    try:
        red = (0.86, 0.15, 0.15)
        white = (1.0, 1.0, 1.0)

        for f in findings:
            bbox = f.get("bbox")
            if not bbox or len(bbox) != 4:
                unlocated.append(f)
                continue

            p_idx = max(0, min(len(doc) - 1, int(f.get("page_number") or 1) - 1))
            page = doc[p_idx]
            pw, ph = float(page.rect.width), float(page.rect.height)
            line_w = max(1.2, pw / 900.0)
            num_size = max(9.0, pw / 160.0)
            pad = max(3.0, pw / 450.0)

            rect = fitz.Rect(
                max(2.0, float(bbox[0]) - pad),
                max(2.0, float(bbox[1]) - pad),
                min(pw - 2.0, float(bbox[2]) + pad),
                min(ph - 2.0, float(bbox[3]) + pad),
            )

            # Native PDF annotation (one annotation per located finding with comment text)
            annot = page.add_rect_annot(rect)
            annot.set_colors(stroke=red)
            annot.set_border(width=line_w)
            status_text = f.get("status_label") or f["status"]
            source_ref = f.get("source_ref") or f.get("source_tag") or "SP 7 2026"
            comment = (
                f"{f['finding_no']} [{status_text}] - {f['checklist_item']}\n"
                f"Source: {source_ref}\n"
                f"Found: {f['what_found']}\n"
                f"Missing: {f['what_missing']}\n"
                f"Location: {f['location']}"
            )
            annot.set_info(title=f["finding_no"], content=comment)
            annot.update()

            # Numbered label F-01, F-02 ... beside the box, scaled to page width
            tag_w = num_size * 3.1
            tag_h = num_size * 1.35
            tx0 = min(pw - tag_w - 4.0, rect.x1 + 3.0)
            ty0 = max(4.0, min(ph - tag_h - 4.0, rect.y0))
            if tx0 <= rect.x1:
                tx0 = max(4.0, rect.x0)
                ty0 = max(4.0, rect.y0 - tag_h - 2.0)
            tag_rect = fitz.Rect(tx0, ty0, tx0 + tag_w, ty0 + tag_h)
            page.draw_rect(tag_rect, color=red, fill=red, width=0.5)
            page.insert_text(
                fitz.Point(tx0 + 3.0, ty0 + num_size * 1.02),
                f["finding_no"],
                fontsize=num_size,
                fontname="helv",
                color=white,
            )

        if unlocated:
            sp = doc.new_page(width=1191.0, height=842.0)
            sp.insert_text((48, 56), f"Unlocated Findings Summary — {run_id}", fontsize=16, fontname="helv", color=(0.06, 0.09, 0.16))
            y = 92.0
            for f in unlocated:
                status_text = f.get("status_label") or f["status"]
                source_ref = f.get("source_ref") or f.get("source_tag") or "SP 7 2026"
                line = f"{f['finding_no']} [{status_text}] {f['checklist_item']} ({source_ref}) | Found: {f['what_found']} | Missing: {f['what_missing']}"
                sp.insert_text((48, y), line[:145], fontsize=10, fontname="helv", color=(0.15, 0.18, 0.24))
                y += 22.0
                if y > 790.0:
                    sp = doc.new_page(width=1191.0, height=842.0)
                    y = 56.0

        stem = _safe_slug(source_pdf_path.stem, "drawing")
        out_path = out_dir / f"marked_{stem}.pdf"
        doc.save(str(out_path))
        return out_path
    finally:
        doc.close()
