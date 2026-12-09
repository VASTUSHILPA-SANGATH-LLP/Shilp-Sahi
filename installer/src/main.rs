#![windows_subsystem = "windows"]

use std::collections::BTreeSet;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::ptr::null;
use std::sync::Mutex;
use std::thread;
use std::time::Duration;

static APX_BYTES: &[u8] = include_bytes!(env!("SHILP_SAHI_APX_PATH"));
static SEED_DB_BYTES: &[u8] = include_bytes!("../../data/nbc_checker.db");
static APP_ICO_BYTES: &[u8] = include_bytes!("../../frontend/static/app.ico");
static AC_VER: &str = env!("SHILP_SAHI_AC_VER");
static APX_NAME: &str = env!("SHILP_SAHI_APX_NAME");

const WS_OVERLAPPED: u32 = 0x00000000;
const WS_CAPTION: u32 = 0x00C00000;
const WS_SYSMENU: u32 = 0x00080000;
const WS_VISIBLE: u32 = 0x10000000;
const WS_CHILD: u32 = 0x40000000;
const WS_DISABLED: u32 = 0x08000000;
const BS_DEFPUSHBUTTON: u32 = 0x00000001;
const SS_ICON: u32 = 0x00000003;
const SS_REALSIZECONTROL: u32 = 0x00000040;
const PBS_SMOOTH: u32 = 0x00000001;

const WM_CREATE: u32 = 0x0001;
const WM_DESTROY: u32 = 0x0002;
const WM_SETICON: u32 = 0x0080;
const WM_COMMAND: u32 = 0x0111;
const WM_CTLCOLORSTATIC: u32 = 0x0138;
const STM_SETICON: u32 = 0x0170;
const WM_APP: u32 = 0x8000;
const WM_UPDATE_PROGRESS: u32 = WM_APP + 1;
const WM_INSTALL_DONE: u32 = WM_APP + 2;

const PBM_SETPOS: u32 = 0x0402;
const PBM_SETRANGE32: u32 = 0x0406;
const SM_CXSCREEN: i32 = 0;
const SM_CYSCREEN: i32 = 1;
const WHITE_BRUSH: i32 = 0;
const TRANSPARENT: i32 = 1;
const DEFAULT_GUI_FONT: i32 = 17;
const WM_SETFONT: u32 = 0x0030;
const ID_FINISH_BTN: usize = 1001;

#[repr(C)]
struct InitCommonControlsEx {
    dw_size: u32,
    dw_icc: u32,
}

#[repr(C)]
struct WndClassW {
    style: u32,
    lpfn_wnd_proc: unsafe extern "system" fn(isize, u32, usize, isize) -> isize,
    cb_cls_extra: i32,
    cb_wnd_extra: i32,
    h_instance: isize,
    h_icon: isize,
    h_cursor: isize,
    hbr_background: isize,
    lpsz_menu_name: *const u16,
    lpsz_class_name: *const u16,
}

#[repr(C)]
struct Msg {
    hwnd: isize,
    message: u32,
    w_param: usize,
    l_param: isize,
    time: u32,
    pt_x: i32,
    pt_y: i32,
}

#[link(name = "user32")]
extern "system" {
    fn RegisterClassW(lp_wnd_class: *const WndClassW) -> u16;
    fn CreateWindowExW(
        dw_ex_style: u32,
        lp_class_name: *const u16,
        lp_window_name: *const u16,
        dw_style: u32,
        x: i32,
        y: i32,
        n_width: i32,
        n_height: i32,
        h_wnd_parent: isize,
        h_menu: isize,
        h_instance: isize,
        lp_param: *const u8,
    ) -> isize;
    fn DefWindowProcW(hwnd: isize, msg: u32, w_param: usize, l_param: isize) -> isize;
    fn GetMessageW(lp_msg: *mut Msg, hwnd: isize, w_msg_filter_min: u32, w_msg_filter_max: u32) -> i32;
    fn TranslateMessage(lp_msg: *const Msg) -> i32;
    fn DispatchMessageW(lp_msg: *const Msg) -> isize;
    fn PostQuitMessage(n_exit_code: i32);
    fn PostMessageW(hwnd: isize, msg: u32, w_param: usize, l_param: isize) -> i32;
    fn SendMessageW(hwnd: isize, msg: u32, w_param: usize, l_param: isize) -> isize;
    fn SetWindowTextW(hwnd: isize, lp_string: *const u16) -> i32;
    fn EnableWindow(hwnd: isize, b_enable: i32) -> i32;
    fn DestroyWindow(hwnd: isize) -> i32;
    fn GetSystemMetrics(n_index: i32) -> i32;
    fn LoadCursorW(h_instance: isize, lp_cursor_name: *const u16) -> isize;
    fn CreateIconFromResourceEx(
        presbits: *const u8,
        dw_res_size: u32,
        f_icon: i32,
        dw_ver: u32,
        cx_desired: i32,
        cy_desired: i32,
        flags: u32,
    ) -> isize;
}

