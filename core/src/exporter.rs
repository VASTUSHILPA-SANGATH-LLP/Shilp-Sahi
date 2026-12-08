use crate::db::handle_get_run;
use crate::{CoreConfig, InvokeResponse};
use base64::{engine::general_purpose::STANDARD as B64, Engine as _};
use serde_json::{json, Value};
use std::path::PathBuf;

fn crc32(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &b in data {
        crc ^= u32::from(b);
        for _ in 0..8 {
            let mask = (crc & 1).wrapping_neg();
            crc = (crc >> 1) ^ (0xEDB8_8320 & mask);
        }
    }
    !crc
}

fn build_zip_store(entries: &[(&str, &[u8])]) -> Vec<u8> {
    let mut out = Vec::new();
    let mut central = Vec::new();

    for (name, data) in entries {
        let name_bytes = name.as_bytes();
        let offset = out.len() as u32;
        let crc = crc32(data);
        let size = data.len() as u32;

        // Local file header
        out.extend_from_slice(&0x0403_4B50u32.to_le_bytes());
        out.extend_from_slice(&20u16.to_le_bytes()); // version needed
        out.extend_from_slice(&0u16.to_le_bytes());  // flags
        out.extend_from_slice(&0u16.to_le_bytes());  // method: Store
        out.extend_from_slice(&0u16.to_le_bytes());  // mod time
        out.extend_from_slice(&0u16.to_le_bytes());  // mod date
        out.extend_from_slice(&crc.to_le_bytes());
        out.extend_from_slice(&size.to_le_bytes());
        out.extend_from_slice(&size.to_le_bytes());
        out.extend_from_slice(&(name_bytes.len() as u16).to_le_bytes());
        out.extend_from_slice(&0u16.to_le_bytes());
        out.extend_from_slice(name_bytes);
        out.extend_from_slice(data);

        // Central directory header
        central.extend_from_slice(&0x0201_4B50u32.to_le_bytes());
        central.extend_from_slice(&20u16.to_le_bytes());
        central.extend_from_slice(&20u16.to_le_bytes());
        central.extend_from_slice(&0u16.to_le_bytes());
        central.extend_from_slice(&0u16.to_le_bytes());
        central.extend_from_slice(&0u16.to_le_bytes());
        central.extend_from_slice(&0u16.to_le_bytes());
        central.extend_from_slice(&crc.to_le_bytes());
        central.extend_from_slice(&size.to_le_bytes());
        central.extend_from_slice(&size.to_le_bytes());
        central.extend_from_slice(&(name_bytes.len() as u16).to_le_bytes());
        central.extend_from_slice(&0u16.to_le_bytes());
        central.extend_from_slice(&0u16.to_le_bytes());
        central.extend_from_slice(&0u16.to_le_bytes());
        central.extend_from_slice(&0u16.to_le_bytes());
        central.extend_from_slice(&0u32.to_le_bytes());
        central.extend_from_slice(&offset.to_le_bytes());
        central.extend_from_slice(name_bytes);
    }

    let cd_offset = out.len() as u32;
    let cd_size = central.len() as u32;
    let count = entries.len() as u16;
    out.extend_from_slice(&central);

    // End of central directory
    out.extend_from_slice(&0x0605_4B50u32.to_le_bytes());
    out.extend_from_slice(&0u16.to_le_bytes());
    out.extend_from_slice(&0u16.to_le_bytes());
    out.extend_from_slice(&count.to_le_bytes());
    out.extend_from_slice(&count.to_le_bytes());
    out.extend_from_slice(&cd_size.to_le_bytes());
    out.extend_from_slice(&cd_offset.to_le_bytes());
    out.extend_from_slice(&0u16.to_le_bytes());
    out
}

fn xml_escape(s: &str) -> String {
    s.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&apos;")
}

fn col_letter(col_idx: usize) -> String {
    let mut n = col_idx + 1;
    let mut out = String::new();
    while n > 0 {
        let rem = (n - 1) % 26;
        out.insert(0, (b'A' + rem as u8) as char);
        n = (n - 1) / 26;
    }
    out
}

