"""Settings API with secret masking so API keys are never exposed in responses or logs."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, HTTPException

from ..db.database import db_session
from ..parsers.dxf_parser import find_oda_converter

router = APIRouter(prefix="/api/settings", tags=["settings"])

DEFAULT_SETTINGS: dict[str, str] = {
    "confidence_threshold": "0.7",
    "oda_converter_path": "",
    "reviewer_name": "",
    "reviewer_role": "",
    "source_pdf_path": "",
    "llm_enabled": "false",
    "llm_provider": "none",
    "llm_model": "",
    "llm_api_key": "",
}

SECRET_KEYS = {"llm_api_key"}


def _mask_secret(raw: str) -> str:
    if not raw:
        return ""
    if len(raw) <= 4:
        return "****"
    return f"****{raw[-4:]}"


@router.get("")
def get_settings_endpoint():
    with db_session() as conn:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    stored = dict(DEFAULT_SETTINGS)
    for r in rows:
        stored[r["key"]] = r["value"]

    raw_key = stored.get("llm_api_key", "")
    oda_detected = find_oda_converter(stored.get("oda_converter_path", ""))

    return {
        "confidence_threshold": float(stored.get("confidence_threshold", "0.7") or 0.7),
        "oda_converter_path": stored.get("oda_converter_path", ""),
        "oda_detected_path": oda_detected,
        "reviewer_name": stored.get("reviewer_name", ""),
        "reviewer_role": stored.get("reviewer_role", ""),
        "source_pdf_path": stored.get("source_pdf_path", ""),
        "llm_enabled": stored.get("llm_enabled", "false").lower() == "true",
        "llm_provider": stored.get("llm_provider", "none"),
        "llm_model": stored.get("llm_model", ""),
        "llm_api_key_masked": _mask_secret(raw_key),
        "llm_api_key_configured": bool(raw_key),
    }


@router.post("/test-oda")
def test_oda_endpoint(payload: dict[str, Any] = Body(default={})):
    candidate = str(payload.get("oda_converter_path") or "").strip()
    if not candidate:
        with db_session() as conn:
            row = conn.execute("SELECT value FROM app_settings WHERE key = 'oda_converter_path'").fetchone()
            candidate = row["value"] if row else ""
    detected = find_oda_converter(candidate)
    if detected:
        return {"found": True, "path": detected, "message": f"ODA File Converter detected at {detected}"}
    return {
        "found": False,
        "path": None,
        "message": "ODAFileConverter.exe was not found. Use .dxf exports from AutoCAD or install ODA File Converter.",
    }


@router.put("")
def update_settings_endpoint(payload: dict[str, Any] = Body(...)):
    allowed = set(DEFAULT_SETTINGS.keys())
    clear_key = bool(payload.get("clear_llm_api_key"))
    with db_session() as conn:
        for key, value in payload.items():
            if key not in allowed:
                continue
            if key == "llm_api_key" and not clear_key and (value is None or not str(value).strip()):
                continue
            if key == "confidence_threshold":
                try:
                    num = float(value)
                except (TypeError, ValueError) as exc:
                    raise HTTPException(status_code=400, detail="confidence_threshold must be numeric (0.1 to 1.0).") from exc
                if not (0.1 <= num <= 1.0):
                    raise HTTPException(status_code=400, detail="confidence_threshold must be between 0.1 and 1.0.")
                val_str = str(num)
            elif key == "llm_enabled":
                val_str = "true" if str(value).lower() in ("true", "1", "yes") else "false"
            else:
                val_str = "" if value is None else str(value).strip()

            conn.execute(
                """
                INSERT INTO app_settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, val_str),
            )
    return get_settings_endpoint()