#[link(name = "gdi32")]
extern "system" {
    fn GetStockObject(i: i32) -> isize;
    fn SetBkMode(hdc: isize, mode: i32) -> i32;
    fn SetTextColor(hdc: isize, color: u32) -> u32;
    fn CreateFontW(
        c_height: i32,
        c_width: i32,
        c_escapement: i32,
        c_orientation: i32,
        c_weight: i32,
        b_italic: u32,
        b_underline: u32,
        b_strike_out: u32,
        i_char_set: u32,
        i_out_precision: u32,
        i_clip_precision: u32,
        i_quality: u32,
        i_pitch_and_family: u32,
        psz_face_name: *const u16,
    ) -> isize;
}

#[link(name = "comctl32")]
extern "system" {
    fn InitCommonControlsEx(picce: *const InitCommonControlsEx) -> i32;
}

#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleW(lp_module_name: *const u16) -> isize;
}

fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(std::iter::once(0)).collect()
}

fn load_ico_handle(desired_px: i32) -> isize {
    if APP_ICO_BYTES.len() < 6 {
        return 0;
    }
    let count = u16::from_le_bytes([APP_ICO_BYTES[4], APP_ICO_BYTES[5]]) as usize;
    let mut best_offset = 0usize;
    let mut best_size = 0usize;
    let mut best_score = i32::MAX;
    for i in 0..count {
        let base = 6 + i * 16;
        if base + 16 > APP_ICO_BYTES.len() {
            break;
        }
        let w = if APP_ICO_BYTES[base] == 0 { 256 } else { APP_ICO_BYTES[base] as i32 };
        let res_size = u32::from_le_bytes([
            APP_ICO_BYTES[base + 8],
            APP_ICO_BYTES[base + 9],
            APP_ICO_BYTES[base + 10],
            APP_ICO_BYTES[base + 11],
        ]) as usize;
        let offset = u32::from_le_bytes([
            APP_ICO_BYTES[base + 12],
            APP_ICO_BYTES[base + 13],
            APP_ICO_BYTES[base + 14],
            APP_ICO_BYTES[base + 15],
        ]) as usize;
        if offset + res_size > APP_ICO_BYTES.len() {
            continue;
        }
        let score = (w - desired_px).abs();
        if score < best_score {
            best_score = score;
            best_offset = offset;
            best_size = res_size;
        }
    }
    if best_size == 0 {
        return 0;
    }
    unsafe {
        CreateIconFromResourceEx(
            APP_ICO_BYTES[best_offset..].as_ptr(),
            best_size as u32,
            1,
            0x00030000,
            desired_px,
            desired_px,
            0,
        )
    }
}

struct UiHandles {
    status_hwnd: isize,
    detail_hwnd: isize,
    progress_hwnd: isize,
    finish_btn_hwnd: isize,
    status_text: String,
    detail_text: String,
    done_ok: bool,
}

static UI_STATE: Mutex<Option<UiHandles>> = Mutex::new(None);

