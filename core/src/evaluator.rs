use crate::db::open_conn;
use crate::rules::{load_national_rules, load_tables};
use crate::{CoreConfig, InvokeResponse};
use chrono::Utc;
use rusqlite::params;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashMap;
use uuid::Uuid;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RawStory {
    pub index: i32,
    pub name: String,
    pub level_m: f64,
    pub is_basement_hint: bool,
    pub is_roof_hint: bool,
}

/// Normalize story elevations so Ground Level (GL) = 0.0 regardless of site RL (e.g. +100.0m).
pub fn normalize_story_datum(stories: &[RawStory]) -> (f64, Vec<RawStory>) {
    if stories.is_empty() {
        return (0.0, Vec::new());
    }
    let gl = stories
        .iter()
        .find(|s| {
            let low = s.name.to_ascii_lowercase();
            low.contains("ground") || low == "gf" || low.contains("plinth") || s.index == 0
        })
        .or_else(|| stories.iter().find(|s| !s.is_basement_hint))
        .map(|s| s.level_m)
        .unwrap_or(stories[0].level_m);

    let normalized = stories
        .iter()
        .map(|s| RawStory {
            index: s.index,
            name: s.name.clone(),
            level_m: ((s.level_m - gl) * 1000.0).round() / 1000.0,
            is_basement_hint: s.is_basement_hint || (s.level_m - gl) < -0.5,
            is_roof_hint: s.is_roof_hint,
        })
        .collect();
    (gl, normalized)
}

/// Convert a length from Archicad working units ("mm", "cm", "m", "ft", "in") to meters.
pub fn to_meters(value: f64, unit: &str) -> f64 {
    match unit.trim().to_ascii_lowercase().as_str() {
        "mm" | "millimeter" | "millimeters" => value / 1000.0,
        "cm" | "centimeter" | "centimeters" => value / 100.0,
        "ft" | "foot" | "feet" => value * 0.3048,
        "in" | "inch" | "inches" => value * 0.0254,
        _ => value,
    }
}

pub fn eval_numeric(op: &str, measured: f64, threshold: &Value) -> bool {
    let t_num = threshold.as_f64();
    match op {
        ">=" | "gte" => t_num.map(|t| measured + 1e-6 >= t).unwrap_or(true),
        ">" | "gt" => t_num.map(|t| measured > t + 1e-6).unwrap_or(true),
        "<=" | "lte" => t_num.map(|t| measured - 1e-6 <= t).unwrap_or(true),
        "<" | "lt" => t_num.map(|t| measured < t - 1e-6).unwrap_or(true),
        "==" | "eq" => t_num
            .map(|t| {
                if (t - 0.0).abs() < 1e-9 || (t - 1.0).abs() < 1e-9 {
                    (measured.round() as i64) == (t.round() as i64)
                } else {
                    (measured - t).abs() <= 1e-6
                }
            })
            .unwrap_or(true),
        "between" => {
            if let Some(arr) = threshold.as_array() {
                if arr.len() >= 2 {
                    let lo = arr[0].as_f64().unwrap_or(f64::NEG_INFINITY);
                    let hi = arr[1].as_f64().unwrap_or(f64::INFINITY);
                    return measured + 1e-6 >= lo && measured - 1e-6 <= hi;
                }
            }
            true
        }
        _ => true,
    }
}

fn param_aliases(key: &str) -> &'static [&'static str] {
    match key {
        "parapet_min_thickness_m" => &["parapet_wall_thickness_m"],
        "parapet_max_height_m" => &["parapet_height_m"],
        "building_max_length_m" => &["building_length_without_expansion_joint_m"],
        "bath_shower_count" => &["bathing_place_count"],
        "corridor_width_m" => &["corridor_min_width_m"],
        "staircase_width_m" => &["stair_width_m", "stair_min_width_m"],
        "max_compartment_area_sqm" => &["max_floor_compartment_area_sqm"],
        "unilateral_daylight_depth_ratio" => &["daylighting_depth_to_window_head_ratio"],
        _ => &[],
    }
}

fn resolve_param_entry<'a>(params_obj: &'a Value, key: &str) -> Option<&'a Value> {
    if let Some(v) = params_obj.get(key) {
        return Some(v);
    }
    for alias in param_aliases(key) {
        if let Some(v) = params_obj.get(*alias) {
            return Some(v);
        }
    }
    None
}

fn param_val(params_obj: &Value, key: &str) -> Option<f64> {
    let entry = resolve_param_entry(params_obj, key)?;
    entry
        .get("value")
        .and_then(|v| {
            v.as_f64()
                .or_else(|| v.as_bool().map(|b| if b { 1.0 } else { 0.0 }))
                .or_else(|| v.as_str().and_then(|s| s.parse().ok()))
        })
        .or_else(|| entry.as_f64())
        .or_else(|| entry.as_bool().map(|b| if b { 1.0 } else { 0.0 }))
}

fn param_str(params_obj: &Value, key: &str) -> Option<String> {
    let entry = resolve_param_entry(params_obj, key)?;
    entry
        .get("value")
        .and_then(|v| v.as_str())
        .or_else(|| entry.as_str())
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
}

