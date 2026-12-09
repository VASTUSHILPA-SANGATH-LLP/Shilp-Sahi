#![recursion_limit = "256"]

pub mod db;
pub mod evaluator;
pub mod exporter;
pub mod ffi;
pub mod pdf_source;
pub mod rules;

mod embedded {
    include!(concat!(env!("OUT_DIR"), "/embedded_assets.rs"));
}

use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::path::{Path, PathBuf};
use std::sync::OnceLock;

#[derive(Debug, Clone)]
pub struct CoreConfig {
    pub data_dir: PathBuf,
    pub resource_dir: PathBuf,
    pub archicad_version: String,
}

static CORE_CONFIG: OnceLock<CoreConfig> = OnceLock::new();
static ASSET_PORT: OnceLock<u16> = OnceLock::new();

fn content_type_for(path: &str) -> &'static str {
    if path.ends_with(".html") {
        "text/html; charset=utf-8"
    } else if path.ends_with(".css") {
        "text/css; charset=utf-8"
    } else if path.ends_with(".js") || path.ends_with(".mjs") {
        "application/javascript; charset=utf-8"
    } else if path.ends_with(".json") {
        "application/json; charset=utf-8"
    } else if path.ends_with(".png") {
        "image/png"
    } else if path.ends_with(".ico") {
        "image/x-icon"
    } else if path.ends_with(".svg") {
        "image/svg+xml"
    } else {
        "application/octet-stream"
    }
}

pub fn ensure_asset_server() -> u16 {
    *ASSET_PORT.get_or_init(|| {
        let Ok(listener) = std::net::TcpListener::bind("127.0.0.1:0") else {
            return 0;
        };
        let port = listener.local_addr().map(|a| a.port()).unwrap_or(0);
        std::thread::spawn(move || {
            use base64::{engine::general_purpose::STANDARD as B64, Engine as _};
            use std::io::{Read, Write};

            for stream in listener.incoming().flatten() {
                std::thread::spawn(move || {
                    let mut stream = stream;
                    let mut buf = Vec::with_capacity(4096);
                    let mut tmp = [0u8; 4096];
                    let mut header_end = None;

                    loop {
                        let n = stream.read(&mut tmp).unwrap_or(0);
                        if n == 0 {
                            break;
                        }
                        buf.extend_from_slice(&tmp[..n]);
                        if let Some(pos) = buf.windows(4).position(|w| w == b"\r\n\r\n") {
                            header_end = Some(pos + 4);
                            break;
                        }
                        if buf.len() > 65536 {
                            break;
                        }
                    }

                    let Some(hdr_end) = header_end else {
                        return;
                    };
                    let (method, raw_path, content_len) = {
                        let hdr_str = String::from_utf8_lossy(&buf[..hdr_end]);
                        let first_line = hdr_str.lines().next().unwrap_or("");
                        let mut parts = first_line.split_whitespace();
                        let method = parts.next().unwrap_or("GET").to_string();
                        let raw_path = parts.next().unwrap_or("/").to_string();
                        let content_len: usize = hdr_str
                            .lines()
                            .find_map(|l| {
                                let (k, v) = l.split_once(':')?;
                                if k.trim().eq_ignore_ascii_case("content-length") {
                                    v.trim().parse().ok()
                                } else {
                                    None
                                }
                            })
                            .unwrap_or(0);
                        (method, raw_path, content_len)
                    };

                    while buf.len() < hdr_end + content_len {
                        let n = stream.read(&mut tmp).unwrap_or(0);
                        if n == 0 {
                            break;
                        }
                        buf.extend_from_slice(&tmp[..n]);
                    }

                    let clean_path = raw_path.split('?').next().unwrap_or("/");
                    if clean_path.starts_with("/api/") {
                        let body_bytes = &buf[hdr_end..buf.len().min(hdr_end + content_len)];
                        let body_str = String::from_utf8_lossy(body_bytes);
                        let resp = dispatch(&method, &raw_path, &body_str);

                        if resp.is_base64 {
                            if let Some(b64) = resp.body.get("data_base64").and_then(|v| v.as_str()) {
                                if let Ok(raw_bin) = B64.decode(b64) {
                                    let mime = resp.body["mime"].as_str().unwrap_or("application/octet-stream");
                                    let disp = resp.body["filename"]
                                        .as_str()
                                        .map(|f| format!("Content-Disposition: attachment; filename=\"{f}\"\r\n"))
                                        .unwrap_or_default();
                                    let header = format!(
                                        "HTTP/1.1 {} OK\r\nContent-Type: {mime}\r\n{disp}Content-Length: {}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n",
                                        resp.status,
                                        raw_bin.len()
                                    );
                                    let _ = stream.write_all(header.as_bytes());
                                    let _ = stream.write_all(&raw_bin);
                                    return;
                                }
                            }
                        }

                        let json_bytes = serde_json::to_vec(&resp.body).unwrap_or_else(|_| b"{}".to_vec());
                        let header = format!(
                            "HTTP/1.1 {} OK\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: {}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n",
                            resp.status,
                            json_bytes.len()
                        );
                        let _ = stream.write_all(header.as_bytes());
                        let _ = stream.write_all(&json_bytes);
                        return;
                    }

                    let asset_key = if clean_path == "/" || clean_path == "/index.html" {
                        "frontend/index.html".to_string()
                    } else {
                        format!("frontend/{}", clean_path.trim_start_matches('/'))
                    };

                    if let Some((_, bytes)) = embedded::EMBEDDED_ASSETS.iter().find(|(k, _)| *k == asset_key) {
                        let ctype = content_type_for(&asset_key);
                        let header = format!(
                            "HTTP/1.1 200 OK\r\nContent-Type: {ctype}\r\nContent-Length: {}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n",
                            bytes.len()
                        );
                        let _ = stream.write_all(header.as_bytes());
                        let _ = stream.write_all(bytes);
                    } else {
                        let body = b"Not Found";
                        let header = format!(
                            "HTTP/1.1 404 Not Found\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                            body.len()
                        );
                        let _ = stream.write_all(header.as_bytes());
                        let _ = stream.write_all(body);
                    }
                });
            }
        });
        port
    })
}