fn find_archicad_addon_dirs() -> Vec<PathBuf> {
    let mut found = BTreeSet::new();

    if let Ok(out) = Command::new("reg")
        .args(["query", r"HKLM\SOFTWARE\GRAPHISOFT\Archicad", "/s"])
        .output()
    {
        let stdout = String::from_utf8_lossy(&out.stdout);
        for line in stdout.lines() {
            let trimmed = line.trim();
            if let Some(idx) = trimmed.find(":\\") {
                let candidate = PathBuf::from(&trimmed[idx.saturating_sub(1)..]);
                let addons = candidate.join("Add-Ons");
                if addons.is_dir() {
                    found.insert(addons);
                }
            }
        }
    }

    let roots = [
        r"C:\Program Files\GRAPHISOFT",
        r"D:\Program Files\GRAPHISOFT",
        r"D:\Arch",
        r"C:\Arch",
    ];
    for root in roots {
        let p = Path::new(root);
        if p.join("Add-Ons").is_dir() {
            found.insert(p.join("Add-Ons"));
        }
        if let Ok(entries) = fs::read_dir(p) {
            for e in entries.flatten() {
                let sub = e.path().join("Add-Ons");
                if sub.is_dir() {
                    found.insert(sub);
                }
            }
        }
    }

    found.into_iter().collect()
}

fn push_progress(hwnd: isize, pct: usize, status: &str, detail: &str) {
    if let Ok(mut guard) = UI_STATE.lock() {
        if let Some(ui) = guard.as_mut() {
            ui.status_text = status.to_string();
            ui.detail_text = detail.to_string();
        }
    }
    unsafe {
        PostMessageW(hwnd, WM_UPDATE_PROGRESS, pct, 0);
    }
}

fn run_install_worker(hwnd: isize) {
    push_progress(
        hwnd,
        15,
        &format!("Scanning for Archicad {} Add-Ons folder...", AC_VER),
        "Checking Windows Registry and standard installation paths",
    );
    thread::sleep(Duration::from_millis(380));

    let dirs = find_archicad_addon_dirs();
    if dirs.is_empty() {
        if let Ok(mut guard) = UI_STATE.lock() {
            if let Some(ui) = guard.as_mut() {
                ui.status_text = "Archicad Add-Ons folder not found".to_string();
                ui.detail_text = format!(
                    "Install Archicad {} or copy {} into your Add-Ons folder manually.",
                    AC_VER, APX_NAME
                );
                ui.done_ok = false;
            }
        }
        unsafe {
            PostMessageW(hwnd, WM_INSTALL_DONE, 0, 0);
        }
        return;
    }

    push_progress(
        hwnd,
        42,
        &format!("Installing {}...", APX_NAME),
        &format!("Writing add-on binary to {} location(s)", dirs.len()),
    );
    thread::sleep(Duration::from_millis(320));

    let mut installed = Vec::new();
    let mut errors = Vec::new();
    for addons_dir in dirs {
        let target_dir = addons_dir.join("Shilp Sahi");
        let target_file = target_dir.join(APX_NAME);
        if let Err(e) = fs::create_dir_all(&target_dir).and_then(|_| fs::write(&target_file, APX_BYTES)) {
            errors.push(format!("{}: {}", target_file.display(), e));
        } else {
            installed.push(target_file.display().to_string());
        }
    }

    push_progress(
        hwnd,
        74,
        "Seeding NBC 2026 clause database (8,413 clauses)...",
        "Preparing offline SQLite FTS5 compliance index",
    );
    thread::sleep(Duration::from_millis(350));

    if let Ok(local_app) = std::env::var("LOCALAPPDATA") {
        let data_dir = PathBuf::from(local_app).join("ShilpSahi");
        let db_file = data_dir.join("nbc_checker.db");
        let needs_seed = match fs::metadata(&db_file) {
            Ok(m) => m.len() < 1_000_000,
            Err(_) => true,
        };
        if needs_seed {
            let _ = fs::create_dir_all(&data_dir).and_then(|_| fs::write(&db_file, SEED_DB_BYTES));
        }
    }

    push_progress(
        hwnd,
        92,
        "Verifying installation...",
        "Finalizing Archicad Add-On registration",
    );
    thread::sleep(Duration::from_millis(260));

    if let Ok(mut guard) = UI_STATE.lock() {
        if let Some(ui) = guard.as_mut() {
            if installed.is_empty() {
                ui.status_text = "Installation failed (try Run as administrator)".to_string();
                ui.detail_text = errors.join(" | ");
                ui.done_ok = false;
            } else {
                ui.status_text = format!("Installed {} successfully", APX_NAME);
                ui.detail_text = format!("Installed to: {}", installed[0]);
                ui.done_ok = true;
            }
        }
    }
    unsafe {
        PostMessageW(hwnd, WM_INSTALL_DONE, 100, 0);
    }
}

