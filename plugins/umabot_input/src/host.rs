//! Small host-side pieces: logging through Hachimi, the port config file, the random token, the info file the bot
//! reads. Everything that can be tested without the game is tested here.

use std::ffi::{CString, c_char, c_void};
use std::path::{Path, PathBuf};
use std::sync::OnceLock;

use serde_json::{Value, json};

pub const DEFAULT_PORT: u16 = 17230;
/// The Hachimi Edge release this plugin's API layout was checked against (src/core/plugin_api.rs, `VERSION = 3`).
pub const HACHIMI_BUILT_FOR: &str = "0.33.1";
/// The plugin API version Hachimi must announce in `hachimi_init_v3`. Anything else: refuse to run.
pub const PLUGIN_API_VERSION: i32 = 3;

// ---------------------------------------------------------------- logging

type LogFn = unsafe extern "C" fn(i32, *const c_char, *const c_char);
static LOG: OnceLock<usize> = OnceLock::new();

pub fn set_logger(f: LogFn) {
    let _ = LOG.set(f as usize);
}

/// Hachimi levels: 1 error, 2 warn, 3 info, 4 debug.
pub fn log(level: i32, msg: &str) {
    let Some(&f) = LOG.get() else { return };
    let f: LogFn = unsafe { std::mem::transmute::<usize, LogFn>(f) };
    let clean: String = msg.chars().map(|c| if c == '\0' { ' ' } else { c }).collect();
    if let (Ok(t), Ok(m)) = (CString::new("umabot_input"), CString::new(clean)) {
        unsafe { f(level, t.as_ptr(), m.as_ptr()) };
    }
}

pub fn info(msg: &str) {
    log(3, msg);
}
pub fn warn(msg: &str) {
    log(2, msg);
}
pub fn error(msg: &str) {
    log(1, msg);
}

// ---------------------------------------------------------------- config

/// `umabot_input.json` next to the DLL: `{"port": 17230}`. Anything unusable means the default.
pub fn parse_port(text: &str) -> u16 {
    serde_json::from_str::<Value>(text)
        .ok()
        .and_then(|v| v.get("port").and_then(Value::as_u64))
        .and_then(|p| u16::try_from(p).ok())
        .unwrap_or(DEFAULT_PORT)
}

pub fn load_port(dll_dir: Option<&Path>) -> u16 {
    dll_dir
        .and_then(|d| std::fs::read_to_string(d.join("umabot_input.json")).ok())
        .map(|t| parse_port(&t))
        .unwrap_or(DEFAULT_PORT)
}

// ---------------------------------------------------------------- token

pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

#[cfg(windows)]
#[link(name = "advapi32")]
unsafe extern "system" {
    /// RtlGenRandom: the OS random generator.
    fn SystemFunction036(buffer: *mut u8, length: u32) -> u8;
}

#[cfg(windows)]
#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetModuleHandleExW(flags: u32, address: *const c_void, module: *mut *mut c_void) -> i32;
    fn GetModuleFileNameW(module: *mut c_void, buf: *mut u16, size: u32) -> u32;
}

/// 32 random bytes from the OS, as 64 hex characters.
#[cfg(windows)]
pub fn random_token() -> Result<String, String> {
    let mut b = [0u8; 32];
    let ok = unsafe { SystemFunction036(b.as_mut_ptr(), b.len() as u32) };
    if ok == 0 || b.iter().all(|&x| x == 0) {
        return Err("the OS random generator failed".into());
    }
    Ok(hex(&b))
}

