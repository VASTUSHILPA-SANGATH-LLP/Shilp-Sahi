use crate::{CoreConfig, InvokeResponse};
use chrono::Utc;
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};
use std::path::Path;

pub fn db_path(data_dir: &Path) -> std::path::PathBuf {
    data_dir.join("nbc_checker.db")
}

pub fn open_conn(data_dir: &Path) -> Result<Connection, String> {
    let conn = Connection::open(db_path(data_dir)).map_err(|e| e.to_string())?;
    conn.execute_batch("PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON;")
        .map_err(|e| e.to_string())?;
    Ok(conn)
}

pub fn ensure_schema(data_dir: &Path) -> Result<(), String> {
    let conn = open_conn(data_dir)?;
    conn.execute_batch(
        "
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS check_runs (
            run_id TEXT PRIMARY KEY,
            project_name TEXT NOT NULL,
            file_name TEXT NOT NULL,
            file_type TEXT NOT NULL,
            project_attrs_json TEXT NOT NULL,
            facts_json TEXT NOT NULL,
            summary_json TEXT NOT NULL,
            report_path TEXT,
            duration_ms REAL NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS check_findings (
            id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            issue_code TEXT,
            rule_id TEXT NOT NULL,
            pack_name TEXT NOT NULL,
            rule_code TEXT NOT NULL,
            rule_title TEXT NOT NULL,
            severity TEXT NOT NULL,
            status TEXT NOT NULL,
            measured_value REAL,
            required_text TEXT NOT NULL,
            unit TEXT NOT NULL DEFAULT '',
            page_number INTEGER NOT NULL DEFAULT 1,
            bbox_json TEXT,
            location_label TEXT,
            remediation_note TEXT NOT NULL DEFAULT '',
            reviewer_signoff_note TEXT,
            FOREIGN KEY (run_id) REFERENCES check_runs(run_id) ON DELETE CASCADE
        );
        ",
    )
    .map_err(|e| e.to_string())?;
    Ok(())
}

pub fn handle_health(cfg: &CoreConfig) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "Failed to open SQLite DB");
    };
    let clause_count: i64 = conn
        .query_row("SELECT COUNT(*) FROM clauses", [], |r| r.get(0))
        .unwrap_or(0);
    let db_rules: i64 = conn
        .query_row("SELECT COUNT(*) FROM rules", [], |r| r.get(0))
        .unwrap_or(0);
    let nat_rules = crate::rules::load_national_rules(cfg).len() as i64;
    let rules_total = if db_rules > 0 { db_rules } else { nat_rules };
    let resolved_pdf = crate::pdf_source::resolve_pdf_path(cfg);
    InvokeResponse::ok(json!({
        "status": "ok",
        "mode": "archicad_addon",
        "archicad_version": cfg.archicad_version,
        "ingested": clause_count > 0,
        "ingest_ready": clause_count > 0,
        "ingest_meta": { "clause_count": clause_count },
        "clause_count": clause_count,
        "rule_count": rules_total,
        "rules_total": rules_total,
        "pdf_found": resolved_pdf.is_some(),
        "pdf_path": resolved_pdf.map(|p| p.display().to_string()).unwrap_or_default(),
    }))
}

pub fn handle_get_settings(cfg: &CoreConfig) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let mut map = serde_json::Map::new();
    if let Ok(mut stmt) = conn.prepare("SELECT key, value FROM app_settings") {
        if let Ok(rows) = stmt.query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?))) {
            for row in rows.flatten() {
                map.insert(row.0, Value::String(row.1));
            }
        }
    }
    InvokeResponse::ok(Value::Object(map))
}

pub fn handle_put_settings(cfg: &CoreConfig, body: &Value) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    if let Some(obj) = body.as_object() {
        for (k, v) in obj {
            let mut val_str = match v {
                Value::String(s) => s.clone(),
                other => other.to_string(),
            };
            if k == "source_pdf_path" {
                val_str = crate::pdf_source::normalize_pdf_location(&val_str);
            }
            let _ = conn.execute(
                "INSERT INTO app_settings (key, value) VALUES (?1, ?2)
                 ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                params![k, val_str],
            );
            if k == "source_pdf_path" {
                let _ = std::fs::remove_dir_all(cfg.data_dir.join("page_cache"));
            }
        }
    }
    handle_get_settings(cfg)
}

