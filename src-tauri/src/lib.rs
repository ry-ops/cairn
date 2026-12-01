mod backup;
pub mod search;
pub mod vault;

use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;
use std::sync::Mutex;
use tauri::menu::{Menu, MenuItem, PredefinedMenuItem, Submenu};
use tauri::{AppHandle, Emitter, LogicalSize, Manager, State};
use vault::{NoteMeta, Notebook, NotebookMeta, Result, Vault, VaultError};

/// App config persisted at `<app_config_dir>/config.json`. The `sync` key
/// from versions before 0.20.0 is ignored, and dropped on the next save.
#[derive(Default, Serialize, Deserialize)]
struct Config {
    vault_path: Option<PathBuf>,
    /// Copy notes to iCloud Drive/Cairn Backup (only when the vault isn't
    /// already in iCloud Drive).
    #[serde(default)]
    mirror: bool,
}

#[derive(Default)]
struct AppState {
    vault: Mutex<Option<Vault>>,
    /// Window frame saved while the notebook sits on the desktop.
    desk: Mutex<Option<(tauri::PhysicalPosition<i32>, tauri::PhysicalSize<u32>)>>,
    /// Full-text index, built on first search.
    search: Mutex<Option<search::SearchIndex>>,
}

fn config_path(app: &AppHandle) -> Option<PathBuf> {
    app.path()
        .app_config_dir()
        .ok()
        .map(|d| d.join("config.json"))
}

fn load_config(app: &AppHandle) -> Config {
    config_path(app)
        .and_then(|p| fs::read_to_string(p).ok())
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or_default()
}

fn save_config(app: &AppHandle, cfg: &Config) -> Result<()> {
    if let Some(p) = config_path(app) {
        if let Some(d) = p.parent() {
            fs::create_dir_all(d)?;
        }
        fs::write(p, serde_json::to_string_pretty(cfg).unwrap_or_default())?;
    }
    Ok(())
}

fn today() -> String {
    chrono::Local::now().format("%Y-%m-%d").to_string()
}

/// Run `f` against the open vault, or fail with `NoVault`.
fn with_vault<T>(state: &State<AppState>, f: impl FnOnce(&Vault) -> Result<T>) -> Result<T> {
    let guard = state.vault.lock().unwrap_or_else(|e| e.into_inner());
    match guard.as_ref() {
        Some(v) => f(v),
        None => Err(VaultError::NoVault),
    }
}

#[tauri::command]
fn get_vault(state: State<AppState>) -> Option<String> {
    let guard = state.vault.lock().unwrap_or_else(|e| e.into_inner());
    guard.as_ref().map(|v| v.root().display().to_string())
}

#[tauri::command]
fn set_vault(app: AppHandle, state: State<AppState>, path: String) -> Result<String> {
    // An empty folder becomes a new vault with a starter notebook.
    let blank = Vault::is_blank(std::path::Path::new(&path));
    let v = Vault::open(&path)?;
    if blank {
        v.seed(&today())?;
    }
    let root = v.root().to_path_buf();
    *state.vault.lock().unwrap_or_else(|e| e.into_inner()) = Some(v);
    let mut cfg = load_config(&app);
    cfg.vault_path = Some(root.clone());
    save_config(&app, &cfg)?;
    Ok(root.display().to_string())
}

#[tauri::command]
fn list_notebooks(state: State<AppState>) -> Result<Vec<Notebook>> {
    with_vault(&state, |v| v.list_notebooks())
}

#[tauri::command]
fn create_notebook(
    state: State<AppState>,
    title: String,
    color: String,
    paper: String,
) -> Result<Notebook> {
    with_vault(&state, |v| {
        v.create_notebook(&title, &color, &paper, &today())
    })
}

#[tauri::command]
fn update_notebook(state: State<AppState>, id: String, meta: NotebookMeta) -> Result<()> {
    with_vault(&state, |v| v.update_notebook(&id, &meta))
}

#[tauri::command]
fn list_notes(state: State<AppState>, notebook: String) -> Result<Vec<NoteMeta>> {
    with_vault(&state, |v| v.list_notes(&notebook))
}

#[tauri::command]
fn read_note(state: State<AppState>, notebook: String, file: String) -> Result<String> {
    with_vault(&state, |v| v.read_note(&notebook, &file))
}

