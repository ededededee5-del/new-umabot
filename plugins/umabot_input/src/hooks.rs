//! The Unity input hooks behind `back`. Installed once at start through Hachimi's interceptor (MinHook), because
//! `Gallop.BackKeyInputManager.IsTriggeredBackKey` is already hooked by Hachimi and a function can't be hooked twice.
//!
//! Hooked internal calls (resolved with `il2cpp_resolve_icall`):
//!   * `UnityEngine.Input::GetKeyDownInt(UnityEngine.KeyCode)`  `fn(i32) -> u8`: true for Escape during the back frame;
//!   * `UnityEngine.Input::GetMouseButtonDown(System.Int32)`    `fn(i32) -> u8`: true for button 1 during the back frame.
//! Everything else goes to the original through the trampoline. The hooks use atomics only (see `backkey.rs`), and a
//! panic never crosses the FFI boundary. A hook that fails to install is logged and the rest of the plugin works.

use std::ffi::c_char;
use std::panic::catch_unwind;
use std::sync::atomic::{AtomicUsize, Ordering};

use crate::backkey::{BackState, KEYCODE_ESCAPE, MOUSE_RIGHT, Stamp, Via, now_ms};
use crate::host;
use crate::unity::{Host, P};

/// The one back state the hooks and the `back` command share.
pub static BACK: BackState = BackState::new();

static TRAMP_KEY: AtomicUsize = AtomicUsize::new(0);
static TRAMP_MOUSE: AtomicUsize = AtomicUsize::new(0);
static FRAME_COUNT: AtomicUsize = AtomicUsize::new(0);
// the virtual mouse (vmouse.rs): GetMouseButton, GetMouseButtonUp, mousePosition (GetMouseButtonDown is TRAMP_MOUSE)
static TRAMP_HELD: AtomicUsize = AtomicUsize::new(0);
static TRAMP_UP: AtomicUsize = AtomicUsize::new(0);
static TRAMP_POS: AtomicUsize = AtomicUsize::new(0);

/// Whether every hook the virtual mouse needs is in (and frames can be counted).
pub fn vmouse_ready() -> bool {
    [&TRAMP_MOUSE, &TRAMP_HELD, &TRAMP_UP, &TRAMP_POS, &FRAME_COUNT].iter().all(|s| s.load(Ordering::SeqCst) != 0)
}

fn frame_now() -> i32 {
    let f = FRAME_COUNT.load(Ordering::SeqCst);
    if f == 0 {
        return 0;
    }
    let get: unsafe extern "C" fn() -> i32 = unsafe { std::mem::transmute(f) };
    unsafe { get() }
}

unsafe extern "C" fn hook_mouse_held(button: i32) -> u8 {
    catch_unwind(|| {
        if button == 0 && crate::vmouse::query_held(frame_now()) {
            return 1;
        }
        let t = TRAMP_HELD.load(Ordering::SeqCst);
        if t == 0 {
            return 0;
        }
        let orig: unsafe extern "C" fn(i32) -> u8 = unsafe { std::mem::transmute(t) };
        unsafe { orig(button) }
    })
    .unwrap_or(0)
}

unsafe extern "C" fn hook_mouse_up(button: i32) -> u8 {
    catch_unwind(|| {
        if button == 0 && crate::vmouse::query_up(frame_now()) {
            return 1;
        }
        let t = TRAMP_UP.load(Ordering::SeqCst);
        if t == 0 {
            return 0;
        }
        let orig: unsafe extern "C" fn(i32) -> u8 = unsafe { std::mem::transmute(t) };
        unsafe { orig(button) }
    })
    .unwrap_or(0)
}

unsafe extern "C" fn hook_mouse_pos(out: *mut [f32; 3]) {
    let _ = catch_unwind(|| {
        let t = TRAMP_POS.load(Ordering::SeqCst);
        if t != 0 {
            let orig: unsafe extern "C" fn(*mut [f32; 3]) = unsafe { std::mem::transmute(t) };
            unsafe { orig(out) };
        }
        if let Some((x, y)) = crate::vmouse::position()
            && !out.is_null()
        {
            unsafe { *out = [x, y, 0.0] };
        }
    });
}

/// Which hooks are in: for `ping` and for refusing `back` when there is none.
pub fn installed() -> Vec<&'static str> {
    let mut v = Vec::new();
    if TRAMP_KEY.load(Ordering::SeqCst) != 0 {
        v.push("key");
    }
    if TRAMP_MOUSE.load(Ordering::SeqCst) != 0 {
        v.push("mouse");
    }
    v
}

