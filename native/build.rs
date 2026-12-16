// 03/12 : icone de l'exe (res/app.ico) compilee avec rc.exe du Windows SDK, puis liee comme ressource.
use std::path::PathBuf;
use std::process::Command;

fn rc_exe() -> Option<PathBuf> {
    if let Ok(p) = std::env::var("RC_EXE") {
        return Some(PathBuf::from(p));
    }
    let base = PathBuf::from(r"C:\Program Files (x86)\Windows Kits\10\bin");
    let mut vers: Vec<_> = std::fs::read_dir(&base).ok()?.flatten().map(|e| e.path()).filter(|p| p.join("x64").join("rc.exe").is_file()).collect();
    vers.sort();
    vers.pop().map(|p| p.join("x64").join("rc.exe"))
}

fn main() {
    println!("cargo:rerun-if-changed=res/app.rc");
    println!("cargo:rerun-if-changed=res/app.ico");
    // 16/12 : sur Mac l'icone est dans l'app (Contents/Resources/app.icns, tools/build_mac.py), pas dans l'executable
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return;
    }
    let out = PathBuf::from(std::env::var("OUT_DIR").unwrap()).join("app.res");
    match rc_exe() {
        Some(rc) => {
            let ok = Command::new(rc).arg("/nologo").arg("/fo").arg(&out).arg("res/app.rc").status().map(|s| s.success()).unwrap_or(false);
            if ok {
                println!("cargo:rustc-link-arg-bins={}", out.display());
            } else {
                println!("cargo:warning=rc.exe failed: no icon in the exe");
            }
        }
        None => println!("cargo:warning=rc.exe not found: no icon in the exe"),
    }
}
