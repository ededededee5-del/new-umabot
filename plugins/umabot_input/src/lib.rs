//! umabot_input: Umabot's own Hachimi Edge plugin.
//!
//! What it does, and all it does:
//!   * sets `UnityEngine.Application.runInBackground = true`, so the game keeps running when it isn't the front window;
//!   * listens on 127.0.0.1 (never anything else) for line-delimited JSON from the bot, every request carrying a
//!     random token written to `%LOCALAPPDATA%\umabot\input_plugin.json`;
//!   * answers `ping`, `hit {x,y}` (what UI object is under the point), `tap {x,y}` (send pointerDown, pointerUp
//!     and pointerClick to it, the way Unity's own input module does for a mouse click), `back` (Escape / right
//!     mouse button for one frame, through hooks on Unity's input calls) and `scroll {x,y,dy}` (move the content of
//!     the ScrollRect under the point).
//! It makes no decisions and has no named actions: it can't "buy" or "confirm" anything, only tap a point. The carat
//! guard and every other rule stay in the bot. See README.md.

pub mod backkey;
pub mod vmouse;
pub mod host;
pub mod protocol;
pub mod server;

#[cfg(windows)]
pub mod hooks;
#[cfg(windows)]
pub mod mainthread;
#[cfg(windows)]
pub mod unity;

#[cfg(windows)]
mod entry {
    use std::panic::catch_unwind;
    use std::sync::Arc;
    use std::sync::atomic::{AtomicBool, Ordering};

    use crate::unity::{GetApi, Host};
    use crate::{host, mainthread, server};

    /// Hachimi's `InitResult`: 0 error, 1 ok.
    const INIT_ERROR: i32 = 0;
    const INIT_OK: i32 = 1;

    static STARTED: AtomicBool = AtomicBool::new(false);

    fn init(get_api: GetApi, version: i32) -> i32 {
        if version != host::PLUGIN_API_VERSION {
            // Can't even log: the log function's layout is part of what a different version might change.
            return INIT_ERROR;
        }
        let h = match unsafe { Host::from_get_api(get_api) } {
            Ok(h) => h,
            Err(_) => return INIT_ERROR,
        };
        host::set_logger(h.log);
        if STARTED.swap(true, Ordering::SeqCst) {
            host::warn("initialised twice; ignoring");
            return INIT_OK;
        }
        mainthread::set_host(h);
        // Input hooks for `back`. A failure is logged and the rest of the plugin (taps, scroll) still works.
        let hooked = catch_unwind(|| unsafe { crate::hooks::install(&h) }).unwrap_or_else(|_| {
            host::error("back: installing the input hooks panicked; `back` is disabled");
            0
        });
        host::info(&format!("{hooked} input hook(s) installed"));

        let token = match host::random_token() {
            Ok(t) => t,
            Err(e) => {
                host::error(&format!("not starting: {e}"));
                return INIT_ERROR;
            }
        };
        let port = host::load_port(host::dll_dir().as_deref());
        let handle = match server::start(port, token.clone(), Arc::new(mainthread::UnityBackend)) {
            Ok(h) => h,
            Err(e) => {
                host::error(&format!("not starting: can't listen on 127.0.0.1:{port}: {e}"));
                return INIT_ERROR;
            }
        };
        let Some(path) = host::info_path() else {
            host::error("not starting: no %LOCALAPPDATA% to write the info file to");
            return INIT_ERROR;
        };
        let version_text = format!("{} (plugin API {})", host::HACHIMI_BUILT_FOR, version);
        let info = host::info_json(handle.addr.port(), &token, std::process::id(), &version_text);
        if let Err(e) = host::write_info(&path, &info) {
            host::error(&format!("not starting: {e}"));
            return INIT_ERROR;
        }
        host::info(&format!("listening on {} (token in {})", handle.addr, path.display()));

        // runInBackground has to be set on the main thread, which may not be running yet: do it off to the side.
        let _ = std::thread::Builder::new().name("umabot_input init".into()).spawn(|| {
            match mainthread::run(mainthread::Job::Init) {
                Ok(_) => host::info("runInBackground set"),
                Err(e) => host::warn(&format!("could not set runInBackground: {e}")),
            }
        });
        INIT_OK
    }

    /// Hachimi calls this once, after the game has initialised. Never lets a panic reach the game.
    #[unsafe(no_mangle)]
    pub extern "C" fn hachimi_init_v3(get_api: GetApi, version: i32) -> i32 {
        catch_unwind(|| init(get_api, version)).unwrap_or(INIT_ERROR)
    }
}

#[cfg(windows)]
pub use entry::hachimi_init_v3;