fn build_xlsx_bytes(run: &Value) -> Vec<u8> {
    let mut sheet = String::from(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>"#,
    );

    let headers = [
        "Issue Code",
        "Clause",
        "Rule Title",
        "Status",
        "Severity",
        "Measured",
        "Unit",
        "Required",
        "Location / Action",
    ];
    sheet.push_str("<row r=\"1\">");
    for (ci, h) in headers.iter().enumerate() {
        let r = format!("{}{}", col_letter(ci), 1);
        sheet.push_str(&format!(
            "<c r=\"{r}\" t=\"inlineStr\"><is><t>{}</t></is></c>",
            xml_escape(h)
        ));
    }
    sheet.push_str("</row>");

    if let Some(findings) = run.get("findings").and_then(|v| v.as_array()) {
        for (idx, f) in findings.iter().enumerate() {
            let row_num = idx + 2;
            sheet.push_str(&format!("<row r=\"{row_num}\">"));
            let text_cols = [
                (0usize, f["issue_code"].as_str().unwrap_or("")),
                (1usize, f["clause_id"].as_str().or_else(|| f["rule_code"].as_str()).unwrap_or("")),
                (2usize, f["rule_title"].as_str().unwrap_or("")),
                (3usize, f["status"].as_str().unwrap_or("")),
                (4usize, f["severity"].as_str().unwrap_or("")),
            ];
            for (ci, val) in text_cols {
                let r = format!("{}{row_num}", col_letter(ci));
                sheet.push_str(&format!(
                    "<c r=\"{r}\" t=\"inlineStr\"><is><t>{}</t></is></c>",
                    xml_escape(val)
                ));
            }
            let r5 = format!("F{row_num}");
            if let Some(m) = f["measured_value"].as_f64() {
                sheet.push_str(&format!("<c r=\"{r5}\"><v>{m}</v></c>"));
            } else {
                sheet.push_str(&format!("<c r=\"{r5}\" t=\"inlineStr\"><is><t>—</t></is></c>"));
            }
            let tail_cols = [
                (6usize, f["unit"].as_str().unwrap_or("")),
                (7usize, f["required_text"].as_str().unwrap_or("")),
                (8usize, f["remediation_note"].as_str().unwrap_or("")),
            ];
            for (ci, val) in tail_cols {
                let r = format!("{}{row_num}", col_letter(ci));
                sheet.push_str(&format!(
                    "<c r=\"{r}\" t=\"inlineStr\"><is><t>{}</t></is></c>",
                    xml_escape(val)
                ));
            }
            sheet.push_str("</row>");
        }
    }
    sheet.push_str("</sheetData></worksheet>");

    let content_types = r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>"#;

    let root_rels = r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"#;

    let workbook = r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets><sheet name="NBC 2026 Findings" sheetId="1" r:id="rId1"/></sheets>
</workbook>"#;

    let wb_rels = r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>"#;

    build_zip_store(&[
        ("[Content_Types].xml", content_types.as_bytes()),
        ("_rels/.rels", root_rels.as_bytes()),
        ("xl/workbook.xml", workbook.as_bytes()),
        ("xl/_rels/workbook.xml.rels", wb_rels.as_bytes()),
        ("xl/worksheets/sheet1.xml", sheet.as_bytes()),
    ])
}

fn pdf_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        if c == '(' || c == ')' || c == '\\' {
            out.push('\\');
            out.push(c);
        } else if c.is_ascii() && !c.is_control() {
            out.push(c);
        } else {
            out.push(' ');
        }
    }
    out
}

