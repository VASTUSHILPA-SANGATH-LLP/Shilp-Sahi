use std::ffi::{CStr, CString};
use std::os::raw::{c_char, c_int};

fn cstr_to_str(ptr: *const c_char) -> &'static str {
    if ptr.is_null() {
        return "";
    }
    unsafe { CStr::from_ptr(ptr) }.to_str().unwrap_or("")
}

#[no_mangle]
pub extern "C" fn shilp_sahi_init(
    data_dir_utf8: *const c_char,
    resource_dir_utf8: *const c_char,
    archicad_version_utf8: *const c_char,
) -> c_int {
    let data_dir = cstr_to_str(data_dir_utf8);
    let res_dir = cstr_to_str(resource_dir_utf8);
    let ac_ver = cstr_to_str(archicad_version_utf8);
    match crate::init_core(data_dir, res_dir, ac_ver) {
        Ok(()) => 0,
        Err(_) => 1,
    }
}

#[no_mangle]
pub extern "C" fn shilp_sahi_invoke(
    method_utf8: *const c_char,
    path_utf8: *const c_char,
    body_json_utf8: *const c_char,
) -> *mut c_char {
    let method = cstr_to_str(method_utf8);
    let path = cstr_to_str(path_utf8);
    let body = cstr_to_str(body_json_utf8);

    let resp = crate::dispatch(method, path, body);
    let serialized = serde_json::to_string(&resp).unwrap_or_else(|e| {
        format!(
            "{{\"status\":500,\"body\":{{\"detail\":\"serialize error: {}\"}},\"is_base64\":false}}",
            e
        )
    });
    CString::new(serialized)
        .unwrap_or_else(|_| CString::new("{\"status\":500}").unwrap())
        .into_raw()
}

#[no_mangle]
pub extern "C" fn shilp_sahi_invoke_envelope(envelope_json_utf8: *const c_char) -> *mut c_char {
    let raw = cstr_to_str(envelope_json_utf8);
    let val: serde_json::Value = serde_json::from_str(raw).unwrap_or(serde_json::Value::Null);
    let method = val.get("method").and_then(|v| v.as_str()).unwrap_or("GET");
    let path = val.get("path").and_then(|v| v.as_str()).unwrap_or("/api/health");
    let body = val.get("body").and_then(|v| v.as_str()).unwrap_or("");

    let resp = crate::dispatch(method, path, body);
    let serialized = serde_json::to_string(&resp).unwrap_or_else(|e| {
        format!(
            "{{\"status\":500,\"body\":{{\"detail\":\"serialize error: {}\"}},\"is_base64\":false}}",
            e
        )
    });
    CString::new(serialized)
        .unwrap_or_else(|_| CString::new("{\"status\":500}").unwrap())
        .into_raw()
}

#[no_mangle]
pub extern "C" fn shilp_sahi_asset_port() -> u16 {
    crate::ensure_asset_server()
}

pub type PdfRenderFn = extern "C" fn(*const c_char, c_int, c_int, *const c_char) -> c_int;

#[no_mangle]
pub extern "C" fn shilp_sahi_set_pdf_renderer(fn_ptr: Option<PdfRenderFn>) {
    if let Some(f) = fn_ptr {
        crate::pdf_source::register_native_renderer(f);
    }
}

#[no_mangle]
pub extern "C" fn shilp_sahi_free_string(ptr: *mut c_char) {
    if !ptr.is_null() {
        unsafe {
            drop(CString::from_raw(ptr));
        }
    }
}
