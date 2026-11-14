# ZPORT experiments

Each experiment states its success / failure conditions. **Honesty note on timing:** ZPORT-001/002 criteria
were written in the same session that built the engine, *after* the first host runs; the Android-side
criteria (device rows below) and ZPORT-005/008 thresholds were fixed before any device run.
ZPORT-004 rules were frozen by SHA-256 (`ZPORT-004/FROZEN-RULES.sha256`) before the held-out fixtures were written.

| ID | Question | Status |
|---|---|---|
| ZPORT-001 | Native C ABI/calldata engine matches eth_abi + cast? | see RESEARCH-RESULTS |
| ZPORT-002 | Native disassembler/analyzer matches cast + solc ground truth? | see RESEARCH-RESULTS |
| ZPORT-003 | Which offline Solidity compile path works on Android? | host parity done; device timing pending |
| ZPORT-004 | Can a static-analysis subset run on-device and agree with Slither? | host parity + held-out done |
| ZPORT-005 | Does a bounded libFuzzer campaign run on Android? | host done; device pending |
| ZPORT-006 | Rust engine cross-compiles for aarch64-linux-android? | BLOCKED: no rustup/Android std on host |
| ZPORT-007 | Desktop vs Android parity on identical fixtures | needs device run |
| ZPORT-008 | APK performance budget | needs device run |