/// The folder this DLL was loaded from.
#[cfg(windows)]
pub fn dll_dir() -> Option<PathBuf> {
    const FROM_ADDRESS: u32 = 0x4;
    const UNCHANGED_REFCOUNT: u32 = 0x2;
    let mut module: *mut c_void = std::ptr::null_mut();
    let here = dll_dir as *const c_void;
    unsafe {
        if GetModuleHandleExW(FROM_ADDRESS | UNCHANGED_REFCOUNT, here, &mut module) == 0 {
            return None;
        }
        let mut buf = vec![0u16; 1024];
        let n = GetModuleFileNameW(module, buf.as_mut_ptr(), buf.len() as u32) as usize;
        if n == 0 || n >= buf.len() {
            return None;
        }
        let path = PathBuf::from(String::from_utf16_lossy(&buf[..n]));
        path.parent().map(Path::to_path_buf)
    }
}

// ---------------------------------------------------------------- info file

/// What the bot reads to find and authenticate to this plugin.
pub fn info_json(port: u16, token: &str, pid: u32, hachimi_version: &str) -> Value {
    json!({
        "port": port,
        "token": token,
        "pid": pid,
        "hachimi_version": hachimi_version,
        "plugin": "umabot_input",
        "plugin_version": env!("CARGO_PKG_VERSION"),
        "plugin_api": PLUGIN_API_VERSION,
    })
}

/// `%LOCALAPPDATA%\umabot\input_plugin.json`.
pub fn info_path() -> Option<PathBuf> {
    std::env::var_os("LOCALAPPDATA").map(|d| PathBuf::from(d).join("umabot").join("input_plugin.json"))
}

/// Write the file whole or not at all (temp file, then rename). The folder is the user's own profile, so other
/// Windows accounts can't read it.
pub fn write_info(path: &Path, value: &Value) -> Result<(), String> {
    let dir = path.parent().ok_or("no folder for the info file")?;
    std::fs::create_dir_all(dir).map_err(|e| format!("can't create {}: {e}", dir.display()))?;
    let tmp = path.with_extension("json.tmp");
    std::fs::write(&tmp, value.to_string()).map_err(|e| format!("can't write {}: {e}", tmp.display()))?;
    std::fs::rename(&tmp, path).map_err(|e| format!("can't replace {}: {e}", path.display()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn port_defaults_and_overrides() {
        assert_eq!(parse_port(r#"{"port": 18000}"#), 18000);
        assert_eq!(parse_port("{}"), DEFAULT_PORT);
        assert_eq!(parse_port("garbage"), DEFAULT_PORT);
        assert_eq!(parse_port(r#"{"port": 70000}"#), DEFAULT_PORT);
        assert_eq!(parse_port(r#"{"port": "x"}"#), DEFAULT_PORT);
        assert_eq!(load_port(None), DEFAULT_PORT);
    }

    #[test]
    fn hex_is_lowercase_two_per_byte() {
        assert_eq!(hex(&[0, 15, 255]), "000fff");
    }

    #[cfg(windows)]
    #[test]
    fn tokens_are_64_hex_and_differ() {
        let a = random_token().unwrap();
        let b = random_token().unwrap();
        assert_eq!(a.len(), 64);
        assert!(a.chars().all(|c| c.is_ascii_hexdigit()));
        assert_ne!(a, b);
    }

    #[test]
    fn info_file_round_trips() {
        let dir = std::env::temp_dir().join(format!("umabot_input_test_{}", std::process::id()));
        let path = dir.join("sub").join("input_plugin.json");
        let v = info_json(17230, "tok", 42, "0.33.1");
        write_info(&path, &v).unwrap();
        let back: Value = serde_json::from_str(&std::fs::read_to_string(&path).unwrap()).unwrap();
        assert_eq!(back["port"], 17230);
        assert_eq!(back["token"], "tok");
        assert_eq!(back["pid"], 42);
        assert_eq!(back["hachimi_version"], "0.33.1");
        write_info(&path, &info_json(1, "t2", 43, "x")).unwrap(); // overwrite works
        let back: Value = serde_json::from_str(&std::fs::read_to_string(&path).unwrap()).unwrap();
        assert_eq!(back["token"], "t2");
        let _ = std::fs::remove_dir_all(dir);
    }
}
