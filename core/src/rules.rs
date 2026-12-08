use crate::{CoreConfig, InvokeResponse};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::path::PathBuf;

pub fn load_tables(cfg: &CoreConfig) -> HashMap<String, Value> {
    let mut map = HashMap::new();
    let tables_dir = resolve_resource(cfg, "tables");
    let Ok(entries) = std::fs::read_dir(tables_dir) else {
        return map;
    };
    for p in entries.flatten().map(|e| e.path()) {
        if p.extension().and_then(|s| s.to_str()) == Some("json") {
            if let (Some(name), Ok(txt)) = (p.file_name().and_then(|s| s.to_str()), std::fs::read_to_string(&p)) {
                if let Ok(val) = serde_json::from_str::<Value>(&txt) {
                    map.insert(name.to_string(), val);
                }
            }
        }
    }
    map
}

pub fn resolve_resource(cfg: &CoreConfig, rel: &str) -> PathBuf {
    let r1 = cfg.resource_dir.join(rel);
    if r1.exists() {
        return r1;
    }
    cfg.data_dir.join(rel)
}

pub fn load_national_parts(cfg: &CoreConfig) -> Vec<Value> {
    let dir = resolve_resource(cfg, "rules/national");
    let mut parts = Vec::new();
    let Ok(entries) = std::fs::read_dir(dir) else {
        return parts;
    };
    let mut paths: Vec<_> = entries.flatten().map(|e| e.path()).collect();
    paths.sort();
    for p in paths {
        if p.extension().and_then(|s| s.to_str()) == Some("json") {
            if let Ok(text) = std::fs::read_to_string(&p) {
                if let Ok(val) = serde_json::from_str::<Value>(&text) {
                    parts.push(val);
                }
            }
        }
    }
    parts
}

pub fn load_national_rules(cfg: &CoreConfig) -> Vec<Value> {
    let mut out = Vec::new();
    for part in load_national_parts(cfg) {
        if let Some(arr) = part.get("rules").and_then(|v| v.as_array()) {
            out.extend(arr.iter().cloned());
        } else if let Some(arr) = part.as_array() {
            out.extend(arr.iter().cloned());
        }
    }
    out
}

pub fn handle_get_packs(cfg: &CoreConfig) -> InvokeResponse {
    let total = load_national_rules(cfg).len();
    InvokeResponse::ok(json!({
        "packs": [
            {
                "id": "national_nbc_2026",
                "name": "National Building Code of India 2026 (SP 7)",
                "jurisdiction": "India (National)",
                "code_reference": "NBCS 2026 (SP 7)",
                "is_default": true,
                "description": "Deterministic NBCS 2026 Parts B–F architectural, fire/life safety, accessibility, services, and sanitary rules.",
                "total_rules": total,
                "approved_rules": total,
                "draft_rules": 0,
            }
        ]
    }))
}

pub fn handle_get_national(cfg: &CoreConfig) -> InvokeResponse {
    let parts = load_national_parts(cfg);
    let mut auto_model = 0u64;
    let mut architect_input = 0u64;
    let mut unmeasurable = 0u64;
    let mut not_checkable = 0u64;

    for part in &parts {
        if let Some(cs) = part.get("coverage_summary") {
            auto_model += cs["auto_model"].as_u64().unwrap_or(0);
            architect_input += cs["architect_input"].as_u64().unwrap_or(0);
            unmeasurable += cs["unmeasurable_geometry"].as_u64().unwrap_or(0);
            not_checkable += cs["not_checkable_process_or_material"].as_u64().unwrap_or(0);
        }
    }

    let tables_dir = resolve_resource(cfg, "tables");
    let mut tables = Vec::new();
    if let Ok(entries) = std::fs::read_dir(tables_dir) {
        let mut paths: Vec<_> = entries.flatten().map(|e| e.path()).collect();
        paths.sort();
        for p in paths {
            if p.extension().and_then(|s| s.to_str()) == Some("json") {
                if let Ok(txt) = std::fs::read_to_string(&p) {
                    if let Ok(td) = serde_json::from_str::<Value>(&txt) {
                        tables.push(json!({
                            "file": p.file_name().and_then(|s| s.to_str()).unwrap_or(""),
                            "table_number": td.get("table_number").cloned().unwrap_or(Value::Null),
                            "title": td.get("title").cloned().unwrap_or(Value::Null),
                            "pages": td.get("pages").cloned().unwrap_or_else(|| json!([])),
                            "verified": td.get("verified").and_then(|v| v.as_bool()).unwrap_or(false),
                            "rows_count": td.get("rows").and_then(|v| v.as_array()).map(|a| a.len()).unwrap_or(0),
                        }));
                    }
                }
            }
        }
    }

    InvokeResponse::ok(json!({
        "parts": parts,
        "coverage_summary": {
            "auto_model": auto_model,
            "architect_input": architect_input,
            "unmeasurable_geometry": unmeasurable,
            "not_checkable_process_or_material": not_checkable,
        },
        "tables": tables,
    }))
}

