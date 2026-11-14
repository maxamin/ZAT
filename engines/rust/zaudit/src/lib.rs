//! zaudit: offline RustSec audit of a Cargo.lock (cargo-audit's engine, without git/network).
use rustsec::{advisory::Informational, report, Database, Lockfile, Report};
use std::ffi::{c_char, CStr, CString};
use std::path::Path;
use std::str::FromStr;

/// Maximum lockfile size accepted (bytes); larger inputs are rejected before parsing.
pub const MAX_LOCKFILE: usize = 16 * 1024 * 1024;

/// Same defaults as `cargo audit` with no config file: warn on unmaintained, unsound and notice
/// advisories; no target filtering; no severity threshold; no ignores. (Yanked-crate warnings need
/// the crates.io index and are intentionally not produced.)
pub fn settings() -> report::Settings {
    report::Settings {
        informational_warnings: vec![Informational::Unmaintained, Informational::Unsound, Informational::Notice],
        ..Default::default()
    }
}

fn err_json(msg: &str) -> String {
    serde_json::json!({"ok": false, "error": msg}).to_string()
}

/// Loads the advisory DB from `db_dir` (an advisory-db checkout or extracted snapshot).
pub fn open_db(db_dir: &Path) -> Result<Database, String> {
    Database::open(db_dir).map_err(|e| format!("advisory database: {e}"))
}

/// Audits lockfile text against an open DB; returns `{"ok":true,"report":<cargo-audit JSON report>}`.
pub fn audit_with(db: &Database, lock_text: &str) -> String {
    if lock_text.len() > MAX_LOCKFILE {
        return err_json("lockfile larger than 16 MiB");
    }
    let lockfile = match Lockfile::from_str(lock_text) {
        Ok(l) => l,
        Err(e) => return err_json(&format!("Cargo.lock parse error: {e}")),
    };
    let rep = Report::generate(db, &lockfile, &settings());
    serde_json::json!({
        "ok": true,
        "engine": "zaudit 0.1.0 (rustsec 0.34.0, offline)",
        "database": {"advisories": db.iter().count()},
        "report": rep,
    })
    .to_string()
}

pub fn audit(db_dir: &Path, lock_text: &str) -> String {
    match open_db(db_dir) {
        Ok(db) => audit_with(&db, lock_text),
        Err(e) => err_json(&e),
    }
}

/// C ABI for the Android JNI shim. Returns a heap JSON string; free with `zaudit_free`.
/// Panics are caught and reported as JSON errors (never unwind across FFI).
///
/// # Safety
/// `db_dir` and `lock_text` must be valid NUL-terminated strings (or null).
#[no_mangle]
pub unsafe extern "C" fn zaudit_scan(db_dir: *const c_char, lock_text: *const c_char) -> *mut c_char {
    let out = std::panic::catch_unwind(|| {
        if db_dir.is_null() || lock_text.is_null() {
            return err_json("null argument");
        }
        let db = CStr::from_ptr(db_dir).to_string_lossy().into_owned();
        let lock = match CStr::from_ptr(lock_text).to_str() {
            Ok(s) => s.to_owned(),
            Err(_) => return err_json("lockfile is not valid UTF-8"),
        };
        audit(Path::new(&db), &lock)
    })
    .unwrap_or_else(|_| err_json("internal panic"));
    CString::new(out).map(|c| c.into_raw()).unwrap_or(std::ptr::null_mut())
}

/// # Safety
/// `p` must come from `zaudit_scan` and not be freed twice.
#[no_mangle]
pub unsafe extern "C" fn zaudit_free(p: *mut c_char) {
    if !p.is_null() {
        drop(CString::from_raw(p));
    }
}
