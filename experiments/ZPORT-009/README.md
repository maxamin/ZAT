# ZPORT-009 — cargo-audit (ZIION "Audit") on Android via the rustsec engine
Strategy B (Rust library + C ABI + JNI) and A (CLI). Engine: rustsec 0.34.0 at commit e3cf3703 (= cargo-audit
v0.23.0 release), `default-features = false` → no gix/HTTP; advisory-db snapshot 4ef2df8e bundled (CC0-1.0).
Reference: official cargo-audit 0.23.0 x86_64 binary (sha256 b7799353…fb59), `audit --db <snapshot> --no-fetch --json`.

Criteria fixed before the first zaudit build:
- Success: for all 13 lockfiles in fixtures/rust/lockfiles, identical sets of (advisory id, crate, version) for
  vulnerabilities and for unmaintained/unsound/notice warnings, on host and on the Android emulator CLI; the
  malformed lockfile is rejected by both; the Workbench module reproduces the CLI result for its sample.
- Excluded by design: `yanked` warnings (need the crates.io index; host-state dependent).
- Failure: any set difference not explained by a documented engine-version difference; any crash.
- Also measured: DB load time, per-lockfile audit time, APK size delta.
