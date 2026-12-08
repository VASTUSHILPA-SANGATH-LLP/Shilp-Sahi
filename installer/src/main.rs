#![windows_subsystem = "windows"]

use std::collections::BTreeSet;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

static APX_BYTES: &[u8] = include_bytes!("../../build/Release/ShilpSahi_AC29.apx");
static SEED_DB_BYTES: &[u8] = include_bytes!("../../data/nbc_checker.db");

#[link(name = "user32")]
extern "system" {
    fn MessageBoxW(hwnd: isize, text: *const u16, caption: *const u16, utype: u32) -> i32;
}

fn show_message(title: &str, body: &str, is_error: bool) {
    let t: Vec<u16> = title.encode_utf16().chain(std::iter::once(0)).collect();
    let b: Vec<u16> = body.encode_utf16().chain(std::iter::once(0)).collect();
    let flags = if is_error { 0x10 } else { 0x40 };
    unsafe {
        MessageBoxW(0, b.as_ptr(), t.as_ptr(), flags);
    }
}

fn find_archicad_addon_dirs() -> Vec<PathBuf> {
    let mut found = BTreeSet::new();

    // 1. Query Windows Registry for GRAPHISOFT Archicad install paths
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

    // 2. Scan standard & custom drive roots for Archicad / Add-Ons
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

fn main() {
    let dirs = find_archicad_addon_dirs();
    if dirs.is_empty() {
        show_message(
            "Shilp Sahi Installer",
            "Could not find an Archicad Add-Ons folder automatically.\n\nPlease install Archicad 29 or copy ShilpSahi_AC29.apx into your Archicad Add-Ons folder manually.",
            true,
        );
        return;
    }

    let mut installed = Vec::new();
    let mut errors = Vec::new();

    for addons_dir in dirs {
        let target_dir = addons_dir.join("Shilp Sahi");
        let target_file = target_dir.join("ShilpSahi_AC29.apx");
        if let Err(e) = fs::create_dir_all(&target_dir).and_then(|_| fs::write(&target_file, APX_BYTES)) {
            errors.push(format!("{}: {}", target_file.display(), e));
        } else {
            installed.push(target_file.display().to_string());
        }
    }

    // Seed pre-indexed NBC 2026 SP 7 database into %LOCALAPPDATA%\ShilpSahi if missing or unindexed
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

    if installed.is_empty() {
        show_message(
            "Shilp Sahi Installer",
            &format!(
                "Installation failed (try right-clicking and choosing 'Run as administrator'):\n\n{}",
                errors.join("\n")
            ),
            true,
        );
    } else {
        show_message(
            "Shilp Sahi Installed",
            &format!(
                "Installed ShilpSahi_AC29.apx to:\n{}\n\nRestart Archicad 29 and open:\nShilp Sahi > Compliance Checker",
                installed.join("\n")
            ),
            false,
        );
    }
}
