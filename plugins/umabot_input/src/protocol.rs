//! The wire protocol: one JSON object per line in, one JSON object per line out. No game code here, so it is unit
//! tested on its own.
//!
//! Request:  `{"token": "<hex>", "cmd": "ping" | "hit" | "tap" | "back" | "scroll", "x": 960, "y": 540, "dy": 300,
//!            "id": <anything, echoed>}` (`x`,`y` for hit/tap/scroll; `dy` for scroll only)
//! Response: `{"ok": true, ...}` or `{"ok": false, "error": "..."}`.
//!
//! Before authentication nothing is answered: a malformed line, a missing token or a wrong token just closes the
//! connection, so a stranger on localhost learns nothing.

use serde_json::{Map, Value, json};

/// Longest request line accepted, bytes.
pub const MAX_LINE: usize = 4096;

#[derive(Debug, Clone, PartialEq)]
pub enum Command {
    Ping,
    /// Client pixels, origin top-left. Looks only: nothing is clicked.
    Hit { x: f64, y: f64 },
    /// Client pixels, origin top-left. pointerDown, pointerUp, pointerClick on the topmost UI object there.
    Tap { x: f64, y: f64 },
    /// A click through the virtual mouse: (wx, wy) window-client pixels (origin top-left) for the mouse position;
    /// (x, y) the same point in `Tap`'s client pixels, used only to report what is under it.
    VTap { wx: f64, wy: f64, x: f64, y: f64 },
    /// Press the game's back (Escape / right mouse button) for one frame, through the input hooks.
    Back,
    /// Client pixels like `Tap`; `dy` in UI pixels, positive = the content moves up (the list scrolls down).
    Scroll { x: f64, y: f64, dy: f64 },
}

/// Largest |dy| a scroll may ask for, UI pixels (the UI surface is 1920 high: more is a bug in the caller).
pub const MAX_SCROLL_DY: f64 = 20000.0;

#[derive(Debug, Clone, PartialEq)]
pub enum Rejected {
    /// Not JSON, not an object, no token or the wrong one: close the connection, answer nothing.
    Unauthenticated,
    /// Authenticated, but the request itself is bad: answered with an error, the connection stays open.
    Bad { id: Option<Value>, error: String },
}

/// Compare without stopping at the first difference (the token is a secret, even on localhost).
pub fn tokens_match(a: &str, b: &str) -> bool {
    let (a, b) = (a.as_bytes(), b.as_bytes());
    let mut diff = (a.len() ^ b.len()) as u8;
    for i in 0..a.len().max(b.len()) {
        diff |= a.get(i).copied().unwrap_or(0) ^ b.get(i).copied().unwrap_or(0);
    }
    diff == 0
}

/// Parse one request line. `Ok` carries the command and the request's `id` (echoed in the reply).
pub fn parse_request(line: &str, token: &str) -> Result<(Command, Option<Value>), Rejected> {
    let Ok(Value::Object(obj)) = serde_json::from_str::<Value>(line.trim()) else {
        return Err(Rejected::Unauthenticated);
    };
    match obj.get("token").and_then(Value::as_str) {
        Some(t) if tokens_match(t, token) => {}
        _ => return Err(Rejected::Unauthenticated),
    }
    let id = obj.get("id").cloned();
    let bad = |error: String| Rejected::Bad { id: id.clone(), error };
    let Some(cmd) = obj.get("cmd").and_then(Value::as_str) else {
        return Err(bad("missing \"cmd\"".into()));
    };
    let point = || -> Result<(f64, f64), Rejected> {
        let get = |k: &str| match obj.get(k).and_then(Value::as_f64) {
            Some(v) if v.is_finite() => Ok(v),
            _ => Err(bad(format!("\"{k}\" must be a finite number"))),
        };
        Ok((get("x")?, get("y")?))
    };
    let command = match cmd {
        "ping" => Command::Ping,
        "hit" => {
            let (x, y) = point()?;
            Command::Hit { x, y }
        }
        "tap" => {
            let (x, y) = point()?;
            Command::Tap { x, y }
        }
        "back" => Command::Back,
        "vtap" => {
            let (x, y) = point()?;
            let get = |k: &str| match obj.get(k).and_then(Value::as_f64) {
                Some(v) if v.is_finite() => Ok(v),
                _ => Err(bad(format!("\"{k}\" must be a finite number"))),
            };
            Command::VTap { wx: get("wx")?, wy: get("wy")?, x, y }
        }
        "scroll" => {
            let (x, y) = point()?;
            let dy = match obj.get("dy").and_then(Value::as_f64) {
                Some(v) if v.is_finite() && v.abs() <= MAX_SCROLL_DY => v,
                _ => return Err(bad(format!("\"dy\" must be a finite number within +-{MAX_SCROLL_DY}"))),
            };
            Command::Scroll { x, y, dy }
        }
        other => return Err(bad(format!("unknown command {other:?}"))),
    };
    Ok((command, id))
}

