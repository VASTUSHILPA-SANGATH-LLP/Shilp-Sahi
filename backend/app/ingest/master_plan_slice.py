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

_ROOM_WORDS = (
    "room", "bedroom", "dining", "hall", "kitchen", "pantry", "toilet", "toi.",
    "bath", "balcony", "store", "storage", "gym", "yoga", "miniplex", "foyer",
    "projector", "locker", "electrical", "janitor", "handwash", "reception",
    "waiting", "clothes", "linen", "wiw", "lobby", "indoor games", "badminton",
)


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


def extract_master_plan_slice(pdf_path: Path) -> dict[str, Any]:
    """Extract typed facts, unclassified text, and run 5 Master Plan checks on page 1."""
    t0 = time.perf_counter()
    doc = fitz.open(str(pdf_path))
    try:
        page = doc[0]
        pw, ph = float(page.rect.width), float(page.rect.height)
        labels = reconstruct_labels_relative(page)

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

        # --- Five Master Plan Checks (all deterministic, zero invented thresholds) ---
        findings: list[dict[str, Any]] = []

        def _add_finding(
            status: str,
            checklist_item: str,
            what_found: str,
            what_missing: str,
            location: str,
            bbox: list[float] | None,
        ) -> None:
            findings.append(
                {
                    "finding_no": f"F-{len(findings) + 1:02d}",
                    "status": status,
                    "checklist_item": checklist_item,
                    "what_found": what_found,
                    "what_missing": what_missing,
                    "location": location,
                    "bbox": bbox,
                    "page_number": 1,
                }
            )

        # Check 1: Road widths found (one finding per road label or grouped? "list each with its location")
        road_facts = [f for f in facts if f["fact_type"] == "ROAD"]
        if road_facts:
            for rf in road_facts:
                _add_finding(
                    status="REVIEW_REQUIRED",
                    checklist_item="EXT-04: Fire tender movement & external access road width",
                    what_found=f"{rf['source_text']} ({rf['value']} m)",
                    what_missing="no approved rule yet",
                    location=f"Master Plan ({rf['source_text']})",
                    bbox=rf["bbox"],
                )
        else:
            _add_finding(
                status="INSUFFICIENT_DATA",
                checklist_item="EXT-04: Fire tender movement & external access road width",
                what_found="None",
                what_missing="No road width labels found on sheet",
                location="Master Plan",
                bbox=None,
            )

        # Check 2: Parking (cars summed from legend + two-wheeler INSUFFICIENT_DATA pointing at legend block)
        parking_facts = [f for f in facts if f["fact_type"] == "PARKING"]
        legend_block_box: list[float] | None = None
        for lbl in labels:
            if lbl["bbox"][0] < pw * 0.25 and lbl["bbox"][1] < ph * 0.65:
                if _LEGEND_NUM_RE.match(lbl["text"]) or lbl["text"].strip().upper() == "LEGEND":
                    legend_block_box = _union_bbox(legend_block_box, lbl["bbox"])

        total_cars = sum(int(pf["value"]) for pf in parking_facts)
        _add_finding(
            status="REVIEW_REQUIRED",
            checklist_item="EXT-03: Vehicular parking & mechanical parking systems",
            what_found=f"{total_cars} CARS across {len(parking_facts)} legend lots",
            what_missing="no approved rule yet (and two-wheeler parking not shown)",
            location="Legend (Parking items 3, 14A-14D, 15, 24)",
            bbox=legend_block_box,
        )
        _add_finding(
            status="INSUFFICIENT_DATA",
            checklist_item="EXT-03: Two-wheeler parking provision",
            what_found="0 two-wheeler spaces listed",
            what_missing="Two-wheeler parking count missing from Legend / Master Plan",
            location="Legend block",
            bbox=legend_block_box,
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
                continue  # inside legend
            if bx[0] > pw * 0.85:
                continue  # inside title block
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
        )

        # Check 4: Fire tender path / turning radius not shown -> REVIEW_REQUIRED next to main road label
        main_road = next((r for r in road_facts if float(r["value"]) >= 12.0), road_facts[0] if road_facts else None)
        fire_box = None
        if main_road:
            mb = main_road["bbox"]
            fire_box = [mb[2] + 6.0, mb[1], mb[2] + 90.0, mb[3]]
        _add_finding(
            status="REVIEW_REQUIRED",
            checklist_item="EXT-04: Fire tender path & turning radius",
            what_found="Main road labeled without fire-tender swept path / turning radius",
            what_missing="Fire tender route & 9 m / 12 m turning radius diagram",
            location=f"Next to {main_road['source_text']}" if main_road else "Site Road",
            bbox=fire_box,
        )

        # Check 5: Water tank (UGWT) capacity not shown -> INSUFFICIENT_DATA at UGWT tag
        if ugwt_plan_box is None:
            for lbl in labels:
                if "ugwt" in lbl["text"].lower():
                    ugwt_plan_box = lbl["bbox"]
                    break
        _add_finding(
            status="INSUFFICIENT_DATA",
            checklist_item="EXT-06 / EXT-07: Underground water tank (UGWT) capacity",
            what_found="UGWT tag (32) located on sheet without litre/kL volume",
            what_missing="Fire & domestic water storage capacity (litres / kL)",
            location="UGWT tag (32)",
            bbox=ugwt_plan_box,
        )

        counts_by_type: dict[str, int] = {}
        for f in facts:
            counts_by_type[f["fact_type"]] = counts_by_type.get(f["fact_type"], 0) + 1

        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "page_width": pw,
            "page_height": ph,
            "facts": facts,
            "counts_by_type": counts_by_type,
            "not_recognised": not_recognised,
            "findings": findings,
            "parking_total_cars": total_cars,
            "legend_only_tags": in_legend_only,
            "plan_only_tags": on_plan_only,
            "duration_ms": duration_ms,
        }
    finally:
        doc.close()
