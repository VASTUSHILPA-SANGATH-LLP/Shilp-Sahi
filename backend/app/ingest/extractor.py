import re
from typing import Any
import fitz

# Sanitization patterns — stripped from all stored text, search, and exports
WATERMARK_LINE_RE = re.compile(
    r"(?:"
    r"Free Standard provided by BIS|"
    r"BSB Edge Private Limited|"
    r"Spam Spam|"
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
    r")",
    re.I,
)

# Match public IPv4 addresses (first octet >= 50; NBC clause numbers never exceed 40)
IPV4_EXPLICIT_RE = re.compile(
    r"(?<!\d)(?:25[0-5]|2[0-4]\d|1\d\d|[5-9]\d)\.(?:\d{1,3}\.){2}\d{1,3}(?!\.\d)"
)

RUNNING_HEADER_RE = re.compile(
    r"^(?:"
    r"(?:\d+\s+)?NATIONAL BUILDING CONSTRUCTION STANDARDS\s+2026(?:\s+\d+)?|"
    r"(?:\d+\s+)?PART\s+[A-F]\s+(?:INTRODUCTION|BUILDING MATERIALS|STRUCTURAL DESIGN|BUILDING SERVICES|PLUMBING SERVICES|FIRE AND LIFE SAFETY).*?\s*(?:\d+)?|"
    r"VOLUME\s+[12]|"
    r"\([ivxlcdm]{1,7}\)|"
    r"\d{1,4}"
    r")\s*$",
    re.I,
)

EMAIL_OR_IP_INLINE_RE = re.compile(
    r"(?:[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|"
    r"(?<!\d)(?:25[0-5]|2[0-4]\d|1\d\d|[5-9]\d)\.(?:\d{1,3}\.){2}\d{1,3}(?!\.\d))"
)

# Strict BIS caption patterns (reject prose sentences like "Figure 1 gives..." or "Table 4 shows...")
TABLE_CAPTION_RE = re.compile(
    r"^(?:TABLE|Table)\s+\d+[A-Z]?(?:\s+(?!gives\b|shows\b|lists\b|is\b|are\b|shall\b|should\b|may\b|can\b|has\b|have\b)[A-Z0-9(\[].*)?$"
)
FIG_CAPTION_RE = re.compile(
    r"^(?:FIG\.?|FIGURE)\s+\d+[A-Z]?(?:\s+(?!gives\b|shows\b|illustrates\b|depicts\b|is\b|are\b|shall\b|should\b|may\b|can\b)[A-Z0-9(\[].*)?$"
)

CLAUSE_LINE_RE = re.compile(
    r"^(?P<num>(?:\d+(?:\.\d+){1,6}|[A-Z]-\d+(?:\.\d+){0,4}))(?:\s+(?P<rest>.*))?$"
)

LIST_ITEM_START_RE = re.compile(
    r"^(?:[a-hj-np-z]\)|\d+\)|[ivx]+\)|NOTE\s*[—–:-]|NOTES\b|where\b)",
    re.I,
)

LIGATURE_MAP = str.maketrans({
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb00": "ff",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
})


def sanitize_line(line: str) -> str:
    """Return empty string if line is watermark/licence/header/footer/page-num; otherwise scrub any email/IP."""
    s = re.sub(r"\s+", " ", line).strip()
    if not s:
        return ""
    if WATERMARK_LINE_RE.search(s) or IPV4_EXPLICIT_RE.search(s):
        return ""
    if RUNNING_HEADER_RE.match(s):
        return ""
    s = EMAIL_OR_IP_INLINE_RE.sub("", s).strip()
    return s


def normalize_for_fts(text: str) -> str:
    return text.translate(LIGATURE_MAP)


def _rect_intersects(a: list[float], b: list[float], pad: float = 2.0) -> bool:
    return not (
        a[2] < b[0] - pad
        or a[0] > b[2] + pad
        or a[3] < b[1] - pad
        or a[1] > b[3] + pad
    )


def _center_inside(inner: list[float], outer: list[float], pad: float = 3.0) -> bool:
    cx = (inner[0] + inner[2]) * 0.5
    cy = (inner[1] + inner[3]) * 0.5
    return (
        (outer[0] - pad) <= cx <= (outer[2] + pad)
        and (outer[1] - pad) <= cy <= (outer[3] + pad)
    )


