use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::Read,
    net::TcpListener,
    path::{Path, PathBuf},
    process::Stdio,
    sync::Arc,
};
use tauri::{AppHandle, Emitter, Manager, State};
use tauri_plugin_dialog::DialogExt;
use tauri_plugin_shell::ShellExt;
use tokio::{process::Command, sync::Mutex, time::{sleep, Duration}};

const DEFAULT_ENGINE_URL: &str = "http://127.0.0.1:48176";
const CONSENT_FILE: &str = "ocr-model-consent.json";

#[derive(Clone, Serialize, Deserialize, Default)]
struct ModelConsent {
    accepted: bool,
    model_id: Option<String>,
    sha256: Option<String>,
    accepted_at: Option<String>,
}

#[derive(Clone, Serialize)]
struct EngineStatus {
    state: String,
    url: String,
    managed: bool,
    message: Option<String>,
}

struct EngineProcess {
    child: tokio::process::Child,
    url: String,
}

struct AppState {
    engine: Arc<Mutex<Option<EngineProcess>>>,
    engine_url: Arc<Mutex<String>>,
}

fn app_data_dir(app: &AppHandle) -> Result<PathBuf, String> {
    let dir = app.path().app_local_data_dir().map_err(|e| e.to_string())?;
    fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    Ok(dir)
}

fn consent_path(app: &AppHandle) -> Result<PathBuf, String> {
    Ok(app_data_dir(app)?.join(CONSENT_FILE))
}

fn read_consent(app: &AppHandle) -> Result<ModelConsent, String> {
    let path = consent_path(app)?;
    if !path.exists() {
        return Ok(ModelConsent::default());
    }
    let text = fs::read_to_string(path).map_err(|e| e.to_string())?;
    serde_json::from_str(&text).map_err(|e| e.to_string())
}

fn write_consent(app: &AppHandle, consent: &ModelConsent) -> Result<(), String> {
    let path = consent_path(app)?;
    fs::write(path, serde_json::to_string_pretty(consent).map_err(|e| e.to_string())?)
        .map_err(|e| e.to_string())
}

fn sha256_file(path: &Path) -> Result<String, String> {
    let mut file = fs::File::open(path).map_err(|e| format!("Cannot read {}: {e}", path.display()))?;
    let mut hasher = Sha256::new();
    let mut buf = [0u8; 8192];
    loop {
        let n = file.read(&mut buf).map_err(|e| e.to_string())?;
        if n == 0 { break; }
        hasher.update(&buf[..n]);
    }
    Ok(hex::encode(hasher.finalize()))
}

fn select_free_port() -> Option<u16> {
    TcpListener::bind(("127.0.0.1", 0)).ok().and_then(|l| l.local_addr().ok().map(|a| a.port()))
}

fn bundled_engine_dir(app: &AppHandle) -> Option<PathBuf> {
    let resource = app.path().resource_dir().ok()?;
    let dir = resource.join("engine");
    if dir.exists() { Some(dir) } else { None }
}

fn find_embedded_python(engine_dir: &Path) -> Option<PathBuf> {
    let candidates = [
        engine_dir.join("python/python.exe"),
        engine_dir.join("python/bin/python3"),
        engine_dir.join("python/bin/python"),
        engine_dir.join(".venv/Scripts/python.exe"),
        engine_dir.join(".venv/bin/python"),
    ];
    candidates.into_iter().find(|p| p.exists())
}

async fn health_ok(url: &str) -> bool {
    let endpoint = format!("{}/api/v1/health", url.trim_end_matches('/'));
    let client = match reqwest::Client::builder().timeout(Duration::from_millis(900)).build() {
        Ok(c) => c,
        Err(_) => return false,
    };
    match client.get(endpoint).send().await {
        Ok(resp) if resp.status().is_success() => true,
        _ => false,
    }
}

async fn wait_for_health(url: &str, attempts: usize) -> bool {
    for _ in 0..attempts {
        if health_ok(url).await { return true; }
        sleep(Duration::from_millis(500)).await;
    }
    false
}

#[tauri::command]
async fn get_engine_status(state: State<'_, AppState>) -> Result<EngineStatus, String> {
    let url = state.engine_url.lock().await.clone();
    let managed = state.engine.lock().await.is_some();
    let ok = health_ok(&url).await;
    Ok(EngineStatus {
        state: if ok { "connected".into() } else { "unavailable".into() },
        url,
        managed,
        message: if ok { None } else { Some("Local extraction engine is not reachable.".into()) },
    })
}

