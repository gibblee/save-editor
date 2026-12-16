//! GTA6 Save Editor : application de bureau native.
//!
//! Fenetre native (tao) + WebView2 (wry) qui affiche l'interface du moteur local.
//! Le moteur reste le moteur Python existant (repo/engine, Save Garage, GarlicSaves) : il est demarre ici,
//! cache (pas de console), et arrete a la fermeture de la fenetre, sauf si un travail tourne encore
//! (envoi, import...) : dans ce cas il est laisse finir.
//!
//! Recherche du moteur, dans l'ordre :
//!   1. GSE_ENGINE_DIR (dossier contenant engine/main.py, ou GTA6SaveEditor.exe)
//!   2. <dossier de l'exe>/engine/GTA6SaveEditor.exe (version figee PyInstaller, pour distribuer)
//!   3. un dossier parent qui contient repo/engine/main.py et .venv/Scripts/python.exe (developpement)
//!
//! 03/12 : version « exe unique » (feature `bundle`) : Python + moteur + donnees du jeu sont dans l'exe
//! (payload/payload.zip, include_bytes), extraits une fois dans %LOCALAPPDATA%/GTA6SaveEditor/runtime/<empreinte>
//! avec le tar.exe de Windows. Les donnees du joueur (sessions, sauvegardes) vont dans ...\GTA6SaveEditor\data.
//!
//! 16/12 : macOS. Meme fenetre (tao + WKWebView). En version `bundle`, Python et le moteur ne sont pas dans l'executable :
//! ils sont dans l'app elle-meme (GTA6 Save Editor.app/Contents/Resources/python et .../app, voir tools/build_mac.py), lus
//! sur place, sans extraction. Les donnees du joueur vont dans ~/Library/Application Support/GTA6SaveEditor/data.
//! En plus sur Mac : barre de menus (Cmd+Q, Cmd+C/V...), fenetres confirm() natives, telechargements dans ~/Downloads.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

use tao::dpi::LogicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoopBuilder};
use tao::window::{Icon, WindowBuilder};
use wry::{NewWindowResponse, WebContext, WebViewBuilder};

#[cfg(windows)]
use std::os::windows::process::CommandExt;

const TITLE: &str = "GTA6 Save Editor";
#[cfg(windows)]
const NO_WINDOW: u32 = 0x0800_0000;

