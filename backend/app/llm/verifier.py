"""Fast Stage-2 Multimodal Vision + Text AI verification for drawing extraction and review.

Stage 1 always runs deterministically first. When AI Assistant is enabled in Settings,
Stage 2 inspects the rendered sheet image + text lines to:
1. Verify and fill metadata (sheet_type, package_building, floor_or_level, occupancy, occupants).
2. Read parameters Stage 1 missed (e.g. typoed 'Door Shedule', visually counted WCs/basins/exits,
   room areas, staircase/corridor/road widths).
3. Produce grounded 'AI Vision Review' findings comparing the sheet against SP 7 2026 / checklist items.
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

import httpx

from ..db.database import db_session

_DEFAULT_MODELS = {
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
    "ollama": "qwen2.5:7b",
}


def load_llm_config() -> dict[str, Any]:
    """Read AI Assistant configuration from app_settings without exposing secrets in logs."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT key, value FROM app_settings WHERE key IN ('llm_enabled','llm_provider','llm_model','llm_api_key')"
        ).fetchall()
    cfg = {r["key"]: r["value"] for r in rows}
    enabled = str(cfg.get("llm_enabled", "false")).lower() == "true"
    provider = str(cfg.get("llm_provider", "none")).strip().lower()
    model = str(cfg.get("llm_model", "")).strip() or _DEFAULT_MODELS.get(provider, "")
    api_key = str(cfg.get("llm_api_key", "")).strip()
    return {
        "enabled": enabled,
        "provider": provider,
        "model": model,
        "api_key": api_key,
    }


def _extract_json_block(raw: str) -> dict[str, Any]:
    txt = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", txt, re.S)
    if fence:
        txt = fence.group(1)
    else:
        m = re.search(r"\{.*\}", txt, re.S)
        if m:
            txt = m.group(0)
    return json.loads(txt)


def _call_provider(cfg: dict[str, Any], prompt: str, image_b64: str | None = None) -> str:
    provider = cfg["provider"]
    model = cfg["model"]
    api_key = cfg["api_key"]
    timeout = 22.0 if image_b64 else 12.0

    with httpx.Client(timeout=timeout) as client:
        if provider == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            parts: list[dict[str, Any]] = [{"text": prompt}]
            if image_b64:
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": image_b64}})
            body = {
                "contents": [{"parts": parts}],
                "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
            }
            resp = client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

        if provider == "openai":
            content: Any = prompt
            if image_b64:
                content = [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                ]
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": content}],
                },
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

        if provider == "anthropic":
            content = prompt
            if image_b64:
                content = [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64},
                    },
                    {"type": "text", "text": prompt},
                ]
            resp = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                json={
                    "model": model,
                    "max_tokens": 1400,
                    "temperature": 0,
                    "messages": [{"role": "user", "content": content}],
                },
            )
            resp.raise_for_status()
            return resp.json()["content"][0]["text"]

        if provider == "ollama":
            msg: dict[str, Any] = {"role": "user", "content": prompt}
            if image_b64:
                msg["images"] = [image_b64]
            resp = client.post(
                "http://127.0.0.1:11434/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "format": "json",
                    "messages": [msg],
                },
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"]

    raise ValueError(f"Unsupported LLM provider: {provider}")


def render_page_jpeg_b64(pdf_path: str | None) -> str | None:
    """Render page 1 of a drawing PDF to a fast compact JPEG for Vision AI."""
    if not pdf_path:
        return None
    try:
        import fitz

        doc = fitz.open(pdf_path)
        try:
            page = doc[0]
            # Target ~1500px longest side for crisp text & symbols with fast upload
            zoom = min(1.8, 1500.0 / max(page.rect.width, page.rect.height, 1.0))
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            raw_jpg = pix.tobytes("jpeg", jpg_quality=82)
            return base64.b64encode(raw_jpg).decode("ascii")
        finally:
            doc.close()
    except Exception:
        return None


