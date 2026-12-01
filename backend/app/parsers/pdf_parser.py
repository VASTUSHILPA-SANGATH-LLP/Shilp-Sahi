"""Beta vector-PDF parser. Extracted values always carry confidence <= 0.5."""

from __future__ import annotations

import re
from typing import Any

import fitz

from .models import (
    BuildingTotalsFact,
    CorridorFact,
    DoorFact,
    FactValue,
    ProjectAttributes,
    ProjectFacts,
    RoomFact,
    StairFact,
)
from .units import ParserError, convert_value

PDF_MAX_CONFIDENCE = 0.5

_DIM_PATTERNS = {
    "room": re.compile(
        r"\b(living\s+room|bedroom|kitchen|room)\b[^\n]{0,40}?(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(mm|cm|m|ft)?",
        re.I,
    ),
    "corridor": re.compile(
        r"\b(?:corridor|passage)\b[^\n]{0,30}?(?:width|w)?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\b",
        re.I,
    ),
    "stair": re.compile(
        r"\b(?:stair|staircase)\b[^\n]{0,30}?(?:width|w)?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\b",
        re.I,
    ),
    "door": re.compile(
        r"\b(?:exit\s+door|fire\s+door|door)\b[^\n]{0,30}?(?:width|w)?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\b",
        re.I,
    ),
    "travel": re.compile(
        r"\btravel\s+distance\b[^\n]{0,25}?[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\b",
        re.I,
    ),
    "height": re.compile(
        r"\bbuilding\s+height\b[^\n]{0,25}?[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\b",
        re.I,
    ),
}


