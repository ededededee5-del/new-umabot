//! The virtual mouse behind `vtap`: Unity's own mouse checks (hooked in `hooks.rs`) report a left-button press at a
//! point for a few frames, then the release, so the game's input module and anything reading the mouse directly
//! (the PC training menu: its "current" tile and press/release, live 2026-11-15) see an ordinary click.
//!
//! State machine over frames (atomics only; driven by the game's own queries, all on the main thread):
//!   Idle -> DownPending (`begin`) -> Down(frame d) on the first GetMouseButtonDown(0) query
//!        -> Up(frame u) on the first GetMouseButtonUp(0) query at frame >= d + HOLD_FRAMES -> Idle after frame u.
//! The position stays at the last tap point while the virtual mouse is active (a real mouse rests where it clicked),
//! until the real cursor moves: then the game reads the real mouse again (live 2026-11-16: after a run the owner's
//! own clicks landed where the bot last tapped, until the game restarted). The bot stops when the owner moves the
//! mouse anyway, so a move never hands the position back in the middle of its work.

use std::sync::atomic::{AtomicI32, AtomicU8, AtomicU32, Ordering};

/// Frames the button stays down (about 80 ms at 60 fps), like a finger tap.
pub const HOLD_FRAMES: i32 = 5;

const IDLE: u8 = 0;
const DOWN_PENDING: u8 = 1;
const DOWN: u8 = 2;
const UP: u8 = 3;

static ACTIVE: AtomicU8 = AtomicU8::new(0);
static POS_X: AtomicU32 = AtomicU32::new(0);
static POS_Y: AtomicU32 = AtomicU32::new(0);
static PHASE: AtomicU8 = AtomicU8::new(IDLE);
static DOWN_FRAME: AtomicI32 = AtomicI32::new(0);
static UP_FRAME: AtomicI32 = AtomicI32::new(0);
static REAL_X: AtomicI32 = AtomicI32::new(i32::MIN); // the real cursor (screen pixels) when the tap began
static REAL_Y: AtomicI32 = AtomicI32::new(i32::MIN);

/// Real-cursor moves up to this many pixels (either axis) keep the virtual position.
const MOVE_SLACK: i32 = 3;

/// The real cursor in screen pixels (None: not on Windows, or the call failed).
fn real_cursor() -> Option<(i32, i32)> {
    #[cfg(windows)]
    {
        #[repr(C)]
        struct Point {
            x: i32,
            y: i32,
        }
        unsafe extern "system" {
            fn GetCursorPos(p: *mut Point) -> i32;
        }
        let mut p = Point { x: 0, y: 0 };
        // SAFETY: GetCursorPos writes one POINT to the pointer it is given.
        if unsafe { GetCursorPos(&mut p) } != 0 {
            return Some((p.x, p.y));
        }
    }
    None
}

/// Start a click at (x, y) in Unity screen coordinates (origin bottom-left).
pub fn begin(x: f32, y: f32) {
    begin_with(x, y, real_cursor());
}

/// `begin` with the real cursor given (tests).
pub fn begin_with(x: f32, y: f32, real: Option<(i32, i32)>) {
    let (rx, ry) = real.unwrap_or((i32::MIN, i32::MIN));
    REAL_X.store(rx, Ordering::SeqCst);
    REAL_Y.store(ry, Ordering::SeqCst);
    POS_X.store(x.to_bits(), Ordering::SeqCst);
    POS_Y.store(y.to_bits(), Ordering::SeqCst);
    ACTIVE.store(1, Ordering::SeqCst);
    PHASE.store(DOWN_PENDING, Ordering::SeqCst);
}

/// Give up on a click the game never picked up (so it can't fire late).
pub fn cancel() {
    PHASE.store(IDLE, Ordering::SeqCst);
}

pub fn is_idle() -> bool {
    PHASE.load(Ordering::SeqCst) == IDLE
}

/// Whether a click is under way (pressed but not yet released).
pub fn phase_name() -> &'static str {
    match PHASE.load(Ordering::SeqCst) {
        IDLE => "idle",
        DOWN_PENDING => "down_pending",
        DOWN => "down",
        _ => "up",
    }
}

