//! The localhost TCP server. It knows the wire protocol and nothing about Unity: it hands parsed commands to a
//! `Backend`. Tested here with a fake backend over real sockets.

use std::io::{self, Read, Write};
use std::net::{IpAddr, Ipv4Addr, SocketAddr, TcpListener, TcpStream};
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::time::Duration;

use serde_json::Value;

use crate::protocol::{Command, MAX_LINE, Rejected, error_reply, ok_reply, parse_request};

const MAX_CONNECTIONS: usize = 4;
const IDLE_TIMEOUT: Duration = Duration::from_secs(120);

pub trait Backend: Send + Sync + 'static {
    fn ping(&self) -> Result<Value, String>;
    fn hit(&self, x: f64, y: f64) -> Result<Value, String>;
    fn tap(&self, x: f64, y: f64) -> Result<Value, String>;
    /// Press back for one frame; waits (up to ~1.5 s) to see whether the game's input polling took it.
    fn back(&self) -> Result<Value, String>;
    fn scroll(&self, x: f64, y: f64, dy: f64) -> Result<Value, String>;
    fn vtap(&self, _wx: f64, _wy: f64, _x: f64, _y: f64) -> Result<Value, String> {
        Err("vtap is not supported".into())
    }
}

pub struct ServerHandle {
    pub addr: SocketAddr,
    stop: Arc<AtomicBool>,
}

impl ServerHandle {
    /// Stop accepting (tests; the plugin itself runs until the game exits).
    pub fn stop(&self) {
        self.stop.store(true, Ordering::SeqCst);
        let _ = TcpStream::connect_timeout(&self.addr, Duration::from_millis(200)); // wake the accept loop
    }
}

/// Bind 127.0.0.1 only. A busy `port` falls back to any free one (the info file says which).
pub fn start(port: u16, token: String, backend: Arc<dyn Backend>) -> io::Result<ServerHandle> {
    let loopback = IpAddr::V4(Ipv4Addr::LOCALHOST);
    let listener = match TcpListener::bind(SocketAddr::new(loopback, port)) {
        Ok(l) => l,
        Err(_) if port != 0 => TcpListener::bind(SocketAddr::new(loopback, 0))?,
        Err(e) => return Err(e),
    };
    let addr = listener.local_addr()?;
    let stop = Arc::new(AtomicBool::new(false));
    let stop2 = stop.clone();
    let live = Arc::new(AtomicUsize::new(0));
    std::thread::Builder::new().name("umabot_input accept".into()).spawn(move || {
        for conn in listener.incoming() {
            if stop2.load(Ordering::SeqCst) {
                break;
            }
            let Ok(stream) = conn else { continue };
            // Belt and braces: bound to loopback already, but never serve anything else.
            if !stream.peer_addr().map(|a| a.ip().is_loopback()).unwrap_or(false) {
                continue;
            }
            if live.fetch_add(1, Ordering::SeqCst) >= MAX_CONNECTIONS {
                live.fetch_sub(1, Ordering::SeqCst);
                continue; // dropped: closed
            }
            let (token, backend, live_in_thread) = (token.clone(), backend.clone(), live.clone());
            let spawned = std::thread::Builder::new().name("umabot_input conn".into()).spawn(move || {
                let _ = catch_unwind(AssertUnwindSafe(|| serve(stream, &token, backend.as_ref())));
                live_in_thread.fetch_sub(1, Ordering::SeqCst);
            });
            if spawned.is_err() {
                live.fetch_sub(1, Ordering::SeqCst); // the thread never ran, so it never gave its slot back
            }
        }
    })?;
    Ok(ServerHandle { addr, stop })
}

/// Read one `\n`-terminated line of at most MAX_LINE bytes. `Ok(None)` = closed or too long.
fn read_line(stream: &mut TcpStream, buf: &mut Vec<u8>) -> io::Result<Option<String>> {
    loop {
        if let Some(pos) = buf.iter().position(|&b| b == b'\n') {
            let line: Vec<u8> = buf.drain(..=pos).collect();
            return Ok(String::from_utf8(line).ok());
        }
        if buf.len() > MAX_LINE {
            return Ok(None);
        }
        let mut chunk = [0u8; 1024];
        let n = stream.read(&mut chunk)?;
        if n == 0 {
            return Ok(None);
        }
        buf.extend_from_slice(&chunk[..n]);
    }
}