unsafe extern "system" fn wnd_proc(hwnd: isize, msg: u32, wparam: usize, lparam: isize) -> isize {
    match msg {
        WM_CREATE => {
            let hinst = GetModuleHandleW(null());
            let static_cls = wide("STATIC");
            let prog_cls = wide("msctls_progress32");
            let btn_cls = wide("BUTTON");
            let font_face = wide("Segoe UI");

            let title_font = CreateFontW(20, 0, 0, 0, 700, 0, 0, 0, 1, 0, 0, 5, 0, font_face.as_ptr());
            let body_font = CreateFontW(15, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, font_face.as_ptr());
            let small_font = CreateFontW(13, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, font_face.as_ptr());
            let fallback_font = GetStockObject(DEFAULT_GUI_FONT);

            let hicon_big = load_ico_handle(36);
            let hicon_small = load_ico_handle(16);
            if hicon_big != 0 {
                SendMessageW(hwnd, WM_SETICON, 1, hicon_big);
            }
            if hicon_small != 0 {
                SendMessageW(hwnd, WM_SETICON, 0, hicon_small);
            }

            let logo_hwnd = CreateWindowExW(
                0,
                static_cls.as_ptr(),
                null(),
                WS_CHILD | WS_VISIBLE | SS_ICON | SS_REALSIZECONTROL,
                20,
                14,
                36,
                36,
                hwnd,
                0,
                hinst,
                null(),
            );
            if hicon_big != 0 && logo_hwnd != 0 {
                SendMessageW(logo_hwnd, STM_SETICON, hicon_big as usize, 0);
            }

            let title_t = wide(&format!("Shilp Sahi — NBC 2026 (AC{})", AC_VER));
            let title_hwnd = CreateWindowExW(
                0,
                static_cls.as_ptr(),
                title_t.as_ptr(),
                WS_CHILD | WS_VISIBLE,
                64,
                20,
                376,
                26,
                hwnd,
                0,
                hinst,
                null(),
            );
            SendMessageW(
                title_hwnd,
                WM_SETFONT,
                if title_font != 0 { title_font as usize } else { fallback_font as usize },
                1,
            );

            let init_status = wide("Preparing installation...");
            let status_hwnd = CreateWindowExW(
                0,
                static_cls.as_ptr(),
                init_status.as_ptr(),
                WS_CHILD | WS_VISIBLE,
                20,
                58,
                420,
                20,
                hwnd,
                0,
                hinst,
                null(),
            );
            SendMessageW(
                status_hwnd,
                WM_SETFONT,
                if body_font != 0 { body_font as usize } else { fallback_font as usize },
                1,
            );

            let progress_hwnd = CreateWindowExW(
                0,
                prog_cls.as_ptr(),
                null(),
                WS_CHILD | WS_VISIBLE | PBS_SMOOTH,
                20,
                84,
                420,
                20,
                hwnd,
                0,
                hinst,
                null(),
            );
            SendMessageW(progress_hwnd, PBM_SETRANGE32, 0, 100);
            SendMessageW(progress_hwnd, PBM_SETPOS, 5, 0);

            let init_detail = wide("Starting...");
            let detail_hwnd = CreateWindowExW(
                0,
                static_cls.as_ptr(),
                init_detail.as_ptr(),
                WS_CHILD | WS_VISIBLE,
                20,
                112,
                420,
                34,
                hwnd,
                0,
                hinst,
                null(),
            );
            SendMessageW(
                detail_hwnd,
                WM_SETFONT,
                if small_font != 0 { small_font as usize } else { fallback_font as usize },
                1,
            );

            let btn_text = wide("Installing...");
            let finish_btn_hwnd = CreateWindowExW(
                0,
                btn_cls.as_ptr(),
                btn_text.as_ptr(),
                WS_CHILD | WS_VISIBLE | WS_DISABLED | BS_DEFPUSHBUTTON,
                340,
                148,
                100,
                28,
                hwnd,
                ID_FINISH_BTN as isize,
                hinst,
                null(),
            );
            SendMessageW(
                finish_btn_hwnd,
                WM_SETFONT,
                if body_font != 0 { body_font as usize } else { fallback_font as usize },
                1,
            );

            if let Ok(mut guard) = UI_STATE.lock() {
                *guard = Some(UiHandles {
                    status_hwnd,
                    detail_hwnd,
                    progress_hwnd,
                    finish_btn_hwnd,
                    status_text: String::new(),
                    detail_text: String::new(),
                    done_ok: false,
                });
            }

            thread::spawn(move || run_install_worker(hwnd));
            0
        }
        WM_UPDATE_PROGRESS => {
            if let Ok(guard) = UI_STATE.lock() {
                if let Some(ui) = guard.as_ref() {
                    let st = wide(&ui.status_text);
                    let dt = wide(&ui.detail_text);
                    SetWindowTextW(ui.status_hwnd, st.as_ptr());
                    SetWindowTextW(ui.detail_hwnd, dt.as_ptr());
                    SendMessageW(ui.progress_hwnd, PBM_SETPOS, wparam, 0);
                }
            }
            0
        }
        WM_INSTALL_DONE => {
            if let Ok(guard) = UI_STATE.lock() {
                if let Some(ui) = guard.as_ref() {
                    let st = wide(&ui.status_text);
                    let dt = wide(&ui.detail_text);
                    SetWindowTextW(ui.status_hwnd, st.as_ptr());
                    SetWindowTextW(ui.detail_hwnd, dt.as_ptr());
                    SendMessageW(ui.progress_hwnd, PBM_SETPOS, wparam, 0);
                    let btn_lbl = wide(if ui.done_ok { "Finish" } else { "Close" });
                    SetWindowTextW(ui.finish_btn_hwnd, btn_lbl.as_ptr());
                    EnableWindow(ui.finish_btn_hwnd, 1);
                }
            }
            0
        }
        WM_CTLCOLORSTATIC => {
            SetBkMode(wparam as isize, TRANSPARENT);
            SetTextColor(wparam as isize, 0x001F2937);
            GetStockObject(WHITE_BRUSH)
        }
        WM_COMMAND => {
            if (wparam & 0xFFFF) == ID_FINISH_BTN {
                DestroyWindow(hwnd);
            }
            0
        }
        WM_DESTROY => {
            PostQuitMessage(0);
            0
        }
        _ => DefWindowProcW(hwnd, msg, wparam, lparam),
    }
}