#[tauri::command]
fn write_note(
    state: State<AppState>,
    notebook: String,
    file: String,
    contents: String,
) -> Result<()> {
    with_vault(&state, |v| v.write_note(&notebook, &file, &contents))
}

#[tauri::command]
fn create_note(state: State<AppState>, notebook: String, title: String) -> Result<NoteMeta> {
    with_vault(&state, |v| v.create_note(&notebook, &title, &today()))
}

#[tauri::command]
fn trash_notebook(state: State<AppState>, id: String) -> Result<()> {
    with_vault(&state, |v| v.trash_notebook(&id))
}

#[tauri::command]
fn trash_note(state: State<AppState>, notebook: String, file: String) -> Result<()> {
    with_vault(&state, |v| v.trash_note(&notebook, &file))
}

#[tauri::command]
fn read_cover(state: State<AppState>, notebook: String) -> Result<Option<String>> {
    with_vault(&state, |v| v.read_cover(&notebook))
}

#[tauri::command]
fn read_button(state: State<AppState>, notebook: String) -> Result<Option<String>> {
    with_vault(&state, |v| v.read_button(&notebook))
}

#[tauri::command]
fn list_library(state: State<AppState>) -> Result<Vec<String>> {
    with_vault(&state, |v| v.list_library())
}

#[tauri::command]
fn read_library(state: State<AppState>, name: String) -> Result<Option<String>> {
    with_vault(&state, |v| v.read_library(&name))
}

#[tauri::command]
fn set_shelf_order(state: State<AppState>, order: Vec<String>) -> Result<()> {
    with_vault(&state, |v| v.write_shelf(&order))
}

#[tauri::command]
fn read_badges(state: State<AppState>) -> Result<std::collections::BTreeMap<String, String>> {
    with_vault(&state, |v| v.read_badges())
}

#[tauri::command]
fn write_badges(
    state: State<AppState>,
    earned: std::collections::BTreeMap<String, String>,
) -> Result<()> {
    with_vault(&state, |v| v.write_badges(&earned))
}

#[tauri::command]
fn list_stickers(state: State<AppState>) -> Result<Vec<(String, String)>> {
    with_vault(&state, |v| v.list_stickers())
}

#[tauri::command]
fn all_notes(state: State<AppState>) -> Result<Vec<vault::NoteText>> {
    with_vault(&state, |v| v.all_notes())
}

/// Search every note. Brings the index up to date first (only changed files
/// are re-read).
#[tauri::command]
fn search(
    state: State<AppState>,
    query: String,
    limit: Option<usize>,
) -> std::result::Result<Vec<search::Hit>, String> {
    let vault = state.vault.lock().unwrap_or_else(|e| e.into_inner());
    let vault = vault.as_ref().ok_or("no vault selected")?;
    let mut ix = state.search.lock().unwrap_or_else(|e| e.into_inner());
    if ix.is_none() {
        *ix = Some(search::SearchIndex::new().map_err(|e| e.to_string())?);
    }
    let ix = ix.as_mut().expect("just set");
    ix.refresh(vault)?;
    ix.search(&query, limit.unwrap_or(40).min(200))
}

#[tauri::command]
fn save_to_library(state: State<AppState>, notebook: String, name: String) -> Result<String> {
    with_vault(&state, |v| v.save_to_library(&notebook, &name))
}

// ---------------------------------------------------------------- backup

fn vault_root(state: &State<AppState>) -> std::result::Result<PathBuf, String> {
    let guard = state.vault.lock().unwrap_or_else(|e| e.into_inner());
    guard
        .as_ref()
        .map(|v| v.root().to_path_buf())
        .ok_or_else(|| "no vault selected".into())
}

#[derive(Serialize)]
struct BackupInfo {
    mirror: bool,
    vault_in_icloud: bool,
    icloud_available: bool,
}

#[tauri::command]
fn get_backup(app: AppHandle, state: State<AppState>) -> BackupInfo {
    let root = vault_root(&state).ok();
    BackupInfo {
        mirror: load_config(&app).mirror,
        vault_in_icloud: root.as_deref().is_some_and(backup::in_icloud),
        icloud_available: backup::icloud_drive().is_some(),
    }
}

