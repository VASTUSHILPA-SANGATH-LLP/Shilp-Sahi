"""Deterministic unit conversion and scalar parsing helpers."""

from __future__ import annotations

import re
from typing import Any


class ParserError(Exception):
    """Raised when an uploaded file cannot be parsed or lacks mappable building data."""

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


LENGTH_TO_M: dict[str, float] = {
    "m": 1.0,
    "meter": 1.0,
    "meters": 1.0,
    "metre": 1.0,
    "metres": 1.0,
    "mm": 0.001,
    "millimeter": 0.001,
    "millimeters": 0.001,
    "millimetre": 0.001,
    "cm": 0.01,
    "centimeter": 0.01,
    "centimetre": 0.01,
    "ft": 0.3048,
    "foot": 0.3048,
    "feet": 0.3048,
    "in": 0.0254,
    "inch": 0.0254,
    "inches": 0.0254,
}

AREA_TO_SQM: dict[str, float] = {
    "sqm": 1.0,
    "sq.m": 1.0,
    "sq m": 1.0,
    "m2": 1.0,
    "m^2": 1.0,
    "sqft": 0.09290304,
    "sq.ft": 0.09290304,
    "sq ft": 0.09290304,
    "ft2": 0.09290304,
    "ft^2": 0.09290304,
}

VOLUME_TO_LITRES: dict[str, float] = {
    "l": 1.0,
    "litre": 1.0,
    "litres": 1.0,
    "liter": 1.0,
    "liters": 1.0,
    "kl": 1000.0,
    "m3": 1000.0,
    "cu.m": 1000.0,
    "cum": 1000.0,
}

TIME_TO_MIN: dict[str, float] = {
    "min": 1.0,
    "mins": 1.0,
    "minute": 1.0,
    "minutes": 1.0,
    "hr": 60.0,
    "hrs": 60.0,
    "hour": 60.0,
    "hours": 60.0,
}

CANONICAL_UNIT_ALIASES: dict[str, str] = {
    "m": "m",
    "meter": "m",
    "meters": "m",
    "metre": "m",
    "metres": "m",
    "mm": "mm",
    "cm": "cm",
    "ft": "ft",
    "feet": "ft",
    "in": "in",
    "inch": "in",
    "inches": "in",
    "sqm": "sqm",
    "sq.m": "sqm",
    "sq m": "sqm",
    "m2": "sqm",
    "m^2": "sqm",
    "sqft": "sqft",
    "sq.ft": "sqft",
    "sq ft": "sqft",
    "ft2": "sqft",
    "l": "L",
    "litre": "L",
    "litres": "L",
    "liter": "L",
    "liters": "L",
    "kl": "kL",
    "m3": "m3",
    "cum": "m3",
    "min": "min",
    "mins": "min",
    "hr": "hr",
    "count": "count",
    "nos": "count",
    "no": "count",
    "ecs": "ECS",
    "%": "%",
    "pct": "%",
    "percent": "%",
    "ratio": "ratio",
    "bool": "bool",
}


def normalize_unit_name(unit: str | None) -> str | None:
    if unit is None:
        return None
    cleaned = re.sub(r"\s+", " ", unit.strip()).lower()
    if not cleaned:
        return None
    return CANONICAL_UNIT_ALIASES.get(cleaned, unit.strip())


def convert_value(value: float, from_unit: str | None, to_unit: str | None) -> tuple[float, str | None]:
    """Convert numeric value between compatible units deterministically."""
    src = normalize_unit_name(from_unit)
    dst = normalize_unit_name(to_unit)

    if src is None or dst is None or src == dst:
        return float(value), dst or src

    s_low = src.lower()
    d_low = dst.lower()

    if s_low in LENGTH_TO_M and d_low in LENGTH_TO_M:
        meters = float(value) * LENGTH_TO_M[s_low]
        return round(meters / LENGTH_TO_M[d_low], 6), dst

    if s_low in AREA_TO_SQM and d_low in AREA_TO_SQM:
        sqm = float(value) * AREA_TO_SQM[s_low]
        return round(sqm / AREA_TO_SQM[d_low], 6), dst

    if s_low in VOLUME_TO_LITRES and d_low in VOLUME_TO_LITRES:
        litres = float(value) * VOLUME_TO_LITRES[s_low]
        return round(litres / VOLUME_TO_LITRES[d_low], 6), dst

    if s_low in TIME_TO_MIN and d_low in TIME_TO_MIN:
        mins = float(value) * TIME_TO_MIN[s_low]
        return round(mins / TIME_TO_MIN[d_low], 6), dst

    raise ValueError(f"Incompatible units: cannot convert '{from_unit}' to '{to_unit}'.")


_NUM_WITH_UNIT_RE = re.compile(
    r"^\s*([+-]?\d+(?:,\d{3})*(?:\.\d+)?)\s*([a-zA-Z%^./2]+(?:\s+[a-zA-Z]+)?)?\s*$"
)


def parse_numeric_with_unit(raw: Any, default_unit: str | None = None) -> tuple[float | None, str | None]:
    """Parse scalar float and optional inline unit suffix (e.g. '1200 mm' or '1.5 m')."""
    if raw is None or isinstance(raw, bool):
        return None, normalize_unit_name(default_unit)
    if isinstance(raw, (int, float)):
        return float(raw), normalize_unit_name(default_unit)

    text = str(raw).strip()
    if not text:
        return None, normalize_unit_name(default_unit)

    match = _NUM_WITH_UNIT_RE.match(text)
    if not match:
        return None, normalize_unit_name(default_unit)

    num_str = match.group(1).replace(",", "")
    unit_part = match.group(2)
    try:
        val = float(num_str)
    except ValueError:
        return None, normalize_unit_name(default_unit)

    parsed_unit = normalize_unit_name(unit_part) if unit_part else normalize_unit_name(default_unit)
    return val, parsed_unit


def parse_bool_value(raw: Any) -> bool | None:
    """Parse standard spreadsheet/CAD truthy and falsy flags."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return bool(raw)
    text = str(raw).strip().lower()
    if text in {"true", "yes", "y", "1", "provided", "present", "outward", "ok"}:
        return True
    if text in {"false", "no", "n", "0", "absent", "none", "inward", "missing"}:
        return False
    return None
