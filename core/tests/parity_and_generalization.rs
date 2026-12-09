use serde_json::json;
use shilp_sahi_core::evaluator::{eval_numeric, normalize_story_datum, to_meters, RawStory};
use shilp_sahi_core::{dispatch, init_core};

#[test]
fn normalizes_arbitrary_site_datum_to_ground_level_zero() {
    let stories = vec![
        RawStory {
            index: -1,
            name: "Basement 1".into(),
            level_m: 96.4,
            is_basement_hint: true,
            is_roof_hint: false,
        },
        RawStory {
            index: 0,
            name: "Ground Floor".into(),
            level_m: 100.0,
            is_basement_hint: false,
            is_roof_hint: false,
        },
        RawStory {
            index: 1,
            name: "First Floor".into(),
            level_m: 103.3,
            is_basement_hint: false,
            is_roof_hint: false,
        },
    ];
    let (gl, norm) = normalize_story_datum(&stories);
    assert!((gl - 100.0).abs() < 1e-6);
    assert!((norm[0].level_m - (-3.6)).abs() < 1e-6);
    assert!((norm[1].level_m - 0.0).abs() < 1e-6);
    assert!((norm[2].level_m - 3.3).abs() < 1e-6);
    assert!(norm[0].is_basement_hint);
}

#[test]
fn converts_working_units_to_meters() {
    assert!((to_meters(2460.0, "mm") - 2.46).abs() < 1e-6);
    assert!((to_meters(120.0, "cm") - 1.2).abs() < 1e-6);
    assert!((to_meters(10.0, "ft") - 3.048).abs() < 1e-6);
}

