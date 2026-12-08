use crate::db::{open_conn, parse_query_param};
use crate::{CoreConfig, InvokeResponse};
use base64::{engine::general_purpose::STANDARD as B64, Engine as _};
use rusqlite::OptionalExtension;
use serde_json::json;
use std::ffi::CString;
use std::os::raw::{c_char, c_int};
use std::path::PathBuf;
use std::sync::OnceLock;

pub type NativePdfRenderFn = extern "C" fn(*const c_char, c_int, c_int, *const c_char) -> c_int;
static NATIVE_PDF_RENDERER: OnceLock<NativePdfRenderFn> = OnceLock::new();

pub fn register_native_renderer(f: NativePdfRenderFn) {
    let _ = NATIVE_PDF_RENDERER.set(f);
}

pub fn normalize_pdf_location(raw: &str) -> String {
    let s = raw.trim().trim_matches('"').trim_matches('\'').trim();
    if let Some(rest) = s.strip_prefix("file:///") {
        let decoded = rest.replace("%20", " ");
        return decoded.replace('/', "\\");
    }
    s.to_string()
}

pub fn resolve_pdf_path(cfg: &CoreConfig) -> Option<PathBuf> {
    if let Ok(conn) = open_conn(&cfg.data_dir) {
        if let Ok(Some(val)) = conn
            .query_row(
                "SELECT value FROM app_settings WHERE key = 'source_pdf_path'",
                [],
                |r| r.get::<_, String>(0),
            )
            .optional()
        {
            let clean = normalize_pdf_location(&val);
            if clean.starts_with("http://") || clean.starts_with("https://") {
                let cached = cfg.data_dir.join("nbc_downloaded.pdf");
                if cached.is_file() {
                    return Some(cached);
                }
                if std::process::Command::new("curl")
                    .args(["-fsSL", &clean, "-o", &cached.to_string_lossy()])
                    .status()
                    .map(|s| s.success())
                    .unwrap_or(false)
                    && cached.is_file()
                {
                    return Some(cached);
                }
            } else if !clean.is_empty() {
                let p = PathBuf::from(&clean);
                if p.is_file() {
                    return Some(p);
                }
            }
        }
        if let Ok(Some(db_pdf)) = conn
            .query_row("SELECT pdf_path FROM ingest_meta WHERE id = 1", [], |r| r.get::<_, String>(0))
            .optional()
        {
            let p = PathBuf::from(normalize_pdf_location(&db_pdf));
            if p.is_file() {
                return Some(p);
            }
        }
    }

    for cand in [
        cfg.resource_dir.join("sp7_2026_nbc.pdf"),
        cfg.data_dir.join("sp7_2026_nbc.pdf"),
    ] {
        if cand.is_file() {
            return Some(cand);
        }
    }
    None
}

pub fn handle_page_image(cfg: &CoreConfig, page_str: &str, query: &str) -> InvokeResponse {
    let page_num: i32 = page_str.parse::<i32>().unwrap_or(1).max(1);
    let dpi: i32 = parse_query_param(query, "dpi")
        .and_then(|s| s.parse::<i32>().ok())
        .unwrap_or(150)
        .clamp(72, 250);

    let Some(pdf_path) = resolve_pdf_path(cfg) else {
        return InvokeResponse::err(
            404,
            "Reference PDF not configured. Paste the path/link to sp7_2026_nbc.pdf in Settings.",
        );
    };

    let cache_dir = cfg.data_dir.join("page_cache");
    let _ = std::fs::create_dir_all(&cache_dir);
    let cache_png = cache_dir.join(format!("p_{page_num}_{dpi}.png"));

    if !cache_png.is_file() {
        let Some(render_fn) = NATIVE_PDF_RENDERER.get() else {
            return InvokeResponse::err(501, "Native PDF page renderer not registered");
        };
        let Ok(c_pdf) = CString::new(pdf_path.to_string_lossy().as_ref()) else {
            return InvokeResponse::err(400, "Invalid PDF path");
        };
        let Ok(c_out) = CString::new(cache_png.to_string_lossy().as_ref()) else {
            return InvokeResponse::err(500, "Invalid cache path");
        };
        let rc = render_fn(c_pdf.as_ptr(), page_num, dpi, c_out.as_ptr());
        if rc != 0 || !cache_png.is_file() {
            return InvokeResponse::err(500, format!("Failed to render PDF page {page_num} (code {rc})"));
        }
    }

    match std::fs::read(&cache_png) {
        Ok(png_bytes) => InvokeResponse {
            status: 200,
            body: json!({
                "page_num": page_num,
                "mime": "image/png",
                "data_base64": B64.encode(&png_bytes),
            }),
            is_base64: true,
        },
        Err(e) => InvokeResponse::err(500, format!("Failed to read cached page PNG: {e}")),
    }
}