pub fn ok_reply(id: Option<Value>, fields: Value) -> String {
    let mut m = match fields {
        Value::Object(m) => m,
        _ => Map::new(),
    };
    m.insert("ok".into(), json!(true));
    if let Some(id) = id {
        m.insert("id".into(), id);
    }
    Value::Object(m).to_string()
}

pub fn error_reply(id: Option<Value>, error: &str) -> String {
    let mut m = Map::new();
    m.insert("ok".into(), json!(false));
    m.insert("error".into(), json!(error));
    if let Some(id) = id {
        m.insert("id".into(), id);
    }
    Value::Object(m).to_string()
}

/// Game-client pixels (origin top-left, x right, y down) to Unity screen coordinates (origin bottom-left, y up).
/// `None` only for nonsense (non-finite, no screen). No bounds check: on Steam the game's UI surface is 1440x1920
/// (portrait) while `Screen` says 1920x1080, so valid UI points fall outside it (live 2026-11-14). The bot maps its
/// window points onto the UI surface and checks they are inside the game area; a point off every surface hits nothing.
pub fn client_to_unity(x: f64, y: f64, width: i32, height: i32) -> Option<(f32, f32)> {
    if width <= 0 || height <= 0 || !x.is_finite() || !y.is_finite() {
        return None;
    }
    Some((x as f32, (f64::from(height) - y) as f32))
}

#[cfg(test)]
mod tests {
    use super::*;

    const TOKEN: &str = "abc123";

