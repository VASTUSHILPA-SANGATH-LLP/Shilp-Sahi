import re
from typing import Any
import fitz

# Target page ranges for structured table extraction (1-based inclusive)
TARGET_TABLE_RANGES: list[tuple[int, int]] = [
    (46, 54),       # Part A Introduction
    (1525, 1640),   # Part D Sec 1 Lighting & Natural Ventilation
    (2203, 2458),   # Part D Sec 5 Lifts, Escalators, Moving Walks & Parking
    (2505, 2568),   # Part E Sec 1 Water Supply
    (2569, 2682),   # Part E Sec 2 Drainage & Sanitation
    (2683, 2704),   # Part E Sec 3 Solid Waste Management
    (2731, 2974),   # Part F Fire and Life Safety
]

WATERMARK_PATTERNS = [
    re.compile(r"Free Standard provided by BIS via BSB Edge Private Limited.*", re.I),
    re.compile(r"ahmedabad\(spam\.zzz1202@gmail\.com\).*", re.I),
    re.compile(r"^NATIONAL BUILDING CONSTRUCTION STANDARDS 2026\s*$", re.I),
    re.compile(r"^PART [A-F]\s+.*$", re.I),
]

CLAUSE_LINE_RE = re.compile(
    r"^(?P<num>(?:\d+(?:\.\d+){1,6}|[A-Z]-\d+(?:\.\d+){0,4}))(?:\s+(?P<rest>.*))?$"
)

LIGATURE_MAP = str.maketrans({
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb00": "ff",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
})


def clean_page_text(raw_text: str) -> str:
    """Strip recurring BIS watermark lines and normalize whitespace while preserving UTF-8 symbols."""
    lines: list[str] = []
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if any(pat.match(stripped) for pat in WATERMARK_PATTERNS):
            continue
        lines.append(stripped)
    return "\n".join(lines)


def normalize_for_fts(text: str) -> str:
    return text.translate(LIGATURE_MAP)


def is_target_table_page(page_num: int) -> bool:
    return any(start <= page_num <= end for start, end in TARGET_TABLE_RANGES)


def extract_text_chunk(args: tuple[str, list[int]]) -> list[tuple[int, str, int, int]]:
    """Worker-safe top-level function: extract cleaned text and image flag for a batch of 1-based page numbers."""
    pdf_path, page_nums = args
    doc = fitz.open(pdf_path)
    results: list[tuple[int, str, int, int]] = []
    try:
        for pnum in page_nums:
            if pnum < 1 or pnum > doc.page_count:
                continue
            page = doc[pnum - 1]
            raw = page.get_text("text")
            cleaned = clean_page_text(raw)
            has_images = 1 if page.get_images(full=False) else 0
            results.append((pnum, cleaned, len(cleaned), has_images))
    finally:
        doc.close()
    return results


def extract_tables_chunk(
    args: tuple[str, list[int]]
) -> list[tuple[int, list[list[list[str]]], bool]]:
    """Worker-safe top-level function: detect and extract table cell grids on target pages."""
    pdf_path, page_nums = args
    doc = fitz.open(pdf_path)
    results: list[tuple[int, list[list[list[str]]], bool]] = []
    try:
        for pnum in page_nums:
            if pnum < 1 or pnum > doc.page_count:
                continue
            page = doc[pnum - 1]
            has_images = bool(page.get_images(full=False))
            text_len = len(page.get_text("text").strip())
            extracted_tables: list[list[list[str]]] = []
            needs_review = False
            try:
                finder = page.find_tables()
                tables = finder.tables if finder else []
                for tbl in tables:
                    rows = tbl.extract()
                    if not rows:
                        continue
                    cleaned_rows = [
                        [(cell or "").replace("\n", " ").strip() for cell in row]
                        for row in rows
                    ]
                    # Keep tables with at least 2 rows and 2 columns
                    if len(cleaned_rows) >= 2 and max(len(r) for r in cleaned_rows) >= 2:
                        extracted_tables.append(cleaned_rows)
            except Exception:
                needs_review = True

            if has_images and not extracted_tables and text_len < 1500:
                needs_review = True

            results.append((pnum, extracted_tables, needs_review))
    finally:
        doc.close()
    return results


