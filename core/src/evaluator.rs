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
        "==" | "eq" => t_num.map(|t| (measured - t).abs() <= 1e-4).unwrap_or(true),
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
        .and_then(|v| v.as_f64().or_else(|| v.as_str().and_then(|s| s.parse().ok())))
        .or_else(|| entry.as_f64())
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
    let is_sprinklered = param_val(params_obj, "is_sprinklered").map(|v| v > 0.5).unwrap_or(false);
    let is_high_rise = h.map(|x| x > 15.0).unwrap_or(false);
    let has_parapet_walls = param_val(params_obj, "parapet_min_thickness_m").is_some()
        || param_val(params_obj, "parapet_max_height_m").is_some();
    let has_escalator = param_val(params_obj, "escalator_clear_height_m").is_some()
        || param_val(params_obj, "escalator_step_width_m").is_some();
    let has_external_stair = param_val(params_obj, "external_stair_width_m").is_some();
    let has_exit_ramp = param_val(params_obj, "exit_ramp_slope_pct").is_some();
    let occ_low = occ.to_ascii_lowercase();
    let requires_two_exits = is_high_rise
        || occ_low == "business"
        || max_floor_area.map(|a| a >= 500.0).unwrap_or(false);
    let requires_fire_water_tank = is_high_rise
        || max_floor_area.map(|a| a > 500.0).unwrap_or(false);
    let table_6_applies = basements > 0
        || is_high_rise
        || matches!(occ_low.as_str(), "institutional" | "mercantile" | "assembly" | "business" | "industrial" | "storage");
    let flag_or = |key: &str, default_val: bool| -> bool {
        param_val(params_obj, key).map(|v| v >= 1.0).unwrap_or(default_val)
    };
    let occ_code = match occ_low.as_str() {
        "educational" => "B",
        "institutional" => "C",
        "assembly" => "D",
        "business" => "E",
        "mercantile" => "F",
        "industrial" => "G",
        "storage" => "H",
        _ => "A",
    };
    json!({
        "occupancy": occ,
        "occupancy_code": occ_code,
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
        "has_stairs": stair_count > 0 && param_val(params_obj, "stair_count").map(|v| v > 0.0).unwrap_or(true),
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
        "has_utility_room": flag_or("has_utility_room", is_high_rise),
        "has_commercial_kitchen": flag_or("has_commercial_kitchen", false),
        "has_false_ceiling_over_800mm": flag_or("has_false_ceiling_over_800mm", false),
        "has_atrium": flag_or("has_atrium", false),
        "has_ev_parking": flag_or("has_ev_parking", false),
    })
}