def _overlap_ratio(inner: list[float], outer: list[float]) -> float:
    ix0 = max(inner[0], outer[0])
    iy0 = max(inner[1], outer[1])
    ix1 = min(inner[2], outer[2])
    iy1 = min(inner[3], outer[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    inter = (ix1 - ix0) * (iy1 - iy0)
    area = max(1.0, (inner[2] - inner[0]) * (inner[3] - inner[1]))
    return inter / area


def _union_bbox(a: list[float], b: list[float]) -> list[float]:
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def _cluster_bboxes(boxes: list[list[float]], margin: float = 16.0) -> list[list[float]]:
    """Merge nearby graphic bounding boxes into figure clusters."""
    if not boxes:
        return []
    clusters: list[tuple[list[float], int]] = []
    for box in boxes:
        merged = False
        for idx, (cbox, cnt) in enumerate(clusters):
            if _rect_intersects(box, cbox, pad=margin):
                clusters[idx] = (_union_bbox(cbox, box), cnt + 1)
                merged = True
                break
        if not merged:
            clusters.append((list(box), 1))

    changed = True
    while changed:
        changed = False
        new_clusters: list[tuple[list[float], int]] = []
        for cbox, cnt in clusters:
            merged = False
            for idx, (nbox, ncnt) in enumerate(new_clusters):
                if _rect_intersects(cbox, nbox, pad=margin):
                    new_clusters[idx] = (_union_bbox(nbox, cbox), ncnt + cnt)
                    merged = True
                    changed = True
                    break
            if not merged:
                new_clusters.append((cbox, cnt))
        clusters = new_clusters

    result: list[list[float]] = []
    for cbox, cnt in clusters:
        w = cbox[2] - cbox[0]
        h = cbox[3] - cbox[1]
        if cnt >= 4 and (w * h) >= 2200 and h >= 25 and w >= 25:
            result.append([round(v, 1) for v in cbox])
    return result


def _block_lines(block: dict[str, Any]) -> list[tuple[list[float], str]]:
    out: list[tuple[list[float], str]] = []
    for line in block.get("lines", []):
        txt = "".join(span.get("text", "") for span in line.get("spans", []))
        cleaned = sanitize_line(txt)
        if cleaned:
            out.append(([round(v, 1) for v in line["bbox"]], cleaned))
    return out


def _is_valid_table(
    tbl: Any,
    figure_regions: list[dict[str, Any]],
    pw: float = 595.0,
    ph: float = 842.0,
    table_captions: list[tuple[list[float], str]] | None = None,
) -> bool:
    """Validate table candidate strictly in memory (cells are NEVER stored).

    Rejects parallel stair-tread/drawing grids, figure-overlapping boxes, and full-page decorative borders.
    """
    tb = [float(v) for v in tbl.bbox]
    tw = tb[2] - tb[0]
    th = tb[3] - tb[1]
    if tw < 80 or th < 24:
        return False

    # Reject decorative full-page border frames (e.g. Part C-3B p614) unless a TABLE caption sits on/above it
    if tw > 0.72 * pw and th > 0.78 * ph:
        near_cap = any(
            _rect_intersects(cb, tb, pad=20.0) for cb, _ in (table_captions or [])
        )
        if not near_cap:
            return False

    # 1. Figure wins if > 50% of table bbox overlaps a figure bbox
    for fr in figure_regions:
        if _overlap_ratio(tb, fr["bbox"]) > 0.50:
            return False

    # 2. Must have >= 2 rows and >= 2 populated columns (ignoring PyMuPDF all-empty split columns)
    try:
        rows = tbl.extract()
    except Exception:
        return False
    if not rows or len(rows) < 2:
        return False
    raw_col_count = max((len(r) for r in rows), default=0)
    if raw_col_count < 2:
        return False

    active_cols = [
        c_idx for c_idx in range(raw_col_count)
        if any(c_idx < len(r) and r[c_idx] is not None and r[c_idx].strip() for r in rows)
    ]
    if len(active_cols) < 2:
        return False
    active_col_set = set(active_cols)

    # 3. >= 50% of actual (non-merged) cells in active columns contain text, and >= 6 words total
    actual_cells = 0
    non_empty_cells = 0
    word_count = 0
    col_populated_rows: list[list[tuple[float, float]]] = [[] for _ in range(raw_col_count)]

    tbl_rows = getattr(tbl, "rows", [])
    for r_idx, row in enumerate(rows):
        row_cells_bbox = tbl_rows[r_idx].cells if r_idx < len(tbl_rows) else []
        for c_idx, cell_val in enumerate(row):
            if c_idx not in active_col_set or cell_val is None:
                continue
            actual_cells += 1
            txt = cell_val.strip()
            if txt:
                non_empty_cells += 1
                word_count += len(txt.split())
                if c_idx < len(row_cells_bbox) and row_cells_bbox[c_idx]:
                    cb = row_cells_bbox[c_idx]
                    col_populated_rows[c_idx].append((float(cb[0]), float(cb[2])))

    if actual_cells == 0 or (non_empty_cells / actual_cells) < 0.50:
        return False
    if word_count < 6:
        return False

    # 4. Consistent column alignment: at least 2 columns each have >= 2 populated cells
    # sharing a consistent x-range (mean x-center falls inside column bounds)
    aligned_cols = 0
    for xs in col_populated_rows:
        if len(xs) < 2:
            continue
        x0_min = min(a for a, _ in xs)
        x1_max = max(b for _, b in xs)
        centers = [(a + b) * 0.5 for a, b in xs]
        avg_w = sum((b - a) for a, b in xs) / len(xs)
        if avg_w >= 8.0 and (max(centers) - min(centers)) <= max(avg_w * 0.85, (x1_max - x0_min) * 0.75):
            aligned_cols += 1

    return aligned_cols >= 2


def extract_page_chunk(args: tuple[str, list[int]]) -> list[dict[str, Any]]:
    """Worker-safe function: detect figures first, then valid tables outside figures, and clean prose."""
    pdf_path, page_nums = args
    doc = fitz.open(pdf_path)
    pages_out: list[dict[str, Any]] = []

    try:
        for pnum in page_nums:
            if pnum < 1 or pnum > doc.page_count:
                continue
            page = doc[pnum - 1]
            pw = round(float(page.rect.width), 2)
            ph = round(float(page.rect.height), 2)
            top_margin = 46.0
            bot_margin = ph - 55.0

            text_dict = page.get_text("dict")
            raw_blocks = text_dict.get("blocks", [])

            prose_blocks: list[dict[str, Any]] = []
            table_captions: list[tuple[list[float], str]] = []
            fig_captions: list[tuple[list[float], str]] = []
            has_table_keyword = False

            for b in raw_blocks:
                if b.get("type") != 0:
                    continue
                bbox = [round(v, 1) for v in b["bbox"]]
                if bbox[3] <= top_margin or bbox[1] >= bot_margin:
                    continue
                lines = _block_lines(b)
                if not lines:
                    continue
                joined = " ".join(t for _, t in lines)
                if "TABLE" in joined.upper():
                    has_table_keyword = True
                # Scan line-by-line for captions so an adjacent clause line in the same block is never swallowed
                for l_idx, (lbox, ltxt) in enumerate(lines):
                    if TABLE_CAPTION_RE.match(ltxt):
                        cap_box = list(lbox)
                        cap_parts = [ltxt]
                        for nlbox, nltxt in lines[l_idx + 1 :]:
                            if CLAUSE_LINE_RE.match(nltxt):
                                break
                            cap_box = _union_bbox(cap_box, nlbox)
                            cap_parts.append(nltxt)
                        table_captions.append(([round(v, 1) for v in cap_box], " ".join(cap_parts)[:180]))
                        break
                    if FIG_CAPTION_RE.match(ltxt):
                        cap_box = list(lbox)
                        cap_parts = [ltxt]
                        for nlbox, nltxt in lines[l_idx + 1 :]:
                            if CLAUSE_LINE_RE.match(nltxt):
                                break
                            cap_box = _union_bbox(cap_box, nlbox)
                            cap_parts.append(nltxt)
                        fig_captions.append(([round(v, 1) for v in cap_box], " ".join(cap_parts)[:180]))
                        break
                prose_blocks.append({"bbox": bbox, "lines": lines, "joined": joined})

            # Collect vector drawings, filtering out page border frames and margin lines
            drawings = page.get_drawings()
            body_draw_boxes: list[list[float]] = []
            horiz_rules: list[list[float]] = []
            vert_count = 0
            for d in drawings:
                r = d.get("rect")
                if not r:
                    continue
                db = [float(r.x0), float(r.y0), float(r.x1), float(r.y1)]
                if db[3] <= top_margin or db[1] >= bot_margin:
                    continue
                w = db[2] - db[0]
                h = db[3] - db[1]
                # Reject page border frames (>70% width & >70% height) and full-width/height border lines
                if (w > 0.70 * pw and h > 0.70 * ph) or (w > 0.76 * pw and h <= 3.0) or (h > 0.76 * ph and w <= 3.0):
                    continue
                if h <= 3.0 and w >= 45.0:
                    horiz_rules.append(db)
                elif w <= 3.0 and h >= 20.0:
                    vert_count += 1
                body_draw_boxes.append(db)

            # 1. DETECT FIGURES FIRST (image blocks + vector drawing clusters + FIG. captions)
            figure_regions: list[dict[str, Any]] = []
            for b in raw_blocks:
                if b.get("type") == 1:
                    ib = [round(float(v), 1) for v in b["bbox"]]
                    if ib[3] <= top_margin or ib[1] >= bot_margin:
                        continue
                    if (ib[2] - ib[0]) >= 24 and (ib[3] - ib[1]) >= 24:
                        figure_regions.append({"type": "figure", "bbox": ib, "caption": "", "has_img": True})

            # Cluster vector drawings that are NOT simply horizontal table rules
            # Wait: if a page has a dense graphic (like stair drawings or diagrams) vs a simple ruled table,
            # exclude pure long horizontal table-border rules if vert_count >= 2 & total draws < 60
            cluster_candidates = body_draw_boxes
            for cbox in _cluster_bboxes(cluster_candidates):
                # Do not treat a pure ruled grid that looks like a table (has TABLE caption or dense prose table) as a figure
                if (cbox[2] - cbox[0]) > 0.72 * pw and (cbox[3] - cbox[1]) > 0.72 * ph:
                    continue
                # Count how much multi-line prose sits inside cbox; if >450 chars of normal clause prose and no image/FIG caption, skip (page frame artifact)
                enclosed_chars = sum(
                    len(pb["joined"])
                    for pb in prose_blocks
                    if _center_inside(pb["bbox"], cbox, pad=1.0) and len(pb["joined"]) > 45
                )
                near_fig_cap = any(_rect_intersects(cb, cbox, pad=55.0) for cb, _ in fig_captions)
                overlaps_img = any(_rect_intersects(fr["bbox"], cbox, pad=16.0) for fr in figure_regions if fr.get("has_img"))
                overlaps_tbl_cap = any(_rect_intersects(cb, cbox, pad=25.0) for cb, _ in table_captions)
                if overlaps_tbl_cap and not near_fig_cap and not overlaps_img:
                    continue
                if enclosed_chars > 450 and not near_fig_cap and not overlaps_img:
                    continue
                # Also skip small pure 2-line / 4-line table grids that contain dense table cells when no FIG caption or image exists
                if not near_fig_cap and not overlaps_img and len(body_draw_boxes) < 45 and enclosed_chars > 90:
                    continue

                merged = False
                for fr in figure_regions:
                    if _rect_intersects(cbox, fr["bbox"], pad=16.0):
                        fr["bbox"] = [round(v, 1) for v in _union_bbox(fr["bbox"], cbox)]
                        merged = True
                        break
                if not merged:
                    figure_regions.append({"type": "figure", "bbox": cbox, "caption": "", "has_img": False})

            # Attach FIG. captions to nearest figure bbox above/overlapping, or anchor a compact figure box
            for cap_bbox, cap_text in fig_captions:
                best_idx = -1
                best_dist = 9999.0
                for idx, fr in enumerate(figure_regions):
                    fb = fr["bbox"]
                    if _rect_intersects(cap_bbox, fb, pad=18.0):
                        best_idx = idx
                        best_dist = 0.0
                        break
                    dist = cap_bbox[1] - fb[3]
                    if -10 <= dist <= 75 and dist < best_dist:
                        best_idx = idx
                        best_dist = dist
                if best_idx >= 0:
                    fr = figure_regions[best_idx]
                    fr["bbox"] = [round(v, 1) for v in _union_bbox(fr["bbox"], cap_bbox)]
                    fr["caption"] = fr["caption"] or cap_text
                else:
                    fbox = list(cap_bbox)
                    for pb in prose_blocks:
                        pb_box = pb["bbox"]
                        if (cap_bbox[1] - 180) <= pb_box[1] <= cap_bbox[3] and len(pb["joined"]) <= 75:
                            if not CLAUSE_LINE_RE.match(pb["joined"]):
                                fbox = _union_bbox(fbox, pb_box)
                    figure_regions.append({
                        "type": "figure",
                        "bbox": [round(v, 1) for v in fbox],
                        "caption": cap_text,
                    })

            # 2. DETECT TABLES OUTSIDE FIGURE REGIONS (strict 5-point validation)
            non_fig_horiz = [
                hr for hr in horiz_rules
                if not any(_overlap_ratio(hr, fr["bbox"]) > 0.50 for fr in figure_regions)
            ]
            has_grid_lines = (len(non_fig_horiz) >= 2 and vert_count >= 2) or len(non_fig_horiz) >= 2
            table_regions: list[dict[str, Any]] = []

            if has_grid_lines or has_table_keyword or table_captions:
                candidates = []
                try:
                    finder = page.find_tables()
                    candidates = finder.tables if finder else []
                except Exception:
                    candidates = []

                for tbl in candidates:
                    if _is_valid_table(tbl, figure_regions, pw=pw, ph=ph, table_captions=table_captions):
                        tb = [round(float(v), 1) for v in tbl.bbox]
                        table_regions.append({"type": "table", "bbox": tb, "caption": ""})

                # Fallback for BIS horizontal-rule tables without vertical grid lines (e.g. p2765)
                if not table_regions and len([hr for hr in non_fig_horiz if (hr[2] - hr[0]) >= 100]) >= 2:
                    try:
                        finder2 = page.find_tables(horizontal_strategy="lines", vertical_strategy="text")
                        for tbl in (finder2.tables if finder2 else []):
                            if _is_valid_table(tbl, figure_regions, pw=pw, ph=ph, table_captions=table_captions):
                                tb = [round(float(v), 1) for v in tbl.bbox]
                                # Snap horizontal edges to enclosing horizontal rules so edge cells aren't clipped
                                enc_rules = [
                                    hr for hr in non_fig_horiz
                                    if (tb[1] - 6) <= hr[1] <= (tb[3] + 6) and _rect_intersects(hr, tb, pad=45.0)
                                ]
                                if enc_rules:
                                    tb[0] = round(min(tb[0], min(r[0] for r in enc_rules)), 1)
                                    tb[2] = round(max(tb[2], max(r[2] for r in enc_rules)), 1)
                                table_regions.append({"type": "table", "bbox": tb, "caption": ""})
                    except Exception:
                        pass

            # Attach TABLE captions to matching valid table bbox or create borderless region when TABLE caption has tabular content
            for cap_bbox, cap_text in table_captions:
                matched = False
                for reg in table_regions:
                    rb = reg["bbox"]
                    if _rect_intersects(cap_bbox, rb, pad=6.0) or (
                        0 <= (rb[1] - cap_bbox[3]) <= 32 and cap_bbox[2] >= rb[0] and cap_bbox[0] <= rb[2]
                    ):
                        reg["bbox"] = [round(v, 1) for v in _union_bbox(rb, cap_bbox)]
                        reg["caption"] = reg["caption"] or cap_text
                        matched = True
                        break
                if not matched and not any(_overlap_ratio(cap_bbox, fr["bbox"]) > 0.50 for fr in figure_regions):
                    region_box = list(cap_bbox)
                    for pb in prose_blocks:
                        pb_box = pb["bbox"]
                        if pb_box[1] >= cap_bbox[1] and (pb_box[1] - region_box[3]) <= 28:
                            if CLAUSE_LINE_RE.match(pb["joined"]) and len(pb["joined"]) > 20:
                                break
                            if len(pb["joined"]) > 130 and pb["joined"].endswith("."):
                                break
                            region_box = _union_bbox(region_box, pb_box)
                    if (region_box[3] - region_box[1]) > (cap_bbox[3] - cap_bbox[1]) + 10:
                        table_regions.append({
                            "type": "table",
                            "bbox": [round(v, 1) for v in region_box],
                            "caption": cap_text,
                        })

            # Strip temporary key has_img
            for fr in figure_regions:
                fr.pop("has_img", None)

            all_regions = table_regions + figure_regions

            # 3. Exclude ALL text inside table or figure bboxes (plus captions) from clause prose
            clean_blocks: list[dict[str, Any]] = []
            for pb in prose_blocks:
                pb_box = pb["bbox"]
                if TABLE_CAPTION_RE.match(pb["joined"]) or FIG_CAPTION_RE.match(pb["joined"]):
                    continue
                if any(_center_inside(pb_box, reg["bbox"], pad=3.0) or _overlap_ratio(pb_box, reg["bbox"]) >= 0.35 for reg in all_regions):
                    continue
                kept_lines: list[tuple[list[float], str]] = []
                for lbox, ltxt in pb["lines"]:
                    if TABLE_CAPTION_RE.match(ltxt) or FIG_CAPTION_RE.match(ltxt):
                        continue
                    if any(_center_inside(lbox, reg["bbox"], pad=3.0) for reg in all_regions):
                        continue
                    kept_lines.append((lbox, ltxt))
                if kept_lines:
                    clean_blocks.append({"bbox": pb_box, "lines": kept_lines})

            page_plain_text = "\n".join(
                " ".join(t for _, t in blk["lines"])
                for blk in clean_blocks
            )

            pages_out.append({
                "page_num": pnum,
                "page_width": pw,
                "page_height": ph,
                "clean_blocks": clean_blocks,
                "regions": all_regions,
                "text": page_plain_text,
                "char_count": len(page_plain_text),
                "has_images": 1 if any(b.get("type") == 1 for b in raw_blocks) else 0,
                "has_tables": 1 if table_regions else 0,
                "has_figures": 1 if figure_regions else 0,
                "needs_visual_review": 1 if (table_regions or figure_regions) else 0,
            })
    finally:
        doc.close()
    return pages_out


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


def _unwrap_block_paragraphs(lines: list[tuple[list[float], str]]) -> list[str]:
    """Join wrapped PDF lines within a block into clean prose paragraphs while keeping list items separate."""
    paragraphs: list[str] = []
    buf: list[str] = []
    for _, txt in lines:
        if LIST_ITEM_START_RE.match(txt) and buf:
            paragraphs.append(" ".join(buf))
            buf = [txt]
        else:
            buf.append(txt)
    if buf:
        paragraphs.append(" ".join(buf))
    return paragraphs


def parse_clauses_and_regions(
    extracted_pages: list[dict[str, Any]],
    page_meta: dict[int, tuple[str, str, str, str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Parse numbered clauses with wrapped prose, per-page bboxes, parse_notes, and link table/figure regions."""
    clauses: list[dict[str, Any]] = []
    linked_regions: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def flush():
        nonlocal current
        if current and (current["heading"] or current["paragraphs"]):
            body = "\n\n".join(current["paragraphs"]).strip()
            if len(body) >= 12 or current["heading"] or current["has_table"] or current["has_figure"]:
                bboxes_list = [
                    {
                        "page_num": p,
                        "page_width": info["pw"],
                        "page_height": info["ph"],
                        "bbox": [round(v, 1) for v in info["bbox"]],
                    }
                    for p, info in sorted(current["page_bboxes"].items())
                ]
                clauses.append({
                    "clause_no": current["clause_no"],
                    "heading": current["heading"][:240],
                    "text": body,
                    "page_num": current["page_num"],
                    "volume": current["volume"],
                    "part": current["part"],
                    "section": current["section"],
                    "section_path": current["section_path"],
                    "bboxes": bboxes_list,
                    "has_table": 1 if current["has_table"] else 0,
                    "has_figure": 1 if current["has_figure"] else 0,
                    "parse_notes": "; ".join(current["parse_notes"]),
                    "region_refs": current["region_refs"],
                })
        current = None

    def add_bbox(pnum: int, pw: float, ph: float, box: list[float]):
        if current is None:
            return
        if pnum not in current["page_bboxes"]:
            current["page_bboxes"][pnum] = {"pw": pw, "ph": ph, "bbox": list(box)}
            if pnum > current["page_num"]:
                note = f"Continuation merged from page {pnum}"
                if note not in current["parse_notes"]:
                    current["parse_notes"].append(note)
        else:
            current["page_bboxes"][pnum]["bbox"] = _union_bbox(
                current["page_bboxes"][pnum]["bbox"], box
            )

    for page_data in sorted(extracted_pages, key=lambda x: x["page_num"]):
        pnum = page_data["page_num"]
        pw = page_data["page_width"]
        ph = page_data["page_height"]
        vol, part, sec, sec_path = page_meta.get(pnum, ("", "", "", ""))

        events: list[tuple[float, int, str, Any]] = []
        for blk in page_data["clean_blocks"]:
            events.append((blk["bbox"][1], 0, "block", blk))
        for reg in page_data["regions"]:
            events.append((reg["bbox"][1], 1, "region", reg))
        events.sort(key=lambda e: (e[0], e[1]))

        for _, _, kind, payload in events:
            if kind == "region":
                reg = payload
                reg_rec = {
                    "page_num": pnum,
                    "page_width": pw,
                    "page_height": ph,
                    "region_type": reg["type"],
                    "bbox": reg["bbox"],
                    "caption": reg.get("caption", ""),
                    "clause_no": current["clause_no"] if current else "",
                    "clause_index": None,
                }
                if current is not None:
                    if reg["type"] == "table":
                        current["has_table"] = True
                        placeholder = "[Table: see page image]"
                    else:
                        current["has_figure"] = True
                        placeholder = "[Figure: see page image]"
                    if not current["paragraphs"] or current["paragraphs"][-1] != placeholder:
                        current["paragraphs"].append(placeholder)
                    current["region_refs"].append(len(linked_regions))
                linked_regions.append(reg_rec)
                continue

            blk = payload
            blk_lines = blk["lines"]
            pending_lines: list[tuple[list[float], str]] = []

            def flush_pending():
                if not pending_lines or current is None:
                    return
                paras = _unwrap_block_paragraphs(pending_lines)
                for ptxt in paras:
                    if not current["heading"] and not current["paragraphs"] and len(ptxt) <= 100 and not ptxt.endswith("."):
                        current["heading"] = ptxt
                    else:
                        current["paragraphs"].append(ptxt)
                for lb, _ in pending_lines:
                    add_bbox(pnum, pw, ph, lb)
                pending_lines.clear()

            for lbox, ltxt in blk_lines:
                m = CLAUSE_LINE_RE.match(ltxt)
                if m:
                    cno = m.group("num")
                    rest = (m.group("rest") or "").strip()
                    first_seg = cno.split(".")[0].lstrip("A-Z-")
                    looks_like_unit = bool(re.match(r"^(m|mm|cm|m2|m3|kg|kN|Pa|lux|dB|%|min|hr)\b", rest, re.I))
                    is_valid_clause_num = (
                        not looks_like_unit
                        and len(cno) <= 16
                        and (first_seg.isdigit() and int(first_seg) <= 40)
                        and not (cno.count(".") == 1 and rest == "" and len(cno) <= 5)
                    )
                    if is_valid_clause_num and (rest or cno.count(".") >= 2):
                        flush_pending()
                        flush()
                        is_heading = bool(rest) and len(rest) <= 100 and not rest.endswith((".", ";", ":"))
                        current = {
                            "clause_no": cno,
                            "heading": rest if is_heading else "",
                            "paragraphs": [] if is_heading else ([rest] if rest else []),
                            "page_num": pnum,
                            "volume": vol,
                            "part": part,
                            "section": sec,
                            "section_path": sec_path,
                            "page_bboxes": {pnum: {"pw": pw, "ph": ph, "bbox": list(lbox)}},
                            "has_table": False,
                            "has_figure": False,
                            "parse_notes": [],
                            "region_refs": [],
                        }
                        continue
                pending_lines.append((lbox, ltxt))

            flush_pending()

    flush()

    for idx, cl in enumerate(clauses):
        for r_idx in cl["region_refs"]:
            linked_regions[r_idx]["clause_index"] = idx
            linked_regions[r_idx]["clause_no"] = cl["clause_no"]

    return clauses, linked_regions
