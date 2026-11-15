//! zrust: C ABI for the Workbench. Re-exports zaudit's `zaudit_scan`/`zaudit_free` and adds evmole.
use std::ffi::{c_char, CString};
pub use zaudit::{zaudit_free, zaudit_scan};

/// Upper bound on bytecode size accepted (EIP-170 is 24 KiB; leave room for initcode / non-mainnet chains).
pub const MAX_CODE: usize = 1024 * 1024;

/// # Safety
/// `code` must point to `len` readable bytes (or be null with len 0). Free the result with `zaudit_free`.
#[no_mangle]
pub unsafe extern "C" fn zevmole_info(code: *const u8, len: usize) -> *mut c_char {
    let out = std::panic::catch_unwind(|| {
        if len > MAX_CODE { return r#"{"ok":false,"error":"bytecode larger than 1 MiB"}"#.to_string(); }
        let bytes: &[u8] = if code.is_null() || len == 0 { &[] } else { std::slice::from_raw_parts(code, len) };
        zport_evmole::info_json(bytes)
    })
    .unwrap_or_else(|_| r#"{"ok":false,"error":"internal panic"}"#.to_string());
    CString::new(out).map(|c| c.into_raw()).unwrap_or(std::ptr::null_mut())
}
