// ZPORT-010 fuzz target: every public entry point of zelf on arbitrary bytes must return JSON, never panic.
// Run via scripts/fuzz-zelf-host.sh (cargo-fuzz, ASan on Rust and on the bundled Capstone C code).
#![no_main]
use libfuzzer_sys::fuzz_target;

fuzz_target!(|data: &[u8]| {
    let _ = zelf::inspect(data, 21);
    let _ = zelf::inspect(data, 30);
    let _ = zelf::disasm(data, "entry", 64);
    let _ = zelf::disasm(data, "JNI_OnLoad", 16);
});