#[test]
fn evaluates_rules_and_persists_run_in_sqlite() {
    let tmp = std::env::temp_dir().join(format!("shilp_sahi_test_{}", uuid::Uuid::new_v4()));
    let res_dir = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .unwrap()
        .join("data");
    init_core(
        tmp.to_str().unwrap(),
        res_dir.to_str().unwrap(),
        "AC29-Test",
    )
    .expect("init_core");

    let health = dispatch("GET", "/api/health", "");
    assert_eq!(health.status, 200);
    assert_eq!(health.body["mode"], "archicad_addon");

    let run_body = json!({
        "project_name": "Generalized Tower",
        "file_name": "Tower.pln",
        "occupancy_group": "Residential",
        "parameters": {
            "building_height_m": { "value": 14.5 },
            "floor_count": { "value": 4 },
            "male_population": { "value": 20 },
            "female_population": { "value": 20 },
            "max_floor_compartment_area_sqm": { "value": 850.0 }
        }
    });
    let run_resp = dispatch("POST", "/api/checks/run", &run_body.to_string());
    assert_eq!(run_resp.status, 200);
    assert!(run_resp.body["counts"]["TOTAL"].as_u64().unwrap_or(0) > 0);
    let run_id = run_resp.body["run_id"].as_str().unwrap();
    let xlsx_resp = dispatch("GET", &format!("/api/reports/{run_id}/excel"), "");
    assert_eq!(xlsx_resp.status, 200);
    assert!(xlsx_resp.body["data_base64"].as_str().unwrap_or("").len() > 100);
    let pdf_resp = dispatch("GET", &format!("/api/reports/{run_id}/pdf"), "");
    assert_eq!(pdf_resp.status, 200);
    assert_eq!(dispatch("GET", "/api/rules/national", "").body["parts"].as_array().map(|a| a.is_empty()), Some(false));
    assert!(dispatch("GET", "/api/rules/formulas", "").body["total_rules"].as_u64().unwrap_or(0) > 0);
    assert_eq!(
        shilp_sahi_core::pdf_source::normalize_pdf_location(r#""D:\Docs\sp7_2026_nbc.pdf""#),
        r"D:\Docs\sp7_2026_nbc.pdf"
    );
    assert!(eval_numeric(">=", 1.0, &json!(1.0)));

    let _ = std::fs::remove_dir_all(&tmp);
}

#[test]
fn overlapping_rules_and_aliases_evaluate_exclusively() {
    let tmp = std::env::temp_dir().join(format!("shilp_sahi_test_{}", uuid::Uuid::new_v4()));
    let res_dir = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .unwrap()
        .join("data");
    init_core(tmp.to_str().unwrap(), res_dir.to_str().unwrap(), "AC29-Test").expect("init_core");

    let status_of = |findings: &[serde_json::Value], id: &str| -> String {
        findings
            .iter()
            .find(|f| f["rule_id"] == id)
            .and_then(|f| f["status"].as_str())
            .unwrap_or("MISSING_RULE")
            .to_string()
    };

    // Residential: 1.2m door & 1.5m corridor pass non-Assembly rules; Assembly rules are NOT_APPLICABLE.
    // Legacy alias parapet_wall_thickness_m=0.15 must resolve to parapet_min_thickness_m and FAIL.
    let res_run = dispatch(
        "POST",
        "/api/checks/run",
        &json!({
            "project_name": "Res Check",
            "occupancy_group": "Residential",
            "parameters": {
                "building_height_m": { "value": 10.0 },
                "floor_count": { "value": 3 },
                "exit_door_min_width_m": { "value": 1.2 },
                "corridor_width_m": { "value": 1.5 },
                "parapet_wall_thickness_m": { "value": 0.15 }
            }
        })
        .to_string(),
    );
    assert_eq!(res_run.status, 200);
    let rf = res_run.body["findings"].as_array().unwrap();
    assert_eq!(status_of(rf, "NBC_F_4_4_2_4_1_EXIT_DOOR_WIDTH"), "PASS");
    assert_eq!(status_of(rf, "NBC_F_4_4_2_4_1_EXIT_DOOR_WIDTH_ASSEMBLY"), "NOT_APPLICABLE");
    assert_eq!(status_of(rf, "NBC_F_6_4_2_2_CORRIDOR_WIDTH_MALL_ASM"), "NOT_APPLICABLE");
    assert_eq!(status_of(rf, "NBC_C4_10_2_5_2_PARAPET_THICKNESS"), "FAIL");

    // Assembly: 1.2m door & 1.5m corridor FAIL Assembly rules; non-Assembly rules are NOT_APPLICABLE.
    let asm_run = dispatch(
        "POST",
        "/api/checks/run",
        &json!({
            "project_name": "Asm Check",
            "occupancy_group": "Assembly",
            "parameters": {
                "building_height_m": { "value": 10.0 },
                "floor_count": { "value": 2 },
                "exit_door_min_width_m": { "value": 1.2 },
                "corridor_width_m": { "value": 1.5 }
            }
        })
        .to_string(),
    );
    assert_eq!(asm_run.status, 200);
    let af = asm_run.body["findings"].as_array().unwrap();
    assert_eq!(status_of(af, "NBC_F_4_4_2_4_1_EXIT_DOOR_WIDTH"), "NOT_APPLICABLE");
    assert_eq!(status_of(af, "NBC_F_4_4_2_4_1_EXIT_DOOR_WIDTH_ASSEMBLY"), "FAIL");
    assert_eq!(status_of(af, "NBC_F_4_4_2_4_2_CORRIDOR_WIDTH"), "NOT_APPLICABLE");
    assert_eq!(status_of(af, "NBC_F_6_4_2_2_CORRIDOR_WIDTH_MALL_ASM"), "FAIL");

    let _ = std::fs::remove_dir_all(&tmp);
}

#[test]
fn guards_missing_population_and_zero_stairs() {
    let tmp = std::env::temp_dir().join(format!("shilp_sahi_test_{}", uuid::Uuid::new_v4()));
    let res_dir = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .unwrap()
        .join("data");
    init_core(tmp.to_str().unwrap(), res_dir.to_str().unwrap(), "AC29-Test").expect("init_core");

    let status_of = |findings: &[serde_json::Value], id: &str| -> String {
        findings
            .iter()
            .find(|f| f["rule_id"] == id)
            .and_then(|f| f["status"].as_str())
            .unwrap_or("MISSING_RULE")
            .to_string()
    };

    // High-rise without population must return INSUFFICIENT_DATA for refuge_area_sqm (not PASS)
    let r1 = dispatch(
        "POST",
        "/api/checks/run",
        &json!({
            "project_name": "No Pop Highrise",
            "occupancy_group": "Business",
            "parameters": {
                "building_height_m": { "value": 28.0 },
                "floor_count": { "value": 8 },
                "refuge_area_sqm": { "value": 15.0 }
            }
        })
        .to_string(),
    );
    assert_eq!(r1.status, 200);
    assert_eq!(
        status_of(r1.body["findings"].as_array().unwrap(), "NBC_F_D_4_2_REFUGE_AREA"),
        "INSUFFICIENT_DATA"
    );

    // Zero stairs with population must not divide by zero in per_stair_capacity_width_m
    let r2 = dispatch(
        "POST",
        "/api/checks/run",
        &json!({
            "project_name": "Zero Stairs",
            "occupancy_group": "Business",
            "parameters": {
                "building_height_m": { "value": 8.0 },
                "floor_count": { "value": 2 },
                "stair_count": { "value": 0 },
                "staircase_width_m": { "value": 1.5 },
                "male_population": { "value": 50 },
                "female_population": { "value": 50 }
            }
        })
        .to_string(),
    );
    assert_eq!(r2.status, 200);
    assert_eq!(
        status_of(r2.body["findings"].as_array().unwrap(), "NBC_F_4_4_2_3_STAIR_CAPACITY_WIDTH"),
        "NOT_APPLICABLE"
    );

    let _ = std::fs::remove_dir_all(&tmp);
}

#[test]
fn unextracted_model_keys_report_insufficient_data_and_l_corridor_fails_table3() {
    let tmp = std::env::temp_dir().join(format!("shilp_sahi_test_{}", uuid::Uuid::new_v4()));
    let res_dir = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .unwrap()
        .join("data");
    init_core(tmp.to_str().unwrap(), res_dir.to_str().unwrap(), "AC29-Test").expect("init_core");

    let find_rule = |findings: &[serde_json::Value], id: &str| -> serde_json::Value {
        findings.iter().find(|f| f["rule_id"] == id).cloned().expect("rule present")
    };

    // High-rise with stairs + L-shaped corridor clear width 1.0m vs Table 3 capacity >= 2.0m (Business, 400 pop/floor -> 400 * 6.5mm = 2.6m)
    let run = dispatch(
        "POST",
        "/api/checks/run",
        &json!({
            "project_name": "Corridor + Unextracted Keys",
            "occupancy_group": "Business",
            "parameters": {
                "building_height_m": { "value": 18.0 },
                "floor_count": { "value": 4 },
                "stair_count": { "value": 2 },
                "male_population": { "value": 800 },
                "female_population": { "value": 800 },
                "corridor_width_m": { "value": 1.0 }
            }
        })
        .to_string(),
    );
    assert_eq!(run.status, 200);
    let findings = run.body["findings"].as_array().unwrap();

    // 1. All 3 unextracted model keys must appear as INSUFFICIENT_DATA (never PASS or omitted)
    for id in [
        "NBC_D5A_7_1_1_FIREMAN_LIFT_COUNT",
        "NBC_F_4_4_2_4_3_2_STAIR_LANDING_WIDTH",
        "NBC_F_4_4_2_4_3_4_HANDRAIL_HEIGHT",
    ] {
        let f = find_rule(findings, id);
        assert_eq!(f["status"], "INSUFFICIENT_DATA", "{id} should be INSUFFICIENT_DATA");
    }

    // 2. 1.0m L-corridor must FAIL against Table 3 capacity (unverified JSON 6.5mm/p * (1600/4 floors) = 2.6m)
    let corr = find_rule(findings, "NBC_F_4_4_2_4_2_CORRIDOR_WIDTH");
    assert_eq!(corr["status"], "FAIL");

    // 3. 190m continuous building block length must FAIL Rule 4 (<= 180m)
    let run_len = dispatch(
        "POST",
        "/api/checks/run",
        &json!({
            "project_name": "Long Block",
            "occupancy_group": "Residential",
            "parameters": {
                "building_height_m": { "value": 10.0 },
                "floor_count": { "value": 3 },
                "building_max_length_m": { "value": 190.0 }
            }
        })
        .to_string(),
    );
    assert_eq!(run_len.status, 200);
    let len_f = find_rule(run_len.body["findings"].as_array().unwrap(), "NBC_C6A_10_11_3_1_BLOCK_LENGTH_EXPANSION");
    assert_eq!(len_f["status"], "FAIL");

    // 4. Atrium rule: NOT_APPLICABLE when has_atrium=false; INSUFFICIENT_DATA when has_atrium=true on unlisted occupancy
    let no_atr = dispatch(
        "POST",
        "/api/checks/run",
        &json!({
            "project_name": "No Atrium",
            "occupancy_group": "Residential",
            "parameters": { "building_height_m": { "value": 10.0 }, "floor_count": { "value": 3 } }
        })
        .to_string(),
    );
    assert_eq!(
        find_rule(no_atr.body["findings"].as_array().unwrap(), "NBC_F_E1_ATRIUM_SMOKE_EXHAUST_ACPH")["status"],
        "NOT_APPLICABLE"
    );

    let res_atr = dispatch(
        "POST",
        "/api/checks/run",
        &json!({
            "project_name": "Ind Atrium",
            "occupancy_group": "Industrial",
            "parameters": {
                "building_height_m": { "value": 10.0 },
                "floor_count": { "value": 3 },
                "has_atrium": { "value": 1 },
                "atrium_smoke_exhaust_acph": { "value": 8.0 }
            }
        })
        .to_string(),
    );
    assert_eq!(
        find_rule(res_atr.body["findings"].as_array().unwrap(), "NBC_F_E1_ATRIUM_SMOKE_EXHAUST_ACPH")["status"],
        "INSUFFICIENT_DATA"
    );

    let _ = std::fs::remove_dir_all(&tmp);
}

#[test]
fn all_model_sourced_rules_have_bim_extractor_producers() {
    let root = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).parent().unwrap().to_path_buf();
    let bim_cpp = std::fs::read_to_string(root.join("addon/Src/BimExtractor.cpp")).expect("BimExtractor.cpp");
    let rules_dir = root.join("data/rules/national");
    let mut unmatched = Vec::new();
    for entry in std::fs::read_dir(rules_dir).unwrap().flatten() {
        let p = entry.path();
        if p.extension().and_then(|s| s.to_str()) != Some("json") { continue; }
        let val: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&p).unwrap()).unwrap();
        if let Some(arr) = val["rules"].as_array() {
            for r in arr {
                let ds = r["data_source"].as_str().unwrap_or("");
                if ds == "model" || ds == "model_estimate" {
                    let param = r["parameter"].as_str().unwrap_or("");
                    if !bim_cpp.contains(&format!("\"{param}\"")) {
                        unmatched.push(format!("{}: {}", r["id"].as_str().unwrap_or("?"), param));
                    }
                }
            }
        }
    }
    assert!(unmatched.is_empty(), "Unmatched model keys: {:?}", unmatched);
}