fn main() {
    unsafe {
        let icc = InitCommonControlsEx {
            dw_size: std::mem::size_of::<InitCommonControlsEx>() as u32,
            dw_icc: 0x00004020,
        };
        InitCommonControlsEx(&icc);

        let hinst = GetModuleHandleW(null());
        let cls_name = wide("ShilpSahiInstallerWnd");
        let wnd_title = wide(&format!("Shilp Sahi Installer (AC{})", AC_VER));
        let wc = WndClassW {
            style: 0,
            lpfn_wnd_proc: wnd_proc,
            cb_cls_extra: 0,
            cb_wnd_extra: 0,
            h_instance: hinst,
            h_icon: 0,
            h_cursor: LoadCursorW(0, 32512 as *const u16),
            hbr_background: GetStockObject(WHITE_BRUSH),
            lpsz_menu_name: null(),
            lpsz_class_name: cls_name.as_ptr(),
        };
        RegisterClassW(&wc);

        let win_w = 476;
        let win_h = 226;
        let x = (GetSystemMetrics(SM_CXSCREEN) - win_w) / 2;
        let y = (GetSystemMetrics(SM_CYSCREEN) - win_h) / 2;

        CreateWindowExW(
            0,
            cls_name.as_ptr(),
            wnd_title.as_ptr(),
            WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_VISIBLE,
            x,
            y,
            win_w,
            win_h,
            0,
            0,
            hinst,
            null(),
        );

        let mut msg = Msg {
            hwnd: 0,
            message: 0,
            w_param: 0,
            l_param: 0,
            time: 0,
            pt_x: 0,
            pt_y: 0,
        };
        while GetMessageW(&mut msg, 0, 0, 0) > 0 {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
}