def inspect_pdf_drawing(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Inspect a vector PDF for selectable text and page count."""
    if not file_bytes:
        raise ParserError("Uploaded PDF file is empty (0 bytes).")
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ParserError(f"Could not read PDF '{filename}': {exc}") from exc

    try:
        pages = len(doc)
        total_chars = 0
        sample_lines: list[str] = []
        for idx in range(min(pages, 5)):
            txt = doc[idx].get_text("text") or ""
            total_chars += len(txt.strip())
            if idx == 0:
                sample_lines = [ln.strip() for ln in txt.splitlines() if ln.strip()][:10]
        if total_chars < 10:
            raise ParserError(
                "PDF contains no selectable vector text (appears scanned).",
                hint="Scanned PDFs/OCR are excluded in v1. Export a vector PDF from CAD or upload DXF/Excel.",
            )
        return {
            "file_name": filename,
            "file_type": "pdf",
            "page_count": pages,
            "beta_warning": "Vector PDF extraction is beta; all values are capped at confidence 0.5 and routed to Review required.",
            "sample_lines": sample_lines,
        }
    finally:
        doc.close()


def parse_pdf_drawing(file_bytes: bytes, filename: str, project_name: str | None = None) -> ProjectFacts:
    """Extract low-confidence (<= 0.5) geometric cues from a vector PDF."""
    if not file_bytes:
        raise ParserError("Uploaded PDF file is empty (0 bytes).")
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        raise ParserError(f"Could not read PDF '{filename}': {exc}") from exc

    rooms: list[RoomFact] = []
    doors: list[DoorFact] = []
    stairs: list[StairFact] = []
    corridors: list[CorridorFact] = []
    building_facts: dict[str, FactValue] = {}
    attrs = ProjectAttributes()
    total_chars = 0

    try:
        for pno, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            total_chars += len(text.strip())
            loc = f"PDF p.{pno}"

            for m in _DIM_PATTERNS["room"].finditer(text):
                name = m.group(1).strip().title()
                unit = (m.group(4) or "m").lower()
                w_m, _ = convert_value(float(m.group(2)), unit, "m")
                h_m, _ = convert_value(float(m.group(3)), unit, "m")
                area = round(w_m * h_m, 3)
                rooms.append(
                    RoomFact(
                        entity_id=f"PDF-R-{len(rooms)+1}",
                        label=name,
                        type="habitable",
                        location=loc,
                        facts={
                            "area_sqm": FactValue(value=area, unit="sqm", source="pdf_beta", location=loc, confidence=PDF_MAX_CONFIDENCE),
                            "min_width_m": FactValue(value=min(w_m, h_m), unit="m", source="pdf_beta", location=loc, confidence=PDF_MAX_CONFIDENCE),
                        },
                    )
                )

            for m in _DIM_PATTERNS["corridor"].finditer(text):
                unit = (m.group(2) or "m").lower()
                w_m, _ = convert_value(float(m.group(1)), unit, "m")
                corridors.append(
                    CorridorFact(
                        entity_id=f"PDF-C-{len(corridors)+1}",
                        label=f"Corridor p.{pno}",
                        type="corridor",
                        location=loc,
                        facts={
                            "clear_width_m": FactValue(value=w_m, unit="m", source="pdf_beta", location=loc, confidence=PDF_MAX_CONFIDENCE)
                        },
                    )
                )

            for m in _DIM_PATTERNS["stair"].finditer(text):
                unit = (m.group(2) or "m").lower()
                w_m, _ = convert_value(float(m.group(1)), unit, "m")
                stairs.append(
                    StairFact(
                        entity_id=f"PDF-ST-{len(stairs)+1}",
                        label=f"Stair p.{pno}",
                        type="internal",
                        location=loc,
                        facts={
                            "clear_width_m": FactValue(value=w_m, unit="m", source="pdf_beta", location=loc, confidence=PDF_MAX_CONFIDENCE)
                        },
                    )
                )

            for m in _DIM_PATTERNS["door"].finditer(text):
                unit = (m.group(2) or "m").lower()
                w_m, _ = convert_value(float(m.group(1)), unit, "m")
                doors.append(
                    DoorFact(
                        entity_id=f"PDF-D-{len(doors)+1}",
                        label=f"Door p.{pno}",
                        type="exit" if "exit" in m.group(0).lower() else "internal",
                        location=loc,
                        facts={
                            "clear_width_m": FactValue(value=w_m, unit="m", source="pdf_beta", location=loc, confidence=PDF_MAX_CONFIDENCE)
                        },
                    )
                )

            for m in _DIM_PATTERNS["travel"].finditer(text):
                unit = (m.group(2) or "m").lower()
                dist_m, _ = convert_value(float(m.group(1)), unit, "m")
                corridors.append(
                    CorridorFact(
                        entity_id=f"PDF-C-{len(corridors)+1}",
                        label=f"Egress Travel p.{pno}",
                        type="corridor",
                        location=loc,
                        facts={
                            "travel_distance_m": FactValue(value=dist_m, unit="m", source="pdf_beta", location=loc, confidence=PDF_MAX_CONFIDENCE)
                        },
                    )
                )

            hm = _DIM_PATTERNS["height"].search(text)
            if hm and attrs.building_height_m is None:
                unit = (hm.group(2) or "m").lower()
                h_m, _ = convert_value(float(hm.group(1)), unit, "m")
                attrs.building_height_m = h_m
                building_facts["building_height_m"] = FactValue(
                    value=h_m, unit="m", source="pdf_beta", location=loc, confidence=PDF_MAX_CONFIDENCE
                )

        if total_chars < 10:
            raise ParserError(
                f"PDF '{filename}' contains no selectable text (likely scanned raster PDF).",
                hint="Scanned PDFs are not supported in v1. Export a vector PDF or upload DXF/Excel.",
            )

        final_name = (project_name or filename.rsplit(".", 1)[0]).strip()
        return ProjectFacts(
            project_name=final_name,
            file_name=filename,
            file_type="pdf",
            attributes=attrs,
            rooms=rooms,
            doors=doors,
            stairs=stairs,
            corridors=corridors,
            building_totals=BuildingTotalsFact(facts=building_facts),
            warnings=[
                "Vector PDF parser is beta; extracted facts are capped at confidence 0.50 and flagged as REVIEW_REQUIRED."
            ],
            parse_metadata={"max_confidence": PDF_MAX_CONFIDENCE, "pages": len(doc)},
        )
    finally:
        doc.close()