/// Resolve dynamic SP 7 table threshold & human-readable label (returns (threshold, req_text, unverified, missing_msg)).
fn resolve_table_threshold(
    rule: &Value,
    profile: &Value,
    tables: &HashMap<String, Value>,
) -> (Option<Value>, String, bool, Option<String>) {
    let Some(tl) = rule.get("table_lookup").and_then(|v| v.as_object()) else {
        return (None, "Threshold missing".into(), false, None);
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
    let is_spr = profile["is_sprinklered"].as_bool().unwrap_or(false);
    let storeys = profile["storeys"].as_i64().unwrap_or(1).max(1) as f64;
    let stair_count = profile["stair_count"].as_i64().unwrap_or(1).max(1) as f64;
    let basements = profile["basement_count"].as_i64().unwrap_or(0);
    let height_m = profile["height_m"].as_f64().unwrap_or(0.0);
    let has_pop = profile["has_population"].as_bool().unwrap_or(false);
    let total_pop = profile["population"].as_i64().unwrap_or(0) as f64;

    match mode {
        "dead_end_corridor_m" => {
            let lim = if matches!(occ_code, "B" | "C" | "D") { 6.0 } else { 15.0 };
            (Some(json!(lim)), format!("<= {lim} m ({occ_name})"), false, None)
        }
        "stair_min_width_by_occupancy_m" => {
            let lim = match occ_code {
                "A" => 1.25,
                "C" | "D" => 2.00,
                _ => 1.50,
            };
            (Some(json!(lim)), format!(">= {lim} m ({occ_name})"), false, None)
        }
        "max_travel_distance_m" => {
            let col = if is_spr { "type_1_2_sprinklered_m" } else { "type_1_2_unsprinklered_m" };
            let lim = rows
                .iter()
                .find(|r| r["occupancy_group"].as_str() == Some(occ_code))
                .and_then(|r| r[col].as_f64())
                .unwrap_or(30.0);
            let spr_lbl = if is_spr { "Sprinklered" } else { "Unsprinklered" };
            (Some(json!(lim)), format!("<= {lim} m (Table 4, {spr_lbl})"), unverified, None)
        }
        "common_path_m" => {
            let col = if is_spr { "type_1_2_sprinklered_m" } else { "type_1_2_unsprinklered_m" };
            let mut lim = rows
                .iter()
                .find(|r| r["occupancy_group"].as_str() == Some(occ_code))
                .and_then(|r| r[col].as_f64())
                .map(|v| (0.5 * v * 100.0).round() / 100.0)
                .unwrap_or(15.0);
            if matches!(occ_code, "C" | "D" | "F") {
                lim = lim.min(30.0);
            }
            (Some(json!(lim)), format!("<= {lim} m (50% of Table 4)"), unverified, None)
        }
        "corridor_capacity_width_m" => {
            let min_floor = tl.get("min_floor_m").and_then(|v| v.as_f64()).unwrap_or(1.0);
            if !has_pop {
                return (
                    Some(json!(min_floor)),
                    format!(">= {min_floor} m (min exit width; add population for Table 3)"),
                    unverified,
                    None,
                );
            }
            let mm_pp = rows
                .iter()
                .find(|r| r["occupancy_group"].as_str() == Some(occ_code))
                .and_then(|r| r["level_and_ramps_mm_per_person"].as_f64())
                .unwrap_or(6.5);
            let floor_pop = (total_pop / storeys).ceil();
            let lim = min_floor.max(((floor_pop * mm_pp / 1000.0) * 100.0).round() / 100.0);
            (Some(json!(lim)), format!(">= {lim} m (Table 3: {mm_pp} mm/p)"), unverified, None)
        }
        "per_stair_capacity_width_m" => {
            if !has_pop {
                return (
                    None,
                    "Table 3 stair capacity".into(),
                    unverified,
                    Some("Enter male_population / female_population for Table 3 stair capacity.".into()),
                );
            }
            if stair_count <= 0.0 {
                return (
                    None,
                    "Table 3 stair capacity".into(),
                    unverified,
                    Some("No staircases modeled to compute per-stair capacity width.".into()),
                );
            }
            let mm_pp = rows
                .iter()
                .find(|r| r["occupancy_group"].as_str() == Some(occ_code))
                .and_then(|r| r["stairways_mm_per_person"].as_f64())
                .unwrap_or(10.0);
            let floor_pop = (total_pop / storeys.max(1.0)).ceil();
            let per_stair = (((floor_pop * mm_pp / 1000.0) / stair_count) * 100.0).round() / 100.0;
            (Some(json!(per_stair)), format!(">= {per_stair} m/stair (Table 3)"), unverified, None)
        }
        "max_compartment_area_sqm" => {
            let col = if is_spr { "max_area_sprinklered_m2" } else { "max_area_unsprinklered_m2" };
            let wanted = match occ_code {
                "C" => "Hospitals",
                "F" => "Mercantile",
                "D" => "Assembly",
                "E" => "Business",
                "G" => "Industrial",
                "H" => "Warehouses",
                _ if basements > 0 => "Basements other than",
                _ => "Business",
            };
            let lim = rows
                .iter()
                .find(|r| {
                    r["building_category"]
                        .as_str()
                        .map(|s| s.to_ascii_lowercase().contains(&wanted.to_ascii_lowercase()))
                        .unwrap_or(false)
                })
                .and_then(|r| r[col].as_f64())
                .unwrap_or(750.0);
            (Some(json!(lim)), format!("<= {lim} sqm (Table 6)"), unverified, None)
        }
        "refuge_area_sqm" => {
            if !has_pop {
                return (
                    None,
                    ">= 15 sqm or 0.3 sqm/p (D-4.2)".into(),
                    unverified,
                    Some("Enter male_population / female_population to compute D-4.2 refuge area.".into()),
                );
            }
            let two_floor_pop = ((total_pop / storeys.max(1.0)) * 2.0).ceil();
            let wc_spaces = (two_floor_pop / 200.0).ceil();
            let req = (15.0_f64.max(two_floor_pop * 0.3 + wc_spaces * 0.9) * 100.0).round() / 100.0;
            (Some(json!(req)), format!(">= {req} sqm (D-4.2)"), unverified, None)
        }
        "atrium_acph" => {
            let lim = if occ_code == "E" { 6.0 } else { 8.0 };
            (Some(json!(lim)), format!(">= {lim} ACPH ({occ_name})"), false, None)
        }
        "fire_water_tank_litres" => {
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
                        if let Some(picked) = if height_m > 24.0 || profile["max_floor_area_sqm"].as_f64().unwrap_or(0.0) > 1000.0 {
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
            (Some(json!(litres)), format!(">= {litres} L ({level}, Table 7K/7M)"), unverified, None)
        }
        "domestic_water_2day_litres" => {
            if !has_pop {
                return (None, "Table 1 x 2 days".into(), unverified, Some("Enter male_population / female_population for Table 1 water demand.".into()));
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
            (Some(json!(req)), format!(">= {req} L (2 days @ {l_per_day} L/p/day)"), unverified, None)
        }
        "sanitary_cleaners_sink_count" => {
            let req = storeys.max(1.0);
            (Some(json!(req)), format!(">= {req} (1 per floor, Table 1-15)"), unverified, None)
        }
        "sanitary_wc_count" | "sanitary_urinal_count" | "sanitary_wash_basin_count" => {
            let m_pop = profile["male_population"].as_f64();
            let f_pop = profile["female_population"].as_f64();
            let (Some(m), Some(f)) = (m_pop, f_pop) else {
                return (
                    None,
                    "Part E Table 1-15".into(),
                    unverified,
                    Some("Enter male_population and female_population in Step 2.".into()),
                );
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
                return (None, "Part E Table 1-15".into(), unverified, Some("Sanitary table row missing.".into()));
            };
            let tref = row["table_ref"].as_str().unwrap_or("Table 1-15");
            if mode == "sanitary_wc_count" {
                let m_wc = if m > 0.0 { (m / row["male_persons_per_wc"].as_f64().unwrap_or(25.0)).ceil() } else { 0.0 };
                let f_wc = if f > 0.0 { (f / row["female_persons_per_wc"].as_f64().unwrap_or(15.0)).ceil() } else { 0.0 };
                let req = (m_wc + f_wc).max(1.0);
                (Some(json!(req)), format!(">= {req} ({m_wc}M + {f_wc}F, {tref})"), unverified, None)
            } else if mode == "sanitary_urinal_count" {
                let exempt = row["male_urinal_exempt_up_to"].as_f64().unwrap_or(6.0);
                let req = if m <= exempt { 0.0 } else { (m / row["male_persons_per_urinal"].as_f64().unwrap_or(25.0)).ceil() };
                (Some(json!(req)), format!(">= {req} ({m}M, {tref})"), unverified, None)
            } else {
                let req = ((m + f) / row["persons_per_wash_basin"].as_f64().unwrap_or(25.0)).ceil().max(1.0);
                (Some(json!(req)), format!(">= {req} ({} persons, {tref})", m + f), unverified, None)
            }
        }
        _ => (None, "Threshold missing".into(), unverified, None),
    }
}

fn rule_applies(rule: &Value, profile: &Value) -> bool {
    let Some(aw) = rule.get("applies_when").and_then(|v| v.as_object()) else {
        return true;
    };
    let occ_low = profile["occupancy"].as_str().unwrap_or("Residential").to_ascii_lowercase();
    if let Some(allowed) = aw.get("occupancies").and_then(|v| v.as_array()) {
        let ok = allowed.iter().any(|x| x.as_str().map(|s| s.eq_ignore_ascii_case(&occ_low)).unwrap_or(false));
        if !ok {
            return false;
        }
    }
    if let Some(excluded) = aw.get("occupancies_not").and_then(|v| v.as_array()) {
        let bad = excluded.iter().any(|x| x.as_str().map(|s| s.eq_ignore_ascii_case(&occ_low)).unwrap_or(false));
        if bad {
            return false;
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
        "has_stairs", "has_parapet_walls", "has_low_glazing", "has_escalator",
        "has_external_stair", "has_exit_ramp", "requires_two_exits", "table_6_applies",
        "requires_fire_water_tank", "has_rooms", "has_wide_room_7m", "has_mech_parking",
        "has_oht", "has_ugt", "has_substation", "has_turnstiles", "has_spiral_stair",
        "has_utility_room", "has_commercial_kitchen", "has_false_ceiling_over_800mm",
        "has_atrium", "has_ev_parking",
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
        "plot_area_sqm",
        "front_road_width_m",
        "travel_distance_m",
        "max_dead_end_corridor_m",
        "parapet_wall_thickness_m",
        "parapet_height_m",
        "fire_resistance_rating_hr",
    ];

    // Always include population keys for occupant load & sanitary checks
    for (pk, lbl, unit) in [
        ("male_population", "Male Occupant Count", "persons"),
        ("female_population", "Female Occupant Count", "persons"),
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
    let mut missing_count = 0usize;
    let mut na_count = 0usize;

    for (idx, r) in rules.iter().enumerate() {
        let rule_id = r["id"]
            .as_str()
            .or_else(|| r["rule_id"].as_str())
            .unwrap_or("RULE")
            .to_string();
        let param_key = r["parameter"].as_str().unwrap_or("").to_string();
        let op = r["comparator"]
            .as_str()
            .or_else(|| r["operator"].as_str())
            .unwrap_or(">=");
        let mut threshold = r.get("threshold").cloned().unwrap_or(Value::Null);
        let title = r["title"].as_str().unwrap_or(&rule_id).to_string();
        let clause = r["clause"].as_str().unwrap_or("NBC 2026").to_string();
        let unit = r["unit"].as_str().unwrap_or("").to_string();
        let severity = r["severity"].as_str().unwrap_or("Major").to_string();
        let page_num = r["page"].as_i64().unwrap_or(1);

        let param_entry = resolve_param_entry(&extracted_params, &param_key);
        let measured = param_val(&extracted_params, &param_key);
        let raw_extra = param_entry.cloned().unwrap_or_else(|| json!({}));

        let mut req_text_override: Option<String> = None;
        let mut table_missing_msg: Option<String> = None;
        let mut unverified_table = false;
        if threshold.is_null() && r.get("table_lookup").is_some() {
            let (resolved_t, rtxt, unv, mmsg) = resolve_table_threshold(r, &profile, &tables);
            if let Some(rt) = resolved_t {
                threshold = rt;
            }
            req_text_override = Some(rtxt);
            unverified_table = unv;
            table_missing_msg = mmsg;
        }

        let (status, note) = if !rule_applies(r, &profile) {
            na_count += 1;
            ("NOT_APPLICABLE", "Not applicable for this building profile.".to_string())
        } else if let Some(tmsg) = table_missing_msg {
            missing_count += 1;
            ("INSUFFICIENT_DATA", tmsg)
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
                pass_count += 1;
                ("PASS", "Compliant".to_string())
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
            required_text.push_str(" [table value, unverified]");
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
        "REVIEW_REQUIRED": 0,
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