#[test]
fn phase3_master_spec_rules_evaluate_correctly() {
    let tmp = std::env::temp_dir().join(format!("shilp_sahi_test_{}", uuid::Uuid::new_v4()));
    let res_dir = std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).parent().unwrap().join("data");
    init_core(tmp.to_str().unwrap(), res_dir.to_str().unwrap(), "AC29-Test").expect("init_core");

    let find = |arr: &[serde_json::Value], id: &str| -> serde_json::Value {
        arr.iter().find(|f| f["rule_id"].as_str() == Some(id)).cloned().unwrap()
    };

    // Test 1: Low-rise Residential (Guest House profile) with zero fixtures modeled + explicit Type 1 + Unsprinklered
    let gh = dispatch("POST", "/api/checks/run", &json!({
        "project_name": "Guest House Verify",
        "occupancy_group": "Residential",
        "parameters": {
            "occupancy_subdivision": { "value": "A-I" },
            "construction_type": { "value": "Type 1" },
            "is_sprinklered": { "value": 0 },
            "building_height_m": { "value": 8.925 },
            "floor_count": { "value": 2 },
            "basement_count": { "value": 2 },
            "basement_clear_height_m": { "value": 2.925, "is_estimate": true },
            "max_compartment_area_sqm": { "value": 450.0 },
            "fixtures_modeled": { "value": 0 },
            "wc_count": { "value": 0 },
            "potable_water_supply_provided": { "value": 1 },
            "has_spiral_stair": { "value": 1 },
            "spiral_stair_diameter_m": { "value": 1.6 },
            "has_atrium": { "value": 1 },
            "atrium_smoke_exhaust_acph": { "value": 8.0 },
            "has_basement_parking": { "value": 1 },
            "parking_max_stair_dist_m": { "value": 40.0 },
            "parking_escape_stair_width_m": { "value": 1.3 },
            "has_ev_parking": { "value": 1 },
            "ev_basement_compartment_sqm": { "value": 800.0 },
            "ev_parking_lowest_basement_level": { "value": 2 },
            "basement_vent_mode": { "value": "mechanical" },
            "basement_mech_vent_acph": { "value": 12.0 }
        }
    }).to_string());
    let f = gh.body["findings"].as_array().unwrap();
    // Rule 18 residential potable water -> PASS
    assert_eq!(find(f, "NBC_E1_3_1_1_POTABLE_WATER_MIN")["status"], "PASS");
    // Zero-fixture MEP guard -> INSUFFICIENT_DATA instead of FAIL
    assert_eq!(find(f, "NBC_E2_4_2_2_RES_WC_MIN")["status"], "INSUFFICIENT_DATA");
    // Rule 62 basement clear height held at REVIEW_REQUIRED
    assert_eq!(find(f, "NBC_F_4_2_19_5_BASEMENT_CLEAR_HEIGHT")["status"], "REVIEW_REQUIRED");
    // Rule 64 mechanical mode 12 ACPH -> PASS
    assert_eq!(find(f, "NBC_F_4_6_2_BASEMENT_SMOKE_VENT")["status"], "PASS");
    // Rule 66 low-rise residential < 15m, < 500 sqm -> NOT_APPLICABLE
    assert_eq!(find(f, "NBC_F_5_1_2_1_FIRE_WATER_TANK")["status"], "NOT_APPLICABLE");
    // Rule 84 Residential (non-hotel) atrium -> INSUFFICIENT_DATA
    assert_eq!(find(f, "NBC_F_E1_ATRIUM_SMOKE_EXHAUST_ACPH")["status"], "INSUFFICIENT_DATA");
    // Rule 85 split 85a + 85b -> PASS
    assert_eq!(find(f, "NBC_F_G5_BASEMENT_PARKING_STAIR_DIST")["status"], "PASS");
    // Rule 86 EV on Basement 2 -> FAIL
    assert_eq!(find(f, "NBC_F_G6_EV_PARKING_COMPARTMENT_AREA")["status"], "FAIL");

    // Test 2: High-rise Business with spiral stair (> 9m FAIL), Type 3 atrium (FAIL), open gantry 130m (FAIL), 3 compartments -> 2 shafts
    let hr = dispatch("POST", "/api/checks/run", &json!({
        "project_name": "HighRise Biz",
        "occupancy_group": "Business",
        "parameters": {
            "construction_type": { "value": "Type 3" },
            "is_sprinklered": { "value": 1 },
            "building_height_m": { "value": 28.0 },
            "floor_count": { "value": 8 },
            "block_type": { "value": "open_gantry" },
            "building_max_length_m": { "value": 130.0 },
            "has_spiral_stair": { "value": 1 },
            "spiral_stair_diameter_m": { "value": 1.8 },
            "has_atrium": { "value": 1 },
            "atrium_smoke_exhaust_acph": { "value": 6.0 },
            "max_compartments_per_floor": { "value": 3 },
            "firefighting_shaft_count": { "value": 1 },
            "apartments_have_balconies": { "value": 0 },
            "male_population": { "value": 100 },
            "female_population": { "value": 100 },
            "refuge_area_sqm": { "value": 20.0 }
        }
    }).to_string());
    let f2 = hr.body["findings"].as_array().unwrap();
    assert_eq!(find(f2, "NBC_C6A_10_11_3_1_BLOCK_LENGTH_EXPANSION")["status"], "FAIL");
    assert_eq!(find(f2, "NBC_F_4_4_2_4_3_4_SPIRAL_STAIR_DIA")["status"], "FAIL");
    assert_eq!(find(f2, "NBC_F_E1_ATRIUM_SMOKE_EXHAUST_ACPH")["status"], "FAIL");
    assert_eq!(find(f2, "NBC_F_D2_HIGHRISE_FIREFIGHTING_SHAFTS")["status"], "FAIL");
    assert_eq!(find(f2, "NBC_F_D_4_2_REFUGE_AREA")["status"], "REVIEW_REQUIRED");

    let _ = std::fs::remove_dir_all(&tmp);
}