def verify_extraction_with_ai(
    filename: str,
    sheet_lines: list[str],
    stage1_meta: dict[str, Any],
    stage1_params: dict[str, Any] | None = None,
    pdf_path: str | None = None,
) -> dict[str, Any]:
    """Run Stage-2 AI Vision + Text verification on Stage-1 extraction."""
    cfg = load_llm_config()
    if not cfg["enabled"] or cfg["provider"] in ("", "none"):
        return {
            "used": False,
            "status": "disabled",
            "key_saved": bool(cfg["api_key"]) or cfg["provider"] == "ollama",
            "provider": cfg["provider"],
            "message": "AI verification is off (enable in Admin / Senior mode -> Settings).",
        }
    if cfg["provider"] != "ollama" and not cfg["api_key"]:
        return {
            "used": False,
            "status": "missing_key",
            "key_saved": False,
            "provider": cfg["provider"],
            "message": f"AI provider '{cfg['provider']}' is enabled but API key is missing in Settings.",
        }

    compact_lines = "\n".join(ln[:140] for ln in sheet_lines[:180])[:6500]
    compact_params = {
        k: {"value": v.get("value"), "unit": v.get("unit"), "location": v.get("location_label")}
        for k, v in (stage1_params or {}).items()
        if isinstance(v, dict) and v.get("value") not in (None, "")
    }
    image_b64 = render_page_jpeg_b64(pdf_path)

    prompt = (
        "You are an expert Indian Architect verifying an architectural CAD/PDF drawing against NBC 2026 (SP 7).\n"
        "Stage 1 already parsed what it could. Now inspect the drawing IMAGE and TEXT LINES carefully.\n"
        "RULES: Never invent measurements not shown on the sheet. Count visible fixtures (WCs, wash basins, exit doors) carefully.\n"
        f"Filename: {filename}\n"
        f"Stage-1 Metadata: {json.dumps(stage1_meta, ensure_ascii=False)}\n"
        f"Stage-1 Extracted Parameters: {json.dumps(compact_params, ensure_ascii=False)}\n"
        "Sheet Text Lines:\n"
        f"{compact_lines}\n\n"
        "Return strict JSON with keys:\n"
        '- "sheet_type": one of ["master_plan","floor_plan","elevation","section","road_section","schedule","other"]\n'
        '- "package_building": string (e.g. "10 - Gym Building & Yoga Hall", "04 - Hostel Block", "06 - Kitchen and Dining")\n'
        '- "floor_or_level": string (exact floor title shown on sheet, e.g. "Ground Floor", "Ground & First Floor")\n'
        '- "occupancy_group": string (e.g. "Residential", "Assembly", "Business", "Not sure: ask senior")\n'
        '- "occupants": integer or null (only if explicitly printed e.g. 106 PAX)\n'
        '- "parameter_updates": object mapping any readable keys from '
        '["parapet_height_m","building_height_m","floor_to_floor_height_m","staircase_width_m","corridor_width_m",'
        '"max_travel_distance_m","exit_count","door_min_width_m","window_min_width_m","habitable_room_area_sqm",'
        '"access_road_width_m","buffer_setback_m","parking_ecs_total","wc_count","wash_basin_count"] '
        'to {"value": number, "evidence": "exact label/schedule/count on sheet"}\n'
        '- "ai_findings": list of 3 to 6 concise compliance observations for THIS sheet type (never site/road checks on a floor plan!), each item an object with:\n'
        '   {"title": short check title, "status": "PASS"|"FAIL"|"REVIEW_REQUIRED"|"INSUFFICIENT_DATA", '
        '"missing_reason": null|"NOT_DRAWN"|"NEEDS_INPUT"|"COULD_NOT_READ"|"NEEDS_MEASURING"|"NOT_EXPECTED_ON_SHEET", '
        '"clause_id": string or null, "source_page": integer or null, "measured": string, "required": string, "location": string, "note": string}\n'
        '- "summary": concise 1-sentence summary of what AI extracted/verified.\n'
    )

    try:
        raw_reply = _call_provider(cfg, prompt, image_b64=image_b64)
        parsed = _extract_json_block(raw_reply)
        return {
            "used": True,
            "status": "verified",
            "vision_used": bool(image_b64),
            "provider": cfg["provider"],
            "model": cfg["model"],
            "sheet_type": parsed.get("sheet_type"),
            "package_building": parsed.get("package_building"),
            "floor_or_level": parsed.get("floor_or_level"),
            "occupancy_group": parsed.get("occupancy_group"),
            "occupants": parsed.get("occupants"),
            "parameter_updates": parsed.get("parameter_updates") or {},
            "ai_findings": parsed.get("ai_findings") or [],
            "summary": str(parsed.get("summary") or "AI verified Stage-1 extraction."),
        }
    except Exception as exc:
        return {
            "used": False,
            "status": "error",
            "key_saved": True,
            "provider": cfg["provider"],
            "message": f"AI verification skipped ({type(exc).__name__}: {str(exc)[:100]}); Stage-1 deterministic values kept.",
        }