pub fn handle_get_notepad(cfg: &CoreConfig) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let content: String = conn
        .query_row(
            "SELECT value FROM app_settings WHERE key = 'notepad_content'",
            [],
            |r| r.get(0),
        )
        .unwrap_or_default();
    InvokeResponse::ok(json!({ "content": content }))
}

pub fn handle_put_notepad(cfg: &CoreConfig, body: &Value) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let content = body
        .get("content")
        .and_then(|v| v.as_str())
        .unwrap_or("");
    let _ = conn.execute(
        "INSERT INTO app_settings (key, value) VALUES ('notepad_content', ?1)
         ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        params![content],
    );
    InvokeResponse::ok(json!({ "content": content, "saved": true }))
}

pub fn handle_list_rules(cfg: &CoreConfig) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let mut items = Vec::new();
    if let Ok(mut stmt) = conn.prepare(
        "SELECT rule_id, title, parameter, operator, unit, severity, status FROM rules ORDER BY rule_id",
    ) {
        if let Ok(rows) = stmt.query_map([], |r| {
            Ok(json!({
                "rule_id": r.get::<_, String>(0)?,
                "title": r.get::<_, String>(1)?,
                "parameter": r.get::<_, String>(2)?,
                "operator": r.get::<_, String>(3)?,
                "unit": r.get::<_, Option<String>>(4)?,
                "severity": r.get::<_, String>(5)?,
                "status": r.get::<_, String>(6)?,
            }))
        }) {
            items.extend(rows.flatten());
        }
    }
    InvokeResponse::ok(json!({ "rules": items }))
}

pub fn handle_list_runs(cfg: &CoreConfig) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let mut runs = Vec::new();
    if let Ok(mut stmt) = conn.prepare(
        "SELECT run_id, project_name, file_name, file_type, summary_json, duration_ms, created_at
         FROM check_runs ORDER BY created_at DESC LIMIT 100",
    ) {
        if let Ok(rows) = stmt.query_map([], |r| {
            let summary_str: String = r.get(4)?;
            let counts: Value = serde_json::from_str(&summary_str).unwrap_or_else(|_| json!({}));
            Ok(json!({
                "run_id": r.get::<_, String>(0)?,
                "project_name": r.get::<_, String>(1)?,
                "drawing_no": "BIM-MODEL",
                "file_name": r.get::<_, String>(2)?,
                "file_type": r.get::<_, String>(3)?,
                "summary_counts": counts,
                "counts": counts,
                "summary": counts,
                "duration_ms": r.get::<_, f64>(5)?,
                "created_at": r.get::<_, String>(6)?,
            }))
        }) {
            runs.extend(rows.flatten());
        }
    }
    InvokeResponse::ok(json!({ "runs": runs }))
}