fn port() -> u16 {
    std::env::var("GSE_PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(46606)
}

fn addr() -> SocketAddr {
    SocketAddr::from(([127, 0, 0, 1], port()))
}

fn base_url() -> String {
    format!("http://127.0.0.1:{}", port())
}

/// GET minimal sur le moteur local (pas de proxy, pas de dependance HTTP).
fn get(path: &str) -> Option<String> {
    let mut s = TcpStream::connect_timeout(&addr(), Duration::from_millis(500)).ok()?;
    s.set_read_timeout(Some(Duration::from_secs(3))).ok()?;
    write!(s, "GET {path} HTTP/1.0\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n").ok()?;
    let mut buf = String::new();
    s.read_to_string(&mut buf).ok()?;
    buf.split_once("\r\n\r\n").map(|(_, body)| body.to_string())
}

/// Le moteur repond (meme test que le moteur lui-meme : /api/state contient "titles").
fn engine_up() -> bool {
    get("/api/state").is_some_and(|b| b.contains("\"titles\""))
}

/// Un travail du moteur est en cours (job.status == running).
fn job_running() -> bool {
    get("/api/state").is_some_and(|b| {
        b.find("\"job\"").is_some_and(|i| {
            let tail = &b[i..b.len().min(i + 400)];
            tail.contains("\"status\": \"running\"") || tail.contains("\"status\":\"running\"")
        })
    })
}

enum Engine {
    Frozen(PathBuf),                  // GTA6SaveEditor.exe
    Dev { python: PathBuf, repo: PathBuf },
}

/// Moteur fige par PyInstaller (repo/build.bat) : GTA6SaveEditor.exe sous Windows, GTA6SaveEditor ailleurs.
const FROZEN_NAME: &str = if cfg!(windows) { "GTA6SaveEditor.exe" } else { "GTA6SaveEditor" };

/// Python d'un venv : Scripts\python.exe sous Windows, bin/python3 sur Mac et Linux.
fn venv_python(venv: &Path) -> PathBuf {
    if cfg!(windows) { venv.join("Scripts").join("python.exe") } else { venv.join("bin").join("python3") }
}

#[cfg(all(feature = "bundle", not(target_os = "macos")))]
const PAYLOAD: &[u8] = include_bytes!("../payload/payload.zip");

/// Empreinte FNV-1a de l'archive : un nouvel exe = un nouveau dossier runtime.
#[cfg(all(feature = "bundle", not(target_os = "macos")))]
fn payload_id() -> String {
    let mut h: u64 = 0xcbf29ce484222325;
    for b in PAYLOAD {
        h ^= *b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    format!("{h:016x}")
}

/// Extrait l'archive embarquee si besoin et renvoie le moteur qu'elle contient.
#[cfg(all(feature = "bundle", not(target_os = "macos")))]
fn bundled_engine() -> Result<Engine, String> {
    let root = app_data().join("runtime");
    let dir = root.join(payload_id());
    let ok = dir.join(".ok");
    if !ok.is_file() {
        let tmp = root.join(format!("{}.tmp", payload_id()));
        let _ = std::fs::remove_dir_all(&tmp);
        std::fs::create_dir_all(&tmp).map_err(|e| format!("cannot create {}: {e}", tmp.display()))?;
        let zip = root.join("payload.zip");
        std::fs::write(&zip, PAYLOAD).map_err(|e| format!("cannot write the archive: {e}"))?;
        let tar = std::env::var_os("SystemRoot").map(PathBuf::from).unwrap_or_else(|| PathBuf::from(r"C:\Windows")).join("System32").join("tar.exe");
        let mut c = Command::new(tar);
        c.arg("-xf").arg(&zip).arg("-C").arg(&tmp).stdout(Stdio::null()).stderr(Stdio::null());
        #[cfg(windows)]
        c.creation_flags(NO_WINDOW);
        let st = c.status().map_err(|e| format!("tar.exe: {e}"))?;
        let _ = std::fs::remove_file(&zip);
        if !st.success() {
            return Err(format!("tar.exe failed ({st})"));
        }
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::rename(&tmp, &dir).map_err(|e| format!("cannot finish the install: {e}"))?;
        std::fs::write(&ok, b"ok").map_err(|e| e.to_string())?;
        // anciennes versions extraites
        if let Ok(rd) = std::fs::read_dir(&root) {
            for e in rd.flatten() {
                if e.path() != dir && e.path().is_dir() {
                    let _ = std::fs::remove_dir_all(e.path());
                }
            }
        }
    }
    Ok(Engine::Dev { python: dir.join("python").join("python.exe"), repo: dir.join("app").join("repo") })
}

/// Mac : Python et le moteur sont dans l'app (Contents/Resources), signes avec elle ; rien a extraire.
#[cfg(all(feature = "bundle", target_os = "macos"))]
fn bundled_engine() -> Result<Engine, String> {
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let res = exe.parent().and_then(Path::parent).map(|c| c.join("Resources")).ok_or("no Resources folder")?;
    let python = res.join("python").join("bin").join("python3");
    let repo = res.join("app").join("repo");
    if python.is_file() && repo.join("engine").join("main.py").is_file() {
        Ok(Engine::Dev { python, repo })
    } else {
        Err(format!("The app is incomplete ({} is missing). Download it again.", res.display()))
    }
}

fn find_engine() -> Option<Engine> {
    let me = std::env::current_exe().ok().and_then(|p| p.canonicalize().ok());
    let check = |dir: &Path| -> Option<Engine> {
        let frozen = dir.join(FROZEN_NAME);
        // jamais soi-meme (le lanceur ne doit pas se relancer en boucle)
        if frozen.is_file() && frozen.canonicalize().ok() != me {
            return Some(Engine::Frozen(frozen));
        }
        for repo in [dir.to_path_buf(), dir.join("repo")] {
            if repo.join("engine").join("main.py").is_file() {
                for venv in [repo.join(".venv"), repo.parent()?.join(".venv")] {
                    let py = venv_python(&venv);
                    if py.is_file() {
                        return Some(Engine::Dev { python: py, repo });
                    }
                }
            }
        }
        None
    };
    if let Ok(d) = std::env::var("GSE_ENGINE_DIR") {
        if let Some(e) = check(Path::new(&d)) {
            return Some(e);
        }
    }
    let exe = std::env::current_exe().ok()?;
    let mut dir = exe.parent()?.to_path_buf();
    if let Some(e) = check(&dir.join("engine")) {
        return Some(e);
    }
    for _ in 0..6 {
        if let Some(e) = check(&dir) {
            return Some(e);
        }
        dir = dir.parent()?.to_path_buf();
    }
    None
}

/// Dossier de l'app pour cet utilisateur : %LOCALAPPDATA%\GTA6SaveEditor sous Windows,
/// ~/Library/Application Support/GTA6SaveEditor sur Mac (~/.local/share/GTA6SaveEditor sous Linux).
fn app_data() -> PathBuf {
    #[cfg(windows)]
    let base = std::env::var_os("LOCALAPPDATA").map(PathBuf::from);
    #[cfg(target_os = "macos")]
    let base = std::env::var_os("HOME").map(|h| PathBuf::from(h).join("Library").join("Application Support"));
    #[cfg(not(any(windows, target_os = "macos")))]
    let base = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".local").join("share")));
    base.unwrap_or_else(std::env::temp_dir).join("GTA6SaveEditor")
}

