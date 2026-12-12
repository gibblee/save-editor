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

#[cfg(feature = "bundle")]
const PAYLOAD: &[u8] = include_bytes!("../payload/payload.zip");

/// Empreinte FNV-1a de l'archive : un nouvel exe = un nouveau dossier runtime.
#[cfg(feature = "bundle")]
fn payload_id() -> String {
    let mut h: u64 = 0xcbf29ce484222325;
    for b in PAYLOAD {
        h ^= *b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    format!("{h:016x}")
}

/// Extrait l'archive embarquee si besoin et renvoie le moteur qu'elle contient.
#[cfg(feature = "bundle")]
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

fn find_engine() -> Option<Engine> {
    let me = std::env::current_exe().ok().and_then(|p| p.canonicalize().ok());
    let check = |dir: &Path| -> Option<Engine> {
        let frozen = dir.join("GTA6SaveEditor.exe");
        // jamais soi-meme (le lanceur ne doit pas se relancer en boucle)
        if frozen.is_file() && frozen.canonicalize().ok() != me {
            return Some(Engine::Frozen(frozen));
        }
        for repo in [dir.to_path_buf(), dir.join("repo")] {
            if repo.join("engine").join("main.py").is_file() {
                for venv in [repo.join(".venv"), repo.parent()?.join(".venv")] {
                    let py = venv.join("Scripts").join("python.exe");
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

fn app_data() -> PathBuf {
    let base = std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(std::env::temp_dir);
    base.join("GTA6SaveEditor")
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
        cmd.env("GSE_DATA", app_data().join("data")).env("PYTHONNOUSERSITE", "1").env("PYTHONDONTWRITEBYTECODE", "1");
    }
    cmd.env("GSE_NO_OPEN", "1")
        .env("GSE_NO_BROWSER", "1")
        .env("GSE_PORT", port().to_string())
        .stdin(Stdio::null())
        .stdout(log.try_clone()?)
        .stderr(log);
    #[cfg(windows)]
    cmd.creation_flags(NO_WINDOW);
    cmd.spawn()
}

/// Arrete le moteur et ses sous-processus (taskkill /T), sauf si un travail tourne.
fn stop_engine(child: &mut Option<Child>) {
    let Some(c) = child.as_mut() else { return };
    if job_running() {
        return; // un envoi ou import en cours : on le laisse finir
    }
    let pid = c.id().to_string();
    let mut k = Command::new("taskkill");
    k.args(["/PID", &pid, "/T", "/F"]).stdout(Stdio::null()).stderr(Stdio::null());
    #[cfg(windows)]
    k.creation_flags(NO_WINDOW);
    if k.status().is_err() {
        let _ = c.kill();
    }
    let _ = c.wait();
    *child = None;
}

fn open_external(url: &str) {
    if url.starts_with("http://") || url.starts_with("https://") {
        let mut c = Command::new("rundll32");
        c.args(["url.dll,FileProtocolHandler", url]);
        #[cfg(windows)]
        c.creation_flags(NO_WINDOW);
        let _ = c.spawn();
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
}

/// 12/12 : efface « GTA6 Editor.old.exe », « .old2.exe »... a cote de l'exe. Juste apres une mise a jour, l'ancien tourne
/// encore un instant : on reessaie pendant 30 s, en arriere-plan.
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

    let mut ctx = WebContext::new(Some(app_data().join("webview")));
    let webview = WebViewBuilder::new_with_web_context(&mut ctx)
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
