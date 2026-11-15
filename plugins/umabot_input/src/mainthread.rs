//! Running work on the game's main thread. Unity and IL2CPP objects may only be touched there, so the socket threads
//! queue a job, ask Hachimi to run a callback on the main thread (`il2cpp_schedule_on_thread`), and wait.
//!
//! A job that has not started when its caller gives up is cancelled and never runs later: a tap must not fire
//! seconds after the bot has already moved on.

use std::collections::VecDeque;
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::sync::{Arc, Condvar, Mutex, OnceLock};
use std::time::{Duration, Instant};

use serde_json::{Value, json};

use crate::host;
use crate::hooks;
use crate::server::Backend;
use crate::unity::{Host, Unity};

#[derive(Clone, Copy, Debug)]
pub enum Job {
    /// Set `Application.runInBackground = true` (once, at start-up).
    Init,
    Ping,
    Hit(f64, f64),
    Tap(f64, f64),
    /// the release of the last `Tap` (a later frame)
    TapUp,
    /// focus + report before a virtual-mouse click
    VTapPrep(f64, f64),
    Scroll(f64, f64, f64),
}

enum State {
    Pending,
    Running,
    Done(Result<Value, String>),
    Cancelled,
}

struct Slot {
    job: Job,
    state: Mutex<State>,
    done: Condvar,
}

static QUEUE: Mutex<VecDeque<Arc<Slot>>> = Mutex::new(VecDeque::new());
static RUN_ONE_AT_A_TIME: Mutex<()> = Mutex::new(());
static HOST: OnceLock<Host> = OnceLock::new();
static UNITY: Mutex<Option<Arc<Unity>>> = Mutex::new(None);

/// How long a job may wait for the main thread to pick it up. The main thread only runs while the game renders;
/// a minimised window stops it (a covered or unfocused one keeps going once runInBackground is set).
const START_TIMEOUT: Duration = Duration::from_secs(4);
const FINISH_TIMEOUT: Duration = Duration::from_secs(6);

/// How long `back` waits for the game's input polling to take the request.
const BACK_TIMEOUT: Duration = Duration::from_millis(1500);
static BACK_ONE_AT_A_TIME: Mutex<()> = Mutex::new(());

pub fn set_host(h: Host) {
    let _ = HOST.set(h);
}

fn unity() -> Result<Arc<Unity>, String> {
    let mut guard = UNITY.lock().map_err(|_| "poisoned".to_string())?;
    if let Some(u) = guard.as_ref() {
        return Ok(u.clone());
    }
    let host = *HOST.get().ok_or("plugin not initialised")?;
    let u = Arc::new(unsafe { Unity::load(host)? });
    host::info("resolved Unity UI classes and methods");
    *guard = Some(u.clone());
    Ok(u)
}

fn execute(job: Job) -> Result<Value, String> {
    let u = unity()?;
    unsafe {
        match job {
            Job::Init => {
                u.set_run_in_background(true)?;
                let now = u.run_in_background()?;
                host::info(&format!("Application.runInBackground = {now}"));
                if !now {
                    return Err("runInBackground did not stick".into());
                }
                Ok(serde_json::json!({"run_in_background": now}))
            }
            Job::Ping => u.ping(),
            Job::Hit(x, y) => u.hit(x, y),
            Job::Tap(x, y) => u.tap(x, y),
            Job::TapUp => u.tap_up(),
            Job::VTapPrep(x, y) => u.vtap_prepare(x, y),
            Job::Scroll(x, y, dy) => u.scroll(x, y, dy),
        }
    }
}

/// The callback Hachimi runs on the main thread (a `SendOrPostCallback`; its argument is ignored).
unsafe extern "C" fn trampoline() {
    let _ = catch_unwind(AssertUnwindSafe(|| {
        let slot = match QUEUE.lock() {
            Ok(mut q) => q.pop_front(),
            Err(_) => None,
        };
        let Some(slot) = slot else { return };
        {
            let Ok(mut st) = slot.state.lock() else { return };
            if matches!(*st, State::Cancelled) {
                return; // the caller gave up: do nothing
            }
            *st = State::Running;
        }
        let result = catch_unwind(AssertUnwindSafe(|| execute(slot.job)))
            .unwrap_or_else(|_| Err("internal error (panic) on the main thread".into()));
        if let Ok(mut st) = slot.state.lock() {
            *st = State::Done(result);
        }
        slot.done.notify_all();
    }));
}