pub fn handle_get_run(cfg: &CoreConfig, run_id: &str) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let row = conn
        .query_row(
            "SELECT run_id, project_name, file_name, file_type, project_attrs_json, facts_json, summary_json, duration_ms, created_at
             FROM check_runs WHERE run_id = ?1",
            params![run_id],
            |r| {
                let attrs: Value = serde_json::from_str::<Value>(&r.get::<_, String>(4)?).unwrap_or_else(|_| json!({}));
                let counts: Value = serde_json::from_str::<Value>(&r.get::<_, String>(6)?).unwrap_or_else(|_| json!({}));
                Ok(json!({
                    "run_id": r.get::<_, String>(0)?,
                    "project_name": r.get::<_, String>(1)?,
                    "drawing_no": attrs.get("drawing_no").and_then(|v| v.as_str()).unwrap_or("BIM-MODEL"),
                    "file_name": r.get::<_, String>(2)?,
                    "file_type": r.get::<_, String>(3)?,
                    "project_attrs": attrs,
                    "building_profile": attrs.get("building_profile").cloned().unwrap_or_else(|| json!({})),
                    "facts": serde_json::from_str::<Value>(&r.get::<_, String>(5)?).unwrap_or_else(|_| json!({})),
                    "summary_counts": counts,
                    "counts": counts,
                    "summary": counts,
                    "duration_ms": r.get::<_, f64>(7)?,
                    "created_at": r.get::<_, String>(8)?,
                }))
            },
        )
        .optional()
        .unwrap_or(None);

    let Some(mut run_obj) = row else {
        return InvokeResponse::err(404, "Run not found");
    };

    let mut findings = Vec::new();
    if let Ok(mut stmt) = conn.prepare(
        "SELECT id, issue_code, rule_id, pack_name, rule_code, rule_title, severity, status,
                measured_value, required_text, unit, page_number, bbox_json, location_label,
                remediation_note, reviewer_signoff_note
         FROM check_findings WHERE run_id = ?1",
    ) {
        if let Ok(rows) = stmt.query_map(params![run_id], |r| {
            let bbox_raw: Option<String> = r.get(12)?;
            let extra: Value = bbox_raw
                .as_deref()
                .and_then(|s| serde_json::from_str(s).ok())
                .unwrap_or_else(|| json!({}));
            Ok(json!({
                "id": r.get::<_, String>(0)?,
                "issue_code": r.get::<_, Option<String>>(1)?,
                "rule_id": r.get::<_, String>(2)?,
                "pack_name": r.get::<_, String>(3)?,
                "rule_code": r.get::<_, String>(4)?,
                "clause_id": r.get::<_, String>(4)?,
                "rule_title": r.get::<_, String>(5)?,
                "severity": r.get::<_, String>(6)?,
                "status": r.get::<_, String>(7)?,
                "measured_value": r.get::<_, Option<f64>>(8)?,
                "required_text": r.get::<_, String>(9)?,
                "unit": r.get::<_, String>(10)?,
                "page_number": r.get::<_, i64>(11)?,
                "source_page": r.get::<_, i64>(11)?,
                "bbox": extra,
                "extra": extra,
                "location_label": r.get::<_, Option<String>>(13)?,
                "remediation_note": r.get::<_, String>(14)?,
                "reviewer_signoff_note": r.get::<_, Option<String>>(15)?,
            }))
        }) {
            findings.extend(rows.flatten());
        }
    }

    if let Some(m) = run_obj.as_object_mut() {
        m.insert("findings".to_string(), Value::Array(findings));
    }
    InvokeResponse::ok(run_obj)
}

pub fn handle_delete_run(cfg: &CoreConfig, run_id: &str) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let _ = conn.execute("DELETE FROM check_runs WHERE run_id = ?1", params![run_id]);
    InvokeResponse::ok(json!({ "deleted": run_id }))
}

pub fn handle_delete_all_runs(cfg: &CoreConfig) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let _ = conn.execute("DELETE FROM check_runs", []);
    InvokeResponse::ok(json!({ "deleted_all": true }))
}

pub fn handle_finding_signoff(cfg: &CoreConfig, finding_id: &str, body: &Value) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let note = body.get("note").and_then(|v| v.as_str()).unwrap_or("");
    let status = body.get("status").and_then(|v| v.as_str()).unwrap_or("ACCEPTED");
    let _ = conn.execute(
        "UPDATE check_findings SET reviewer_signoff_note = ?1, status = ?2 WHERE id = ?3",
        params![note, status, finding_id],
    );
    InvokeResponse::ok(json!({ "id": finding_id, "status": status, "note": note, "updated_at": Utc::now().to_rfc3339() }))
}

pub fn handle_finding_review(cfg: &CoreConfig, finding_id: &str, body: &Value) -> InvokeResponse {
    handle_finding_signoff(cfg, finding_id, body)
}

pub fn handle_ingest_status(cfg: &CoreConfig) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let row = conn
        .query_row(
            "SELECT pdf_path, page_count, clause_count, table_region_count, figure_region_count, duration_sec, ingested_at
             FROM ingest_meta WHERE id = 1",
            [],
            |r| {
                Ok(json!({
                    "pdf_path": r.get::<_, String>(0)?,
                    "page_count": r.get::<_, i64>(1)?,
                    "clause_count": r.get::<_, i64>(2)?,
                    "table_region_count": r.get::<_, i64>(3)?,
                    "figure_region_count": r.get::<_, i64>(4)?,
                    "duration_sec": r.get::<_, f64>(5)?,
                    "ingested_at": r.get::<_, String>(6)?,
                }))
            },
        )
        .optional()
        .unwrap_or(None);
    InvokeResponse::ok(json!({
        "running": false,
        "meta": row,
    }))
}