fn build_profile(occ: &str, params_obj: &Value) -> Value {
    let h = param_val(params_obj, "building_height_m");
    let storeys = param_val(params_obj, "floor_count").map(|v| v.round() as i64);
    let basements = param_val(params_obj, "basement_count").map(|v| v.round() as i64).unwrap_or(0);
    let stair_count = param_val(params_obj, "stair_count").map(|v| v.round() as i64).unwrap_or(1).max(1);
    let max_floor_area = param_val(params_obj, "max_compartment_area_sqm");
    let pop_m = param_val(params_obj, "male_population");
    let pop_f = param_val(params_obj, "female_population");
    let total_pop = match (pop_m, pop_f) {
        (Some(m), Some(f)) => Some((m + f).round() as i64),
        (Some(m), None) => Some(m.round() as i64),
        (None, Some(f)) => Some(f.round() as i64),
        (None, None) => param_val(params_obj, "occupant_load").map(|v| v.round() as i64),
    };
    let is_sprinklered_explicit = param_val(params_obj, "is_sprinklered").is_some();
    let is_sprinklered = param_val(params_obj, "is_sprinklered").map(|v| v > 0.5).unwrap_or(false);
    let is_high_rise = h.map(|x| x > 15.0).unwrap_or(false);
    let flag_or = |key: &str, default_val: bool| -> bool {
        param_val(params_obj, key).map(|v| v >= 0.5).unwrap_or(default_val)
    };
    let has_parapet_walls = flag_or(
        "has_parapet_walls",
        param_val(params_obj, "parapet_min_thickness_m").is_some()
            || param_val(params_obj, "parapet_max_height_m").is_some(),
    );
    let has_escalator = flag_or(
        "has_escalator",
        param_val(params_obj, "escalator_clear_height_m").is_some()
            || param_val(params_obj, "escalator_step_width_m").is_some(),
    );
    let has_external_stair = flag_or(
        "has_external_stair",
        param_val(params_obj, "external_stair_width_m").is_some(),
    );
    let has_exit_ramp = flag_or(
        "has_exit_ramp",
        param_val(params_obj, "exit_ramp_max_slope_pct").is_some()
            || param_val(params_obj, "exit_ramp_slope_pct").is_some(),
    );
    let has_stairs = stair_count > 0 && param_val(params_obj, "stair_count").map(|v| v > 0.0).unwrap_or(true);
    let occ_low = occ.to_ascii_lowercase();
    let occ_sub = param_str(params_obj, "occupancy_subdivision").unwrap_or_default();
    let occ_sub_low = occ_sub.to_ascii_lowercase();
    let construction_type = param_str(params_obj, "construction_type");
    let requires_two_exits = is_high_rise
        || occ_low == "business"
        || max_floor_area.map(|a| a >= 500.0).unwrap_or(false);
    let table_6_applies = basements > 0
        || matches!(
            occ_low.as_str(),
            "institutional" | "mercantile" | "assembly" | "business" | "industrial" | "storage" | "hazardous"
        )
        || occ_sub_low.contains("hotel")
        || occ_sub_low.contains("a-iv")
        || occ_sub_low.contains("a-v");
    let requires_fire_water_tank = if occ_low == "residential" && !occ_sub_low.contains("hotel") {
        h.map(|x| x >= 15.0).unwrap_or(false) || max_floor_area.map(|a| a >= 500.0).unwrap_or(false)
    } else {
        true
    };
    let occ_code = match occ_low.as_str() {
        "educational" => "B",
        "institutional" => "C",
        "assembly" => "D",
        "business" => "E",
        "mercantile" => "F",
        "industrial" => "G",
        "storage" => "H",
        "hazardous" => "J",
        _ => "A",
    };
    json!({
        "occupancy": occ,
        "occupancy_code": occ_code,
        "occupancy_subdivision": occ_sub,
        "construction_type": construction_type,
        "block_type": param_str(params_obj, "block_type").unwrap_or_else(|| "covered_building".into()),
        "lift_bank_arrangement": param_str(params_obj, "lift_bank_arrangement").unwrap_or_else(|| "dual_line".into()),
        "dwelling_unit_count": param_val(params_obj, "dwelling_unit_count").map(|v| v.round() as i64),
        "fixtures_modeled": flag_or("fixtures_modeled", true),
        "height_m": h,
        "is_high_rise": is_high_rise,
        "storeys": storeys,
        "basement_count": basements,
        "stair_count": stair_count,
        "max_floor_area_sqm": max_floor_area,
        "male_population": pop_m,
        "female_population": pop_f,
        "population": total_pop.unwrap_or(0),
        "has_population": total_pop.is_some(),
        "is_sprinklered": is_sprinklered,
        "is_sprinklered_explicit": is_sprinklered_explicit,
        "is_sprinklered_defaulted": !is_sprinklered_explicit,
        "has_stairs": has_stairs,
        "has_stairs_or_ramp": has_stairs || has_exit_ramp,
        "has_parapet_walls": has_parapet_walls,
        "has_low_glazing": flag_or("has_low_glazing", false),
        "has_escalator": has_escalator,
        "has_external_stair": has_external_stair,
        "has_exit_ramp": has_exit_ramp,
        "requires_two_exits": requires_two_exits,
        "requires_fire_water_tank": requires_fire_water_tank,
        "table_6_applies": table_6_applies,
        "has_rooms": flag_or("has_rooms", true),
        "has_wide_room_7m": flag_or("has_wide_room_7m", false),
        "has_mech_parking": flag_or("has_mech_parking", false),
        "has_oht": flag_or("has_oht", false),
        "has_ugt": flag_or("has_ugt", false),
        "has_substation": flag_or("has_substation", false),
        "has_turnstiles": flag_or("has_turnstiles", false),
        "has_spiral_stair": flag_or("has_spiral_stair", false),
        "has_utility_room": flag_or("has_utility_room", false),
        "has_commercial_kitchen": flag_or("has_commercial_kitchen", false),
        "has_false_ceiling_over_800mm": flag_or("has_false_ceiling_over_800mm", false),
        "has_atrium": flag_or("has_atrium", false),
        "has_ev_parking": flag_or("has_ev_parking", false),
        "has_basement_parking": flag_or("has_basement_parking", false),
        "has_basement_parking_direct_approach": flag_or("has_basement_parking_direct_approach", false),
        "has_fire_wall_openings": flag_or("has_fire_wall_openings", false),
        "has_destination_control": flag_or("has_destination_control", false),
        "has_edu_room_over_45_persons": flag_or("has_edu_room_over_45_persons", false),
        "is_mixed_use_mall": flag_or("is_mixed_use_mall", false),
        "apartments_have_balconies": flag_or("apartments_have_balconies", false),
        "uses_refuge_spaces_d42b": flag_or("uses_refuge_spaces_d42b", false),
        "is_asm_under_150": flag_or("is_asm_under_150", false),
    })
}

enum TableOutcome {
    Threshold {
        value: Value,
        req_text: String,
        unverified: bool,
    },
    Missing {
        req_text: String,
        unverified: bool,
        message: String,
    },
    NotApplicable(String),
    Prohibited(String),
}