/// Whether the back frame uses `Time.frameCount` (else a 20 ms window).
pub fn uses_frame_count() -> bool {
    FRAME_COUNT.load(Ordering::SeqCst) != 0
}

fn stamp() -> Stamp {
    let f = FRAME_COUNT.load(Ordering::SeqCst);
    if f == 0 {
        return Stamp::Ms(now_ms());
    }
    let get: unsafe extern "C" fn() -> i32 = unsafe { std::mem::transmute(f) };
    Stamp::Frame(unsafe { get() })
}

unsafe extern "C" fn hook_key_down(code: i32) -> u8 {
    catch_unwind(|| {
        if code == KEYCODE_ESCAPE && BACK.query(Via::Key, stamp()) {
            return 1;
        }
        let t = TRAMP_KEY.load(Ordering::SeqCst);
        if t == 0 {
            return 0; // the instant between MinHook enabling the hook and the trampoline being stored
        }
        let orig: unsafe extern "C" fn(i32) -> u8 = unsafe { std::mem::transmute(t) };
        unsafe { orig(code) }
    })
    .unwrap_or(0)
}

unsafe extern "C" fn hook_mouse_down(button: i32) -> u8 {
    catch_unwind(|| {
        if button == MOUSE_RIGHT && BACK.query(Via::Mouse, stamp()) {
            return 1;
        }
        if button == 0 && crate::vmouse::query_down(frame_now()) {
            return 1;
        }
        let t = TRAMP_MOUSE.load(Ordering::SeqCst);
        if t == 0 {
            return 0;
        }
        let orig: unsafe extern "C" fn(i32) -> u8 = unsafe { std::mem::transmute(t) };
        unsafe { orig(button) }
    })
    .unwrap_or(0)
}

/// Install both hooks. Returns how many went in; every failure is logged.
pub unsafe fn install(h: &Host) -> usize {
    unsafe {
        let (Some(resolve_icall), Some(instance), Some(get_interceptor), Some(hook)) =
            (h.resolve_icall, h.hachimi_instance, h.get_interceptor, h.interceptor_hook)
        else {
            host::warn("back: Hachimi's interceptor (or il2cpp_resolve_icall) is not available; `back` is disabled");
            return 0;
        };
        let hachimi = instance();
        let interceptor = if hachimi.is_null() { std::ptr::null_mut() } else { get_interceptor(hachimi) };
        if interceptor.is_null() {
            host::warn("back: no Hachimi interceptor; `back` is disabled");
            return 0;
        }
        let frame = resolve_icall(c"UnityEngine.Time::get_frameCount()".as_ptr());
        if frame.is_null() {
            host::warn("back: Time.frameCount is not reachable; the back frame is a 20 ms window instead");
        } else {
            FRAME_COUNT.store(frame as usize, Ordering::SeqCst);
        }

        let mut n = 0;
        let mut put = |name: *const c_char, label: &str, hook_fn: P, slot: &AtomicUsize| {
            let orig = resolve_icall(name);
            if orig.is_null() {
                host::warn(&format!("back: internal call {label} not found; that route is disabled"));
                return;
            }
            let tramp = hook(interceptor, orig, hook_fn);
            if tramp.is_null() {
                host::warn(&format!("back: could not hook {label}; that route is disabled"));
                return;
            }
            slot.store(tramp as usize, Ordering::SeqCst);
            host::info(&format!("back: hooked {label}"));
            n += 1;
        };
        put(
            c"UnityEngine.Input::GetKeyDownInt(UnityEngine.KeyCode)".as_ptr(),
            "Input.GetKeyDownInt",
            hook_key_down as P,
            &TRAMP_KEY,
        );
        put(
            c"UnityEngine.Input::GetMouseButtonDown(System.Int32)".as_ptr(),
            "Input.GetMouseButtonDown",
            hook_mouse_down as P,
            &TRAMP_MOUSE,
        );
        put(
            c"UnityEngine.Input::GetMouseButton(System.Int32)".as_ptr(),
            "Input.GetMouseButton",
            hook_mouse_held as P,
            &TRAMP_HELD,
        );
        put(
            c"UnityEngine.Input::GetMouseButtonUp(System.Int32)".as_ptr(),
            "Input.GetMouseButtonUp",
            hook_mouse_up as P,
            &TRAMP_UP,
        );
        put(
            c"UnityEngine.Input::get_mousePosition_Injected(UnityEngine.Vector3&)".as_ptr(),
            "Input.get_mousePosition_Injected",
            hook_mouse_pos as P,
            &TRAMP_POS,
        );
        n
    }
}
