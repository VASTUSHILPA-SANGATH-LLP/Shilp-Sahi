use std::env;
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

fn collect_files(base: &Path, dir: &Path, prefix: &str, out: &mut Vec<(String, PathBuf)>) {
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    let mut paths: Vec<_> = entries.flatten().map(|e| e.path()).collect();
    paths.sort();
    for p in paths {
        if p.is_dir() {
            collect_files(base, &p, prefix, out);
        } else if p.is_file() {
            if let Ok(rel) = p.strip_prefix(base) {
                let rel_posix = rel.to_string_lossy().replace('\\', "/");
                out.push((format!("{prefix}/{rel_posix}"), p));
            }
        }
    }
}

fn main() {
    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap());
    let repo_root = manifest_dir.parent().unwrap();

    let frontend_dir = repo_root.join("frontend");
    let rules_dir = repo_root.join("data").join("rules");
    let tables_dir = repo_root.join("data").join("tables");

    println!("cargo:rerun-if-changed={}", frontend_dir.display());
    println!("cargo:rerun-if-changed={}", rules_dir.display());
    println!("cargo:rerun-if-changed={}", tables_dir.display());

    let mut files = Vec::new();
    collect_files(&frontend_dir, &frontend_dir, "frontend", &mut files);
    collect_files(&rules_dir, &rules_dir, "rules", &mut files);
    collect_files(&tables_dir, &tables_dir, "tables", &mut files);

    let out_dir = PathBuf::from(env::var("OUT_DIR").unwrap());
    let dest = out_dir.join("embedded_assets.rs");
    let mut f = fs::File::create(&dest).expect("create embedded_assets.rs");

    writeln!(f, "pub static EMBEDDED_ASSETS: &[(&str, &[u8])] = &[").unwrap();
    for (rel, abs) in files {
        let abs_str = abs.to_string_lossy().replace('\\', "/");
        writeln!(f, "    ({rel:?}, include_bytes!({abs_str:?})),").unwrap();
    }
    writeln!(f, "];").unwrap();
}
