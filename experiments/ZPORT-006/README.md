# ZPORT-006 — Rust blockchain engine portability
Candidates: `rustsec` (cargo-audit core, Cargo.lock vs advisory DB), `evmole`, `rust-bitcoin`.
Status: BLOCKED on toolchain. Host has Debian `rustc`/`cargo` without rustup and without the
`aarch64-linux-android` standard library (`rustc --print target-libdir --target aarch64-linux-android` has no std).
Next action: user-approved install of rustup in the home directory (`rustup target add aarch64-linux-android x86_64-linux-android`),
then `cargo build --target aarch64-linux-android` for `evmole` (smallest, MIT) linked with NDK clang; compare
selectors with libzevm on the ZPORT-002 corpus.
Success: binary runs on device, selector output equals host evmole on every corpus row.