    #[test]
    fn ping_parses_and_echoes_id() {
        let (c, id) = parse_request(r#"{"token":"abc123","cmd":"ping","id":7}"#, TOKEN).unwrap();
        assert_eq!(c, Command::Ping);
        assert_eq!(id, Some(json!(7)));
    }

    #[test]
    fn tap_and_hit_take_a_point() {
        let (c, _) = parse_request(r#"{"token":"abc123","cmd":"tap","x":960,"y":540.5}"#, TOKEN).unwrap();
        assert_eq!(c, Command::Tap { x: 960.0, y: 540.5 });
        let (c, _) = parse_request(r#"{"token":"abc123","cmd":"hit","x":1,"y":2}"#, TOKEN).unwrap();
        assert_eq!(c, Command::Hit { x: 1.0, y: 2.0 });
    }

    #[test]
    fn back_takes_no_arguments() {
        let (c, id) = parse_request(r#"{"token":"abc123","cmd":"back","id":3}"#, TOKEN).unwrap();
        assert_eq!(c, Command::Back);
        assert_eq!(id, Some(json!(3)));
    }

    #[test]
    fn scroll_takes_a_point_and_dy() {
        let (c, _) = parse_request(r#"{"token":"abc123","cmd":"scroll","x":100,"y":200.5,"dy":-340}"#, TOKEN).unwrap();
        assert_eq!(c, Command::Scroll { x: 100.0, y: 200.5, dy: -340.0 });
    }

    #[test]
    fn scroll_rejects_a_missing_or_silly_dy() {
        for line in [
            r#"{"token":"abc123","cmd":"scroll","x":1,"y":2}"#,
            r#"{"token":"abc123","cmd":"scroll","x":1,"y":2,"dy":"5"}"#,
            r#"{"token":"abc123","cmd":"scroll","x":1,"y":2,"dy":1e9}"#,
            r#"{"token":"abc123","cmd":"scroll","x":1,"dy":5}"#,
        ] {
            assert!(matches!(parse_request(line, TOKEN), Err(Rejected::Bad { .. })), "{line}");
        }
    }

    #[test]
    fn wrong_missing_or_malformed_auth_is_unauthenticated() {
        for line in [
            r#"{"token":"nope","cmd":"ping"}"#,
            r#"{"cmd":"ping"}"#,
            r#"{"token":5,"cmd":"ping"}"#,
            r#"{"token":"abc12","cmd":"ping"}"#,
            r#"{"token":"abc1234","cmd":"ping"}"#,
            "not json",
            "[1,2]",
            "",
        ] {
            assert_eq!(parse_request(line, TOKEN), Err(Rejected::Unauthenticated), "{line}");
        }
    }

    #[test]
    fn a_wrong_token_is_not_told_about_other_mistakes() {
        assert_eq!(
            parse_request(r#"{"token":"x","cmd":"format_disk"}"#, TOKEN),
            Err(Rejected::Unauthenticated)
        );
    }

    #[test]
    fn unknown_commands_and_bad_points_are_answered_not_executed() {
        for line in [
            r#"{"token":"abc123","cmd":"call","method":"Foo"}"#,
            r#"{"token":"abc123","cmd":"buy_item"}"#,
            r#"{"token":"abc123"}"#,
            r#"{"token":"abc123","cmd":"tap"}"#,
            r#"{"token":"abc123","cmd":"tap","x":"1","y":2}"#,
            r#"{"token":"abc123","cmd":"tap","x":1}"#,
        ] {
            assert!(matches!(parse_request(line, TOKEN), Err(Rejected::Bad { .. })), "{line}");
        }
    }

    #[test]
    fn bad_request_keeps_its_id() {
        match parse_request(r#"{"token":"abc123","cmd":"zzz","id":"q"}"#, TOKEN) {
            Err(Rejected::Bad { id, .. }) => assert_eq!(id, Some(json!("q"))),
            other => panic!("{other:?}"),
        }
    }

    #[test]
    fn token_compare() {
        assert!(tokens_match("", ""));
        assert!(tokens_match("abc", "abc"));
        assert!(!tokens_match("abc", "abd"));
        assert!(!tokens_match("abc", "ab"));
        assert!(!tokens_match("", "a"));
    }

    #[test]
    fn replies_are_one_line_json() {
        let r = ok_reply(Some(json!(1)), json!({"hit": "Button"}));
        let v: Value = serde_json::from_str(&r).unwrap();
        assert_eq!(v, json!({"ok": true, "hit": "Button", "id": 1}));
        assert!(!r.contains('\n'));
        let v: Value = serde_json::from_str(&error_reply(None, "boom")).unwrap();
        assert_eq!(v, json!({"ok": false, "error": "boom"}));
    }

    #[test]
    fn client_to_unity_flips_y() {
        assert_eq!(client_to_unity(0.0, 0.0, 1920, 1080), Some((0.0, 1080.0)));
        assert_eq!(client_to_unity(100.0, 50.0, 1920, 1080), Some((100.0, 1030.0)));
        assert_eq!(client_to_unity(1919.0, 1079.0, 1920, 1080), Some((1919.0, 1.0)));
    }

    #[test]
    fn client_to_unity_refuses_only_nonsense() {
        // the UI surface is 1440x1920 while Screen is 1920x1080: a point above y=0 is valid (live 2026-11-14)
        assert_eq!(client_to_unity(172.0, -751.0, 1920, 1080), Some((172.0, 1831.0)));
        assert_eq!(client_to_unity(f64::NAN, 5.0, 1920, 1080), None);
        assert_eq!(client_to_unity(5.0, f64::INFINITY, 1920, 1080), None);
        assert_eq!(client_to_unity(5.0, 5.0, 0, 1080), None);
    }
}