/// Resolve dynamic SP 7 table threshold & human-readable label.
fn resolve_table_threshold(
    rule: &Value,
    profile: &Value,
    tables: &HashMap<String, Value>,
) -> TableOutcome {
    let Some(tl) = rule.get("table_lookup").and_then(|v| v.as_object()) else {
        return TableOutcome::Missing {
            req_text: "Threshold missing".into(),
            unverified: false,
            message: "Threshold missing.".into(),
        };
    };
    let mode = tl.get("mode").and_then(|v| v.as_str()).unwrap_or("");
    let t_file = tl.get("table_file").and_then(|v| v.as_str()).unwrap_or("");
    let t_data = tables.get(t_file);
    let mut unverified = t_data
        .map(|d| !d["verified"].as_bool().unwrap_or(false))
        .unwrap_or(false);
    let rows = t_data
        .and_then(|d| d.get("rows"))
        .and_then(|v| v.as_array())
        .cloned()
        .unwrap_or_default();

    let occ_code = profile["occupancy_code"].as_str().unwrap_or("A");
    let occ_name = profile["occupancy"].as_str().unwrap_or("Residential");
    let occ_sub = profile["occupancy_subdivision"].as_str().unwrap_or("");
    let occ_sub_low = occ_sub.to_ascii_lowercase();
    let con_type = profile["construction_type"].as_str();
    let is_spr_explicit = profile["is_sprinklered_explicit"].as_bool().unwrap_or(false);
    let is_spr = profile["is_sprinklered"].as_bool().unwrap_or(false);
    let storeys = profile["storeys"].as_i64().unwrap_or(1).max(1) as f64;
    let stair_count = profile["stair_count"].as_i64().unwrap_or(1) as f64;
    let basements = profile["basement_count"].as_i64().unwrap_or(0);
    let height_m = profile["height_m"].as_f64().unwrap_or(0.0);
    let max_floor_area = profile["max_floor_area_sqm"].as_f64().unwrap_or(0.0);
    let has_pop = profile["has_population"].as_bool().unwrap_or(false);
    let total_pop = profile["population"].as_i64().unwrap_or(0) as f64;

    match mode {
        "block_max_length_m" => {
            let btype = profile["block_type"].as_str().unwrap_or("covered_building");
            if btype.eq_ignore_ascii_case("open_gantry") {
                TableOutcome::Threshold {
                    value: json!(120.0),
                    req_text: "<= 120 m (Open Gantry)".into(),
                    unverified: false,
                }
            } else {
                TableOutcome::Threshold {
                    value: json!(180.0),
                    req_text: "<= 180 m (Covered Building)".into(),
                    unverified: false,
                }
            }
        }
        "lift_lobby_depth_ratio" => {
            let arr = profile["lift_bank_arrangement"].as_str().unwrap_or("dual_line");
            if arr.eq_ignore_ascii_case("single_line") || arr.eq_ignore_ascii_case("in_line") {
                TableOutcome::Threshold {
                    value: json!(0.75),
                    req_text: ">= 0.75x car depth (In-line bank)".into(),
                    unverified: false,
                }
            } else {
                TableOutcome::Threshold {
                    value: json!(1.5),
                    req_text: ">= 1.50x car depth (Dual-line bank)".into(),
                    unverified: false,
                }
            }
        }
        "potable_water_min" => {
            if occ_code == "A" {
                TableOutcome::Threshold {
                    value: json!(1),
                    req_text: "== 1 (Potable water supply confirmed)".into(),
                    unverified: false,
                }
            } else if !has_pop {
                TableOutcome::Missing {
                    req_text: ">= 1 drinking water station (Table 1-15)".into(),
                    unverified,
                    message: "Enter male_population / female_population for drinking water fountain count.".into(),
                }
            } else {
                let ppf = if occ_code == "B" || occ_sub_low.contains("hostel") { 50.0 } else { 100.0 };
                let req = (total_pop / ppf).ceil().max(1.0);
                TableOutcome::Threshold {
                    value: json!(req),
                    req_text: format!(">= {req} (1 per {ppf} persons)"),
                    unverified,
                }
            }
        }
        "residential_per_dwelling_unit" => {
            if let Some(units) = profile["dwelling_unit_count"].as_i64() {
                let req = units.max(1) as f64;
                TableOutcome::Threshold {
                    value: json!(req),
                    req_text: format!(">= {req} (1 per dwelling unit)"),
                    unverified: false,
                }
            } else {
                TableOutcome::Missing {
                    req_text: ">= 1 per dwelling unit".into(),
                    unverified: false,
                    message: "Enter dwelling_unit_count in Step 2.".into(),
                }
            }
        }
        "dead_end_corridor_m" => {
            let lim = if matches!(occ_code, "B" | "C" | "D")
                || (occ_code == "F" && profile["is_mixed_use_mall"].as_bool().unwrap_or(false))
            {
                6.0
            } else {
                15.0
            };
            TableOutcome::Threshold {
                value: json!(lim),
                req_text: format!("<= {lim} m ({occ_name})"),
                unverified: false,
            }
        }
        "stair_min_width_by_occupancy_m" => {
            let (lim, lbl) = if occ_code == "A" {
                if occ_sub_low.contains("row") {
                    (0.75, "2-storey Row Housing")
                } else if occ_sub_low.contains("1-2") || occ_sub_low.contains("family") {
                    (1.00, "1-2 Family Dwelling")
                } else if occ_sub_low.contains("hotel") || occ_sub_low.contains("a-iv") || occ_sub_low.contains("a-v") {
                    (1.50, "Residential Hotel A-IV/A-V")
                } else if occ_sub_low.contains("a-i") || occ_sub_low.contains("a-ii") || occ_sub_low.contains("a-iii") || occ_sub_low.contains("apartment") || occ_sub_low.contains("lodging") || occ_sub_low.contains("hostel") {
                    (1.25, "Residential A-I/A-II/A-III")
                } else {
                    return TableOutcome::Missing {
                        req_text: ">= 1.00 / 1.25 / 1.50 m (select Residential sub-division)".into(),
                        unverified: false,
                        message: "Select Residential sub-division (1-2 Family, A-I/A-II/A-III, or Hotel A-IV/A-V) in Step 2.".into(),
                    };
                }
            } else if occ_code == "D" {
                if profile["is_asm_under_150"].as_bool().unwrap_or(false) {
                    (1.50, "Assembly (< 150 persons)")
                } else {
                    (2.00, "Assembly")
                }
            } else if occ_code == "C" {
                (2.00, "Institutional")
            } else {
                (1.50, occ_name)
            };
            TableOutcome::Threshold {
                value: json!(lim),
                req_text: format!(">= {lim} m ({lbl})"),
                unverified: false,
            }
        }
        "max_travel_distance_m" | "common_path_m" => {
            if con_type.is_none() || !is_spr_explicit {
                return TableOutcome::Missing {
                    req_text: "Table 4 (requires Construction Type & Sprinklered status)".into(),
                    unverified,
                    message: "Confirm Construction Type (Type 1-4) and Sprinklered (Yes/No) in Step 2.".into(),
                };
            }
            let ct = con_type.unwrap_or("Type 1");
            let is_t34 = ct.contains("3") || ct.contains("4");
            let col = match (is_t34, is_spr) {
                (false, true) => "type_1_2_sprinklered_m",
                (false, false) => "type_1_2_unsprinklered_m",
                (true, true) => "type_3_4_sprinklered_m",
                (true, false) => "type_3_4_unsprinklered_m",
            };
            let row = rows.iter().find(|r| r["occupancy_group"].as_str() == Some(occ_code));
            let cell = row.and_then(|r| r.get(col));
            if cell.map(|v| v.is_null()).unwrap_or(false) {
                return TableOutcome::Prohibited(format!(
                    "Combination ({occ_name}, {ct}, {}) is not permitted under Table 4.",
                    if is_spr { "Sprinklered" } else { "Unsprinklered" }
                ));
            }
            let raw_dist = cell.and_then(|v| v.as_f64()).unwrap_or(30.0);
            let spr_lbl = if is_spr { "Sprinklered" } else { "Unsprinklered" };
            if mode == "max_travel_distance_m" {
                TableOutcome::Threshold {
                    value: json!(raw_dist),
                    req_text: format!("<= {raw_dist} m (Table 4, {ct} {spr_lbl})"),
                    unverified,
                }
            } else {
                let mut lim = (0.5 * raw_dist * 100.0).round() / 100.0;
                if matches!(occ_code, "C" | "D" | "F") {
                    lim = lim.min(30.0);
                }
                TableOutcome::Threshold {
                    value: json!(lim),
                    req_text: format!("<= {lim} m (50% of Table 4, {ct} {spr_lbl})"),
                    unverified,
                }
            }
        }
        "corridor_capacity_width_m" => {
            let min_floor = tl.get("min_floor_m").and_then(|v| v.as_f64()).unwrap_or(1.0);
            if !has_pop {
                return TableOutcome::Missing {
                    req_text: format!(">= {min_floor} m (enter population for Table 3)"),
                    unverified,
                    message: "Enter male_population / female_population in Step 2 for Table 3 corridor capacity.".into(),
                };
            }
            let mm_pp = rows
                .iter()
                .find(|r| r["occupancy_group"].as_str() == Some(occ_code))
                .and_then(|r| r["level_and_ramps_mm_per_person"].as_f64())
                .unwrap_or(6.5);
            let floor_pop = (total_pop / storeys).ceil();
            let lim = min_floor.max(((floor_pop * mm_pp / 1000.0) * 100.0).round() / 100.0);
            TableOutcome::Threshold {
                value: json!(lim),
                req_text: format!(">= {lim} m (Table 3: {mm_pp} mm/p, even-split/floor)"),
                unverified,
            }
        }
        "per_stair_capacity_width_m" => {
            if stair_count <= 0.0 {
                return TableOutcome::NotApplicable("No escape staircases modeled (stair_count = 0).".into());
            }
            if !has_pop {
                return TableOutcome::Missing {
                    req_text: "Table 3 stair capacity".into(),
                    unverified,
                    message: "Enter male_population / female_population for Table 3 stair capacity.".into(),
                };
            }
            let mm_pp = rows
                .iter()
                .find(|r| r["occupancy_group"].as_str() == Some(occ_code))
                .and_then(|r| r["stairways_mm_per_person"].as_f64())
                .unwrap_or(10.0);
            let floor_pop = (total_pop / storeys.max(1.0)).ceil();
            let per_stair = (((floor_pop * mm_pp / 1000.0) / stair_count) * 100.0).round() / 100.0;
            TableOutcome::Threshold {
                value: json!(per_stair),
                req_text: format!(">= {per_stair} m/stair (Table 3, even-split/floor)"),
                unverified,
            }
        }
        "max_compartment_area_sqm" => {
            if !is_spr_explicit {
                return TableOutcome::Missing {
                    req_text: "Table 6 (requires Sprinklered status)".into(),
                    unverified,
                    message: "Confirm Sprinklered (Yes/No) in Step 2 for Table 6 compartment limit.".into(),
                };
            }
            let col = if is_spr { "max_area_sprinklered_m2" } else { "max_area_unsprinklered_m2" };
            let wanted = match occ_code {
                "C" => "Hospitals",
                "F" => "Mercantile",
                "D" => "Assembly",
                "E" => "Business",
                "G" => "Industrial",
                "H" => "Warehouses",
                _ if occ_sub_low.contains("hotel") || occ_sub_low.contains("a-iv") || occ_sub_low.contains("a-v") => "Hotels",
                _ if basements > 0 => "Basements other than",
                _ => return TableOutcome::NotApplicable("Standard Residential A-I/A-II/A-III above-ground floors are not compartmented under Table 6.".into()),
            };
            let cell = rows
                .iter()
                .find(|r| {
                    r["building_category"]
                        .as_str()
                        .map(|s| s.to_ascii_lowercase().contains(&wanted.to_ascii_lowercase()))
                        .unwrap_or(false)
                })
                .and_then(|r| r.get(col));
            if let Some(s) = cell.and_then(|v| v.as_str()) {
                let sl = s.to_ascii_lowercase();
                if sl.contains("not essential") || sl.contains("not required") {
                    return TableOutcome::NotApplicable(format!("Table 6 specifies '{s}' for sprinklered {wanted}."));
                }
                if sl.contains("note") {
                    return TableOutcome::Missing {
                        req_text: format!("Table 6 ({s})"),
                        unverified,
                        message: format!("Table 6 requires Authority/Note 1 review for {wanted}."),
                    };
                }
            }
            let lim = cell.and_then(|v| v.as_f64()).unwrap_or(750.0);
            let spr_lbl = if is_spr { "Sprinklered" } else { "Unsprinklered" };
            TableOutcome::Threshold {
                value: json!(lim),
                req_text: format!("<= {lim} sqm (Table 6, {spr_lbl})"),
                unverified,
            }
        }
        "refuge_area_sqm" => {
            if occ_code == "A" && profile["apartments_have_balconies"].as_bool().unwrap_or(false) && height_m <= 60.0 {
                return TableOutcome::NotApplicable("Exempt under D-4.2: apartments with balconies <= 60 m.".into());
            }
            if profile["uses_refuge_spaces_d42b"].as_bool().unwrap_or(false) {
                return TableOutcome::NotApplicable("Using alternative D-4.2(b) refuge spaces.".into());
            }
            if profile["is_mixed_use_mall"].as_bool().unwrap_or(false) {
                if max_floor_area <= 0.0 {
                    return TableOutcome::Missing {
                        req_text: ">= max(100 sqm, 10% floor area) (6.4.2.2(j))".into(),
                        unverified,
                        message: "Missing floor area for mall refuge calculation (6.4.2.2(j)).".into(),
                    };
                }
                let req = 100.0_f64.max((0.10 * max_floor_area * 100.0).round() / 100.0);
                return TableOutcome::Threshold {
                    value: json!(req),
                    req_text: format!(">= {req} sqm (6.4.2.2(j) mixed-use mall)"),
                    unverified,
                };
            }
            if !has_pop {
                return TableOutcome::Missing {
                    req_text: ">= max(15 sqm, 0.3 sqm/p + wheelchair) (D-4.2)".into(),
                    unverified,
                    message: "Enter male_population / female_population to compute D-4.2 refuge area.".into(),
                };
            }
            let two_floor_pop = ((total_pop / storeys.max(1.0)) * 2.0).ceil();
            let wc_spaces = (two_floor_pop / 200.0).ceil();
            let req = (15.0_f64.max(two_floor_pop * 0.3 + wc_spaces * 0.9) * 100.0).round() / 100.0;
            TableOutcome::Threshold {
                value: json!(req),
                req_text: format!(">= {req} sqm (D-4.2)"),
                unverified,
            }
        }
        "atrium_acph" => {
            if let Some(ct) = con_type {
                if ct.contains("3") || ct.contains("4") {
                    return TableOutcome::Prohibited(format!("Atriums are permitted in Type 1 and Type 2 construction only (E-1(a)(1)); {ct} is prohibited."));
                }
            }
            if occ_code == "E" {
                TableOutcome::Threshold {
                    value: json!(6.0),
                    req_text: ">= 6 ACPH (Business, E-1(e))".into(),
                    unverified: false,
                }
            } else if occ_code == "D" || occ_sub_low.contains("hotel") || occ_sub_low.contains("a-iv") || occ_sub_low.contains("a-v") {
                TableOutcome::Threshold {
                    value: json!(8.0),
                    req_text: ">= 8 ACPH (Hotel/Assembly, E-1(e))".into(),
                    unverified: false,
                }
            } else {
                TableOutcome::Missing {
                    req_text: "Occupancy not listed in E-1(e)".into(),
                    unverified: false,
                    message: "Occupancy not listed in E-1(e); confirm atrium smoke exhaust ACPH with Authority.".into(),
                }
            }
        }
        "fire_water_tank_litres" => {
            if occ_code == "A" {
                if let Some(t7a) = tables.get("part_f_table_7a_residential_firefighting.json") {
                    unverified = unverified || !t7a["verified"].as_bool().unwrap_or(false);
                }
                if height_m < 15.0 && max_floor_area < 500.0 && !occ_sub_low.contains("hotel") {
                    return TableOutcome::NotApplicable("Table 7A requires no static firefighting water tank for low-rise residential (< 15 m and < 500 sqm).".into());
                }
            } else if height_m < 9.0 && max_floor_area < 500.0 && matches!(occ_code, "B" | "E" | "F") {
                return TableOutcome::NotApplicable("Tables 7B-7J require no static firefighting water tank for small low-rise floor area (< 500 sqm).".into());
            }
            let mut level = if height_m > 24.0 { "CL-3" } else { "HL-2" }.to_string();
            if occ_code != "A" {
                if let Some(t7) = tables.get("part_f_table_7b_to_7j_firefighting.json") {
                    unverified = unverified || !t7["verified"].as_bool().unwrap_or(false);
                    if let Some(t7_rows) = t7.get("rows").and_then(|v| v.as_array()) {
                        let matches: Vec<_> = t7_rows
                            .iter()
                            .filter(|r| r["occupancy_group"].as_str() == Some(occ_code))
                            .filter_map(|r| r["protection_level"].as_str())
                            .collect();
                        if let Some(picked) = if height_m > 24.0 || max_floor_area > 1000.0 {
                            matches.last()
                        } else {
                            matches.first()
                        } {
                            level = (*picked).to_string();
                        }
                    }
                }
            }
            let litres = rows
                .iter()
                .find(|r| r["level"].as_str() == Some(&level))
                .map(|r| {
                    let dur = r["duration_min_range"].get(0).and_then(|v| v.as_f64()).unwrap_or(60.0);
                    let flow = r["hose_flow_lpm"].as_f64().unwrap_or(900.0) * r["hose_streams"].as_f64().unwrap_or(1.0);
                    let spr = r["sprinkler_area_m2"].as_f64().unwrap_or(0.0) * r["sprinkler_density_mm_min"].as_f64().unwrap_or(0.0);
                    ((flow + spr) * dur).round()
                })
                .unwrap_or(50000.0);
            TableOutcome::Threshold {
                value: json!(litres),
                req_text: format!(">= {litres} L ({level}, Tables 7A-7J/7K/7M)"),
                unverified,
            }
        }
        "domestic_water_2day_litres" => {
            if !has_pop {
                return TableOutcome::Missing {
                    req_text: "Table 1 x 2 days".into(),
                    unverified,
                    message: "Enter male_population / female_population for Table 1 water demand.".into(),
                };
            }
            let target = match occ_code {
                "B" => "Schools/Educational (without boarding)",
                "C" => "Hospital (<= 100 beds)",
                "D" => "Restaurants",
                "F" => "Shopping and retail (mall) - Staff",
                _ => "Offices",
            };
            let l_per_day = rows
                .iter()
                .find(|r| {
                    r["building_type"]
                        .as_str()
                        .map(|s| s.to_ascii_lowercase().contains(&target.to_ascii_lowercase()))
                        .unwrap_or(false)
                })
                .and_then(|r| r["total_l_per_day"].as_f64())
                .unwrap_or(45.0);
            let req = (total_pop * l_per_day * 2.0).round();
            TableOutcome::Threshold {
                value: json!(req),
                req_text: format!(">= {req} L (2 days @ {l_per_day} L/p/day)"),
                unverified,
            }
        }
        "sanitary_cleaners_sink_count" => {
            let req = storeys.max(1.0);
            TableOutcome::Threshold {
                value: json!(req),
                req_text: format!(">= {req} (1 per floor, Table 1-15)"),
                unverified,
            }
        }
        "sanitary_wc_count" | "sanitary_urinal_count" | "sanitary_wash_basin_count" => {
            let m_pop = profile["male_population"].as_f64();
            let f_pop = profile["female_population"].as_f64();
            let (Some(m), Some(f)) = (m_pop, f_pop) else {
                return TableOutcome::Missing {
                    req_text: "Part E Table 1-15".into(),
                    unverified,
                    message: "Enter male_population and female_population in Step 2.".into(),
                };
            };
            let row = rows
                .iter()
                .find(|r| {
                    r["occupancy_group"]
                        .as_str()
                        .map(|s| s.eq_ignore_ascii_case(occ_name))
                        .unwrap_or(false)
                })
                .or_else(|| rows.iter().find(|r| r["occupancy_group"].as_str() == Some("Business")));
            let Some(row) = row else {
                return TableOutcome::Missing {
                    req_text: "Part E Table 1-15".into(),
                    unverified,
                    message: "Sanitary table row missing.".into(),
                };
            };
            let tref = row["table_ref"].as_str().unwrap_or("Table 1-15");
            if mode == "sanitary_wc_count" {
                let m_wc = if m > 0.0 { (m / row["male_persons_per_wc"].as_f64().unwrap_or(25.0)).ceil() } else { 0.0 };
                let f_wc = if f > 0.0 { (f / row["female_persons_per_wc"].as_f64().unwrap_or(15.0)).ceil() } else { 0.0 };
                let req = (m_wc + f_wc).max(1.0);
                TableOutcome::Threshold {
                    value: json!(req),
                    req_text: format!(">= {req} ({m_wc}M + {f_wc}F, {tref})"),
                    unverified,
                }
            } else if mode == "sanitary_urinal_count" {
                let exempt = row["male_urinal_exempt_up_to"].as_f64().unwrap_or(6.0);
                let req = if m <= exempt { 0.0 } else { (m / row["male_persons_per_urinal"].as_f64().unwrap_or(25.0)).ceil() };
                TableOutcome::Threshold {
                    value: json!(req),
                    req_text: format!(">= {req} ({m}M, {tref})"),
                    unverified,
                }
            } else {
                let req = ((m + f) / row["persons_per_wash_basin"].as_f64().unwrap_or(25.0)).ceil().max(1.0);
                TableOutcome::Threshold {
                    value: json!(req),
                    req_text: format!(">= {req} ({} persons, {tref})", m + f),
                    unverified,
                }
            }
        }
        _ => TableOutcome::Missing {
            req_text: "Threshold missing".into(),
            unverified,
            message: "Threshold missing.".into(),
        },
    }
}