fn start_engine(e: &Engine) -> std::io::Result<Child> {
    let logs = app_data();
    std::fs::create_dir_all(&logs)?;
    let log = std::fs::File::create(logs.join("engine.log"))?;
    let mut cmd = match e {
        Engine::Frozen(exe) => {
            let mut c = Command::new(exe);
            if let Some(d) = exe.parent() {
                c.current_dir(d);
            }
            c
        }
        Engine::Dev { python, repo } => {
            let mut c = Command::new(python);
            c.arg("-u").arg(repo.join("engine").join("main.py")).current_dir(repo);
            c
        }
    };
    if cfg!(feature = "bundle") {
        cmd.env("GSE_DATA", app_data().join("data")).env("PYTHONNOUSERSITE", "1");
        if cfg!(target_os = "macos") {
            // l'app est signee et peut etre en lecture seule : le bytecode et les caches du moteur vont dans le dossier utilisateur
            cmd.env("PYTHONPYCACHEPREFIX", app_data().join("pycache")).env("GSE_CACHE", app_data().join("cache"));
            // le Python embarque a son propre OpenSSL : on lui donne les certificats racine du systeme
            if std::env::var_os("SSL_CERT_FILE").is_none() && Path::new("/etc/ssl/cert.pem").is_file() {
                cmd.env("SSL_CERT_FILE", "/etc/ssl/cert.pem");
            }
        } else {
            cmd.env("PYTHONDONTWRITEBYTECODE", "1");
        }
    }
    cmd.env("GSE_NO_OPEN", "1")
        .env("GSE_NO_BROWSER", "1")
        .env("GSE_PORT", port().to_string())
        .stdin(Stdio::null())
        .stdout(log.try_clone()?)
        .stderr(log);
    #[cfg(windows)]
    cmd.creation_flags(NO_WINDOW);
    // Mac/Linux : le moteur ouvre son propre groupe de processus, pour l'arreter avec ses sous-processus
    #[cfg(unix)]
    std::os::unix::process::CommandExt::process_group(&mut cmd, 0);
    cmd.spawn()
}

#[cfg(unix)]
unsafe extern "C" {
    fn killpg(pgrp: i32, sig: i32) -> i32;
}

/// Arrete le moteur et ses sous-processus (taskkill /T, ou son groupe de processus sur Mac), sauf si un travail tourne.
fn stop_engine(child: &mut Option<Child>) {
    let Some(c) = child.as_mut() else { return };
    if job_running() {
        return; // un envoi ou import en cours : on le laisse finir
    }
    #[cfg(windows)]
    {
        let pid = c.id().to_string();
        let mut k = Command::new("taskkill");
        k.args(["/PID", &pid, "/T", "/F"]).stdout(Stdio::null()).stderr(Stdio::null());
        k.creation_flags(NO_WINDOW);
        if k.status().is_err() {
            let _ = c.kill();
        }
    }
    #[cfg(unix)]
    {
        const SIGKILL: i32 = 9;
        if unsafe { killpg(c.id() as i32, SIGKILL) } != 0 {
            let _ = c.kill();
        }
    }
    #[cfg(not(any(windows, unix)))]
    let _ = c.kill();
    let _ = c.wait();
    *child = None;
}

