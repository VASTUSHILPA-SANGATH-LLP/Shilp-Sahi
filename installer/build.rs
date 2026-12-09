use std::env;
use std::path::PathBuf;

fn main() {
    println!("cargo:rerun-if-env-changed=SHILP_SAHI_AC_VERSION");
    let ver = env::var("SHILP_SAHI_AC_VERSION").unwrap_or_else(|_| "29".to_string());
    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap());
    let apx_name = format!("ShilpSahi_AC{}.apx", ver);
    let apx_path = manifest_dir
        .parent()
        .unwrap()
        .join("build")
        .join("Release")
        .join(&apx_name);

    println!("cargo:rerun-if-changed={}", apx_path.display());
    println!("cargo:rustc-env=SHILP_SAHI_AC_VER={}", ver);
    println!("cargo:rustc-env=SHILP_SAHI_APX_NAME={}", apx_name);
    println!("cargo:rustc-env=SHILP_SAHI_APX_PATH={}", apx_path.display());
}