pub fn handle_get_formulas(cfg: &CoreConfig) -> InvokeResponse {
    let parts = load_national_parts(cfg);
    let mut rule_groups = Vec::new();
    let mut total_rules = 0usize;

    for part in parts {
        let rules_arr = part
            .get("rules")
            .and_then(|v| v.as_array())
            .cloned()
            .unwrap_or_default();
        let rules_out: Vec<Value> = rules_arr
            .iter()
            .map(|r| {
                let param = r["parameter"].as_str().unwrap_or("");
                let comp = r["comparator"].as_str().unwrap_or(">=");
                let unit = r["unit"].as_str().unwrap_or("");
                let formula = if let Some(t) = r.get("threshold").filter(|v| !v.is_null()) {
                    if let Some(arr) = t.as_array().filter(|a| a.len() >= 2) {
                        format!("{} <= {} <= {} {}", arr[0], param, arr[1], unit).trim().to_string()
                    } else {
                        format!("{param} {comp} {t} {unit}").trim().to_string()
                    }
                } else {
                    format!("{param} {comp} table lookup {unit}").trim().to_string()
                };
                json!({
                    "id": r["id"].as_str().unwrap_or(""),
                    "clause": r["clause"].as_str().unwrap_or(""),
                    "page": r.get("page").cloned().unwrap_or(Value::Null),
                    "title": r["title"].as_str().unwrap_or(""),
                    "parameter": param,
                    "formula": formula,
                    "architect_explanation": r["fix_message"].as_str().or_else(|| r["source_text_snippet"].as_str()).unwrap_or(""),
                    "applies_when": r.get("applies_when").cloned().unwrap_or_else(|| json!({})),
                })
            })
            .collect();
        total_rules += rules_out.len();
        rule_groups.push(json!({
            "part": part["part"].as_str().unwrap_or(""),
            "note": part["coverage_summary"]["note"].as_str().unwrap_or(""),
            "rule_count": rules_out.len(),
            "rules": rules_out,
        }));
    }

    let bim_formulas = json!([
        {
            "key": "building_height_m",
            "label": "Building Height",
            "unit": "m",
            "category": "Geometry",
            "auto_extracted": true,
            "elements": "Walls, Slabs, Roofs (main connected building cluster)",
            "formula": "max(zMax) - GL_datum",
            "architect_explanation": "Highest structural roof/wall point inside main building footprint relative to normalized Ground Level (GL = 0.0 m)."
        },
        {
            "key": "floor_to_floor_height_m",
            "label": "Floor-to-Floor Height",
            "unit": "m",
            "category": "Geometry",
            "auto_extracted": true,
            "elements": "Archicad Story Settings",
            "formula": "min(next_story_level - current_story_level)",
            "architect_explanation": "Minimum story-to-story elevation spacing across habitable above-ground stories."
        },
        {
            "key": "floor_count",
            "label": "Above-Ground Storeys",
            "unit": "count",
            "category": "Geometry",
            "auto_extracted": true,
            "elements": "Archicad Story Settings",
            "formula": "count(stories where normalized_level >= -0.5m and habitable)",
            "architect_explanation": "Counts above-ground habitable stories excluding basement and roof/terrace levels."
        },
        {
            "key": "basement_count",
            "label": "Basement Storeys",
            "unit": "count",
            "category": "Geometry",
            "auto_extracted": true,
            "elements": "Archicad Story Settings",
            "formula": "count(stories where normalized_level < -0.5m or Basement)",
            "architect_explanation": "Counts below-ground basement levels relative to Ground Level datum."
        },
        {
            "key": "exit_door_min_width_m",
            "label": "Minimum Exit Doorway Clear Width",
            "unit": "m",
            "category": "Egress",
            "auto_extracted": true,
            "elements": "Doors (clear opening width)",
            "formula": "min(Door.width)",
            "architect_explanation": "Smallest clear door leaf/opening width read directly from native Archicad API_DoorType elements."
        },
        {
            "key": "exit_door_min_height_m",
            "label": "Minimum Exit Doorway Clear Height",
            "unit": "m",
            "category": "Egress",
            "auto_extracted": true,
            "elements": "Doors (clear opening height)",
            "formula": "min(Door.height)",
            "architect_explanation": "Smallest clear doorway height read directly from native Archicad API_DoorType elements."
        },
        {
            "key": "stair_min_width_m",
            "label": "Minimum Staircase Flight Width",
            "unit": "m",
            "category": "Egress",
            "auto_extracted": true,
            "elements": "Stairs",
            "formula": "min(Stair.flightWidth)",
            "architect_explanation": "Minimum clear flight width across Archicad Stair elements."
        }
    ]);

    let total_bim = bim_formulas.as_array().map(|a| a.len()).unwrap_or(0);
    InvokeResponse::ok(json!({
        "bim_formulas": bim_formulas,
        "rule_groups": rule_groups,
        "total_bim_params": total_bim,
        "total_auto_formulas": total_bim,
        "total_rules": total_rules,
    }))
}