fn sync_embedded_assets(data_dir: &Path) -> Result<(), String> {
    for (rel, bytes) in embedded::EMBEDDED_ASSETS {
        let target = data_dir.join(rel);
        if let Some(parent) = target.parent() {
            std::fs::create_dir_all(parent).map_err(|e| format!("mkdir failed: {e}"))?;
        }
        let needs_write = match std::fs::read(&target) {
            Ok(existing) => existing != *bytes,
            Err(_) => true,
        };
        if needs_write {
            std::fs::write(&target, bytes).map_err(|e| format!("write asset {rel} failed: {e}"))?;
        }
    }
    Ok(())
}

pub fn init_core(data_dir: &str, resource_dir: &str, archicad_version: &str) -> Result<(), String> {
    let data = PathBuf::from(data_dir);
    std::fs::create_dir_all(&data).map_err(|e| format!("create data_dir failed: {e}"))?;
    sync_embedded_assets(&data)?;
    let cfg = CoreConfig {
        data_dir: data,
        resource_dir: PathBuf::from(resource_dir),
        archicad_version: archicad_version.to_string(),
    };
    let _ = CORE_CONFIG.set(cfg.clone());
    db::ensure_schema(&cfg.data_dir)?;
    Ok(())
}

pub fn get_config() -> Option<&'static CoreConfig> {
    CORE_CONFIG.get()
}

#[derive(Debug, Serialize, Deserialize)]
pub struct InvokeResponse {
    pub status: u16,
    pub body: Value,
    pub is_base64: bool,
}

impl InvokeResponse {
    pub fn ok(body: Value) -> Self {
        Self {
            status: 200,
            body,
            is_base64: false,
        }
    }

    pub fn err(status: u16, msg: impl Into<String>) -> Self {
        Self {
            status,
            body: json!({ "detail": msg.into() }),
            is_base64: false,
        }
    }
}

