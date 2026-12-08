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
