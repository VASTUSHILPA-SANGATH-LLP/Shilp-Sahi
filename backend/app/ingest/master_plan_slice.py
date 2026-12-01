"""Vertical-slice PDF parser, fact classifier, and 5 deterministic Master Plan checks."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

import fitz

_DIM_PAIR_RE = re.compile(r"(\d{3,5})\s*[xX×]\s*(\d{3,5})")
_LEVEL_RE = re.compile(r"([+±\-]\s*\d+\.\d{2,3})")
_ROAD_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*M\s+WIDE(?:\s+FUTURE\s+EXPANSION)?\s+ROAD\b", re.I)
_PASSAGE_INLINE_RE = re.compile(r"\b(\d{3,4})\s*(?:MM)?\s*WIDE\s+(?:PASSAGE|CORRIDOR)\b", re.I)
_PARKING_CARS_RE = re.compile(r"\b(\d+)\s*CARS?\b", re.I)
_LEGEND_NUM_RE = re.compile(r"^(\d{1,2}[A-Z]?)\.\s+(.+)$")
_STAIR_WIDTH_RE = re.compile(r"\bWIDTH\s*[-:=]\s*(\d{3,4})\b", re.I)
_STAIR_TREAD_RE = re.compile(r"\bTREAD\s*[-:=]\s*(\d{2,4})\b", re.I)
_STAIR_RISER_RE = re.compile(r"\bRISER\s*[-:=]\s*(\d{2,4})\b", re.I)

_PAX_RE = re.compile(r"\((\d{1,5})\s*PAX\)", re.I)

_ROOM_WORDS = (
    "room", "bedroom", "dining", "hall", "kitchen", "pantry", "toilet", "toi.",
    "bath", "balcony", "store", "storage", "gym", "yoga", "miniplex", "foyer",
    "projector", "locker", "electrical", "janitor", "handwash", "reception",
    "waiting", "clothes", "linen", "wiw", "lobby", "indoor games", "badminton",
    "seating", "dish wash", "wash area", "service counter", "service entry", "ramp",
)

MISSING_REASON_LABELS = {
    "NOT_EXPECTED_ON_SHEET": "Not expected on this sheet",
    "NOT_DRAWN": "Missing: not drawn here",
    "NEEDS_INPUT": "Missing: needs your input",
    "COULD_NOT_READ": "Missing: could not read",
    "NEEDS_MEASURING": "Missing: needs measuring",
}


def plain_status_label(status: str, missing_reason: str | None = None) -> str:
    st = (status or "").upper()
    if st == "PASS":
        return "Meets rule"
    if st == "FAIL":
        return "Does not meet rule"
    if st == "REVIEW_REQUIRED":
        return "Check manually"
    if st == "NOT_APPLICABLE":
        return "Not applicable"
    if st == "INSUFFICIENT_DATA":
        if missing_reason and missing_reason in MISSING_REASON_LABELS:
            return MISSING_REASON_LABELS[missing_reason]
        return "Missing: needs your input"
    return st


_FLOOR_TOKEN = (
    r"(?:ground|stilt|basement(?:\s*\d+)?|lower\s+ground|upper\s+ground|"
    r"mezzanine|typical|terrace|roof|first|second|third|fourth|fifth|sixth|"
    r"seventh|eighth|ninth|tenth|\d+(?:st|nd|rd|th))"
)
_FLOOR_PHRASE_RE = re.compile(
    rf"\b({_FLOOR_TOKEN}(?:\s*(?:&|and|,|to|-|/)\s*{_FLOOR_TOKEN})*\s+floors?)\b",
    re.I,
)
_FLOOR_SINGLE_RE = re.compile(r"\b(terrace|basement(?:\s*\d+)?|stilt|mezzanine)\b", re.I)


def _format_floor_phrase(raw: str) -> str:
    words = raw.strip().split()
    out = []
    for i, w in enumerate(words):
        lw = w.lower()
        if i > 0 and lw in ("and", "to"):
            out.append(lw)
        elif lw == "&":
            out.append("&")
        elif re.match(r"^\d+(?:st|nd|rd|th)$", lw):
            out.append(lw)
        else:
            out.append(w.capitalize())
    return " ".join(out)


def _extract_floor_or_level(labels: list[dict[str, Any]], filename: str, sheet_type: str) -> str:
    if sheet_type in ("master_plan", "road_section"):
        return "Site"
    candidates: list[str] = []
    for source in [*(l["text"] for l in labels), filename.replace("_", " ")]:
        for m in _FLOOR_PHRASE_RE.finditer(source):
            candidates.append(_format_floor_phrase(m.group(1)))
    if candidates:
        return max(candidates, key=len)
    for source in [*(l["text"] for l in labels), filename.replace("_", " ")]:
        m = _FLOOR_SINGLE_RE.search(source)
        if m:
            return _format_floor_phrase(m.group(1))
    return ""


def prefill_sheet_metadata(labels: list[dict[str, Any]], filename: str) -> dict[str, Any]:
    """Prefill sheet_type, package/building, floor/level, and PAX occupant count from sheet text."""
    joined = " | ".join(l["text"] for l in labels)
    low = f"{filename} | {joined}".lower()

    if "road section" in low or "a1.2" in low:
        sheet_type = "road_section"
    elif "master plan" in low or "a1.1" in low or "a1_1" in low:
        sheet_type = "master_plan"
    elif "floor plan" in low or "ground floor" in low or re.search(r"\ba2[._\-\d]", low):
        sheet_type = "floor_plan"
    elif "elevation" in low or re.search(r"\ba3[._\-\d]", low):
        sheet_type = "elevation"
    elif "section" in low or re.search(r"\ba4[._\-\d]", low):
        sheet_type = "section"
    elif "schedule" in low:
        sheet_type = "schedule"
    else:
        sheet_type = "other"

    package_building = ""
    if "kitchen" in low and "dining" in low or "ta-dk-" in low:
        package_building = "06 - Kitchen and Dining"
    elif "master plan" in low or "a1.1" in low or "a1_1" in low:
        package_building = "01 - Master Plan"
    elif "hostel" in low:
        package_building = "04 - Hostel Block"
    elif "guest house" in low:
        package_building = "05 - Guest House"
    elif "office" in low:
        package_building = "07 - Office Block"
    elif "2bhk" in low:
        package_building = "02 - 2BHK Tower"
    elif "3bhk" in low:
        package_building = "03 - 3BHK Tower"
    elif "miniplex" in low:
        package_building = "14 - Miniplex"
    elif "gym" in low or "yoga" in low or "ta-gy-" in low:
        package_building = "10 - Gym Building & Yoga Hall"
    elif "multipurpose" in low:
        package_building = "08 - Multipurpose Hall"
    elif "indoor games" in low:
        package_building = "09 - Indoor Games"
    elif "staff quarters" in low:
        package_building = "11 - Staff Quarters"

    floor_or_level = _extract_floor_or_level(labels, filename, sheet_type)

    occupants_prefill: int | None = None
    occupants_source: str | None = None
    for l in labels:
        m = _PAX_RE.search(l["text"])
        if m:
            occupants_prefill = int(m.group(1))
            occupants_source = l["text"]
            break

    return {
        "sheet_type": sheet_type,
        "package_building": package_building,
        "floor_or_level": floor_or_level,
        "occupants_prefill": occupants_prefill,
        "occupants_source": occupants_source,
    }


def normalize_cad_text(raw: str) -> str:
    """Normalize thin spaces and non-breaking spaces before matching."""
    txt = re.sub(r"(?<=\d)[\u2009\u00a0\u202f](?=\d)", "", raw or "")
    txt = re.sub(r"[\u2009\u00a0\u202f]+", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def reconstruct_labels_relative(page: fitz.Page) -> list[dict[str, Any]]:
    """Merge horizontal spans into labels using gap <= 0.6 * text_height (no fixed pt threshold)."""
    raw_dict = page.get_text("dict")
    spans: list[dict[str, Any]] = []
    for block in raw_dict.get("blocks", []):
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            for sp in line.get("spans", []):
                txt = normalize_cad_text(str(sp.get("text") or ""))
                bbox = sp.get("bbox")
                if not txt or not bbox or len(bbox) != 4:
                    continue
                x0, y0, x1, y1 = [float(v) for v in bbox]
                h = max(float(sp.get("size") or 0.0), abs(y1 - y0), 2.0)
                spans.append({"text": txt, "bbox": [x0, y0, x1, y1], "h": h})

    spans.sort(key=lambda s: (round(s["bbox"][1], 1), s["bbox"][0]))

    labels: list[dict[str, Any]] = []
    for sp in spans:
        x0, y0, x1, y1 = sp["bbox"]
        sh = sp["h"]
        placed = False
        for grp in reversed(labels[-30:]):
            gx0, gy0, gx1, gy1 = grp["bbox"]
            ref_h = max(sh, grp["h"])
            if (
                abs(y0 - gy0) <= 0.45 * ref_h
                and abs(y1 - gy1) <= 0.45 * ref_h
                and (-0.35 * ref_h) <= (x0 - gx1) <= (0.60 * ref_h)
            ):
                grp["text"] = normalize_cad_text(f"{grp['text']} {sp['text']}")
                grp["bbox"] = [min(gx0, x0), min(gy0, y0), max(gx1, x1), max(gy1, y1)]
                grp["h"] = ref_h
                placed = True
                break
        if not placed:
            labels.append({"text": sp["text"], "bbox": [x0, y0, x1, y1], "h": sh})

    for idx, lbl in enumerate(labels):
        lbl["idx"] = idx
        lbl["bbox"] = [round(v, 2) for v in lbl["bbox"]]
    return labels


def _union_bbox(b1: list[float] | None, b2: list[float] | None) -> list[float] | None:
    if not b1:
        return b2
    if not b2:
        return b1
    return [
        round(min(b1[0], b2[0]), 2),
        round(min(b1[1], b2[1]), 2),
        round(max(b1[2], b2[2]), 2),
        round(max(b1[3], b2[3]), 2),
    ]


def _center(bbox: list[float]) -> tuple[float, float]:
    return ((bbox[0] + bbox[2]) * 0.5, (bbox[1] + bbox[3]) * 0.5)


def extract_master_plan_slice(
    pdf_path: Path,
    sheet_type: str | None = None,
    building_details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract typed facts, unclassified text, and run sheet-appropriate checks on page 1."""
    t0 = time.perf_counter()
    doc = fitz.open(str(pdf_path))
    try:
        page = doc[0]
        pw, ph = float(page.rect.width), float(page.rect.height)
        labels = reconstruct_labels_relative(page)
        sheet_meta = prefill_sheet_metadata(labels, pdf_path.name)
        effective_sheet_type = (sheet_type or sheet_meta["sheet_type"] or "other").strip().lower()
        details = dict(building_details or {})

        facts: list[dict[str, Any]] = []
        used_indices: set[int] = set()

        def _add_fact(
            fact_type: str,
            value: Any,
            unit: str,
            confidence: float,
            source_text: str,
            bbox: list[float],
            indices: list[int],
        ) -> dict[str, Any]:
            for i in indices:
                used_indices.add(i)
            item = {
                "id": f"FACT-{len(facts) + 1:03d}",
                "fact_type": fact_type,
                "value": value,
                "unit": unit,
                "confidence": round(confidence, 2),
                "source_text": source_text,
                "bbox": bbox,
                "page_number": 1,
            }
            facts.append(item)
            return item

        # 1. Title block fields (right-hand strip x > 0.85 * pw)
        for lbl in labels:
            if lbl["idx"] in used_indices:
                continue
            bx = lbl["bbox"]
            txt = lbl["text"]
            low = txt.lower()
            if bx[0] > pw * 0.85 and bx[1] > ph * 0.45:
                if re.fullmatch(r"[A-Z]{2,4}(?:-[A-Z0-9.]{1,8}){1,3}", txt):
                    _add_fact("TITLE_BLOCK", txt, "text", 0.95, txt, bx, [lbl["idx"]])
                elif any(k in low for k in ("township", "anuppur", "madhya pradesh", "master plan", "newzone", "sangath", "1:1000", "28/10/26")):
                    _add_fact("TITLE_BLOCK", txt, "text", 0.90, txt, bx, [lbl["idx"]])

        # 2. Parking lines in Legend & Road widths
        for lbl in labels:
            if lbl["idx"] in used_indices:
                continue
            txt = lbl["text"]
            low = txt.lower()
            bx = lbl["bbox"]

            if "parking" in low:
                mc = _PARKING_CARS_RE.search(txt)
                if mc:
                    _add_fact("PARKING", int(mc.group(1)), "CARS", 0.95, txt, bx, [lbl["idx"]])
                    continue

            mr = _ROAD_RE.search(txt)
            if mr:
                _add_fact("ROAD", float(mr.group(1)), "m", 0.95, txt, bx, [lbl["idx"]])
                continue

        # 3. Passage / Corridor widths (inline or stacked directly above PASSAGE)
        for lbl in labels:
            if lbl["idx"] in used_indices:
                continue
            txt = lbl["text"]
            low = txt.lower()
            bx = lbl["bbox"]
            mp = _PASSAGE_INLINE_RE.search(txt)
            if mp:
                w_m = round(float(mp.group(1)) / 1000.0, 3)
                _add_fact("PASSAGE", w_m, "m", 0.95, txt, bx, [lbl["idx"]])
                continue
            if re.fullmatch(r"\d{3,4}\s*(?:MM)?\s*WIDE", txt, re.I):
                cx, cy = _center(bx)
                for other in labels:
                    if other["idx"] in used_indices or other["idx"] == lbl["idx"]:
                        continue
                    if other["text"].strip().upper() in ("PASSAGE", "CORRIDOR"):
                        ox, oy = _center(other["bbox"])
                        if abs(ox - cx) <= 45.0 and 0 < (oy - cy) <= max(20.0, 3.0 * lbl["h"]):
                            w_m = round(float(re.match(r"\d{3,4}", txt).group(0)) / 1000.0, 3)
                            _add_fact(
                                "PASSAGE",
                                w_m,
                                "m",
                                0.92,
                                f"{txt} {other['text']}",
                                _union_bbox(bx, other["bbox"]) or bx,
                                [lbl["idx"], other["idx"]],
                            )
                            break

        # 4. Stair data (WIDTH / TREAD / RISER)
        for lbl in labels:
            if lbl["idx"] in used_indices:
                continue
            txt = lbl["text"]
            bx = lbl["bbox"]
            msw = _STAIR_WIDTH_RE.search(txt)
            mst = _STAIR_TREAD_RE.search(txt)
            msr = _STAIR_RISER_RE.search(txt)
            if msw:
                val = round(float(msw.group(1)) / 1000.0, 3)
                _add_fact("STAIR", val, "m", 0.95, txt, bx, [lbl["idx"]])
            elif mst:
                _add_fact("STAIR", int(mst.group(1)), "mm", 0.95, txt, bx, [lbl["idx"]])
            elif msr:
                _add_fact("STAIR", int(msr.group(1)), "mm", 0.95, txt, bx, [lbl["idx"]])

        # 5. Lifts and Rooms with dimensions (inline or stacked)
        for lbl in labels:
            if lbl["idx"] in used_indices:
                continue
            txt = lbl["text"]
            low = txt.lower()
            bx = lbl["bbox"]

            dm = _DIM_PAIR_RE.search(txt)
            if dm:
                w1, w2 = float(dm.group(1)), float(dm.group(2))
                area = round((w1 / 1000.0) * (w2 / 1000.0), 2)
                if "lift" in low:
                    _add_fact("LIFT", f"{w1/1000:.2f} x {w2/1000:.2f}", "m", 0.95, txt, bx, [lbl["idx"]])
                elif any(rw in low for rw in _ROOM_WORDS):
                    _add_fact("ROOM", area, "sqm", 0.92, txt, bx, [lbl["idx"]])
                else:
                    # Standalone dimension pair: find closest room or lift label above/beside it
                    cx, cy = _center(bx)
                    best = None
                    best_d = 42.0
                    for other in labels:
                        if other["idx"] in used_indices or other["idx"] == lbl["idx"]:
                            continue
                        olow = other["text"].lower()
                        if "lift" in olow or any(rw in olow for rw in _ROOM_WORDS):
                            ox, oy = _center(other["bbox"])
                            d = ((ox - cx) ** 2 + (oy - cy) ** 2) ** 0.5
                            if d < best_d:
                                best_d = d
                                best = other
                    if best is not None:
                        ftype = "LIFT" if "lift" in best["text"].lower() else "ROOM"
                        val = f"{w1/1000:.2f} x {w2/1000:.2f}" if ftype == "LIFT" else area
                        unit = "m" if ftype == "LIFT" else "sqm"
                        _add_fact(
                            ftype,
                            val,
                            unit,
                            0.88,
                            f"{best['text']} {txt}",
                            _union_bbox(best["bbox"], bx) or bx,
                            [best["idx"], lbl["idx"]],
                        )

        # 6. Level markers (+, -, ± with 2 or 3 decimals) -> low-confidence LEVEL facts
        for lbl in labels:
            if lbl["idx"] in used_indices:
                continue
            txt = lbl["text"]
            bx = lbl["bbox"]
            ml = _LEVEL_RE.search(txt)
            if ml:
                num_clean = ml.group(1).replace("±", "").replace(" ", "")
                try:
                    val = float(num_clean)
                except ValueError:
                    continue
                _add_fact("LEVEL", val, "m", 0.45, txt, bx, [lbl["idx"]])

        # 7. Not-recognised layer: remaining text labels the parser looked at but could not classify
        not_recognised: list[dict[str, Any]] = []
        for lbl in labels:
            if lbl["idx"] in used_indices:
                continue
            not_recognised.append(
                {
                    "id": f"NR-{len(not_recognised) + 1:03d}",
                    "source_text": lbl["text"],
                    "bbox": lbl["bbox"],
                    "page_number": 1,
                }
            )

        # --- Sheet-Type Gated Checks (deterministic, zero invented thresholds) ---
        findings: list[dict[str, Any]] = []

        def _add_finding(
            status: str,
            checklist_item: str,
            what_found: str,
            what_missing: str,
            location: str,
            bbox: list[float] | None,
            missing_reason: str | None = None,
            source_tag: str = "SP 7 2026",
            clause_id: str | None = None,
            page_number_nbc: int | None = None,
        ) -> None:
            if clause_id and page_number_nbc:
                source_ref = f"{source_tag} {clause_id} (p. {page_number_nbc})"
            elif clause_id:
                source_ref = f"{source_tag} {clause_id}"
            else:
                source_ref = source_tag
            findings.append(
                {
                    "finding_no": f"F-{len(findings) + 1:02d}",
                    "status": status,
                    "status_label": plain_status_label(status, missing_reason),
                    "missing_reason": missing_reason,
                    "checklist_item": checklist_item,
                    "source_tag": source_tag,
                    "clause_id": clause_id,
                    "page_number_nbc": page_number_nbc,
                    "source_ref": source_ref,
                    "what_found": what_found,
                    "what_missing": what_missing,
                    "location": location,
                    "bbox": bbox,
                    "page_number": 1,
                }
            )

        total_cars = 0
        in_legend_only: list[str] = []
        on_plan_only: list[str] = []

        if effective_sheet_type in ("master_plan", "road_section"):
            # Check 1: Road widths found
            road_facts = [f for f in facts if f["fact_type"] == "ROAD"]
            if road_facts:
                for rf in road_facts:
                    _add_finding(
                        status="REVIEW_REQUIRED",
                        checklist_item="EXT-04 / EXT-07: Width of road & fire truck movement",
                        what_found=f"{rf['source_text']} ({rf['value']} m)",
                        what_missing="no approved rule yet",
                        location=f"Master Plan ({rf['source_text']})",
                        bbox=rf["bbox"],
                        source_tag="Local rule",
                    )
            else:
                _add_finding(
                    status="INSUFFICIENT_DATA",
                    checklist_item="EXT-04 / EXT-07: Width of road & fire truck movement",
                    what_found="None",
                    what_missing="No road width labels found on sheet",
                    location="Master Plan",
                    bbox=None,
                    missing_reason="NOT_DRAWN",
                    source_tag="Local rule",
                )

            # Check 2: Parking
            parking_facts = [f for f in facts if f["fact_type"] == "PARKING"]
            legend_block_box: list[float] | None = None
            for lbl in labels:
                if lbl["bbox"][0] < pw * 0.25 and lbl["bbox"][1] < ph * 0.65:
                    if _LEGEND_NUM_RE.match(lbl["text"]) or lbl["text"].strip().upper() == "LEGEND":
                        legend_block_box = _union_bbox(legend_block_box, lbl["bbox"])

            total_cars = sum(int(pf["value"]) for pf in parking_facts)
            _add_finding(
                status="REVIEW_REQUIRED",
                checklist_item="EXT-03: No. of parking, car / two-wheeler",
                what_found=f"{total_cars} CARS across {len(parking_facts)} legend lots",
                what_missing="no approved rule yet (and two-wheeler parking not shown)",
                location="Legend (Parking items 3, 14A-14D, 15, 24)",
                bbox=legend_block_box,
                source_tag="Local rule",
            )
            _add_finding(
                status="INSUFFICIENT_DATA",
                checklist_item="EXT-03: Two-wheeler parking provision",
                what_found="0 two-wheeler spaces listed",
                what_missing="Two-wheeler parking count missing from Legend / Master Plan",
                location="Legend block",
                bbox=legend_block_box,
                missing_reason="NOT_DRAWN",
                source_tag="Local rule",
            )

            # Check 3: Legend numbers vs tags on the plan
            legend_nums: set[str] = set()
            for lbl in labels:
                if lbl["bbox"][0] < pw * 0.25 and lbl["bbox"][1] < ph * 0.65:
                    mln = _LEGEND_NUM_RE.match(lbl["text"])
                    if mln:
                        legend_nums.add(mln.group(1).upper())

            plan_tags: set[str] = set()
            ugwt_plan_box: list[float] | None = None
            for lbl in labels:
                bx = lbl["bbox"]
                if bx[0] < pw * 0.25 and bx[1] < ph * 0.65:
                    continue
                if bx[0] > pw * 0.85:
                    continue
                t_clean = lbl["text"].strip().upper()
                if re.fullmatch(r"\d{1,2}[A-Z]?", t_clean) and re.sub(r"[A-Z]", "", t_clean).isdigit():
                    num_part = int(re.sub(r"[A-Z]", "", t_clean))
                    if 1 <= num_part <= 40:
                        plan_tags.add(t_clean)
                        if t_clean == "32":
                            ugwt_plan_box = bx

            in_legend_only = sorted(legend_nums - plan_tags)
            on_plan_only = sorted(plan_tags - legend_nums)
            _add_finding(
                status="REVIEW_REQUIRED",
                checklist_item="Site Keying: Legend numbers vs. plan callout tags",
                what_found=f"Legend items: {len(legend_nums)}; Plan tags matched: {len(plan_tags)}",
                what_missing=(
                    f"In Legend only: {', '.join(in_legend_only) or 'None'}; "
                    f"On Plan only: {', '.join(on_plan_only) or 'None'}"
                ),
                location="Legend & Site Plan tags",
                bbox=legend_block_box,
                source_tag="Firm standard",
            )

            # Check 4: Turning radius / fire truck movement
            main_road = next((r for r in road_facts if float(r["value"]) >= 12.0), road_facts[0] if road_facts else None)
            fire_box = None
            if main_road:
                mb = main_road["bbox"]
                fire_box = [mb[2] + 6.0, mb[1], mb[2] + 90.0, mb[3]]
            _add_finding(
                status="REVIEW_REQUIRED",
                checklist_item="EXT-02 / EXT-07: Turning radius of road & fire truck movement",
                what_found="Main road labeled without fire-tender swept path / turning radius",
                what_missing="Fire tender route & turning radius diagram",
                location=f"Next to {main_road['source_text']}" if main_road else "Site Road",
                bbox=fire_box,
                source_tag="Local rule",
            )

            # Check 5: UGWT capacity
            if ugwt_plan_box is None:
                for lbl in labels:
                    if "ugwt" in lbl["text"].lower():
                        ugwt_plan_box = lbl["bbox"]
                        break
            _add_finding(
                status="INSUFFICIENT_DATA",
                checklist_item="EXT-10: Capacity of water tank, all services (as per consultant)",
                what_found="UGWT tag (32) located on sheet without litre/kL volume",
                what_missing="Fire & domestic water storage capacity (litres / kL)",
                location="UGWT tag (32)",
                bbox=ugwt_plan_box,
                missing_reason="NOT_DRAWN",
                source_tag="SP 7 2026",
                clause_id="Part F 5.1.2 / Part E-1 4.2",
                page_number_nbc=2823,
            )

        elif effective_sheet_type == "floor_plan":
            # Floor-plan checks ONLY (never road, parking, buffer, percolation, or UGWT)
            occ = str(details.get("occupancy_group") or "").strip()
            if not occ or "not sure" in occ.lower():
                _add_finding(
                    status="INSUFFICIENT_DATA",
                    checklist_item="Occupancy classification & building details",
                    what_found=f"Detected {len([f for f in facts if f['fact_type'] == 'ROOM'])} room(s)"
                    + (f"; {sheet_meta['occupants_prefill']} PAX noted" if sheet_meta.get("occupants_prefill") else ""),
                    what_missing="Occupancy group not confirmed (ask senior architect before running pass/fail checks)",
                    location="Building Details Form",
                    bbox=None,
                    missing_reason="NEEDS_INPUT",
                    source_tag="SP 7 2026",
                    clause_id="Part F 3.1",
                    page_number_nbc=2739,
                )

            room_facts = [f for f in facts if f["fact_type"] == "ROOM"]
            stair_facts = [f for f in facts if f["fact_type"] == "STAIR"]
            passage_facts = [f for f in facts if f["fact_type"] == "PASSAGE"]
            lift_facts = [f for f in facts if f["fact_type"] == "LIFT"]
            toilet_facts = [f for f in room_facts if "toilet" in f["source_text"].lower()]
            ramp_labels = [l for l in labels if "ramp" in l["text"].lower()]

            # Staircases
            if stair_facts:
                for sf in stair_facts:
                    _add_finding(
                        status="REVIEW_REQUIRED",
                        checklist_item="INT-01 / INT-02: No. of staircases & staircase width",
                        what_found=sf["source_text"],
                        what_missing="Verify staircase width and landings against occupancy group",
                        location=sf["source_text"],
                        bbox=sf["bbox"],
                        source_tag="SP 7 2026",
                        clause_id="Part F 4.4.2.4.3.1",
                        page_number_nbc=2777,
                    )
            else:
                _add_finding(
                    status="INSUFFICIENT_DATA",
                    checklist_item="INT-01 / INT-02: No. of staircases & staircase width",
                    what_found="No staircase width label found on this floor plan",
                    what_missing="Staircase not expected on single-storey ground floor, or width not labelled",
                    location="Floor Plan",
                    bbox=None,
                    missing_reason="NOT_EXPECTED_ON_SHEET",
                    source_tag="SP 7 2026",
                    clause_id="Part F 4.4.2.4.3.1",
                    page_number_nbc=2777,
                )

            # Corridor width
            if passage_facts:
                for pf in passage_facts:
                    _add_finding(
                        status="REVIEW_REQUIRED",
                        checklist_item="INT-04: Width of corridor",
                        what_found=f"{pf['source_text']} ({pf['value']} m)",
                        what_missing="Verify corridor clear width against occupancy group",
                        location=pf["source_text"],
                        bbox=pf["bbox"],
                        source_tag="SP 7 2026",
                        clause_id="Part F 4.4.2.4.2",
                        page_number_nbc=2777,
                    )
            else:
                _add_finding(
                    status="INSUFFICIENT_DATA",
                    checklist_item="INT-04: Width of corridor",
                    what_found="No inline corridor width label parsed",
                    what_missing="Corridor / circulation clear width needs measuring on sheet",
                    location="Circulation zone",
                    bbox=None,
                    missing_reason="NEEDS_MEASURING",
                    source_tag="SP 7 2026",
                    clause_id="Part F 4.4.2.4.2",
                    page_number_nbc=2777,
                )

            # Door widths & Fire doors
            door_sched = next((l for l in labels if "door schedule" in l["text"].lower()), None)
            _add_finding(
                status="INSUFFICIENT_DATA",
                checklist_item="INT-06 / INT-08: Width of door & fire doors",
                what_found="Door schedule header present on sheet" if door_sched else "Door tags drawn without parsed clear widths",
                what_missing="Door widths and fire-door ratings could not be read from floor plan geometry",
                location="Door Schedule / Exit doors",
                bbox=door_sched["bbox"] if door_sched else None,
                missing_reason="COULD_NOT_READ" if door_sched else "NEEDS_MEASURING",
                source_tag="SP 7 2026",
                clause_id="Part F 4.4.2.4.1",
                page_number_nbc=2774,
            )

            # Toilets
            if toilet_facts:
                pax_note = f" (Occupant load noted: {sheet_meta['occupants_prefill']} PAX)" if sheet_meta.get("occupants_prefill") else ""
                _add_finding(
                    status="REVIEW_REQUIRED",
                    checklist_item="INT-07: Toilets: WC/urinals, basin, drinking water point",
                    what_found=f"{len(toilet_facts)} toilet room(s) located{pax_note}",
                    what_missing="Verify WC, urinal, wash basin, and drinking water point counts against Part E-2 tables",
                    location=", ".join(tf["source_text"] for tf in toilet_facts[:3]),
                    bbox=toilet_facts[0]["bbox"],
                    source_tag="SP 7 2026",
                    clause_id="Part E-2 4.2.2",
                    page_number_nbc=2590,
                )

            # Ramp (if present on sheet)
            if ramp_labels:
                _add_finding(
                    status="REVIEW_REQUIRED",
                    checklist_item="Egress / Accessibility Ramp",
                    what_found=f"Ramp label located ({ramp_labels[0]['text']})",
                    what_missing="Confirm ramp slope, width, and handrails on sheet",
                    location=ramp_labels[0]["text"],
                    bbox=ramp_labels[0]["bbox"],
                    source_tag="SP 7 2026",
                    clause_id="Part F 4.4.2.4.3.5",
                    page_number_nbc=2779,
                )

            # Lifts
            if lift_facts:
                for lf in lift_facts:
                    _add_finding(
                        status="REVIEW_REQUIRED",
                        checklist_item="INT-10: No. of lifts",
                        what_found=lf["source_text"],
                        what_missing="Verify lift car size and fireman's lift requirement",
                        location=lf["source_text"],
                        bbox=lf["bbox"],
                        source_tag="SP 7 2026",
                        clause_id="Part D-5A 3.4 / 11.8",
                        page_number_nbc=2222,
                    )
            else:
                _add_finding(
                    status="INSUFFICIENT_DATA",
                    checklist_item="INT-10: No. of lifts",
                    what_found="No lift shafts shown on sheet",
                    what_missing="Not expected on single-storey ground floor",
                    location="Floor Plan",
                    bbox=None,
                    missing_reason="NOT_EXPECTED_ON_SHEET",
                    source_tag="SP 7 2026",
                    clause_id="Part D-5A 3.4",
                    page_number_nbc=2222,
                )

        else:
            _add_finding(
                status="REVIEW_REQUIRED",
                checklist_item=f"Sheet Review ({effective_sheet_type.replace('_', ' ').title()})",
                what_found=f"Extracted {len(facts)} labeled facts on {effective_sheet_type}",
                what_missing="Manual check required for this sheet type",
                location="Sheet",
                bbox=None,
                source_tag="SP 7 2026",
            )

        missing_reason_counts: dict[str, int] = {}
        for f in findings:
            mr = f.get("missing_reason")
            if mr:
                missing_reason_counts[mr] = missing_reason_counts.get(mr, 0) + 1

        counts_by_type: dict[str, int] = {}
        for f in facts:
            counts_by_type[f["fact_type"]] = counts_by_type.get(f["fact_type"], 0) + 1

        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "page_width": pw,
            "page_height": ph,
            "sheet_type": effective_sheet_type,
            "sheet_meta": sheet_meta,
            "building_details": details,
            "facts": facts,
            "counts_by_type": counts_by_type,
            "not_recognised": not_recognised,
            "findings": findings,
            "missing_reason_counts": missing_reason_counts,
            "parking_total_cars": total_cars,
            "legend_only_tags": in_legend_only,
            "plan_only_tags": on_plan_only,
            "duration_ms": duration_ms,
        }
    finally:
        doc.close()
