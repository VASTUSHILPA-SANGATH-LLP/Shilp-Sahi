"""Fast Stage-2 AI verification for drawing metadata and extracted parameters.

Stage 1 always runs deterministically first. When AI Assistant is enabled in Settings,
Stage 2 verifies sheet_type, floor/level, package/building, occupancy suggestion, and
extracted numeric parameters against the sheet text in a single fast JSON call.
"""

from __future__ import annotations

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


def _call_provider(cfg: dict[str, Any], prompt: str) -> str:
    provider = cfg["provider"]
    model = cfg["model"]
    api_key = cfg["api_key"]

    with httpx.Client(timeout=12.0) as client:
        if provider == "gemini":
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            body = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
            }
            resp = client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

        if provider == "openai":
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

        if provider == "anthropic":
            resp = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                json={
                    "model": model,
                    "max_tokens": 900,
                    "temperature": 0,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            return resp.json()["content"][0]["text"]

        if provider == "ollama":
            resp = client.post(
                "http://127.0.0.1:11434/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "format": "json",
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"]

    raise ValueError(f"Unsupported LLM provider: {provider}")


def verify_extraction_with_ai(
    filename: str,
    sheet_lines: list[str],
    stage1_meta: dict[str, Any],
    stage1_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run fast Stage-2 AI verification on Stage-1 extraction. Never invents code thresholds."""
    cfg = load_llm_config()
    if not cfg["enabled"] or cfg["provider"] in ("", "none"):
        return {
            "used": False,
            "status": "disabled",
            "message": "AI verification is off (enable in Admin / Senior mode -> Settings).",
        }
    if cfg["provider"] != "ollama" and not cfg["api_key"]:
        return {
            "used": False,
            "status": "missing_key",
            "message": f"AI provider '{cfg['provider']}' is enabled but API key is missing in Settings.",
        }

    compact_lines = "\n".join(ln[:140] for ln in sheet_lines[:140])[:5500]
    compact_params = {
        k: {"value": v.get("value"), "unit": v.get("unit"), "location": v.get("location_label")}
        for k, v in (stage1_params or {}).items()
        if isinstance(v, dict) and v.get("value") not in (None, "")
    }

    prompt = (
        "You are verifying architectural CAD/PDF drawing extraction for an Indian NBC 2026 pre-check.\n"
        "NEVER invent building code thresholds. ONLY verify/correct what is actually printed on the sheet.\n"
        f"Filename: {filename}\n"
        f"Stage-1 Metadata: {json.dumps(stage1_meta, ensure_ascii=False)}\n"
        f"Stage-1 Extracted Values: {json.dumps(compact_params, ensure_ascii=False)}\n"
        "Sheet Text Lines:\n"
        f"{compact_lines}\n\n"
        "Return strict JSON with keys:\n"
        '- "sheet_type": one of ["master_plan","floor_plan","elevation","section","road_section","schedule","other"]\n'
        '- "package_building": string (e.g. "04 - Hostel Block", "06 - Kitchen and Dining", or "")\n'
        '- "floor_or_level": string (exact floor/level title on sheet, e.g. "Ground & First Floor")\n'
        '- "occupancy_group": string (e.g. "Group A - Residential", "Group D - Assembly", or "Not sure: ask senior")\n'
        '- "occupants": integer or null (only if explicitly printed on sheet e.g. 106 PAX)\n'
        '- "parameter_updates": object mapping parameter_key -> {"value": number, "evidence": "exact text from sheet"} for any value Stage 1 missed or misread\n'
        '- "summary": concise 1-sentence verification note\n'
    )

    try:
        raw_reply = _call_provider(cfg, prompt)
        parsed = _extract_json_block(raw_reply)
        return {
            "used": True,
            "status": "verified",
            "provider": cfg["provider"],
            "model": cfg["model"],
            "sheet_type": parsed.get("sheet_type"),
            "package_building": parsed.get("package_building"),
            "floor_or_level": parsed.get("floor_or_level"),
            "occupancy_group": parsed.get("occupancy_group"),
            "occupants": parsed.get("occupants"),
            "parameter_updates": parsed.get("parameter_updates") or {},
            "summary": str(parsed.get("summary") or "AI verified Stage-1 extraction."),
        }
    except Exception as exc:
        return {
            "used": False,
            "status": "error",
            "message": f"AI verification skipped ({type(exc).__name__}); Stage-1 deterministic values kept.",
        }