def build_toc_sections(doc_toc: list[list[Any]], page_count: int) -> list[dict[str, Any]]:
    """Convert PyMuPDF TOC tuples into flat section records with volume/part/section hierarchy and page ranges."""
    entries: list[dict[str, Any]] = []
    for idx, item in enumerate(doc_toc):
        level = int(item[0])
        title = re.sub(r"\s+", " ", str(item[1])).strip()
        page = int(item[2])
        if page < 1:
            continue
        entries.append({
            "toc_id": idx,
            "level": level,
            "title": title,
            "start_page": page,
            "end_page": page_count,
        })

    for i, entry in enumerate(entries):
        end_p = page_count
        for j in range(i + 1, len(entries)):
            if entries[j]["level"] <= entry["level"]:
                end_p = max(entry["start_page"], entries[j]["start_page"] - 1)
                break
        entry["end_page"] = end_p

    # Assign volume / part / section ancestry
    current_vol = ""
    current_part = ""
    current_sec = ""
    for entry in entries:
        t = entry["title"]
        lvl = entry["level"]
        if lvl == 1 and "VOLUME" in t.upper():
            current_vol = t
            current_part = ""
            current_sec = ""
        elif lvl == 2:
            if "PART " in t.upper():
                part_match = re.match(r"^(PART\s+[A-Z](?:\s+[A-Z&,\s]+?)?)(?:\s+SECTION\s+|$)", t, re.I)
                current_part = part_match.group(1).strip() if part_match else t
            if "SECTION " in t.upper():
                sec_match = re.search(r"(SECTION\s+\d+[A-Z]?\s+.*)$", t, re.I)
                current_sec = sec_match.group(1).strip() if sec_match else ""
            elif "PART F" in t.upper():
                current_part = "PART F FIRE AND LIFE SAFETY"
                current_sec = "PART F"
            elif "PART A" in t.upper():
                current_part = "PART A INTRODUCTION"
                current_sec = "PART A"
            elif "PART B" in t.upper():
                current_part = "PART B BUILDING MATERIALS"
                current_sec = "PART B"
            else:
                current_sec = ""
        entry["volume"] = current_vol
        entry["part"] = current_part
        entry["section"] = current_sec
    return entries


def build_page_metadata_map(
    sections: list[dict[str, Any]], page_count: int
) -> dict[int, tuple[str, str, str, str]]:
    """Map each 1-based page number to (volume, part, section, deepest_section_path)."""
    page_map: dict[int, tuple[str, str, str, str]] = {}
    level2 = [s for s in sections if s["level"] <= 2]
    deeper = [s for s in sections if s["level"] >= 3]

    # Sort level2 so later/more-specific entries overwrite broader volume entries
    for p in range(1, page_count + 1):
        vol, part, sec = "", "", ""
        for s in level2:
            if s["start_page"] <= p <= s["end_page"]:
                if s["volume"]:
                    vol = s["volume"]
                if s["part"]:
                    part = s["part"]
                if s["section"]:
                    sec = s["section"]
        heading_ctx = ""
        for s in deeper:
            if s["start_page"] <= p <= s["end_page"] and not s["title"].upper().startswith(("TABLE ", "FIG.")):
                heading_ctx = s["title"]
        path_parts = [x for x in [part, sec if sec and sec != part else "", heading_ctx] if x]
        page_map[p] = (vol, part, sec, " > ".join(path_parts))
    return page_map


def parse_clauses_from_pages(
    pages: list[tuple[int, str, int, int]],
    page_meta: dict[int, tuple[str, str, str, str]],
) -> list[dict[str, Any]]:
    """Parse numbered clauses (e.g. 4.2.1, 4.4.2.4.3, A-2.1) across ordered pages."""
    clauses: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def flush():
        nonlocal current
        if current and (current["heading"] or current["lines"]):
            body = "\n".join(current["lines"]).strip()
            if len(body) >= 12 or current["heading"]:
                clauses.append({
                    "clause_no": current["clause_no"],
                    "heading": current["heading"][:240],
                    "text": body,
                    "page_num": current["page_num"],
                    "volume": current["volume"],
                    "part": current["part"],
                    "section": current["section"],
                    "section_path": current["section_path"],
                })
        current = None

    for pnum, text, _, _ in sorted(pages, key=lambda x: x[0]):
        vol, part, sec, sec_path = page_meta.get(pnum, ("", "", "", ""))
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            m = CLAUSE_LINE_RE.match(stripped)
            if m:
                cno = m.group("num")
                rest = (m.group("rest") or "").strip()
                # Filter out decimal measurements or plain small table numbers (e.g. "12.5" alone or "1.50 m")
                first_seg = cno.split(".")[0].lstrip("A-Z-")
                looks_like_unit = bool(re.match(r"^(m|mm|cm|m2|m3|kg|kN|Pa|lux|dB|%|min|hr)\b", rest, re.I))
                is_valid_clause_num = (
                    not looks_like_unit
                    and len(cno) <= 16
                    and (first_seg.isdigit() and int(first_seg) <= 40)
                    and not (cno.count(".") == 1 and rest == "" and len(cno) <= 5)
                )
                if is_valid_clause_num and (rest or cno.count(".") >= 2):
                    flush()
                    # Heuristic: short title-like rest without trailing period is heading
                    is_heading = bool(rest) and len(rest) <= 100 and not rest.endswith((".", ";", ":"))
                    current = {
                        "clause_no": cno,
                        "heading": rest if is_heading else "",
                        "lines": [] if is_heading else ([rest] if rest else []),
                        "page_num": pnum,
                        "volume": vol,
                        "part": part,
                        "section": sec,
                        "section_path": sec_path,
                    }
                    continue

            if current is not None:
                # If heading was empty and first body line is short title, capture heading
                if not current["heading"] and not current["lines"] and len(stripped) <= 100 and not stripped.endswith("."):
                    current["heading"] = stripped
                else:
                    current["lines"].append(stripped)

    flush()
    return clauses