pub fn handle_source_sections(cfg: &CoreConfig) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let mut sections = Vec::new();
    if let Ok(mut stmt) = conn.prepare(
        "SELECT id, level, title, volume, part, section, start_page, end_page
         FROM sections WHERE level <= 3 ORDER BY id",
    ) {
        if let Ok(rows) = stmt.query_map([], |r| {
            Ok(json!({
                "id": r.get::<_, i64>(0)?,
                "level": r.get::<_, i64>(1)?,
                "title": r.get::<_, String>(2)?,
                "volume": r.get::<_, Option<String>>(3)?,
                "part": r.get::<_, Option<String>>(4)?,
                "section": r.get::<_, Option<String>>(5)?,
                "start_page": r.get::<_, i64>(6)?,
                "end_page": r.get::<_, i64>(7)?,
            }))
        }) {
            sections.extend(rows.flatten());
        }
    }
    let mut parts = Vec::new();
    if let Ok(mut stmt) = conn.prepare("SELECT DISTINCT part FROM clauses WHERE part != '' ORDER BY part") {
        if let Ok(rows) = stmt.query_map([], |r| r.get::<_, String>(0)) {
            parts.extend(rows.flatten().map(Value::String));
        }
    }
    InvokeResponse::ok(json!({ "sections": sections, "parts": parts }))
}

pub fn handle_source_search(cfg: &CoreConfig, query: &str) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let q = parse_query_param(query, "q").unwrap_or_default();
    let part_filter = parse_query_param(query, "part").unwrap_or_default();
    let only_visual = parse_query_param(query, "only_visual").as_deref() == Some("true");
    let like = format!("%{q}%");

    let mut sql = String::from(
        "SELECT id, clause_no, heading, page_num, part, section, substr(text, 1, 240), has_table, has_figure
         FROM clauses WHERE (clause_no LIKE ?1 OR heading LIKE ?1 OR text LIKE ?1)",
    );
    if !part_filter.is_empty() {
        sql.push_str(" AND part = ?2");
    }
    if only_visual {
        sql.push_str(" AND (has_table = 1 OR has_figure = 1)");
    }
    sql.push_str(" LIMIT 50");

    let mut results = Vec::new();
    if let Ok(mut stmt) = conn.prepare(&sql) {
        let map_row = |r: &rusqlite::Row| {
            Ok(json!({
                "id": r.get::<_, i64>(0)?,
                "clause_no": r.get::<_, String>(1)?,
                "heading": r.get::<_, String>(2)?,
                "page_num": r.get::<_, i64>(3)?,
                "part": r.get::<_, String>(4)?,
                "section": r.get::<_, String>(5)?,
                "snippet": r.get::<_, String>(6)?,
                "has_table": r.get::<_, i64>(7)? != 0,
                "has_figure": r.get::<_, i64>(8)? != 0,
            }))
        };
        if !part_filter.is_empty() {
            if let Ok(rows) = stmt.query_map(params![like, part_filter], map_row) {
                results.extend(rows.flatten());
            }
        } else if let Ok(rows) = stmt.query_map(params![like], map_row) {
            results.extend(rows.flatten());
        }
    }
    InvokeResponse::ok(json!({ "results": results, "query": q }))
}

pub fn handle_source_clause(cfg: &CoreConfig, clause_id: &str) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let cid: i64 = clause_id.parse().unwrap_or(0);
    let row = conn
        .query_row(
            "SELECT id, clause_no, heading, text, page_num, part, section, section_path, bbox_json, has_table, has_figure
             FROM clauses WHERE id = ?1",
            params![cid],
            |r| {
                Ok(json!({
                    "id": r.get::<_, i64>(0)?,
                    "clause_no": r.get::<_, String>(1)?,
                    "heading": r.get::<_, String>(2)?,
                    "text": r.get::<_, String>(3)?,
                    "page_num": r.get::<_, i64>(4)?,
                    "part": r.get::<_, String>(5)?,
                    "section": r.get::<_, String>(6)?,
                    "section_path": r.get::<_, String>(7)?,
                    "bboxes": serde_json::from_str::<Value>(&r.get::<_, String>(8)?).unwrap_or_else(|_| json!([])),
                    "has_table": r.get::<_, i64>(9)? != 0,
                    "has_figure": r.get::<_, i64>(10)? != 0,
                }))
            },
        )
        .optional()
        .unwrap_or(None);
    match row {
        Some(v) => InvokeResponse::ok(v),
        None => InvokeResponse::err(404, "Clause not found"),
    }
}