fn rule_applies(rule: &Value, profile: &Value) -> bool {
    let Some(aw) = rule.get("applies_when").and_then(|v| v.as_object()) else {
        return true;
    };
    let occ_low = profile["occupancy"].as_str().unwrap_or("Residential").to_ascii_lowercase();
    let occ_sub_low = profile["occupancy_subdivision"].as_str().unwrap_or("").to_ascii_lowercase();
    let occ_matches = |s: &str| -> bool {
        let sl = s.to_ascii_lowercase();
        sl == occ_low || (!occ_sub_low.is_empty() && sl == occ_sub_low)
    };
    if let Some(allowed) = aw.get("occupancies").and_then(|v| v.as_array()) {
        let ok = allowed.iter().any(|x| x.as_str().map(occ_matches).unwrap_or(false));
        if !ok {
            return false;
        }
    }
    if let Some(excluded) = aw.get("occupancies_not").and_then(|v| v.as_array()) {
        let bad = excluded.iter().any(|x| x.as_str().map(occ_matches).unwrap_or(false));
        if bad {
            return false;
        }
    }

    if aw.get("exempt_lowrise_residential_a2_a4").and_then(|v| v.as_bool()).unwrap_or(false) {
        let h = profile["height_m"].as_f64().unwrap_or(0.0);
        if occ_low == "residential"
            && h < 15.0
            && (occ_sub_low.contains("a-ii") || occ_sub_low.contains("a-iv") || occ_sub_low.contains("1-2") || occ_sub_low.contains("apartment"))
        {
            return false;
        }
    }

    if let Some(cts) = aw.get("construction_types").and_then(|v| v.as_array()) {
        if let Some(ct) = profile["construction_type"].as_str() {
            let ok = cts.iter().any(|x| x.as_str().map(|s| s.eq_ignore_ascii_case(ct)).unwrap_or(false));
            if !ok {
                return false;
            }
        }
    }

    let h = profile["height_m"].as_f64();
    if let Some(min_gt) = aw.get("min_height_gt_m").and_then(|v| v.as_f64()) {
        if !h.map(|x| x > min_gt).unwrap_or(false) {
            return false;
        }
    }
    if let Some(max_h) = aw.get("max_height_m").and_then(|v| v.as_f64()) {
        if h.map(|x| x > max_h).unwrap_or(false) {
            return false;
        }
    }

    let storeys = profile["storeys"].as_i64();
    if let Some(min_s) = aw.get("min_storeys").and_then(|v| v.as_i64()) {
        if !storeys.map(|s| s >= min_s).unwrap_or(false) {
            return false;
        }
    }
    if let Some(min_s_gt) = aw.get("min_storeys_gt").and_then(|v| v.as_i64()) {
        if !storeys.map(|s| s > min_s_gt).unwrap_or(false) {
            return false;
        }
    }
    if let Some(max_s) = aw.get("max_storeys").and_then(|v| v.as_i64()) {
        if storeys.map(|s| s > max_s).unwrap_or(false) {
            return false;
        }
    }

    let basements = profile["basement_count"].as_i64().unwrap_or(0);
    if let Some(min_b) = aw.get("min_basements").or_else(|| aw.get("min_basement_count")).and_then(|v| v.as_i64()) {
        if basements < min_b {
            return false;
        }
    }

    for flag in [
        "has_stairs", "has_stairs_or_ramp", "has_parapet_walls", "has_low_glazing", "has_escalator",
        "has_external_stair", "has_exit_ramp", "requires_two_exits", "table_6_applies",
        "requires_fire_water_tank", "has_rooms", "has_wide_room_7m", "has_mech_parking",
        "has_oht", "has_ugt", "has_substation", "has_turnstiles", "has_spiral_stair",
        "has_utility_room", "has_commercial_kitchen", "has_false_ceiling_over_800mm",
        "has_atrium", "has_ev_parking", "has_basement_parking", "has_basement_parking_direct_approach",
        "has_fire_wall_openings", "has_destination_control", "has_edu_room_over_45_persons",
        "is_mixed_use_mall",
    ] {
        if let Some(want) = aw.get(flag).and_then(|v| v.as_bool()) {
            let actual = profile[flag].as_bool().unwrap_or(false);
            if actual != want {
                return false;
            }
        }
    }

    if aw.get("min_male_pop_for_urinal").and_then(|v| v.as_bool()).unwrap_or(false) {
        if occ_low == "business" && profile["male_population"].as_f64().unwrap_or(0.0) <= 6.0 {
            return false;
        }
    }
    true
}