fn build_audit_pdf_bytes(run: &Value) -> Vec<u8> {
    let project_name = run["project_name"].as_str().unwrap_or("Archicad Model");
    let c = &run["summary_counts"];
    let pass = c["PASS"].as_i64().unwrap_or(0);
    let fail = c["FAIL"].as_i64().unwrap_or(0);
    let missing = c["INSUFFICIENT_DATA"].as_i64().unwrap_or(0);
    let na = c["NOT_APPLICABLE"].as_i64().unwrap_or(0);

    let mut lines: Vec<(f32, String)> = Vec::new();
    lines.push((13.0, format!("Shilp Sahi - NBCS 2026 Compliance Audit: {project_name}")));
    lines.push((
        9.5,
        format!("Summary: PASS {pass} | FAIL {fail} | MISSING {missing} | N/A {na}"),
    ));
    lines.push((8.5, "----------------------------------------------------------------------------------------------".into()));

    if let Some(findings) = run.get("findings").and_then(|v| v.as_array()) {
        for f in findings {
            let st = f["status"].as_str().unwrap_or("");
            if st == "NOT_APPLICABLE" {
                continue;
            }
            let code = f["issue_code"].as_str().unwrap_or("");
            let clause = f["clause_id"].as_str().unwrap_or("");
            let title: String = f["rule_title"].as_str().unwrap_or("").chars().take(52).collect();
            let meas = f["measured_value"]
                .as_f64()
                .map(|m| format!("{m} {}", f["unit"].as_str().unwrap_or("")))
                .unwrap_or_else(|| "-".into());
            let req = f["required_text"].as_str().unwrap_or("-");
            lines.push((8.0, format!("[{st}] {code} ({clause}) {title} | {meas} vs {req}")));
        }
    }

    // Paginate ~48 lines per A4 page
    let chunks: Vec<&[(f32, String)]> = lines.chunks(48).collect();
    let mut objects: Vec<String> = Vec::new();
    objects.push(String::new()); // obj 1 placeholder (Catalog)
    objects.push(String::new()); // obj 2 placeholder (Pages)
    objects.push("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>".to_string()); // obj 3

    let mut page_obj_ids = Vec::new();
    for chunk in chunks {
        let mut stream = String::from("BT\n");
        let mut y = 800.0f32;
        for (sz, txt) in chunk {
            stream.push_str(&format!("/F1 {sz:.1} Tf 36 {y:.1} Td ({}) Tj T*\n", pdf_escape(txt)));
            // Reset positioning cleanly with 1 0 0 1 Tm per line for reliable rendering
            stream.truncate(stream.len());
            y -= 15.0;
        }
        // Rebuild cleanly using absolute Tm positioning per line
        stream.clear();
        stream.push_str("BT\n");
        let mut cy = 805.0f32;
        for (sz, txt) in chunk {
            stream.push_str(&format!("/F1 {sz:.1} Tf 1 0 0 1 36 {cy:.1} Tm ({}) Tj\n", pdf_escape(txt)));
            cy -= 15.5;
        }
        stream.push_str("ET\n");

        let content_id = objects.len() + 1;
        objects.push(format!("<< /Length {} >>\nstream\n{stream}endstream", stream.len()));
        let page_id = objects.len() + 1;
        objects.push(format!(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {content_id} 0 R /Resources << /Font << /F1 3 0 R >> >> >>"
        ));
        page_obj_ids.push(page_id);
    }

    let kids: Vec<String> = page_obj_ids.iter().map(|id| format!("{id} 0 R")).collect();
    objects[0] = "<< /Type /Catalog /Pages 2 0 R >>".to_string();
    objects[1] = format!("<< /Type /Pages /Kids [{}] /Count {} >>", kids.join(" "), page_obj_ids.len());

    let mut pdf = Vec::from(b"%PDF-1.4\n" as &[u8]);
    let mut offsets = Vec::with_capacity(objects.len() + 1);
    offsets.push(0usize);
    for (i, obj) in objects.iter().enumerate() {
        offsets.push(pdf.len());
        pdf.extend_from_slice(format!("{} 0 obj\n{obj}\nendobj\n", i + 1).as_bytes());
    }
    let xref_offset = pdf.len();
    pdf.extend_from_slice(format!("xref\n0 {}\n0000000000 65535 f \n", offsets.len()).as_bytes());
    for off in offsets.iter().skip(1) {
        pdf.extend_from_slice(format!("{off:010} 00000 n \n").as_bytes());
    }
    pdf.extend_from_slice(
        format!(
            "trailer\n<< /Size {} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n",
            offsets.len()
        )
        .as_bytes(),
    );
    pdf
}

fn downloads_dir(cfg: &CoreConfig) -> PathBuf {
    #[cfg(windows)]
    if let Ok(profile) = std::env::var("USERPROFILE") {
        let p = PathBuf::from(profile).join("Downloads");
        if p.is_dir() {
            return p;
        }
    }
    #[cfg(not(windows))]
    if let Ok(home) = std::env::var("HOME") {
        let p = PathBuf::from(home).join("Downloads");
        if p.is_dir() {
            return p;
        }
    }
    cfg.data_dir.join("exports")
}

pub fn handle_export_excel(cfg: &CoreConfig, run_id: &str) -> InvokeResponse {
    let run_resp = handle_get_run(cfg, run_id);
    if run_resp.status != 200 {
        return run_resp;
    }
    let bytes = build_xlsx_bytes(&run_resp.body);
    InvokeResponse {
        status: 200,
        body: json!({
            "filename": format!("shilp_sahi_{run_id}.xlsx"),
            "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "data_base64": B64.encode(&bytes),
        }),
        is_base64: true,
    }
}

pub fn handle_export_pdf(cfg: &CoreConfig, run_id: &str) -> InvokeResponse {
    let run_resp = handle_get_run(cfg, run_id);
    if run_resp.status != 200 {
        return run_resp;
    }
    let bytes = build_audit_pdf_bytes(&run_resp.body);
    InvokeResponse {
        status: 200,
        body: json!({
            "filename": format!("shilp_sahi_audit_{run_id}.pdf"),
            "mime": "application/pdf",
            "data_base64": B64.encode(&bytes),
        }),
        is_base64: true,
    }
}

pub fn handle_save_export(cfg: &CoreConfig, run_id: &str, is_pdf: bool) -> InvokeResponse {
    let run_resp = handle_get_run(cfg, run_id);
    if run_resp.status != 200 {
        return run_resp;
    }
    let dir = downloads_dir(cfg);
    let _ = std::fs::create_dir_all(&dir);
    let (ext, bytes) = if is_pdf {
        ("pdf", build_audit_pdf_bytes(&run_resp.body))
    } else {
        ("xlsx", build_xlsx_bytes(&run_resp.body))
    };
    let filename = format!("shilp_sahi_{run_id}.{ext}");
    let dest = dir.join(&filename);
    match std::fs::write(&dest, &bytes) {
        Ok(()) => InvokeResponse::ok(json!({
            "saved": true,
            "filename": filename,
            "path": dest.display().to_string(),
        })),
        Err(e) => InvokeResponse::err(500, format!("Failed to save export: {e}")),
    }
}