/// Run `job` on the main thread and wait for its result.
pub fn run(job: Job) -> Result<Value, String> {
    let host = *HOST.get().ok_or("plugin not initialised")?;
    let _one = RUN_ONE_AT_A_TIME.lock().map_err(|_| "poisoned".to_string())?;
    let slot = Arc::new(Slot { job, state: Mutex::new(State::Pending), done: Condvar::new() });
    QUEUE.lock().map_err(|_| "poisoned".to_string())?.push_back(slot.clone());
    unsafe {
        let thread = (host.get_main_thread)();
        if thread.is_null() {
            slot.state.lock().map(|mut s| *s = State::Cancelled).ok();
            return Err("no main thread".into());
        }
        (host.schedule_on_thread)(thread, trampoline);
    }
    let started = Instant::now();
    let mut st = slot.state.lock().map_err(|_| "poisoned".to_string())?;
    loop {
        match &*st {
            State::Done(_) => {
                let State::Done(r) = std::mem::replace(&mut *st, State::Cancelled) else { unreachable!() };
                return r;
            }
            State::Pending if started.elapsed() >= START_TIMEOUT => {
                *st = State::Cancelled;
                return Err(
                    "the game's main thread did not pick the job up (window minimised or the game is loading); nothing was sent"
                        .into(),
                );
            }
            State::Running if started.elapsed() >= START_TIMEOUT + FINISH_TIMEOUT => {
                return Err("the job started on the main thread but has not finished".into());
            }
            State::Cancelled => return Err("cancelled".into()),
            _ => {}
        }
        let (g, _) = slot
            .done
            .wait_timeout(st, Duration::from_millis(50))
            .map_err(|_| "poisoned".to_string())?;
        st = g;
    }
}

const TAP_HOLD_MS: u64 = 90;

/// The real backend, behind the socket server.
pub struct UnityBackend;

impl Backend for UnityBackend {
    fn ping(&self) -> Result<Value, String> {
        run(Job::Ping)
    }
    fn hit(&self, x: f64, y: f64) -> Result<Value, String> {
        run(Job::Hit(x, y))
    }
    fn tap(&self, x: f64, y: f64) -> Result<Value, String> {
        // press, then release ~90 ms later (a few frames), like a finger: same-frame press+release made a training
        // tile train instead of select (live 2026-11-15)
        let down = run(Job::Tap(x, y))?;
        if down.get("hit").is_none_or(|h| h.is_null()) {
            return Ok(down);
        }
        std::thread::sleep(std::time::Duration::from_millis(TAP_HOLD_MS));
        run(Job::TapUp)
    }
    fn vtap(&self, wx: f64, wy: f64, x: f64, y: f64) -> Result<Value, String> {
        if !crate::hooks::vmouse_ready() {
            return Err("the virtual mouse hooks are not installed".into());
        }
        let mut info = run(Job::VTapPrep(x, y))?;
        let h = info["screen_h"].as_f64().unwrap_or(1080.0);
        crate::vmouse::begin(wx as f32, (h - wy) as f32);
        let deadline = std::time::Instant::now() + std::time::Duration::from_millis(3000);
        while !crate::vmouse::is_idle() && std::time::Instant::now() < deadline {
            std::thread::sleep(std::time::Duration::from_millis(10));
        }
        let done = crate::vmouse::is_idle();
        if !done {
            info["stuck_in"] = json!(crate::vmouse::phase_name());
            crate::vmouse::cancel();
        }
        info["virtual"] = json!(true);
        info["tapped"] = json!(done);
        Ok(info)
    }
    fn back(&self) -> Result<Value, String> {
        let hooks = hooks::installed();
        if hooks.is_empty() {
            return Err("back is unavailable: no Unity input hook could be installed (see the Hachimi log)".into());
        }
        // One back at a time: a second request would reset the first one's result.
        let _one = BACK_ONE_AT_A_TIME.lock().map_err(|_| "poisoned".to_string())?;
        hooks::BACK.request();
        let via = hooks::BACK.wait(BACK_TIMEOUT, Duration::from_millis(2));
        Ok(serde_json::json!({
            "consumed": via.is_some(),
            "via": via.map(|v| v.as_str()),
            "hooks": hooks,
        }))
    }
    fn scroll(&self, x: f64, y: f64, dy: f64) -> Result<Value, String> {
        run(Job::Scroll(x, y, dy))
    }
}