/// The virtual position, if the virtual mouse is active.
pub fn position() -> Option<(f32, f32)> {
    position_with(real_cursor())
}

/// `position` with the real cursor given (tests). Between clicks, a real cursor that moved from where it was when
/// the last tap began releases the virtual mouse.
pub fn position_with(real: Option<(i32, i32)>) -> Option<(f32, f32)> {
    if ACTIVE.load(Ordering::SeqCst) == 0 {
        return None;
    }
    let start = (REAL_X.load(Ordering::SeqCst), REAL_Y.load(Ordering::SeqCst));
    if let Some((x, y)) = real
        && is_idle()
        && start.0 != i32::MIN
        && ((x - start.0).abs() > MOVE_SLACK || (y - start.1).abs() > MOVE_SLACK)
    {
        ACTIVE.store(0, Ordering::SeqCst);
        return None;
    }
    Some((f32::from_bits(POS_X.load(Ordering::SeqCst)), f32::from_bits(POS_Y.load(Ordering::SeqCst))))
}

fn settle(frame: i32) {
    if PHASE.load(Ordering::SeqCst) == UP && frame > UP_FRAME.load(Ordering::SeqCst) {
        PHASE.store(IDLE, Ordering::SeqCst);
    }
}

/// GetMouseButtonDown(0) at `frame`.
pub fn query_down(frame: i32) -> bool {
    settle(frame);
    match PHASE.load(Ordering::SeqCst) {
        DOWN_PENDING => {
            DOWN_FRAME.store(frame, Ordering::SeqCst);
            PHASE.store(DOWN, Ordering::SeqCst);
            true
        }
        DOWN => DOWN_FRAME.load(Ordering::SeqCst) == frame,
        _ => false,
    }
}

/// GetMouseButton(0) at `frame`: held from the press frame until the release frame (exclusive).
pub fn query_held(frame: i32) -> bool {
    settle(frame);
    PHASE.load(Ordering::SeqCst) == DOWN
}

/// GetMouseButtonUp(0) at `frame`.
pub fn query_up(frame: i32) -> bool {
    settle(frame);
    match PHASE.load(Ordering::SeqCst) {
        DOWN if frame >= DOWN_FRAME.load(Ordering::SeqCst) + HOLD_FRAMES => {
            UP_FRAME.store(frame, Ordering::SeqCst);
            PHASE.store(UP, Ordering::SeqCst);
            true
        }
        UP => UP_FRAME.load(Ordering::SeqCst) == frame,
        _ => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_click_goes_down_holds_releases_and_settles() {
        begin_with(100.0, 200.0, None);
        assert_eq!(position_with(None), Some((100.0, 200.0)));
        assert!(!query_held(10) && !query_up(10));
        assert!(query_down(10) && query_down(10)); // every query in the press frame
        assert!(!query_down(11) && query_held(11) && !query_up(11));
        assert!(query_held(14) && !query_up(14));
        assert!(query_up(15) && query_up(15) && !query_held(15));
        assert!(!is_idle());
        assert!(!query_up(16) && !query_down(16) && is_idle());
        assert_eq!(position_with(None), Some((100.0, 200.0))); // rests where it clicked

        // live 2026-11-16: after a run the owner's real clicks landed where the bot last tapped. Once the real
        // cursor moves, the game reads the real mouse again; it stays released until the next tap.
        begin_with(10.0, 20.0, Some((500, 400)));
        assert_eq!(position_with(Some((500, 400))), Some((10.0, 20.0))); // a click under way: held
        assert!(query_down(30) && query_up(30 + HOLD_FRAMES) && !query_up(31 + HOLD_FRAMES) && is_idle());
        assert_eq!(position_with(Some((501, 401))), Some((10.0, 20.0))); // jitter of a pixel: still the tap point
        assert_eq!(position_with(Some((540, 400))), None); // the owner moved the mouse: released
        assert_eq!(position_with(Some((500, 400))), None); // and stays released
    }
}