pub fn dispatch(method: &str, raw_path: &str, body_json: &str) -> InvokeResponse {
    let Some(cfg) = get_config() else {
        return InvokeResponse::err(500, "Core not initialized");
    };

    let (path, query) = match raw_path.split_once('?') {
        Some((p, q)) => (p, q),
        None => (raw_path, ""),
    };
    let method_up = method.to_ascii_uppercase();
    let body: Value = if body_json.trim().is_empty() {
        Value::Null
    } else {
        serde_json::from_str(body_json).unwrap_or(Value::Null)
    };

    match (method_up.as_str(), path) {
        ("GET", "/api/health") => db::handle_health(cfg),
        ("GET", "/api/settings") => db::handle_get_settings(cfg),
        ("PUT", "/api/settings") => db::handle_put_settings(cfg, &body),
        ("GET", "/api/notepad") => db::handle_get_notepad(cfg),
        ("POST", "/api/notepad") | ("PUT", "/api/notepad") => db::handle_put_notepad(cfg, &body),
        ("GET", "/api/rules/packs") => rules::handle_get_packs(cfg),
        ("GET", "/api/rules/national") => rules::handle_get_national(cfg),
        ("GET", "/api/rules/formulas") => rules::handle_get_formulas(cfg),
        ("GET", "/api/rules") => db::handle_list_rules(cfg),
        ("GET", "/api/checks/runs") | ("GET", "/api/reports/runs") => db::handle_list_runs(cfg),
        ("DELETE", "/api/reports/runs") => db::handle_delete_all_runs(cfg),
        ("POST", "/api/checks/enrich-bim") => evaluator::handle_enrich_bim(cfg, &body),
        ("POST", "/api/checks/run") => evaluator::handle_run_check(cfg, &body),
        ("POST", "/api/checks/preview-inputs") => evaluator::handle_preview_inputs(&body),
        ("GET", "/api/source/sections") => db::handle_source_sections(cfg),
        ("GET", "/api/source/search") => db::handle_source_search(cfg, query),
        ("GET", "/api/ingest/status") => db::handle_ingest_status(cfg),
        ("POST", "/api/ingest/start") => db::handle_ingest_status(cfg),
        _ => dispatch_dynamic(cfg, &method_up, path, query, &body),
    }
}

fn dispatch_dynamic(
    cfg: &CoreConfig,
    method: &str,
    path: &str,
    query: &str,
    body: &Value,
) -> InvokeResponse {
    if let Some(rest) = path.strip_prefix("/api/checks/runs/") {
        if method == "GET" {
            return db::handle_get_run(cfg, rest);
        }
    }
    if let Some(rest) = path.strip_prefix("/api/reports/runs/") {
        if method == "DELETE" {
            return db::handle_delete_run(cfg, rest);
        }
    }
    if let Some(rest) = path.strip_prefix("/api/checks/findings/") {
        if let Some(finding_id) = rest.strip_suffix("/signoff") {
            if method == "POST" {
                return db::handle_finding_signoff(cfg, finding_id, body);
            }
        }
        if let Some(finding_id) = rest.strip_suffix("/review") {
            if method == "POST" {
                return db::handle_finding_review(cfg, finding_id, body);
            }
        }
    }
    if let Some(rest) = path.strip_prefix("/api/reports/") {
        if let Some(run_id) = rest.strip_suffix("/save-excel") {
            if method == "POST" {
                return exporter::handle_save_export(cfg, run_id, false);
            }
        }
        if let Some(run_id) = rest.strip_suffix("/save-pdf") {
            if method == "POST" {
                return exporter::handle_save_export(cfg, run_id, true);
            }
        }
        if let Some(run_id) = rest.strip_suffix("/excel") {
            if method == "GET" {
                return exporter::handle_export_excel(cfg, run_id);
            }
        }
        if let Some(run_id) = rest.strip_suffix("/pdf") {
            if method == "GET" {
                return exporter::handle_export_pdf(cfg, run_id);
            }
        }
    }
    if let Some(rest) = path.strip_prefix("/api/source/clause/") {
        if method == "GET" {
            return db::handle_source_clause(cfg, rest);
        }
    }
    if let Some(rest) = path.strip_prefix("/api/source/page/") {
        if let Some(page_str) = rest.strip_suffix("/image") {
            if method == "GET" {
                return pdf_source::handle_page_image(cfg, page_str, query);
            }
        }
        if method == "GET" {
            return db::handle_source_page(cfg, rest, query);
        }
    }

    InvokeResponse::err(404, format!("Route not implemented in Rust core: {method} {path}"))
}