#[tauri::command]
fn set_backup(app: AppHandle, mirror: bool) -> std::result::Result<(), String> {
    let mut cfg = load_config(&app);
    cfg.mirror = mirror;
    save_config(&app, &cfg).map_err(|e| e.to_string())
}

fn mirror_into_icloud(root: &std::path::Path) -> std::result::Result<backup::MirrorReport, String> {
    let drive = backup::icloud_drive().ok_or("iCloud Drive isn't available on this Mac.")?;
    backup::mirror(root, &drive.join("Cairn Backup")).map_err(|e| e.to_string())
}

/// Copy notes into iCloud Drive/Cairn Backup (one way).
#[tauri::command]
fn mirror_now(
    app: AppHandle,
    state: State<AppState>,
) -> std::result::Result<Option<backup::MirrorReport>, String> {
    let root = vault_root(&state)?;
    if !load_config(&app).mirror || backup::in_icloud(&root) {
        return Ok(None);
    }
    mirror_into_icloud(&root).map(Some)
}

/// What GitHub sync (0.11.0 to 0.19.0) left on this Mac outside the vault:
/// its per-vault state files. The token it may have saved in the Keychain
/// (`dev.ry-ops.cairn`) is left for you to delete; see the changelog.
fn forget_sync(app: &AppHandle) {
    if let Ok(dir) = app.path().app_data_dir() {
        let _ = fs::remove_dir_all(dir.join("sync"));
    }
}

/// Opaque window background for normal use (the native title bar needs it,
/// since the window is created transparent for notebook mode).
const WINDOW_BG: tauri::window::Color = tauri::window::Color(231, 220, 200, 255);
const CLEAR: tauri::window::Color = tauri::window::Color(0, 0, 0, 0);

/// Notebook mode on the desktop: a borderless, transparent window just big
/// enough for the open notebook, centered, so the desktop shows around it.
/// `"book"` turns it on; `"off"` restores the normal window exactly where it
/// was.
#[tauri::command]
fn desk_mode(
    app: AppHandle,
    state: State<AppState>,
    mode: &str,
) -> std::result::Result<(), String> {
    let w = app.get_webview_window("main").ok_or("no main window")?;
    let e = |x: tauri::Error| x.to_string();
    let mut saved = state.desk.lock().unwrap_or_else(|p| p.into_inner());
    if mode == "book" {
        if saved.is_none() {
            if w.is_fullscreen().map_err(e)? {
                w.set_fullscreen(false).map_err(e)?;
            }
            *saved = Some((w.outer_position().map_err(e)?, w.outer_size().map_err(e)?));
        }
        let m = w.current_monitor().map_err(e)?.ok_or("no monitor")?;
        let scale = m.scale_factor();
        let area = m.work_area().size.to_logical::<f64>(scale);
        let origin = m.work_area().position.to_logical::<f64>(scale);
        // Two 4.75 × 7.5 pages side by side, plus room for the shadow.
        let pad = 36.0;
        let page_h = (area.height * 0.92 - 2.0 * pad).min(980.0);
        let page_w = page_h * 4.75 / 7.5;
        let width = (2.0 * page_w + 2.0 * pad + 24.0).min(area.width * 0.98);
        let height = page_h + 2.0 * pad;
        w.set_background_color(Some(CLEAR)).map_err(e)?;
        w.set_decorations(false).map_err(e)?;
        w.set_shadow(false).map_err(e)?;
        w.set_size(LogicalSize::new(width, height)).map_err(e)?;
        // Center in the usable area ourselves: `center()` can run before the
        // new size lands and leave the notebook off to one side.
        w.set_position(tauri::LogicalPosition::new(
            origin.x + (area.width - width) / 2.0,
            origin.y + (area.height - height) / 2.0,
        ))
        .map_err(e)?;
    } else {
        w.set_decorations(true).map_err(e)?;
        w.set_shadow(true).map_err(e)?;
        w.set_background_color(Some(WINDOW_BG)).map_err(e)?;
        if let Some((pos, size)) = saved.take() {
            w.set_size(size).map_err(e)?;
            w.set_position(pos).map_err(e)?;
        }
    }
    w.set_focus().map_err(e)
}