pub fn handle_enrich_bim(cfg: &CoreConfig, body: &Value) -> InvokeResponse {
    let mut payload = if body.is_object() {
        body.clone()
    } else {
        json!({})
    };
    let rules = load_national_rules(cfg);
    let mut master = payload
        .get("parameters")
        .and_then(|v| v.as_object())
        .cloned()
        .unwrap_or_default();

    // Ensure every extracted param has how_found / location_label populated for Step 2 table
    for (_k, v) in master.iter_mut() {
        if let Some(obj) = v.as_object_mut() {
            if !obj.contains_key("how_found") {
                let src = obj.get("source").and_then(|x| x.as_str()).unwrap_or("Native Archicad ACAPI");
                obj.insert("how_found".into(), Value::String(src.to_string()));
            }
            if !obj.contains_key("location_label") {
                if let Some(loc) = obj.get("location").and_then(|x| x.as_str()) {
                    obj.insert("location_label".into(), Value::String(loc.to_string()));
                }
            }
        }
    }

    // Add unmodeled parameters from the 86 NBCS 2026 rules so Architect Inputs & +Add Manual Parameter work 1-to-1
    let mut essential_site = Vec::new();
    let mut seen_essential = std::collections::BTreeSet::new();
    let essential_keys = [
        "male_population",
        "female_population",
        "is_sprinklered",
        "plot_area_sqm",
        "front_road_width_m",
        "travel_distance_m",
        "max_dead_end_corridor_m",
        "parapet_wall_thickness_m",
        "parapet_height_m",
        "fire_resistance_rating_hr",
    ];

    // Always include population & sprinkler keys for occupant load, sanitary, and fire checks
    for (pk, lbl, unit) in [
        ("male_population", "Male Occupant Count", "persons"),
        ("female_population", "Female Occupant Count", "persons"),
        ("is_sprinklered", "Building Fully Sprinklered", "bool"),
    ] {
        master.entry(pk.to_string()).or_insert_with(|| {
            json!({
                "value": Value::Null,
                "unit": unit,
                "label": lbl,
                "category": "Occupant Load",
                "source": "Not in BIM",
            })
        });
    }

    for r in &rules {
        let param = r["parameter"].as_str().unwrap_or("").trim();
        if param.is_empty() {
            continue;
        }
        let unit = r["unit"].as_str().unwrap_or("");
        let cat = r["input_group"].as_str().or_else(|| r["part"].as_str()).unwrap_or("NBCS 2026");
        let lbl = r["title"].as_str().unwrap_or(param);
        let clause = r["clause"].as_str().unwrap_or("");

        master.entry(param.to_string()).or_insert_with(|| {
            json!({
                "value": Value::Null,
                "unit": unit,
                "label": lbl,
                "category": cat,
                "source": "Not in BIM",
            })
        });

        if essential_keys.contains(&param) && seen_essential.insert(param.to_string()) {
            essential_site.push(json!({
                "parameter": param,
                "label": lbl,
                "unit": unit,
                "clauses": [clause],
            }));
        }
    }

    let grouped_inputs = json!([
        {
            "group": "Essential Site, Fire & Specification Inputs",
            "fields": essential_site,
        }
    ]);

    if let Some(m) = payload.as_object_mut() {
        let mp = Value::Object(master);
        m.insert("parameters".into(), mp.clone());
        m.insert("master_parameters".into(), mp);
        m.insert("grouped_inputs".into(), grouped_inputs);
    }

    InvokeResponse::ok(payload)
}

