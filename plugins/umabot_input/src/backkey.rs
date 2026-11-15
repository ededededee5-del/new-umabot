//! The "back frame" state machine, pure logic with no game code so it is unit tested on its own.
//!
//! A `back` command can't call the game's back handler (`Gallop.BackKeyInputManager.IsTriggeredBackKey` is hooked by
//! Hachimi already and a function can't be hooked twice). Instead the plugin hooks Unity's input internal calls
//! (`Input.GetKeyDownInt`, `Input.GetMouseButtonDown`) and, for exactly one frame after a request, answers "yes" for
//! Escape / right mouse button. The game's own back handling then sees a normal key press.
//!
//! * `request()` arms it.
//! * The first hooked call that asks about Escape or button 1 (`query`) opens the *back frame*: it records the current
//!   frame (or, when `Time.frameCount` is unreachable, a 20 ms window) and returns true. Until the frame ends, every
//!   Escape / button-1 query is true; the first one decides `via`. After that the request is spent.
//! * `wait()` is the `back` command's side: it waits up to a timeout for a query to take the request, then cancels it,
//!   so a back that was not consumed can never fire later.
//!
//! Only atomics are touched by the hooks (they run on the game's main thread, inside the game's input polling).

use std::sync::OnceLock;
use std::sync::atomic::{AtomicBool, AtomicU8, AtomicU64, Ordering};
use std::time::{Duration, Instant};

/// `UnityEngine.KeyCode.Escape`.
pub const KEYCODE_ESCAPE: i32 = 27;
/// Mouse button 1 = right button (back on PC).
pub const MOUSE_RIGHT: i32 = 1;
/// The back frame when the frame counter is unavailable.
pub const TIME_WINDOW_MS: u64 = 20;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Via {
    Key,
    Mouse,
}

impl Via {
    pub fn as_str(self) -> &'static str {
        match self {
            Via::Key => "key",
            Via::Mouse => "mouse",
        }
    }
}

/// Where "now" is: a frame number (`Time.frameCount`) or milliseconds since the plugin started.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stamp {
    Frame(i32),
    Ms(u64),
}

const TAG_MASK: u64 = 3 << 62;
const TAG_FRAME: u64 = 1 << 62;
const TAG_MS: u64 = 2 << 62;

fn encode(s: Stamp) -> u64 {
    match s {
        Stamp::Frame(f) => TAG_FRAME | u64::from(f as u32),
        Stamp::Ms(m) => TAG_MS | (m & !TAG_MASK),
    }
}

fn still_in_frame(active: u64, now: Stamp) -> bool {
    match (active & TAG_MASK, now) {
        (TAG_FRAME, Stamp::Frame(f)) => (active & 0xFFFF_FFFF) == u64::from(f as u32),
        (TAG_MS, Stamp::Ms(m)) => {
            let (start, m) = (active & !TAG_MASK, m & !TAG_MASK);
            m >= start && m - start < TIME_WINDOW_MS
        }
        _ => false,
    }
}

/// Milliseconds since the first call (the time-window fallback's clock).
pub fn now_ms() -> u64 {
    static START: OnceLock<Instant> = OnceLock::new();
    START.get_or_init(Instant::now).elapsed().as_millis() as u64
}

pub struct BackState {
    pending: AtomicBool,
    /// 0 = no back frame open, else the encoded `Stamp` of the frame.
    active: AtomicU64,
    /// 0 = nothing consumed it yet, 1 = key, 2 = mouse.
    via: AtomicU8,
}

impl Default for BackState {
    fn default() -> Self {
        Self::new()
    }
}

impl BackState {
    pub const fn new() -> Self {
        BackState { pending: AtomicBool::new(false), active: AtomicU64::new(0), via: AtomicU8::new(0) }
    }

    /// Arm a new back. Forgets any earlier result and frame.
    pub fn request(&self) {
        self.via.store(0, Ordering::SeqCst);
        self.active.store(0, Ordering::SeqCst);
        self.pending.store(true, Ordering::SeqCst);
    }

    /// Disarm: a request that has not been taken never fires later.
    pub fn cancel(&self) {
        self.pending.store(false, Ordering::SeqCst);
    }

    /// What consumed the last request, if anything did.
    pub fn consumed(&self) -> Option<Via> {
        match self.via.load(Ordering::SeqCst) {
            1 => Some(Via::Key),
            2 => Some(Via::Mouse),
            _ => None,
        }
    }

    /// Called by a hook when the game asks "is Escape (via Key) / mouse button 1 (via Mouse) down?". True means the
    /// hook must answer yes. Never blocks.
    pub fn query(&self, via: Via, now: Stamp) -> bool {
        let active = self.active.load(Ordering::SeqCst);
        if active != 0 {
            if still_in_frame(active, now) {
                self.note(via);
                return true;
            }
            // the back frame is over
            let _ = self.active.compare_exchange(active, 0, Ordering::SeqCst, Ordering::SeqCst);
        }
        if self.pending.compare_exchange(true, false, Ordering::SeqCst, Ordering::SeqCst).is_ok() {
            self.active.store(encode(now), Ordering::SeqCst);
            self.note(via);
            return true;
        }
        false
    }

