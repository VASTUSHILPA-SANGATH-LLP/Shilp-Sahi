use std::env;
use std::fs;
use std::path::PathBuf;
use std::process::Command;

fn main() {
    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap());
    let root_dir = manifest_dir.parent().unwrap();

    let ac_ver = env::var("SHILP_SAHI_AC_VERSION")
        .or_else(|_| env::var("SHILP_SAHI_AC_VER"))
        .unwrap_or_else(|_| "29".to_string());
    let apx_name = env::var("SHILP_SAHI_APX_NAME").unwrap_or_else(|_| format!("ShilpSahi_AC{ac_ver}.apx"));
    let apx_path = env::var("SHILP_SAHI_APX_PATH").unwrap_or_else(|_| {
        root_dir
            .join("build/Release")
            .join(&apx_name)
            .to_string_lossy()
            .into_owned()
    });

    println!("cargo:rustc-env=SHILP_SAHI_AC_VER={ac_ver}");
    println!("cargo:rustc-env=SHILP_SAHI_APX_NAME={apx_name}");
    println!("cargo:rustc-env=SHILP_SAHI_APX_PATH={apx_path}");
    println!("cargo:rerun-if-changed={apx_path}");

    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return;
    }
    let ico_path = root_dir.join("frontend/static/app.ico");
    println!("cargo:rerun-if-changed={}", ico_path.display());
    if !ico_path.exists() {
        return;
    }
    let out_dir = PathBuf::from(env::var("OUT_DIR").unwrap());
    let rc_path = out_dir.join("installer_icon.rc");
    let res_path = out_dir.join("installer_icon.res");
    let ico_escaped = ico_path.to_string_lossy().replace('\\', "\\\\");
    fs::write(&rc_path, format!("1 ICON \"{}\"\n", ico_escaped)).ok();
    if let Ok(status) = Command::new("rc.exe")
        .args(["/nologo", "/fo"])
        .arg(&res_path)
        .arg(&rc_path)
        .status()
    {
        if status.success() && res_path.exists() {
            println!("cargo:rustc-link-arg-bins={}", res_path.display());
        }
    }
}