pub fn handle_preview_inputs(body: &Value) -> InvokeResponse {
    let occ = body
        .get("occupancy_group")
        .and_then(|v| v.as_str())
        .unwrap_or("Residential");
    let params = body
        .get("parameters")
        .or_else(|| body.get("extracted_params"))
        .cloned()
        .unwrap_or_else(|| json!({}));
    InvokeResponse::ok(json!({
        "building_profile": build_profile(occ, &params),
        "grouped_inputs": [],
        "parameters": params,
    }))
}

pub fn handle_run_check(cfg: &CoreConfig, body: &Value) -> InvokeResponse {
    let start = std::time::Instant::now();
    let project_name = body
        .get("project_name")
        .and_then(|v| v.as_str())
        .filter(|s| !s.trim().is_empty())
        .unwrap_or("Archicad BIM Project");
    let drawing_no = body
        .get("drawing_no")
        .and_then(|v| v.as_str())
        .unwrap_or("BIM-MODEL");
    let file_name = body
        .get("sheet_title")
        .or_else(|| body.get("file_name"))
        .and_then(|v| v.as_str())
        .unwrap_or("Archicad Live BIM");
    let occ = body
        .get("occupancy_group")
        .and_then(|v| v.as_str())
        .unwrap_or("Residential");
    let extracted_params = body
        .get("parameters")
        .or_else(|| body.get("extracted_params"))
        .cloned()
        .unwrap_or_else(|| json!({}));

    let profile = build_profile(occ, &extracted_params);
    let project_attrs = json!({
        "drawing_no": drawing_no,
        "occupancy_group": occ,
        "building_profile": profile,
    });

    let rules = load_national_rules(cfg);
    let tables = load_tables(cfg);
    let run_id = format!("RUN-{}", &Uuid::new_v4().simple().to_string()[..10].to_uppercase());
    let mut findings = Vec::new();
    let mut pass_count = 0usize;
    let mut fail_count = 0usize;
    let mut review_count = 0usize;
    let mut missing_count = 0usize;
    let mut na_count = 0usize;

    let fixtures_modeled = profile["fixtures_modeled"].as_bool().unwrap_or(true);
    let occ_code = profile["occupancy_code"].as_str().unwrap_or("A");

    for (idx, r) in rules.iter().enumerate() {
        let rule_id = r["id"]
            .as_str()
            .or_else(|| r["rule_id"].as_str())
            .unwrap_or("RULE")
            .to_string();
        let mut param_key = r["parameter"].as_str().unwrap_or("").to_string();
        let mut op = r["comparator"]
            .as_str()
            .or_else(|| r["operator"].as_str())
            .unwrap_or(">=");
        let mut threshold = r.get("threshold").cloned().unwrap_or(Value::Null);
        let title = r["title"].as_str().unwrap_or(&rule_id).to_string();
        let clause = r["clause"].as_str().unwrap_or("NBC 2026").to_string();
        let unit = r["unit"].as_str().unwrap_or("").to_string();
        let severity = r["severity"].as_str().unwrap_or("Major").to_string();
        let page_num = r["page"].as_i64().unwrap_or(1);

        // Rule 18: for Residential, evaluate potable_water_supply_provided == 1
        if rule_id == "NBC_E1_3_1_1_POTABLE_WATER_MIN" && occ_code == "A" {
            param_key = "potable_water_supply_provided".to_string();
            op = "==";
        }

        let param_entry = resolve_param_entry(&extracted_params, &param_key);
        let mut measured = param_val(&extracted_params, &param_key);
        let raw_extra = param_entry.cloned().unwrap_or_else(|| json!({}));
        let is_estimate_param = raw_extra.get("is_estimate").and_then(|v| v.as_bool()).unwrap_or(false);

        let mut req_text_override: Option<String> = None;
        let mut table_missing_msg: Option<String> = None;
        let mut table_na_msg: Option<String> = None;
        let mut table_prohibited_msg: Option<String> = None;
        let mut unverified_table = false;
        if threshold.is_null() && r.get("table_lookup").is_some() {
            match resolve_table_threshold(r, &profile, &tables) {
                TableOutcome::Threshold { value, req_text, unverified } => {
                    threshold = value;
                    req_text_override = Some(req_text);
                    unverified_table = unverified;
                }
                TableOutcome::Missing { req_text, unverified, message } => {
                    req_text_override = Some(req_text);
                    unverified_table = unverified;
                    table_missing_msg = Some(message);
                }
                TableOutcome::NotApplicable(msg) => {
                    table_na_msg = Some(msg);
                }
                TableOutcome::Prohibited(msg) => {
                    table_prohibited_msg = Some(msg);
                }
            }
        }

        // Rule-specific threshold / compound overrides
        if rule_id == "NBC_D5B_8_3_ESCALATOR_STEP_WIDTH"
            && param_val(&extracted_params, "is_moving_walk_lte_6deg").map(|v| v >= 0.5).unwrap_or(false)
        {
            threshold = json!([0.58, 1.65]);
            req_text_override = Some("between [0.58, 1.65] m (Moving walk <= 6 deg)".into());
        } else if rule_id == "NBC_F_3_5_7_3_4_DUCTWORK_FIRE_RATING" {
            if param_val(&extracted_params, "ducts_cross_compartment_without_dampers").map(|v| v >= 0.5).unwrap_or(false) {
                threshold = json!(120.0);
                req_text_override = Some(">= 120 min (crossing compartments without dampers)".into());
            } else {
                threshold = json!(30.0);
                req_text_override = Some(">= 30 min (within compartment; pending SP 7 p. 2763 check)".into());
                unverified_table = true;
            }
        } else if rule_id == "NBC_F_D2_HIGHRISE_FIREFIGHTING_SHAFTS" {
            if let Some(comp) = param_val(&extracted_params, "max_compartments_per_floor") {
                let req = if comp >= 3.0 { 2.0 } else { 1.0 };
                threshold = json!(req);
                req_text_override = Some(format!(">= {req} shaft(s) ({} compartments/floor)", comp.round() as i64));
            } else if rule_applies(r, &profile) {
                table_missing_msg = Some("Enter max_compartments_per_floor in Step 2 (2 shafts required if >= 3 compartments).".into());
            }
        } else if rule_id == "NBC_F_4_6_2_BASEMENT_SMOKE_VENT" && rule_applies(r, &profile) {
            match param_str(&extracted_params, "basement_vent_mode").as_deref() {
                Some("mechanical") => {
                    param_key = "basement_mech_vent_acph".to_string();
                    measured = param_val(&extracted_params, "basement_mech_vent_acph");
                    threshold = json!(12.0);
                    op = ">=";
                    req_text_override = Some(">= 12.0 ACPH (Mechanical exhaust, 4.6.2(b))".into());
                }
                Some("natural") => {
                    threshold = json!(2.5);
                    op = ">=";
                    req_text_override = Some(">= 2.5% floor area (Natural vents, 4.6.2(b))".into());
                }
                _ => {
                    table_missing_msg = Some("Select basement_vent_mode ('natural' or 'mechanical') in Step 2.".into());
                }
            }
        }

        let is_mep_fixture_param = matches!(
            param_key.as_str(),
            "wc_count" | "urinal_count" | "wash_basin_count" | "kitchen_sink_count" | "bath_shower_count" | "cleaners_sink_count" | "drinking_water_count"
        );

        let (status, note) = if !rule_applies(r, &profile) {
            na_count += 1;
            ("NOT_APPLICABLE", "Not applicable for this building profile.".to_string())
        } else if let Some(namsg) = table_na_msg {
            na_count += 1;
            ("NOT_APPLICABLE", namsg)
        } else if let Some(pmsg) = table_prohibited_msg {
            fail_count += 1;
            ("FAIL", pmsg)
        } else if rule_id == "NBC_F_4_4_2_4_3_4_SPIRAL_STAIR_DIA" && profile["height_m"].as_f64().unwrap_or(0.0) > 9.0 {
            fail_count += 1;
            ("FAIL", "Spiral staircases are prohibited in buildings exceeding 9.0 m height (4.4.2.4.3.4(j)).".to_string())
        } else if rule_id == "NBC_F_3_5_4_2_FIRE_WALL_DOOR_AREA" && profile["construction_type"].is_null() {
            missing_count += 1;
            ("INSUFFICIENT_DATA", "Confirm Construction Type (Type 1-4) in Step 2.".to_string())
        } else if is_mep_fixture_param && !fixtures_modeled {
            missing_count += 1;
            ("INSUFFICIENT_DATA", "Zero sanitary objects detected in BIM; confirm fixtures in Step 2 or model MEP objects.".to_string())
        } else if let Some(tmsg) = table_missing_msg {
            missing_count += 1;
            ("INSUFFICIENT_DATA", tmsg)
        } else if rule_id == "NBC_F_4_2_19_5_BASEMENT_CLEAR_HEIGHT" {
            // Rule 62: 3.4 m citation unverified in SP 7 p. 2769; never hard Critical FAIL
            if measured.is_some() {
                review_count += 1;
                ("REVIEW_REQUIRED", "3.4 m basement clear height citation unverified in SP 7 p. 2769; upper-bound estimate shown.".to_string())
            } else {
                missing_count += 1;
                ("INSUFFICIENT_DATA", "Missing basement clear height.".to_string())
            }
        } else if rule_id == "NBC_F_G5_BASEMENT_PARKING_STAIR_DIST" {
            let dist = param_val(&extracted_params, "parking_max_stair_dist_m");
            let width = param_val(&extracted_params, "parking_escape_stair_width_m");
            match (dist, width) {
                (Some(d), Some(w)) => {
                    let ok_d = eval_numeric("<=", d, &json!(45.0));
                    let ok_w = eval_numeric(">=", w, &json!(1.25));
                    req_text_override = Some("<= 45.0 m & stair >= 1.25 m (G-5(f))".into());
                    if ok_d && ok_w {
                        pass_count += 1;
                        ("PASS", "Compliant (85a <= 45.0 m & 85b >= 1.25 m)".to_string())
                    } else {
                        fail_count += 1;
                        ("FAIL", format!("85a dist={d}m (<=45), 85b stair={w}m (>=1.25)."))
                    }
                }
                _ => {
                    missing_count += 1;
                    ("INSUFFICIENT_DATA", "Enter both parking_max_stair_dist_m and parking_escape_stair_width_m in Step 2.".to_string())
                }
            }
        } else if rule_id == "NBC_F_G6_EV_PARKING_COMPARTMENT_AREA" {
            let area = param_val(&extracted_params, "ev_basement_compartment_sqm");
            let lvl = param_val(&extracted_params, "ev_parking_lowest_basement_level");
            match (area, lvl) {
                (Some(a), Some(l)) => {
                    let ok_a = eval_numeric("<=", a, &json!(1000.0));
                    let ok_l = eval_numeric("<=", l, &json!(1.0));
                    req_text_override = Some("<= 1000 sqm & level <= B1 (G-6)".into());
                    if ok_a && ok_l {
                        pass_count += 1;
                        ("PASS", "Compliant (area <= 1000 sqm & restricted to B1 or above)".to_string())
                    } else {
                        fail_count += 1;
                        ("FAIL", format!("EV compartment area={a} sqm (<=1000), lowest basement=B{} (<=B1).", l.round() as i64))
                    }
                }
                _ => {
                    missing_count += 1;
                    ("INSUFFICIENT_DATA", "Enter ev_basement_compartment_sqm and ev_parking_lowest_basement_level in Step 2.".to_string())
                }
            }
        } else if let Some(m) = measured {
            if threshold.is_null() {
                missing_count += 1;
                (
                    "INSUFFICIENT_DATA",
                    r["missing_data_message"]
                        .as_str()
                        .unwrap_or("Threshold table data missing.")
                        .to_string(),
                )
            } else if eval_numeric(op, m, &threshold) {
                if unverified_table || is_estimate_param {
                    review_count += 1;
                    let msg = if is_estimate_param {
                        "Verify against site conditions or structural details.".to_string()
                    } else {
                        "Verify against printed NBC 2026 table.".to_string()
                    };
                    ("REVIEW_REQUIRED", msg)
                } else if rule_id == "NBC_F_4_4_2_4_3_5_EXIT_RAMP_SLOPE" && m > 8.0 {
                    pass_count += 1;
                    ("PASS", "Meets 1 in 12 (8.33%); exceeds rounded 8.0% text.".to_string())
                } else {
                    pass_count += 1;
                    ("PASS", "Compliant".to_string())
                }
            } else {
                fail_count += 1;
                (
                    "FAIL",
                    r["fix_message"]
                        .as_str()
                        .unwrap_or("Adjust BIM geometry or parameter to meet threshold.")
                        .to_string(),
                )
            }
        } else {
            missing_count += 1;
            (
                "INSUFFICIENT_DATA",
                r["missing_data_message"]
                    .as_str()
                    .unwrap_or("Missing BIM or architect input.")
                    .to_string(),
            )
        };

        // Tag per-element diagnostics (failing_guids / all_guids / items) for Archicad highlight & zoom
        let mut tagged_items = Vec::new();
        let mut failing_guids = Vec::new();
        let mut all_guids = Vec::new();
        if let Some(arr) = raw_extra.get("items").and_then(|v| v.as_array()) {
            for item in arr {
                let mut item_obj = item.clone();
                let guid = item
                    .get("guid")
                    .and_then(|v| v.as_str())
                    .unwrap_or("")
                    .trim()
                    .to_string();
                let val_opt = item
                    .get("value")
                    .and_then(|v| v.as_f64().or_else(|| v.as_str().and_then(|s| s.parse().ok())));
                let item_ok = val_opt.map(|v| eval_numeric(op, v, &threshold)).unwrap_or(true);
                let item_st = if item_ok { "PASS" } else { "FAIL" };
                if let Some(m) = item_obj.as_object_mut() {
                    m.insert("status".into(), Value::String(item_st.into()));
                }
                if !guid.is_empty() {
                    all_guids.push(Value::String(guid.clone()));
                    if !item_ok {
                        failing_guids.push(Value::String(guid));
                    }
                }
                tagged_items.push(item_obj);
            }
        }
        let first_guid = failing_guids
            .first()
            .or_else(|| all_guids.first())
            .cloned()
            .unwrap_or(Value::Null);
        let bbox = json!({
            "guid": first_guid,
            "all_guids": all_guids,
            "failing_guids": failing_guids,
            "items": tagged_items,
        });

        let mut required_text = if let Some(rt) = req_text_override {
            rt
        } else if threshold.is_null() {
            op.to_string()
        } else {
            format!("{op} {threshold}")
        };
        if unverified_table {
            required_text.push_str(" (Verify against printed NBC 2026 table.)");
        }

        findings.push(json!({
            "id": format!("{run_id}-{idx}"),
            "issue_code": format!("NBC-{:03}", idx + 1),
            "rule_id": rule_id,
            "pack_name": "NBCS 2026 (SP 7)",
            "rule_code": clause,
            "clause_id": clause,
            "rule_title": title,
            "severity": severity,
            "status": status,
            "measured_value": measured,
            "required_text": required_text,
            "unit": unit,
            "page_number": page_num,
            "source_page": page_num,
            "bbox": bbox,
            "extra": raw_extra,
            "location_label": raw_extra.get("location_label").or_else(|| raw_extra.get("location")).or_else(|| raw_extra.get("source")).and_then(|v| v.as_str()),
            "remediation_note": note,
        }));
    }

    let duration_ms = start.elapsed().as_secs_f64() * 1000.0;
    let counts = json!({
        "TOTAL": findings.len(),
        "PASS": pass_count,
        "FAIL": fail_count,
        "REVIEW_REQUIRED": review_count,
        "INSUFFICIENT_DATA": missing_count,
        "NOT_APPLICABLE": na_count,
    });
    let created_at = Utc::now().to_rfc3339();

    if let Ok(conn) = open_conn(&cfg.data_dir) {
        let _ = conn.execute(
            "INSERT INTO check_runs (run_id, project_name, file_name, file_type, project_attrs_json, facts_json, summary_json, duration_ms, created_at)
             VALUES (?1, ?2, ?3, 'archicad_bim', ?4, ?5, ?6, ?7, ?8)",
            params![
                run_id,
                project_name,
                file_name,
                project_attrs.to_string(),
                extracted_params.to_string(),
                counts.to_string(),
                duration_ms,
                created_at
            ],
        );
        for f in &findings {
            let _ = conn.execute(
                "INSERT INTO check_findings (id, run_id, issue_code, rule_id, pack_name, rule_code, rule_title, severity, status, measured_value, required_text, unit, page_number, bbox_json, location_label, remediation_note)
                 VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15, ?16)",
                params![
                    f["id"].as_str().unwrap_or(""),
                    run_id,
                    f["issue_code"].as_str(),
                    f["rule_id"].as_str().unwrap_or(""),
                    f["pack_name"].as_str().unwrap_or(""),
                    f["rule_code"].as_str().unwrap_or(""),
                    f["rule_title"].as_str().unwrap_or(""),
                    f["severity"].as_str().unwrap_or("Major"),
                    f["status"].as_str().unwrap_or("INSUFFICIENT_DATA"),
                    f["measured_value"].as_f64(),
                    f["required_text"].as_str().unwrap_or(""),
                    f["unit"].as_str().unwrap_or(""),
                    f["page_number"].as_i64().unwrap_or(1),
                    f["bbox"].to_string(),
                    f["location_label"].as_str(),
                    f["remediation_note"].as_str().unwrap_or(""),
                ],
            );
        }
    }

    InvokeResponse::ok(json!({
        "run_id": run_id,
        "project_name": project_name,
        "drawing_no": drawing_no,
        "file_type": "archicad_bim",
        "building_profile": profile,
        "summary_counts": counts,
        "counts": counts,
        "summary": counts,
        "findings": findings,
        "duration_ms": duration_ms,
        "created_at": created_at,
    }))
}