fn serve(mut stream: TcpStream, token: &str, backend: &dyn Backend) {
    let _ = stream.set_read_timeout(Some(IDLE_TIMEOUT));
    let _ = stream.set_write_timeout(Some(Duration::from_secs(10)));
    let _ = stream.set_nodelay(true);
    let mut buf = Vec::new();
    loop {
        let line = match read_line(&mut stream, &mut buf) {
            Ok(Some(l)) => l,
            _ => return,
        };
        let reply = match parse_request(&line, token) {
            Err(Rejected::Unauthenticated) => return, // close, say nothing
            Err(Rejected::Bad { id, error }) => error_reply(id, &error),
            Ok((cmd, id)) => {
                let result = catch_unwind(AssertUnwindSafe(|| match cmd {
                    Command::Ping => backend.ping(),
                    Command::Hit { x, y } => backend.hit(x, y),
                    Command::Tap { x, y } => backend.tap(x, y),
                    Command::Back => backend.back(),
                    Command::Scroll { x, y, dy } => backend.scroll(x, y, dy),
                    Command::VTap { wx, wy, x, y } => backend.vtap(wx, wy, x, y),
                }))
                .unwrap_or_else(|_| Err("internal error (panic) while handling the command".into()));
                match result {
                    Ok(fields) => ok_reply(id, fields),
                    Err(e) => error_reply(id, &e),
                }
            }
        };
        if stream.write_all(reply.as_bytes()).and_then(|_| stream.write_all(b"\n")).is_err() {
            return;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::io::{BufRead, BufReader};
    use std::sync::Mutex;

    #[derive(Default)]
    struct Fake {
        taps: Mutex<Vec<(f64, f64)>>,
        hits: Mutex<Vec<(f64, f64)>>,
        backs: Mutex<usize>,
        scrolls: Mutex<Vec<(f64, f64, f64)>>,
    }

    impl Backend for Fake {
        fn ping(&self) -> Result<Value, String> {
            Ok(json!({"plugin": "fake", "screen": [1920, 1080]}))
        }
        fn hit(&self, x: f64, y: f64) -> Result<Value, String> {
            self.hits.lock().unwrap().push((x, y));
            Ok(json!({"hit": "Btn"}))
        }
        fn tap(&self, x: f64, y: f64) -> Result<Value, String> {
            if x < 0.0 {
                panic!("backend panics must not kill the server");
            }
            self.taps.lock().unwrap().push((x, y));
            Ok(json!({"hit": "Btn", "path": "Root/Btn"}))
        }
        fn back(&self) -> Result<Value, String> {
            *self.backs.lock().unwrap() += 1;
            Ok(json!({"consumed": true, "via": "key"}))
        }
        fn scroll(&self, x: f64, y: f64, dy: f64) -> Result<Value, String> {
            self.scrolls.lock().unwrap().push((x, y, dy));
            Ok(json!({"scrolled": true, "scroll_rect": "Root/List", "before": 0.0, "after": dy}))
        }
    }

    fn up() -> (Arc<Fake>, ServerHandle) {
        let fake = Arc::new(Fake::default());
        let h = start(0, "secret".into(), fake.clone()).unwrap();
        (fake, h)
    }

    fn ask(stream: &mut TcpStream, line: &str) -> Option<Value> {
        stream.write_all(line.as_bytes()).unwrap();
        stream.write_all(b"\n").unwrap();
        let mut r = BufReader::new(stream.try_clone().unwrap());
        let mut out = String::new();
        let n = r.read_line(&mut out).unwrap_or(0);
        if n == 0 { None } else { Some(serde_json::from_str(&out).unwrap()) }
    }

    fn connect(h: &ServerHandle) -> TcpStream {
        let s = TcpStream::connect(h.addr).unwrap();
        s.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
        s
    }

    #[test]
    fn binds_to_loopback_only() {
        let (_f, h) = up();
        assert!(h.addr.ip().is_loopback());
        h.stop();
    }

    #[test]
    fn ping_tap_and_hit_over_a_socket() {
        let (fake, h) = up();
        let mut s = connect(&h);
        let r = ask(&mut s, r#"{"token":"secret","cmd":"ping","id":1}"#).unwrap();
        assert_eq!(r["ok"], true);
        assert_eq!(r["id"], 1);
        assert_eq!(r["screen"], json!([1920, 1080]));
        let r = ask(&mut s, r#"{"token":"secret","cmd":"hit","x":10,"y":20}"#).unwrap();
        assert_eq!(r["hit"], "Btn");
        assert!(fake.taps.lock().unwrap().is_empty(), "hit must not tap");
        let r = ask(&mut s, r#"{"token":"secret","cmd":"tap","x":960,"y":540}"#).unwrap();
        assert_eq!(r["path"], "Root/Btn");
        assert_eq!(*fake.taps.lock().unwrap(), vec![(960.0, 540.0)]);
        h.stop();
    }

    #[test]
    fn back_and_scroll_over_a_socket() {
        let (fake, h) = up();
        let mut s = connect(&h);
        let r = ask(&mut s, r#"{"token":"secret","cmd":"back","id":5}"#).unwrap();
        assert_eq!((r["ok"].clone(), r["consumed"].clone(), r["via"].clone()), (json!(true), json!(true), json!("key")));
        assert_eq!(r["id"], 5);
        let r = ask(&mut s, r#"{"token":"secret","cmd":"scroll","x":100,"y":200,"dy":-50}"#).unwrap();
        assert_eq!(r["scrolled"], true);
        assert_eq!(*fake.backs.lock().unwrap(), 1);
        assert_eq!(*fake.scrolls.lock().unwrap(), vec![(100.0, 200.0, -50.0)]);
        // a scroll without dy is answered with an error and runs nothing
        let r = ask(&mut s, r#"{"token":"secret","cmd":"scroll","x":1,"y":2}"#).unwrap();
        assert_eq!(r["ok"], false);
        assert_eq!(fake.scrolls.lock().unwrap().len(), 1);
        h.stop();
    }

    #[test]
    fn wrong_token_closes_the_connection_and_runs_nothing() {
        let (fake, h) = up();
        let mut s = connect(&h);
        assert!(ask(&mut s, r#"{"token":"WRONG","cmd":"tap","x":1,"y":1}"#).is_none());
        let mut s = connect(&h);
        assert!(ask(&mut s, r#"{"cmd":"tap","x":1,"y":1}"#).is_none());
        let mut s = connect(&h);
        assert!(ask(&mut s, r#"{"cmd":"back"}"#).is_none());
        assert!(fake.taps.lock().unwrap().is_empty());
        assert_eq!(*fake.backs.lock().unwrap(), 0);
        h.stop();
    }

    #[test]
    fn bad_requests_get_an_error_and_the_connection_survives() {
        let (_f, h) = up();
        let mut s = connect(&h);
        let r = ask(&mut s, r#"{"token":"secret","cmd":"call_method"}"#).unwrap();
        assert_eq!(r["ok"], false);
        let r = ask(&mut s, r#"{"token":"secret","cmd":"ping"}"#).unwrap();
        assert_eq!(r["ok"], true);
        h.stop();
    }

    #[test]
    fn a_panicking_backend_is_an_error_reply_not_a_dead_server() {
        let (_f, h) = up();
        let mut s = connect(&h);
        let r = ask(&mut s, r#"{"token":"secret","cmd":"tap","x":-5,"y":1}"#).unwrap();
        assert_eq!(r["ok"], false);
        let r = ask(&mut s, r#"{"token":"secret","cmd":"ping"}"#).unwrap();
        assert_eq!(r["ok"], true);
        h.stop();
    }

    #[test]
    fn an_overlong_line_closes_the_connection() {
        let (_f, h) = up();
        let mut s = connect(&h);
        let junk = "x".repeat(MAX_LINE + 2000);
        assert!(ask(&mut s, &junk).is_none());
        h.stop();
    }

    #[test]
    fn a_busy_port_falls_back_to_a_free_one() {
        let (_f, h1) = up();
        let busy = h1.addr.port();
        let fake: Arc<dyn Backend> = Arc::new(Fake::default());
        let h2 = start(busy, "t".into(), fake).unwrap();
        assert_ne!(h2.addr.port(), busy);
        h1.stop();
        h2.stop();
    }
}