/// Menu items whose accelerators drive app views. Native menu shortcuts fire
/// even when the web view doesn't have keyboard focus; the frontend listens
/// for the `menu` event.
const MENU_NOTEBOOK: &str = "notebook-mode";
const MENU_ALL_NOTEBOOKS: &str = "all-notebooks";
const MENU_SEARCH: &str = "search";
const MENU_UPDATES: &str = "check-updates";

fn build_menu(app: &AppHandle) -> tauri::Result<Menu<tauri::Wry>> {
    let menu = Menu::default(app)?;
    let notebook = MenuItem::with_id(
        app,
        MENU_NOTEBOOK,
        "Notebook Mode",
        true,
        Some("CmdOrCtrl+Shift+F"),
    )?;
    let all = MenuItem::with_id(
        app,
        MENU_ALL_NOTEBOOKS,
        "All Notebooks",
        true,
        Some("CmdOrCtrl+0"),
    )?;
    let find = MenuItem::with_id(
        app,
        MENU_SEARCH,
        "Search All Notes…",
        true,
        Some("CmdOrCtrl+K"),
    )?;
    let sep = PredefinedMenuItem::separator(app)?;
    // Cairn → Check for Updates…, under About.
    let updates = MenuItem::with_id(app, MENU_UPDATES, "Check for Updates…", true, None::<&str>)?;
    if let Some(app_menu) = menu
        .items()?
        .into_iter()
        .find_map(|i| i.as_submenu().cloned())
    {
        app_menu.insert(&updates, 1)?;
    }
    let view = menu
        .items()?
        .into_iter()
        .filter_map(|i| i.as_submenu().cloned())
        .find(|s| s.text().map(|t| t == "View").unwrap_or(false));
    match view {
        Some(v) => v.prepend_items(&[&find, &all, &notebook, &sep])?,
        None => menu.append(&Submenu::with_items(
            app,
            "View",
            true,
            &[&find, &all, &notebook],
        )?)?,
    }
    Ok(menu)
}

/// Default to 1280×820, but never larger than the screen's usable area
/// (menu bar and Dock excluded), then center.
fn create_main_window(app: &AppHandle) -> tauri::Result<()> {
    // Size it for this screen at creation. Resizing a transparent window
    // right after launch leaves the page drawn at the old size, spilling
    // past the window's edges (macOS), so the first size has to be right.
    let (width, height) = app
        .primary_monitor()
        .ok()
        .flatten()
        .map(|m| {
            let area = m.work_area().size.to_logical::<f64>(m.scale_factor());
            (
                1280f64.min(area.width * 0.94),
                820f64.min(area.height * 0.94),
            )
        })
        .unwrap_or((1100.0, 720.0));
    tauri::WebviewWindowBuilder::new(app, "main", tauri::WebviewUrl::default())
        .title("Cairn")
        .inner_size(width, height)
        .min_inner_size(640.0, 420.0)
        .center()
        // Transparent so notebook mode can show the desktop; opaque paint
        // for everyday use so the title bar stays solid.
        .transparent(true)
        .background_color(WINDOW_BG)
        .build()?;
    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .manage(AppState::default())
        .setup(|app| {
            // Reopen the last vault, if it still exists.
            let handle = app.handle().clone();
            if let Some(p) = load_config(&handle).vault_path
                && let Ok(v) = Vault::open(p)
            {
                *app.state::<AppState>().vault.lock().unwrap() = Some(v);
            }
            forget_sync(&handle);
            app.set_menu(build_menu(&handle)?)?;
            create_main_window(&handle)?;
            Ok(())
        })
        .on_menu_event(|app, event| {
            let id = event.id().as_ref();
            if [MENU_NOTEBOOK, MENU_ALL_NOTEBOOKS, MENU_SEARCH, MENU_UPDATES].contains(&id) {
                let _ = app.emit("menu", id);
            }
        })
        .invoke_handler(tauri::generate_handler![
            get_vault,
            set_vault,
            list_notebooks,
            create_notebook,
            update_notebook,
            list_notes,
            read_note,
            write_note,
            create_note,
            trash_note,
            read_cover,
            read_button,
            list_library,
            read_library,
            save_to_library,
            all_notes,
            list_stickers,
            read_badges,
            set_shelf_order,
            trash_notebook,
            write_badges,
            search,
            get_backup,
            set_backup,
            mirror_now,
            desk_mode,
        ])
        .run(tauri::generate_context!())
        .expect("error while running Cairn");
}