pub fn handle_source_page(cfg: &CoreConfig, page_str: &str, _query: &str) -> InvokeResponse {
    let Ok(conn) = open_conn(&cfg.data_dir) else {
        return InvokeResponse::err(500, "DB open error");
    };
    let page_num: i64 = page_str.parse().unwrap_or(1);
    let page = conn
        .query_row(
            "SELECT page_num, page_width, page_height, volume, part, section, text, char_count, has_images, has_tables, has_figures, needs_visual_review
             FROM pages WHERE page_num = ?1",
            params![page_num],
            |r| {
                Ok(json!({
                    "page_num": r.get::<_, i64>(0)?,
                    "page_width": r.get::<_, f64>(1)?,
                    "page_height": r.get::<_, f64>(2)?,
                    "volume": r.get::<_, Option<String>>(3)?,
                    "part": r.get::<_, Option<String>>(4)?,
                    "section": r.get::<_, Option<String>>(5)?,
                    "text": r.get::<_, String>(6)?,
                    "char_count": r.get::<_, i64>(7)?,
                    "has_images": r.get::<_, i64>(8)? != 0,
                    "has_tables": r.get::<_, i64>(9)? != 0,
                    "has_figures": r.get::<_, i64>(10)? != 0,
                    "needs_visual_review": r.get::<_, i64>(11)? != 0,
                }))
            },
        )
        .optional()
        .unwrap_or(None);

    let Some(page_obj) = page else {
        return InvokeResponse::err(404, format!("Page {page_num} is not indexed."));
    };

    let total_pages: Option<i64> = conn
        .query_row("SELECT page_count FROM ingest_meta WHERE id = 1", [], |r| r.get(0))
        .optional()
        .unwrap_or(None);

    let mut clauses = Vec::new();
    if let Ok(mut stmt) = conn.prepare(
        "SELECT id, clause_no, heading, text, page_num, volume, part, section, section_path, bbox_json, has_table, has_figure
         FROM clauses WHERE page_num = ?1 ORDER BY id",
    ) {
        if let Ok(rows) = stmt.query_map(params![page_num], |r| {
            Ok(json!({
                "id": r.get::<_, i64>(0)?,
                "clause_no": r.get::<_, String>(1)?,
                "heading": r.get::<_, String>(2)?,
                "text": r.get::<_, String>(3)?,
                "page_num": r.get::<_, i64>(4)?,
                "volume": r.get::<_, String>(5)?,
                "part": r.get::<_, String>(6)?,
                "section": r.get::<_, String>(7)?,
                "section_path": r.get::<_, String>(8)?,
                "bboxes": serde_json::from_str::<Value>(&r.get::<_, String>(9)?).unwrap_or_else(|_| json!([])),
                "has_table": r.get::<_, i64>(10)? != 0,
                "has_figure": r.get::<_, i64>(11)? != 0,
            }))
        }) {
            clauses.extend(rows.flatten());
        }
    }

    let mut regions = Vec::new();
    if let Ok(mut stmt) = conn.prepare(
        "SELECT id, page_num, page_width, page_height, region_type, bbox_json, caption, clause_no, clause_id
         FROM page_regions WHERE page_num = ?1 ORDER BY id",
    ) {
        if let Ok(rows) = stmt.query_map(params![page_num], |r| {
            Ok(json!({
                "id": r.get::<_, i64>(0)?,
                "page_num": r.get::<_, i64>(1)?,
                "page_width": r.get::<_, f64>(2)?,
                "page_height": r.get::<_, f64>(3)?,
                "region_type": r.get::<_, String>(4)?,
                "bbox": serde_json::from_str::<Value>(&r.get::<_, String>(5)?).unwrap_or_else(|_| json!([])),
                "caption": r.get::<_, String>(6)?,
                "clause_no": r.get::<_, String>(7)?,
                "clause_id": r.get::<_, Option<i64>>(8)?,
            }))
        }) {
            regions.extend(rows.flatten());
        }
    }

    InvokeResponse::ok(json!({
        "page": page_obj,
        "total_pages": total_pages,
        "clauses": clauses,
        "regions": regions,
    }))
}

pub fn parse_query_param(query: &str, key: &str) -> Option<String> {
    for pair in query.split('&') {
        if let Some((k, v)) = pair.split_once('=') {
            if k == key {
                return Some(v.replace('+', " "));
            }
        }
    }
    None
}