#[tauri::command]
async fn start_local_engine(app: AppHandle, state: State<'_, AppState>) -> Result<EngineStatus, String> {
    let current_url = state.engine_url.lock().await.clone();
    if health_ok(&current_url).await {
        return Ok(EngineStatus { state: "connected".into(), url: current_url, managed: state.engine.lock().await.is_some(), message: None });
    }

    let engine_dir = bundled_engine_dir(&app).ok_or_else(|| "No bundled extraction engine was found in this build. Install a packaged desktop release or run the engine manually.".to_string())?;
    let python = find_embedded_python(&engine_dir).ok_or_else(|| "Bundled Python runtime is missing. This desktop package is incomplete.".to_string())?;
    let port = select_free_port().unwrap_or(48176);
    let url = format!("http://127.0.0.1:{port}");
    let data_dir = app_data_dir(&app)?.join("engine-data");
    fs::create_dir_all(&data_dir).map_err(|e| e.to_string())?;

    let mut cmd = Command::new(python);
    cmd.current_dir(&engine_dir)
        .arg("-m").arg("uvicorn")
        .arg("synoptix_engine.api:app")
        .arg("--host").arg("127.0.0.1")
        .arg("--port").arg(port.to_string())
        .env("SYNOPTIX_ENGINE_HOST", "127.0.0.1")
        .env("SYNOPTIX_ENGINE_PORT", port.to_string())
        .env("SYNOPTIX_DATA_DIR", &data_dir)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());

    let child = cmd.spawn().map_err(|e| format!("Failed to start bundled engine: {e}"))?;
    {
        let mut guard = state.engine.lock().await;
        *guard = Some(EngineProcess { child, url: url.clone() });
    }
    {
        let mut url_guard = state.engine_url.lock().await;
        *url_guard = url.clone();
    }

    if wait_for_health(&url, 40).await {
        let _ = app.emit("engine-status", EngineStatus { state: "connected".into(), url: url.clone(), managed: true, message: None });
        return Ok(EngineStatus { state: "connected".into(), url, managed: true, message: None });
    }

    // stop failed child
    let mut guard = state.engine.lock().await;
    if let Some(mut proc) = guard.take() {
        let _ = proc.child.kill().await;
    }
    Err("The bundled engine process started but did not become healthy. Check the packaged engine logs/runtime.".into())
}

#[tauri::command]
async fn stop_local_engine(state: State<'_, AppState>) -> Result<EngineStatus, String> {
    let mut guard = state.engine.lock().await;
    if let Some(mut proc) = guard.take() {
        let _ = proc.child.kill().await;
    }
    let url = state.engine_url.lock().await.clone();
    Ok(EngineStatus { state: "stopped".into(), url, managed: false, message: Some("Managed engine stopped.".into()) })
}

#[derive(Serialize)]
struct ConsentStatus {
    accepted: bool,
    model_id: Option<String>,
    verified: bool,
    message: Option<String>,
}

#[tauri::command]
async fn get_ocr_model_consent(app: AppHandle) -> Result<ConsentStatus, String> {
    let consent = read_consent(&app)?;
    Ok(ConsentStatus { accepted: consent.accepted, model_id: consent.model_id, verified: false, message: None })
}

#[tauri::command]
async fn accept_ocr_model(app: AppHandle, model_id: String, expected_sha256: String, source_path: String) -> Result<ConsentStatus, String> {
    let path = PathBuf::from(&source_path);
    if !path.exists() {
        return Err("Selected OCR model file does not exist.".into());
    }
    let actual = sha256_file(&path)?;
    let expected = expected_sha256.trim().to_lowercase();
    if expected.is_empty() {
        return Err("An expected SHA-256 checksum is required before accepting an OCR model.".into());
    }
    if actual != expected {
        return Err(format!("OCR model checksum mismatch. Expected {expected}, got {actual}. The file was not accepted."));
    }
    let consent = ModelConsent {
        accepted: true,
        model_id: Some(model_id),
        sha256: Some(actual),
        accepted_at: Some(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs().to_string()).unwrap_or_default()),
    };
    write_consent(&app, &consent)?;
    Ok(ConsentStatus { accepted: true, model_id: consent.model_id, verified: true, message: Some("OCR model accepted after checksum verification.".into()) })
}

#[tauri::command]
async fn verify_file_sha256(path: String, expected_sha256: String) -> Result<bool, String> {
    let actual = sha256_file(Path::new(&path))?;
    Ok(actual == expected_sha256.trim().to_lowercase())
}

#[tauri::command]
async fn pick_export_path(app: AppHandle, suggested_name: String) -> Result<Option<String>, String> {
    let (tx, rx) = std::sync::mpsc::channel();
    app.dialog().file().set_file_name(suggested_name).save_file(move |p| {
        let _ = tx.send(p.map(|v| v.to_string()));
    });
    rx.recv().map_err(|e| e.to_string())
}

#[tauri::command]
async fn write_export_file(path: String, contents: Vec<u8>) -> Result<(), String> {
    fs::write(path, contents).map_err(|e| e.to_string())
}

#[tauri::command]
async fn save_app_setting(app: AppHandle, key: String, value: serde_json::Value) -> Result<(), String> {
    let path = app_data_dir(&app)?.join("settings.json");
    let mut current: serde_json::Map<String, serde_json::Value> = if path.exists() {
        serde_json::from_str(&fs::read_to_string(&path).map_err(|e| e.to_string())?).unwrap_or_default()
    } else {
        serde_json::Map::new()
    };
    current.insert(key, value);
    fs::write(path, serde_json::to_string_pretty(&current).map_err(|e| e.to_string())?).map_err(|e| e.to_string())
}

#[tauri::command]
async fn load_app_settings(app: AppHandle) -> Result<serde_json::Value, String> {
    let path = app_data_dir(&app)?.join("settings.json");
    if !path.exists() { return Ok(serde_json::json!({})); }
    let text = fs::read_to_string(path).map_err(|e| e.to_string())?;
    serde_json::from_str(&text).map_err(|e| e.to_string())
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_shell::init())
        .manage(AppState {
            engine: Arc::new(Mutex::new(None)),
            engine_url: Arc::new(Mutex::new(DEFAULT_ENGINE_URL.into())),
        })
        .invoke_handler(tauri::generate_handler![
            get_engine_status,
            start_local_engine,
            stop_local_engine,
            get_ocr_model_consent,
            accept_ocr_model,
            verify_file_sha256,
            pick_export_path,
            write_export_file,
            save_app_setting,
            load_app_settings,
        ])
        .run(tauri::generate_context!())
        .expect("error while running Synoptix desktop");
}