fn open_external(url: &str) {
    if url.starts_with("http://") || url.starts_with("https://") {
        #[cfg(windows)]
        {
            let mut c = Command::new("rundll32");
            c.args(["url.dll,FileProtocolHandler", url]);
            c.creation_flags(NO_WINDOW);
            let _ = c.spawn();
        }
        #[cfg(target_os = "macos")]
        let _ = Command::new("/usr/bin/open").arg(url).spawn();
        #[cfg(not(any(windows, target_os = "macos")))]
        let _ = Command::new("xdg-open").arg(url).spawn();
    }
}

fn is_local(url: &str) -> bool {
    let b = base_url();
    url == b || url.starts_with(&(b.clone() + "/")) || url.starts_with("about:") || url.starts_with("data:")
}

const LOADING: &str = r#"<!doctype html><meta charset="utf-8"><style>
html,body{height:100%;margin:0;background:#0f1115;color:#d7dae0;font:15px system-ui,sans-serif}
body{display:grid;place-items:center}p{opacity:.7}</style><body><div><h2>GTA6 Save Editor</h2><p id="m">Starting the engine… (the first launch unpacks the app, a few seconds)</p></div>"#;

fn error_page(msg: &str) -> String {
    format!(
        r#"<!doctype html><meta charset="utf-8"><style>html,body{{height:100%;margin:0;background:#0f1115;color:#d7dae0;font:15px system-ui,sans-serif}}body{{display:grid;place-items:center}}code{{color:#f0a}}</style><body><div><h2>GTA6 Save Editor</h2><p>{}</p><p>Log: <code>{}</code></p></div>"#,
        msg,
        app_data().join("engine.log").display()
    )
}

enum UserEvent {
    Ready,
    Failed(String),
    #[cfg(target_os = "macos")]
    Menu(muda::MenuId),
}

/// 16/12 : ce qu'une app Mac doit faire elle-meme et que tao / wry ne font pas.
#[cfg(target_os = "macos")]
mod mac {
    use super::TITLE;
    use block2::Block;
    use muda::accelerator::{Accelerator, Code, Modifiers};
    use muda::{AboutMetadata, Menu, MenuId, MenuItem, PredefinedMenuItem, Submenu};
    use objc2::rc::Retained;
    use objc2::runtime::{AnyClass, AnyObject, Bool, Sel};
    use objc2::{MainThreadMarker, msg_send, sel};
    use objc2_app_kit::{NSAlert, NSAlertFirstButtonReturn};
    use objc2_foundation::NSString;

    pub struct Menus {
        pub bar: Menu,
        pub window: Submenu,
        pub quit: MenuId,
        pub reload: MenuId,
    }

    /// Barre de menus standard. Sans elle, Cmd+Q, Cmd+W et le copier-coller (Cmd+C/V/X/A, Cmd+Z) ne marchent pas
    /// dans la page. « Quitter » est a nous (et pas celui du systeme) pour arreter le moteur comme la fermeture de la fenetre.
    pub fn menus() -> Menus {
        let quit = MenuItem::new(format!("Quit {TITLE}"), true, Some(Accelerator::new(Modifiers::META, Code::KeyQ)));
        let reload = MenuItem::new("Reload", true, Some(Accelerator::new(Modifiers::META, Code::KeyR)));
        let about = AboutMetadata { name: Some(TITLE.into()), version: Some(env!("CARGO_PKG_VERSION").into()), ..Default::default() };
        let sep = PredefinedMenuItem::separator;
        let app = Submenu::with_items(
            TITLE,
            true,
            &[
                &PredefinedMenuItem::about(None, Some(about)),
                &sep(),
                &PredefinedMenuItem::services(None),
                &sep(),
                &PredefinedMenuItem::hide(None),
                &PredefinedMenuItem::hide_others(None),
                &PredefinedMenuItem::show_all(None),
                &sep(),
                &quit,
            ],
        )
        .expect("menu");
        let edit = Submenu::with_items(
            "Edit",
            true,
            &[
                &PredefinedMenuItem::undo(None),
                &PredefinedMenuItem::redo(None),
                &sep(),
                &PredefinedMenuItem::cut(None),
                &PredefinedMenuItem::copy(None),
                &PredefinedMenuItem::paste(None),
                &PredefinedMenuItem::select_all(None),
            ],
        )
        .expect("menu");
        let view = Submenu::with_items("View", true, &[&reload, &sep(), &PredefinedMenuItem::fullscreen(None)]).expect("menu");
        let window = Submenu::with_items(
            "Window",
            true,
            &[&PredefinedMenuItem::minimize(None), &PredefinedMenuItem::maximize(None), &sep(), &PredefinedMenuItem::close_window(None)],
        )
        .expect("menu");
        let bar = Menu::with_items(&[&app, &edit, &view, &window]).expect("menu");
        Menus { bar, window, quit: quit.id().clone(), reload: reload.id().clone() }
    }

    /// Test (tools/mac_smoke_test.sh) : avec GSE_TEST_DIALOGS, confirm() et alert() repondent OK sans rien afficher, et la
    /// page ecrit ce que confirm() lui a rendu et son adresse dans <dossier de l'app>/dialog-test.txt (« false » = fenetres non branchees).
    pub fn test_dialogs() -> bool {
        std::env::var_os("GSE_TEST_DIALOGS").is_some()
    }

    fn alert(msg: &NSString, cancel: bool) -> bool {
        if test_dialogs() {
            return true;
        }
        let Some(mtm) = MainThreadMarker::new() else { return false };
        let a = NSAlert::new(mtm);
        a.setMessageText(msg);
        a.addButtonWithTitle(&NSString::from_str("OK"));
        if cancel {
            a.addButtonWithTitle(&NSString::from_str("Cancel"));
        }
        a.runModal() == NSAlertFirstButtonReturn
    }

    extern "C-unwind" fn confirm_panel(_: &AnyObject, _: Sel, _: &AnyObject, msg: &NSString, _: &AnyObject, done: &Block<dyn Fn(Bool)>) {
        done.call((Bool::new(alert(msg, true)),));
    }

    extern "C-unwind" fn alert_panel(_: &AnyObject, _: Sel, _: &AnyObject, msg: &NSString, _: &AnyObject, done: &Block<dyn Fn()>) {
        alert(msg, false);
        done.call(());
    }

    /// WKWebView n'affiche confirm() et alert() que si l'app le fait : sans ca, confirm() repond « Annuler » tout de suite
    /// (Quitter, Retirer, Tout effacer, et les confirmations de l'onglet Save Garage ne passaient jamais).
    /// On ajoute les deux methodes au delegue de wry, puis on le redonne a la vue (WebKit lit ses methodes a ce moment-la).
    pub fn native_dialogs(webview: &wry::WebView) {
        use wry::WebViewExtMacOS;
        let wk = webview.webview();
        unsafe {
            let delegate: Option<Retained<AnyObject>> = msg_send![&*wk, UIDelegate];
            let Some(delegate) = delegate else { return };
            let cls = delegate.class() as *const AnyClass as *mut AnyClass;
            // types : void, self, _cmd, WKWebView, NSString, WKFrameInfo, bloc
            let confirm: unsafe extern "C-unwind" fn() = std::mem::transmute(
                confirm_panel as extern "C-unwind" fn(&AnyObject, Sel, &AnyObject, &NSString, &AnyObject, &Block<dyn Fn(Bool)>),
            );
            let alert: unsafe extern "C-unwind" fn() =
                std::mem::transmute(alert_panel as extern "C-unwind" fn(&AnyObject, Sel, &AnyObject, &NSString, &AnyObject, &Block<dyn Fn()>));
            // class_addMethod ne remplace rien : si une version de wry les fournit un jour, les siennes restent
            objc2::ffi::class_addMethod(
                cls,
                sel!(webView:runJavaScriptConfirmPanelWithMessage:initiatedByFrame:completionHandler:),
                confirm,
                c"v@:@@@@?".as_ptr(),
            );
            objc2::ffi::class_addMethod(
                cls,
                sel!(webView:runJavaScriptAlertPanelWithMessage:initiatedByFrame:completionHandler:),
                alert,
                c"v@:@@@@?".as_ptr(),
            );
            let none: Option<&AnyObject> = None;
            let _: () = msg_send![&*wk, setUIDelegate: none];
            let _: () = msg_send![&*wk, setUIDelegate: &*delegate];
        }
    }

    /// Fichier telecharge (export du modele 3D...) : montre dans le Finder.
    pub fn reveal(path: &std::path::Path) {
        let _ = std::process::Command::new("/usr/bin/open").arg("-R").arg(path).spawn();
    }
}

/// 12/12 : efface « GTA6 Editor.old.exe », « .old2.exe »... a cote de l'exe. Juste apres une mise a jour, l'ancien tourne
/// encore un instant : on reessaie pendant 30 s, en arriere-plan.
#[cfg(windows)]
fn clean_old(dir: std::path::PathBuf, stem: String) {
    std::thread::spawn(move || {
        let prefix = format!("{stem}.old");
        for _ in 0..30 {
            let mut left = false;
            for f in std::fs::read_dir(&dir).into_iter().flatten().flatten() {
                let name = f.file_name().to_string_lossy().into_owned();
                let num = name.strip_prefix(&prefix).and_then(|x| x.strip_suffix(".exe"));
                if num.is_some_and(|x| x.chars().all(|c| c.is_ascii_digit())) && std::fs::remove_file(f.path()).is_err() {
                    left = true;
                }
            }
            if !left {
                return;
            }
            std::thread::sleep(std::time::Duration::from_secs(1));
        }
    });
}

/// 03/12 : mise a jour automatique. Un exe plus recent depose dans %LOCALAPPDATA%\GTA6SaveEditor\updates
/// (« GTA6 Editor.exe ») remplace celui-ci au lancement : l'ancien est renomme en .old.exe (Windows autorise
/// le renommage d'un exe en cours), le nouveau est copie a sa place puis relance. Le .old.exe est efface par la nouvelle version (clean_old).
/// Sur Mac, la mise a jour se fait en remplacant l'app (GTA6 Save Editor.app) : rien a faire ici.
#[cfg(not(windows))]
fn self_update() -> bool {
    false
}

#[cfg(windows)]
fn self_update() -> bool {
    let Ok(me) = std::env::current_exe() else { return false };
    let Some(dir) = me.parent() else { return false };
    let stem = me.file_stem().and_then(|s| s.to_str()).unwrap_or("GTA6 Editor").to_string();
    let old = dir.join(format!("{stem}.old.exe"));
    clean_old(dir.to_path_buf(), stem.clone());
    let cand = app_data().join("updates").join("GTA6 Editor.exe");
    if !cand.is_file() {
        return false;
    }
    let same = match (std::fs::read(&cand), std::fs::read(&me)) {
        (Ok(a), Ok(b)) => a == b,
        _ => true,
    };
    if same {
        let _ = std::fs::remove_file(&cand);
        return false;
    }
    let _ = std::fs::remove_file(&old);
    if std::fs::rename(&me, &old).is_err() {
        return false;
    }
    if std::fs::copy(&cand, &me).is_err() {
        let _ = std::fs::rename(&old, &me); // on remet l'ancien
        return false;
    }
    let _ = std::fs::remove_file(&cand);
    let _ = std::fs::write(app_data().join("updated.flag"), b"1");
    Command::new(&me).args(std::env::args_os().skip(1)).spawn().is_ok()
}

fn main() -> wry::Result<()> {
    if self_update() {
        return Ok(());
    }
    let event_loop = EventLoopBuilder::<UserEvent>::with_user_event().build();
    let proxy = event_loop.create_proxy();

    let window = WindowBuilder::new()
        .with_title(TITLE)
        .with_inner_size(LogicalSize::new(1440.0, 920.0))
        .with_min_inner_size(LogicalSize::new(900.0, 600.0))
        .with_window_icon(Icon::from_rgba(include_bytes!("../res/icon64.rgba").to_vec(), 64, 64).ok())
        .build(&event_loop)
        .expect("fenetre");

    #[cfg(target_os = "macos")]
    let menus = {
        let m = mac::menus();
        let p = std::sync::Mutex::new(proxy.clone());
        muda::MenuEvent::set_event_handler(Some(std::sync::Arc::new(move |e: muda::MenuEvent| {
            let _ = p.lock().unwrap().send_event(UserEvent::Menu(e.id));
        })));
        m
    };

    let mut ctx = WebContext::new(Some(app_data().join("webview")));
    let builder = WebViewBuilder::new_with_web_context(&mut ctx);
    // WebView2 (Windows) gere les telechargements tout seul ; WKWebView (Mac) les ignore sans ces deux fonctions
    #[cfg(target_os = "macos")]
    let builder = builder.with_download_started_handler(|_, _| true).with_download_completed_handler(|_, path, ok| {
        if let (true, Some(p)) = (ok, path) {
            mac::reveal(&p);
        }
    });
    #[cfg(target_os = "macos")]
    let builder = if mac::test_dialogs() {
        let out = app_data().join("dialog-test.txt");
        builder
            .with_initialization_script("setTimeout(function () { window.ipc.postMessage('confirm=' + confirm('GSE dialog test') + ' ' + location.href); }, 300);")
            .with_ipc_handler(move |req| {
                let _ = std::fs::write(&out, req.body());
            })
    } else {
        builder
    };
    let webview = builder
        .with_html(LOADING)
        .with_devtools(cfg!(debug_assertions))
        .with_navigation_handler(|url| {
            if is_local(&url) {
                true
            } else {
                open_external(&url);
                false
            }
        })
        .with_new_window_req_handler(|url, _| {
            if !is_local(&url) {
                open_external(&url);
            }
            NewWindowResponse::Deny
        })
        .build(&window)?;
    #[cfg(target_os = "macos")]
    mac::native_dialogs(&webview);

    // Moteur : on reutilise celui qui tourne deja, sinon on le demarre (apres extraction pour l'exe unique).
    let child: std::sync::Arc<std::sync::Mutex<Option<Child>>> = Default::default();
    if engine_up() {
        let _ = proxy.send_event(UserEvent::Ready);
    } else {
        let p = proxy.clone();
        let slot = child.clone();
        std::thread::spawn(move || {
            #[cfg(feature = "bundle")]
            let found = bundled_engine();
            #[cfg(not(feature = "bundle"))]
            let found = find_engine().ok_or_else(|| "Engine not found (engine/GTA6SaveEditor.exe, or repo/engine/main.py with .venv).".to_string());
            let e = match found {
                Ok(e) => e,
                Err(msg) => {
                    let _ = p.send_event(UserEvent::Failed(msg));
                    return;
                }
            };
            match start_engine(&e) {
                Err(err) => {
                    let _ = p.send_event(UserEvent::Failed(format!("Could not start the engine: {err}")));
                }
                Ok(c) => {
                    *slot.lock().unwrap() = Some(c);
                    let t0 = Instant::now();
                    while t0.elapsed() < Duration::from_secs(90) {
                        if engine_up() {
                            let _ = p.send_event(UserEvent::Ready);
                            return;
                        }
                        std::thread::sleep(Duration::from_millis(250));
                    }
                    let _ = p.send_event(UserEvent::Failed("The engine did not answer within 90 s.".into()));
                }
            }
        });
    }

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Wait;
        let _ = &ctx;
        match event {
            #[cfg(target_os = "macos")]
            Event::NewEvents(tao::event::StartCause::Init) => {
                menus.bar.init_for_nsapp();
                menus.window.set_as_windows_menu_for_nsapp();
            }
            #[cfg(target_os = "macos")]
            Event::UserEvent(UserEvent::Menu(id)) => {
                if id == menus.quit {
                    stop_engine(&mut child.lock().unwrap());
                    *control_flow = ControlFlow::Exit;
                } else if id == menus.reload {
                    let _ = webview.reload();
                }
            }
            // Mac : « Quitter » du Dock, fermeture de session... : le moteur s'arrete aussi
            #[cfg(target_os = "macos")]
            Event::LoopDestroyed => stop_engine(&mut child.lock().unwrap()),
            Event::UserEvent(UserEvent::Ready) => {
                let _ = webview.load_url(&base_url());
            }
            Event::UserEvent(UserEvent::Failed(msg)) => {
                let _ = webview.load_html(&error_page(&msg));
            }
            Event::WindowEvent { event: WindowEvent::CloseRequested, .. } => {
                stop_engine(&mut child.lock().unwrap());
                *control_flow = ControlFlow::Exit;
            }
            _ => {}
        }
    });
}