    fn note(&self, via: Via) {
        let code = if via == Via::Key { 1 } else { 2 };
        let _ = self.via.compare_exchange(0, code, Ordering::SeqCst, Ordering::SeqCst);
    }

    /// Wait for a hook to take the request (polling every `poll`); on timeout cancel it. Returns what consumed it.
    pub fn wait(&self, timeout: Duration, poll: Duration) -> Option<Via> {
        let started = Instant::now();
        loop {
            if let Some(v) = self.consumed() {
                return Some(v);
            }
            if started.elapsed() >= timeout {
                self.cancel();
                return self.consumed(); // a hook that won the race at the last instant still counts
            }
            std::thread::sleep(poll);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Arc;

    #[test]
    fn idle_state_answers_no() {
        let s = BackState::new();
        assert!(!s.query(Via::Key, Stamp::Frame(1)));
        assert!(!s.query(Via::Mouse, Stamp::Ms(5)));
        assert_eq!(s.consumed(), None);
    }

    #[test]
    fn a_request_is_true_for_the_rest_of_one_frame_only() {
        let s = BackState::new();
        s.request();
        assert!(s.query(Via::Key, Stamp::Frame(100)));
        assert!(s.query(Via::Key, Stamp::Frame(100)), "same frame: still true");
        assert!(s.query(Via::Mouse, Stamp::Frame(100)), "both inputs are true in the back frame");
        assert!(!s.query(Via::Key, Stamp::Frame(101)), "next frame: over");
        assert!(!s.query(Via::Key, Stamp::Frame(100)), "and spent");
        assert_eq!(s.consumed(), Some(Via::Key));
    }

    #[test]
    fn the_first_query_decides_via() {
        let s = BackState::new();
        s.request();
        assert!(s.query(Via::Mouse, Stamp::Frame(7)));
        assert!(s.query(Via::Key, Stamp::Frame(7)));
        assert_eq!(s.consumed(), Some(Via::Mouse));
    }

    #[test]
    fn the_time_window_is_20_ms() {
        let s = BackState::new();
        s.request();
        assert!(s.query(Via::Key, Stamp::Ms(1000)));
        assert!(s.query(Via::Key, Stamp::Ms(1019)));
        assert!(!s.query(Via::Key, Stamp::Ms(1020)));
        assert!(!s.query(Via::Key, Stamp::Ms(1021)));
    }

    #[test]
    fn a_switch_between_frame_and_time_stamps_ends_the_frame() {
        let s = BackState::new();
        s.request();
        assert!(s.query(Via::Key, Stamp::Frame(3)));
        assert!(!s.query(Via::Key, Stamp::Ms(3)));
    }

    #[test]
    fn a_new_request_opens_a_new_frame_even_in_the_same_frame_number() {
        let s = BackState::new();
        s.request();
        assert!(s.query(Via::Key, Stamp::Frame(9)));
        s.request();
        assert_eq!(s.consumed(), None, "result is forgotten");
        assert!(s.query(Via::Mouse, Stamp::Frame(9)));
        assert_eq!(s.consumed(), Some(Via::Mouse));
    }

    #[test]
    fn cancel_disarms() {
        let s = BackState::new();
        s.request();
        s.cancel();
        assert!(!s.query(Via::Key, Stamp::Frame(1)));
        assert_eq!(s.consumed(), None);
    }

    #[test]
    fn wait_times_out_and_cancels() {
        let s = BackState::new();
        s.request();
        assert_eq!(s.wait(Duration::from_millis(30), Duration::from_millis(2)), None);
        assert!(!s.query(Via::Key, Stamp::Frame(1)), "an unconsumed back must not fire later");
    }

    #[test]
    fn wait_returns_as_soon_as_a_hook_consumes() {
        let s = Arc::new(BackState::new());
        s.request();
        let s2 = s.clone();
        let t = std::thread::spawn(move || {
            std::thread::sleep(Duration::from_millis(20));
            assert!(s2.query(Via::Key, Stamp::Frame(42)));
        });
        let started = Instant::now();
        assert_eq!(s.wait(Duration::from_secs(5), Duration::from_millis(2)), Some(Via::Key));
        assert!(started.elapsed() < Duration::from_secs(2));
        t.join().unwrap();
    }

    #[test]
    fn negative_frame_numbers_work() {
        let s = BackState::new();
        s.request();
        assert!(s.query(Via::Key, Stamp::Frame(-1)));
        assert!(s.query(Via::Key, Stamp::Frame(-1)));
        assert!(!s.query(Via::Key, Stamp::Frame(0)));
    }
}
