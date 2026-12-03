"""Generates formatted Excel issue workbooks and red-box annotated drawing PDFs."""

from __future__ import annotations

import io
import json
import math
from pathlib import Path
import re
import sqlite3
import threading

import fitz
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..config import REPORTS_DIR

_PDF_GEN_LOCK = threading.Lock()


def _safe_slug(raw: str, fallback: str = "drawing") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", (raw or "").strip()).strip("_")
    return cleaned or fallback


def export_run_excel(
    conn: sqlite3.Connection,
    run_id: str,
    out_dir: Path | None = None,
) -> Path:
    """Create a styled Excel report (single detailed sheet for BIM runs)."""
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
    attrs = json.loads(run_row["project_attrs_json"] or "{}")
    extracted_params = json.loads(run_row["extracted_params_json"] or "{}")

    wb = Workbook()
    header_fill = PatternFill(start_color="1F3A5F", end_color="1F3A5F", fill_type="solid")
    subhdr_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10.5)
    section_font = Font(color="0F172A", bold=True, size=11)
    bold_font = Font(bold=True, size=10)
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )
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

    if run_row["file_type"] == "archicad_bim":
        ws = wb.active
        ws.title = "Compliance Audit Report"
        ws.views.sheetView[0].showGridLines = True

        # Banner
        ws.append(["SHILP SAHI — Archicad BIM & NBC 2026 Compliance Audit Report"])
        ws["A1"].font = Font(bold=True, size=14, color="0F172A")
        ws.merge_cells("A1:L1")
        ws.row_dimensions[1].height = 26

        # Section 1: Project & Population Summary
        ws.append(["1. PROJECT, POPULATION & SUMMARY"])
        ws.cell(row=ws.max_row, column=1).font = section_font
        ws.cell(row=ws.max_row, column=1).fill = subhdr_fill
        ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=12)

        male_pop = attrs.get("male_population")
        female_pop = attrs.get("female_population")
        pop_text = (
            f"Male: {male_pop or 0}, Female: {female_pop or 0}, Total: {(male_pop or 0) + (female_pop or 0)}"
            if (male_pop or female_pop)
            else "Not specified"
        )
        meta_pairs = [
            ("Project Name", run_row["project_name"], "Run ID", run_row["run_id"]),
            ("Model / Drawing", run_row["drawing_no"] or "BIM-MODEL", "Occupancy Group", attrs.get("occupancy_group") or "Residential"),
            ("Design Population", pop_text, "Run Timestamp", run_row["created_at"]),
            ("Guideline Packs", ", ".join(selected_pack_labels) or "National - NBC 2026 (SP 7)", "Summary Counts", f"Pass: {counts.get('PASS', 0)} | Fail: {counts.get('FAIL', 0)} | Review: {counts.get('REVIEW_REQUIRED', 0)} | Missing: {counts.get('INSUFFICIENT_DATA', 0)} | N/A: {counts.get('NOT_APPLICABLE', 0)}"),
        ]
        for k1, v1, k2, v2 in meta_pairs:
            ws.append([k1, v1, "", "", k2, v2])
            r = ws.max_row
            ws.cell(row=r, column=1).font = bold_font
            ws.cell(row=r, column=5).font = bold_font
            ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=4)
            ws.merge_cells(start_row=r, start_column=6, end_row=r, end_column=12)
            for c_i in range(1, 13):
                ws.cell(row=r, column=c_i).border = thin_border
                ws.cell(row=r, column=c_i).alignment = Alignment(vertical="center", wrap_text=True)

        # Section 2: Archicad Story Levels
        bim_summary = attrs.get("bim_summary") or {}
        stories = bim_summary.get("stories") or []
        if stories:
            ws.append([""])
            ws.append(["2. ARCHICAD STORY LEVELS"])
            ws.cell(row=ws.max_row, column=1).font = section_font
            ws.cell(row=ws.max_row, column=1).fill = subhdr_fill
            ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=12)

            ws.append(["Story #", "Story Name", "Elevation (m)"])
            hr = ws.max_row
            for c_i in range(1, 4):
                cell = ws.cell(row=hr, column=c_i)
                cell.fill = header_fill
                cell.font = header_font
            for st_item in stories:
                ws.append([st_item.get("number"), st_item.get("name"), st_item.get("level")])
                rr = ws.max_row
                for c_i in range(1, 4):
                    ws.cell(row=rr, column=c_i).border = thin_border

        # Section 3: Compliance Findings
        ws.append([""])
        ws.append(["3. COMPLIANCE ISSUES & FINDINGS"])
        ws.cell(row=ws.max_row, column=1).font = section_font
        ws.cell(row=ws.max_row, column=1).fill = subhdr_fill
        ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=12)

        f_cols = [
            ("Issue ID", 16),
            ("Status", 20),
            ("Severity", 24),
            ("Guideline Pack", 24),
            ("Rule Code", 18),
            ("Rule Title", 34),
            ("Element ID / Story / (X, Y) Fault Location", 36),
            ("Measured", 13),
            ("Required", 22),
            ("Unit", 10),
            ("Recommended Remediation", 44),
            ("Reviewer Sign-Off", 24),
        ]
        ws.append([c[0] for c in f_cols])
        f_hdr_row = ws.max_row
        for idx, (_, width) in enumerate(f_cols, start=1):
            c = ws.cell(row=f_hdr_row, column=idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(idx)].width = width
        ws.row_dimensions[f_hdr_row].height = 28

        zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
        for f_idx, row in enumerate(finding_rows):
            st = row["status"]
            rem_text = "Compliant — no action required." if st == "PASS" else (row["remediation_note"] or "")
            vals = [
                row["issue_code"] or "—",
                status_display.get(st, st),
                row["severity"],
                row["pack_name"],
                row["rule_code"],
                row["rule_title"],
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
                elif f_idx % 2 == 1:
                    cell.fill = zebra_fill
                col_w = f_cols[c_idx - 1][1]
                max_lines = max(max_lines, math.ceil(len(str(val or "")) / max(col_w - 3, 8)))
            ws.row_dimensions[r_idx].height = max(24, min(110, max_lines * 15 + 8))

        # Section 4: Extracted BIM Parameters & How Found
        if extracted_params:
            ws.append([""])
            ws.append(["4. EXTRACTED BIM PARAMETERS & EXTRACTION METHOD (HOW FOUND)"])
            ws.cell(row=ws.max_row, column=1).font = section_font
            ws.cell(row=ws.max_row, column=1).fill = subhdr_fill
            ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=12)
            ws.row_dimensions[ws.max_row].height = 24

            ws.append(["Parameter", "", "Key", "Value", "Unit", "Source", "How It Was Found", "", "", "Element ID / Story / Location", "", ""])
            p_hdr = ws.max_row
            ws.merge_cells(start_row=p_hdr, start_column=1, end_row=p_hdr, end_column=2)
            ws.merge_cells(start_row=p_hdr, start_column=7, end_row=p_hdr, end_column=9)
            ws.merge_cells(start_row=p_hdr, start_column=10, end_row=p_hdr, end_column=12)
            for c_i in range(1, 13):
                cell = ws.cell(row=p_hdr, column=c_i)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            ws.row_dimensions[p_hdr].height = 26

            p_row_idx = 0
            for pkey, pinfo in extracted_params.items():
                if not isinstance(pinfo, dict):
                    continue
                p_label = pinfo.get("label") or pkey
                p_val = pinfo.get("value") if pinfo.get("value") is not None else "—"
                p_unit = pinfo.get("unit") or ""
                p_src = pinfo.get("source") or ""
                p_how = pinfo.get("how_found") or "—"
                p_loc = pinfo.get("location_label") or "—"
                ws.append([p_label, "", pkey, p_val, p_unit, p_src, p_how, "", "", p_loc, "", ""])
                pr = ws.max_row
                ws.merge_cells(start_row=pr, start_column=1, end_row=pr, end_column=2)
                ws.merge_cells(start_row=pr, start_column=7, end_row=pr, end_column=9)
                ws.merge_cells(start_row=pr, start_column=10, end_row=pr, end_column=12)
                for c_i in range(1, 13):
                    cell = ws.cell(row=pr, column=c_i)
                    cell.border = thin_border
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
                    if p_row_idx % 2 == 1:
                        cell.fill = zebra_fill
                lines_needed = max(
                    math.ceil(len(str(p_label)) / 32),
                    math.ceil(len(str(pkey)) / 22),
                    math.ceil(len(str(p_how)) / 62),
                    math.ceil(len(str(p_loc)) / 66),
                    1,
                )
                ws.row_dimensions[pr].height = max(24, min(100, lines_needed * 15 + 8))
                p_row_idx += 1

        target_dir = out_dir or (REPORTS_DIR / run_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        dwg_slug = _safe_slug(run_row["drawing_no"] or run_row["project_name"], "bim")
        out_path = target_dir / f"audit_{dwg_slug}_{run_id}.xlsx"
        wb.save(out_path)
        return out_path

    # Legacy 2-sheet Excel export for non-BIM runs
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


def _export_bim_annotated_pdf(
    conn: sqlite3.Connection,
    run_row: sqlite3.Row,
    run_id: str,
    out_dir: Path | None = None,
) -> Path:
    """Generate an A4 BIM Compliance Audit summary + A3 visual 2D floor plans per story with red fault annotations."""
    import html as html_esc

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
    pack_labels = ", ".join(pack_names_map.get(pid, pid) for pid in selected_pack_ids) or "National - NBC 2026"
    counts = json.loads(run_row["summary_counts_json"] or "{}")
    attrs = json.loads(run_row["project_attrs_json"] or "{}")
    extracted_params = json.loads(run_row["extracted_params_json"] or "{}")
    bim_summary = attrs.get("bim_summary") or {}
    bim_plan = attrs.get("bim_plan_geometry") or {}

    male_pop = attrs.get("male_population")
    female_pop = attrs.get("female_population")
    pop_str = f"Male: {male_pop or 0}, Female: {female_pop or 0}" if (male_pop or female_pop) else "Not specified"

    flagged_rows = [r for r in finding_rows if r["status"] in ("FAIL", "REVIEW_REQUIRED")]
    action_html_rows = "".join(
        f"<tr style='background:#fef2f2;'><td><b style='color:#b91c1c;'>{html_esc.escape(str(r['issue_code'] or '—'))}</b></td>"
        f"<td><b>{html_esc.escape(str(r['rule_title']))}</b><br/><span style='color:#64748b;'>{html_esc.escape(str(r['remediation_note'] or ''))}</span></td>"
        f"<td><b style='color:#b91c1c;'>{html_esc.escape(str(r['measured_value'] if r['measured_value'] is not None else '—'))} {html_esc.escape(str(r['unit'] or ''))}</b></td>"
        f"<td><b>{html_esc.escape(str(r['required_text'] or ''))}</b></td>"
        f"<td>{html_esc.escape(str(r['location_label'] or '—'))}</td></tr>"
        for r in flagged_rows
    )
    stories_rows = "".join(
        f"<tr><td>{html_esc.escape(str(s.get('number', '')))}</td>"
        f"<td>{html_esc.escape(str(s.get('name', '')))}</td>"
        f"<td>{html_esc.escape(str(s.get('level', '')))} m</td></tr>"
        for s in (bim_summary.get("stories") or [])
    )
    param_rows = "".join(
        f"<tr><td><b>{html_esc.escape(str(p.get('label') or k))}</b></td>"
        f"<td>{html_esc.escape(str(p.get('value') if p.get('value') is not None else '—'))} {html_esc.escape(str(p.get('unit') or ''))}</td>"
        f"<td>{html_esc.escape(str(p.get('how_found') or '—'))}</td>"
        f"<td>{html_esc.escape(str(p.get('location_label') or '—'))}</td></tr>"
        for k, p in extracted_params.items()
        if isinstance(p, dict) and p.get("value") is not None
    )
    finding_html_rows = "".join(
        f"<tr><td><b>{html_esc.escape(str(r['issue_code'] or '—'))}</b></td>"
        f"<td>{html_esc.escape(str(r['status']))}</td>"
        f"<td>{html_esc.escape(str(r['rule_title']))}</td>"
        f"<td>{html_esc.escape(str(r['measured_value'] if r['measured_value'] is not None else '—'))} {html_esc.escape(str(r['unit'] or ''))}</td>"
        f"<td>{html_esc.escape(str(r['required_text'] or ''))}</td>"
        f"<td>{html_esc.escape(str(r['location_label'] or '—'))}</td></tr>"
        for r in finding_rows
    )

    audit_html = f"""
    <style>
      body {{ font-family: sans-serif; font-size: 8.5pt; line-height: 1.38; color: #1e293b; }}
      h1 {{ font-size: 14pt; color: #0f172a; margin: 0 0 4pt 0; }}
      h2 {{ font-size: 10.5pt; color: #1d4ed8; margin: 9pt 0 3pt 0; }}
      .meta {{ margin: 0 0 2pt 0; }}
      .rule {{ border-bottom: 1pt solid #cbd5e1; margin: 5pt 0 8pt 0; }}
      table {{ width: 100%; border-collapse: collapse; margin: 3pt 0 7pt 0; font-size: 8pt; }}
      th, td {{ border: 0.6pt solid #cbd5e1; padding: 3.5pt 5pt; text-align: left; vertical-align: top; }}
      th {{ background-color: #f8fafc; font-weight: bold; color: #0f172a; }}
    </style>
    <h1>Shilp Sahi &mdash; Archicad BIM Compliance Audit</h1>
    <p class="meta"><b>Project:</b> {html_esc.escape(str(run_row['project_name']))} &nbsp;|&nbsp; <b>Run:</b> {html_esc.escape(run_id)}</p>
    <p class="meta"><b>Occupancy:</b> {html_esc.escape(str(attrs.get('occupancy_group') or 'Residential'))} &nbsp;|&nbsp; <b>Population:</b> {html_esc.escape(pop_str)}</p>
    <p class="meta"><b>Rule Books:</b> {html_esc.escape(pack_labels)}</p>
    <p class="meta"><b>Summary:</b> Pass: {counts.get('PASS', 0)} &nbsp;|&nbsp; Fail: {counts.get('FAIL', 0)} &nbsp;|&nbsp; Review: {counts.get('REVIEW_REQUIRED', 0)} &nbsp;|&nbsp; Missing: {counts.get('INSUFFICIENT_DATA', 0)} &nbsp;|&nbsp; N/A: {counts.get('NOT_APPLICABLE', 0)}</p>
    <div class="rule"></div>
    {"<h2>1. Required Changes (Where to Fix in Archicad)</h2><table><tr><th>Issue</th><th>Rule &amp; What to Change</th><th>Measured</th><th>Required</th><th>Exact Element / Story / Location</th></tr>" + action_html_rows + "</table>" if action_html_rows else ""}
    {"<h2>2. Story Levels</h2><table><tr><th>#</th><th>Story Name</th><th>Elevation</th></tr>" + stories_rows + "</table>" if stories_rows else ""}
    <h2>3. Extracted BIM Parameters &amp; Method</h2>
    <table><tr><th>Parameter</th><th>Value</th><th>How It Was Found</th><th>Limiting Element / Story</th></tr>{param_rows}</table>
    <h2>4. Full Compliance Findings</h2>
    <table><tr><th>Issue</th><th>Status</th><th>Rule</th><th>Measured</th><th>Required</th><th>Fault Location</th></tr>{finding_html_rows}</table>
    """

    target_dir = out_dir or (REPORTS_DIR / run_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    dwg_slug = _safe_slug(run_row["drawing_no"] or run_row["project_name"], "bim")
    out_path = target_dir / f"marked_{dwg_slug}_{run_id}.pdf"

    with _PDF_GEN_LOCK:
        bio = io.BytesIO()
        mediabox = fitz.paper_rect("a4")
        where = mediabox + (38, 34, -38, -34)
        story = fitz.Story(html=audit_html)
        writer = fitz.DocumentWriter(bio)
        more = True
        while more:
            dev = writer.begin_page(mediabox)
            more, _ = story.place(where)
            story.draw(dev, None)
            writer.end_page()
        writer.close()

        story_plans = bim_plan.get("stories") or []
        if not story_plans:
            out_path.write_bytes(bio.getvalue())
            return out_path

        doc = fitz.open(stream=bio.getvalue(), filetype="pdf")
        try:
            # PDF Optional Content Groups (Layers) for CAD-style toggling
            oc_walls = doc.add_ocg("Walls & Slabs", on=True)
            oc_cw_cols = doc.add_ocg("Curtain Walls, Columns & Beams", on=True)
            oc_openings = doc.add_ocg("Doors & Windows", on=True)
            oc_stairs = doc.add_ocg("Stairs, Morphs & Railings", on=True)
            oc_faults = doc.add_ocg("Fault Annotations", on=True)

            def _dense_cluster(boxes: list[dict[str, Any]], seeds: list[dict[str, Any]] | None = None) -> tuple[float, float, float, float]:
                seed_pool = seeds if seeds else boxes
                best = seed_pool[0]
                best_cnt = -1
                for c in seed_pool[:200]:
                    cx = (c["xMin"] + c["xMax"]) / 2.0
                    cy = (c["yMin"] + c["yMax"]) / 2.0
                    cnt = sum(1 for o in seed_pool if abs((o["xMin"] + o["xMax"]) / 2.0 - cx) <= 20.0 and abs((o["yMin"] + o["yMax"]) / 2.0 - cy) <= 20.0)
                    if cnt > best_cnt:
                        best_cnt = cnt
                        best = c
                bx0, bx1, by0, by1 = best["xMin"], best["xMax"], best["yMin"], best["yMax"]
                changed = True
                while changed:
                    changed = False
                    for b in boxes:
                        if b["xMax"] >= bx0 - 12.0 and b["xMin"] <= bx1 + 12.0 and b["yMax"] >= by0 - 12.0 and b["yMin"] <= by1 + 12.0:
                            nx0, nx1 = min(bx0, b["xMin"]), max(bx1, b["xMax"])
                            ny0, ny1 = min(by0, b["yMin"]), max(by1, b["yMax"])
                            if (nx0, nx1, ny0, ny1) != (bx0, bx1, by0, by1):
                                bx0, bx1, by0, by1 = nx0, nx1, ny0, ny1
                                changed = True
                return bx0, bx1, by0, by1

            def _hex(h: str) -> tuple[float, float, float]:
                h = h.lstrip("#")
                return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)

            _BIM_PALETTE = {
                "slab": _hex("#F1EFEA"),
                "wall": _hex("#4A4F57"),
                "column": _hex("#2F3339"),
                "curtain_wall": _hex("#9DBBC9"),
                "window": _hex("#7FA8A3"),
                "door": _hex("#C9A27A"),
                "stair": _hex("#D8BE8A"),
                "railing": _hex("#8C7F99"),
                "fault": _hex("#C0392B"),
                "label": _hex("#2B2F36"),
                "frame": _hex("#D9D9D6"),
            }

            def _draw_story_viewport(
                page: fitz.Page,
                sp: dict[str, Any],
                view_bounds: tuple[float, float, float, float],
                plan_rect: fitz.Rect,
                story_faults: list[tuple[sqlite3.Row, dict[str, Any]]],
                label_openings: bool = True,
            ) -> None:
                from shapely.geometry import box as shp_box
                from shapely.ops import unary_union

                min_x, max_x, min_y, max_y = view_bounds
                span_x = max(1.0, max_x - min_x)
                span_y = max(1.0, max_y - min_y)
                scale = min(plan_rect.width / span_x, plan_rect.height / span_y)
                ox = plan_rect.x0 + (plan_rect.width - span_x * scale) / 2.0
                oy = plan_rect.y0 + (plan_rect.height - span_y * scale) / 2.0
                dim_op = 0.60 if story_faults else 1.0

                def _tx(b: dict[str, Any], pad_pt: float = 0.2) -> fitz.Rect:
                    x0 = ox + (b["xMin"] - min_x) * scale - pad_pt
                    x1 = ox + (b["xMax"] - min_x) * scale + pad_pt
                    y0 = oy + (max_y - b["yMax"]) * scale - pad_pt
                    y1 = oy + (max_y - b["yMin"]) * scale + pad_pt
                    return fitz.Rect(x0, y0, max(x0 + 1.5, x1), max(y0 + 1.5, y1))

                def _tx_pt(px: float, py: float) -> fitz.Point:
                    return fitz.Point(ox + (px - min_x) * scale, oy + (max_y - py) * scale)

                def _in_v(b: dict[str, Any]) -> bool:
                    return b["xMax"] >= min_x - 2.0 and b["xMin"] <= max_x + 2.0 and b["yMax"] >= min_y - 2.0 and b["yMin"] <= max_y + 2.0

                # 1. Slabs (fills-only, no outline)
                for sb in (sp.get("slabs") or []):
                    if _in_v(sb):
                        page.draw_rect(_tx(sb, 0.2), color=None, fill=_BIM_PALETTE["slab"], fill_opacity=dim_op, width=0, oc=oc_walls)

                # 2. Walls (straight walls <= 0.85m thick merged via unary_union; wrap-around/L-wall boxes stroked only)
                wall_geoms = []
                wrap_walls = []
                for wb in (sp.get("walls") or []):
                    if not _in_v(wb) or wb["xMax"] <= wb["xMin"] or wb["yMax"] <= wb["yMin"]:
                        continue
                    dx_w = wb["xMax"] - wb["xMin"]
                    dy_w = wb["yMax"] - wb["yMin"]
                    if min(dx_w, dy_w) <= 0.85:
                        wall_geoms.append(shp_box(wb["xMin"], wb["yMin"], wb["xMax"], wb["yMax"]))
                    else:
                        wrap_walls.append(wb)
                if wall_geoms:
                    merged = unary_union(wall_geoms)
                    polys = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
                    shape = page.new_shape()
                    has_poly = False
                    for poly in polys:
                        if poly.geom_type != "Polygon":
                            continue
                        pts = [_tx_pt(x, y) for x, y in poly.exterior.coords]
                        if len(pts) >= 3:
                            shape.draw_polyline(pts)
                            has_poly = True
                            for interior in poly.interiors:
                                hpts = [_tx_pt(x, y) for x, y in interior.coords]
                                if len(hpts) >= 3:
                                    shape.draw_polyline(hpts)
                    if has_poly:
                        shape.finish(color=None, fill=_BIM_PALETTE["wall"], fill_opacity=dim_op, width=0, closePath=True, even_odd=True, oc=oc_walls)
                        shape.commit()
                for ww in wrap_walls:
                    page.draw_rect(_tx(ww, 0.0), color=_BIM_PALETTE["wall"], fill=None, width=1.4, oc=oc_walls)

                # 3. Beams (optional dashed) & Curtain Walls (~70% opacity, fills-only)
                for bm in (sp.get("beams") or []):
                    if _in_v(bm):
                        page.draw_rect(_tx(bm, 0.0), color=_BIM_PALETTE["column"], fill=None, width=0.4, dashes="[3 2] 0", oc=oc_cw_cols)
                for cw in (sp.get("curtain_walls") or []):
                    if _in_v(cw):
                        page.draw_rect(_tx(cw, 0.2), color=None, fill=_BIM_PALETTE["curtain_wall"], fill_opacity=0.70 * dim_op, width=0, oc=oc_cw_cols)

                # 4. Columns (fills-only)
                for col in (sp.get("columns") or []):
                    if _in_v(col):
                        page.draw_rect(_tx(col, 0.2), color=None, fill=_BIM_PALETTE["column"], fill_opacity=dim_op, width=0, oc=oc_cw_cols)

                # 5. Stairs & Morphs (fills-only)
                for mp in (sp.get("morphs") or []):
                    if _in_v(mp):
                        page.draw_rect(_tx(mp, 0.2), color=None, fill=_BIM_PALETTE["stair"], fill_opacity=dim_op, width=0, oc=oc_stairs)
                for stb in (sp.get("stairs") or []):
                    if _in_v(stb):
                        page.draw_rect(_tx(stb, 0.2), color=None, fill=_BIM_PALETTE["stair"], fill_opacity=dim_op, width=0, oc=oc_stairs)

                # 6. Railings (fills-only)
                for rl in (sp.get("railings") or []):
                    if _in_v(rl):
                        page.draw_rect(_tx(rl, 0.2), color=None, fill=_BIM_PALETTE["railing"], fill_opacity=dim_op, width=0, oc=oc_stairs)

                # 7 & 8. Doors & Windows (fills-only, distinct warm/cool contrast)
                placed_labels: list[tuple[float, float, str]] = []

                def _draw_opening_label(rect_op: fitz.Rect, text_id: str) -> None:
                    if not label_openings or not text_id or max(rect_op.width, rect_op.height) < 12.0:
                        return
                    lbl = str(text_id)[:10]
                    if lbl.upper() == "D0":
                        # Skip noisy repeated D0 fallback labels
                        if sum(1 for _, _, pl in placed_labels if pl == "D0") >= 2:
                            return
                    lx = rect_op.x0
                    ly = rect_op.y0 - 2.5 if rect_op.y0 - 11.0 >= plan_rect.y0 else rect_op.y1 + 8.5
                    for px, py, pl in placed_labels:
                        if pl == lbl and abs(px - lx) < 42.0 and abs(py - ly) < 28.0:
                            return
                    placed_labels.append((lx, ly, lbl))
                    tw = max(14.0, len(lbl) * 3.8 + 4.0)
                    halo = fitz.Rect(lx - 1.5, ly - 7.0, lx + tw, ly + 1.5)
                    page.draw_rect(halo, color=None, fill=(1.0, 1.0, 1.0), fill_opacity=0.88, width=0, oc=oc_openings)
                    page.insert_text((lx, ly), lbl, fontsize=6.0, fontname="helv", color=_BIM_PALETTE["label"], oc=oc_openings)

                for db in (sp.get("doors") or []):
                    if _in_v(db):
                        dr = _tx(db, 0.2)
                        page.draw_rect(dr, color=None, fill=_BIM_PALETTE["door"], fill_opacity=dim_op, width=0, oc=oc_openings)
                        _draw_opening_label(dr, db.get("eid", ""))
                for winb in (sp.get("windows") or []):
                    if _in_v(winb):
                        wr = _tx(winb, 0.2)
                        page.draw_rect(wr, color=None, fill=_BIM_PALETTE["window"], fill_opacity=dim_op, width=0, oc=oc_openings)
                        _draw_opening_label(wr, winb.get("eid", ""))

                # 9. Fault Markers (only vivid color #C0392B)
                red = _BIM_PALETTE["fault"]
                for idx_f, (fr, bobj) in enumerate(story_faults):
                    if not _in_v(bobj):
                        continue
                    r = _tx(bobj, 0.0)
                    hl = fitz.Rect(r.x0 - 6, r.y0 - 6, r.x1 + 6, r.y1 + 6)
                    page.draw_rect(hl, color=red, width=2.2, fill=None, oc=oc_faults)
                    dy_off = -26.0 - (idx_f % 3) * 18.0
                    lx = min(plan_rect.x1 - 95.0, max(plan_rect.x0 + 4.0, hl.x0 + 14.0))
                    ly = max(plan_rect.y0 + 16.0, hl.y0 + dy_off)
                    if ly > hl.y0 - 10.0 and ly < hl.y1 + 10.0:
                        ly = min(plan_rect.y1 - 16.0, hl.y1 + 22.0)
                    page.draw_line(fitz.Point((hl.x0 + hl.x1) / 2.0, hl.y0), fitz.Point(lx + 18.0, ly + 8.0), color=red, width=1.3, oc=oc_faults)
                    tag = f"{fr['issue_code'] or 'ISS'}: {bobj.get('eid') or ''}".strip(": ")
                    tr = fitz.Rect(lx, ly - 7.0, lx + max(64.0, len(tag) * 5.4 + 10.0), ly + 8.0)
                    page.draw_rect(tr, color=None, fill=red, width=0, oc=oc_faults)
                    page.insert_text((tr.x0 + 4.0, tr.y1 - 3.5), tag, fontsize=8.0, fontname="helv", color=(1.0, 1.0, 1.0), oc=oc_faults)

                # Scale bar inside bottom-left of plan frame
                bar_m = 10.0 if span_x >= 25.0 else 2.0
                bar_px = bar_m * scale
                bx = plan_rect.x0 + 14.0
                by = plan_rect.y1 - 12.0
                page.draw_line(fitz.Point(bx, by), fitz.Point(bx + bar_px, by), color=_BIM_PALETTE["label"], width=1.2)
                page.draw_line(fitz.Point(bx, by - 3.5), fitz.Point(bx, by + 3.5), color=_BIM_PALETTE["label"], width=1.0)
                page.draw_line(fitz.Point(bx + bar_px, by - 3.5), fitz.Point(bx + bar_px, by + 3.5), color=_BIM_PALETTE["label"], width=1.0)
                page.insert_text((bx + bar_px + 6, by + 3), f"{int(bar_m)} m", fontsize=8.0, fontname="helv", color=_BIM_PALETTE["label"])

            detail_targets: list[tuple[dict[str, Any], sqlite3.Row, dict[str, Any]]] = []
            no_box_count = sum(
                1 for fr in flagged_rows
                if not fr["bbox_json"] or "xMin" not in str(fr["bbox_json"])
            )
            for sp in story_plans:
                sname = str(sp.get("name") or "STORY")
                walls = sp.get("walls") or []
                doors = sp.get("doors") or []
                core = walls or (sp.get("slabs") or []) or doors
                if not core:
                    continue
                if sp.get("bounds") and len(sp["bounds"]) == 4:
                    vb = tuple(float(x) for x in sp["bounds"])
                else:
                    vb = _dense_cluster(core, doors or walls)

                story_faults: list[tuple[sqlite3.Row, dict[str, Any]]] = []
                for fr in flagged_rows:
                    bobj = None
                    braw = fr["bbox_json"]
                    if braw:
                        try:
                            parsed_b = json.loads(braw)
                            if isinstance(parsed_b, dict) and "xMin" in parsed_b:
                                bobj = parsed_b
                        except Exception:
                            pass
                    # Fallback: extract Story and (X, Y) coordinates from location_label if bbox_json is absent
                    if bobj is None and fr["location_label"]:
                        loc_txt = str(fr["location_label"])
                        m_st = re.search(r"Story:\s*([^·]+)", loc_txt)
                        m_xy = re.search(r"\((-?\d+(?:\.\d+)?)m,\s*(-?\d+(?:\.\d+)?)m\)", loc_txt)
                        if m_xy:
                            cx_f, cy_f = float(m_xy.group(1)), float(m_xy.group(2))
                            st_f = m_st.group(1).strip() if m_st else sname
                            eid_f = loc_txt.split("·")[0].strip() if "·" in loc_txt else ""
                            bobj = {"xMin": cx_f - 0.6, "xMax": cx_f + 0.6, "yMin": cy_f - 0.6, "yMax": cy_f + 0.6, "story": st_f, "eid": eid_f}
                    if bobj is None:
                        continue
                    fstory = str(bobj.get("story") or "").strip().lower()
                    if fstory and fstory != sname.lower():
                        continue
                    story_faults.append((fr, bobj))
                    detail_targets.append((sp, fr, bobj))

                page = doc.new_page(width=1191.0, height=842.0)  # A3 landscape
                page.insert_text((32, 30), f"Shilp Sahi BIM Plan — {sname} (El. {sp.get('level', 0)} m)", fontsize=14, fontname="helv", color=(0.06, 0.09, 0.16))
                page.insert_text((32, 46), f"Project: {run_row['project_name']} | Run: {run_id} | Extent: {round(vb[1]-vb[0], 1)}m x {round(vb[3]-vb[2], 1)}m | Findings: {len(flagged_rows)} total, {len(story_faults)} on this story, {no_box_count} without element_box", fontsize=8.5, fontname="helv", color=(0.35, 0.42, 0.52))

                # Single horizontal legend strip using _BIM_PALETTE (only non-zero layers)
                legend_candidates = [
                    ("Walls", len(walls), _BIM_PALETTE["wall"]),
                    ("Curtain Walls", len(sp.get("curtain_walls") or []), _BIM_PALETTE["curtain_wall"]),
                    ("Columns", len(sp.get("columns") or []), _BIM_PALETTE["column"]),
                    ("Stairs", len(sp.get("stairs") or []), _BIM_PALETTE["stair"]),
                    ("Morphs", len(sp.get("morphs") or []), _BIM_PALETTE["stair"]),
                    ("Railings", len(sp.get("railings") or []), _BIM_PALETTE["railing"]),
                    ("Doors", len(doors), _BIM_PALETTE["door"]),
                    ("Windows", len(sp.get("windows") or []), _BIM_PALETTE["window"]),
                    ("Faults", len(story_faults), _BIM_PALETTE["fault"]),
                ]
                lx_cursor = 32.0
                for lname, lcnt, lcol in legend_candidates:
                    if lcnt <= 0:
                        continue
                    page.draw_rect(fitz.Rect(lx_cursor, 57, lx_cursor + 11, 66), color=None, fill=lcol, width=0)
                    ltxt = f"{lname} ({lcnt})"
                    page.insert_text((lx_cursor + 15, 65), ltxt, fontsize=8.0, fontname="helv", color=_BIM_PALETTE["label"])
                    lx_cursor += max(72.0, len(ltxt) * 4.7 + 26.0)

                # North arrow in empty top-right header band (never overlaps top wall)
                nx, ny = 1142.0, 44.0
                page.draw_line(fitz.Point(nx, ny + 10), fitz.Point(nx, ny - 10), color=_BIM_PALETTE["label"], width=1.5)
                page.draw_line(fitz.Point(nx, ny - 10), fitz.Point(nx - 4.0, ny - 3), color=_BIM_PALETTE["label"], width=1.5)
                page.draw_line(fitz.Point(nx, ny - 10), fitz.Point(nx + 4.0, ny - 3), color=_BIM_PALETTE["label"], width=1.5)
                page.insert_text((nx - 3.5, ny - 13), "N", fontsize=8.5, fontname="helv", color=_BIM_PALETTE["label"])

                # Full-width plan frame sized proportionally to building aspect ratio, soft frame #D9D9D6
                plan_w = 1127.0
                span_x = max(1.0, vb[1] - vb[0])
                span_y = max(1.0, vb[3] - vb[2])
                target_h = min(450.0, max(240.0, plan_w * (span_y / span_x) + 52.0))
                plan_rect = fitz.Rect(32.0, 76.0, 32.0 + plan_w, 76.0 + target_h)
                page.draw_rect(plan_rect, color=_BIM_PALETTE["frame"], fill=None, width=0.5)
                _draw_story_viewport(page, sp, vb, plan_rect, story_faults, label_openings=False)

                # Full-width Issue Summary Table below the plan (localized + project-wide findings)
                ty = plan_rect.y1 + 18.0
                table_rows = list(story_faults)
                if not table_rows and flagged_rows:
                    table_rows = [(fr, {}) for fr in flagged_rows]
                    hdr_txt = f"PROJECT-WIDE / MODEL FINDINGS ({len(table_rows)} flagged)"
                else:
                    hdr_txt = f"ISSUES ON {sname} — {len(story_faults)} localized | {no_box_count} project-wide"
                page.insert_text((32, ty), hdr_txt, fontsize=10, fontname="helv", color=(0.06, 0.09, 0.16))
                ty += 12.0
                if not table_rows:
                    page.insert_text((32, ty + 8), "No compliance issues flagged on this run.", fontsize=8.5, fontname="helv", color=(0.40, 0.45, 0.55))
                else:
                    for fr, bobj in table_rows[:6]:
                        if ty + 28.0 > 812.0:
                            break
                        row_r = fitz.Rect(32.0, ty, 1159.0, ty + 26.0)
                        page.draw_rect(row_r, color=(0.95, 0.78, 0.78), fill=(0.99, 0.96, 0.96), width=0.6)
                        page.insert_text((40, ty + 16), f"{fr['issue_code'] or 'ISS'}", fontsize=8.5, fontname="helv", color=_BIM_PALETTE["fault"])
                        page.insert_text((95, ty + 16), f"{str(fr['rule_title'])[:42]}", fontsize=8.2, fontname="helv", color=(0.06, 0.09, 0.16))
                        page.insert_text((380, ty + 16), f"Meas: {fr['measured_value']} {fr['unit'] or ''} | Req: {fr['required_text']}", fontsize=8.0, fontname="helv", color=(0.15, 0.20, 0.28))
                        page.insert_text((670, ty + 16), f"Loc: {str(fr['location_label'] or bobj.get('eid') or 'Project-wide')[:64]}", fontsize=7.8, fontname="helv", color=(0.35, 0.42, 0.52))
                        ty += 30.0

                page.insert_text((32, 826), "Note: Archicad JSON API provides 3D bounding boxes; slab void cutouts and door swing arcs are not exposed.", fontsize=7.5, fontname="helv", color=(0.45, 0.50, 0.58))

            # Zoomed detail pages for localized faults (+/- 8m around failing element)
            for sp, fr, bobj in detail_targets[:4]:
                cx = (bobj["xMin"] + bobj["xMax"]) / 2.0
                cy = (bobj["yMin"] + bobj["yMax"]) / 2.0
                z_bounds = (cx - 8.0, cx + 8.0, cy - 8.0, cy + 8.0)
                dpage = doc.new_page(width=1191.0, height=842.0)
                dpage.insert_text((32, 32), f"Fault Detail Zoom — {fr['issue_code'] or 'ISS'}: {fr['rule_title']}", fontsize=14, fontname="helv", color=(0.72, 0.10, 0.10))
                dpage.insert_text((32, 48), f"Story: {sp.get('name')} | Element: {fr['location_label'] or bobj.get('eid')} | Measured: {fr['measured_value']} {fr['unit'] or ''} vs Required: {fr['required_text']}", fontsize=9, fontname="helv", color=(0.20, 0.25, 0.32))
                drect = fitz.Rect(32.0, 66.0, 1159.0, 792.0)
                dpage.draw_rect(drect, color=(0.82, 0.85, 0.90), fill=None, width=0.6)
                _draw_story_viewport(dpage, sp, z_bounds, drect, [(fr, bobj)], label_openings=False)

            out_path.write_bytes(doc.tobytes())
        finally:
            doc.close()

    return out_path


def export_run_annotated_pdf(
    conn: sqlite3.Connection,
    run_id: str,
    out_dir: Path | None = None,
) -> Path:
    """Draw red outline boxes and compact ISS-XXX tags onto the working drawing PDF (or generate BIM PDF)."""
    run_row = conn.execute("SELECT * FROM check_runs WHERE run_id = ?", (run_id,)).fetchone()
    if run_row is None:
        raise KeyError(f"Check run '{run_id}' not found.")

    working_pdf = Path(run_row["working_pdf_path"] or "")
    if not working_pdf.is_file():
        if run_row["file_type"] == "archicad_bim":
            return _export_bim_annotated_pdf(conn, run_row, run_id, out_dir=out_dir)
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
