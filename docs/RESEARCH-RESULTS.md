# Research results (2026-11-14, updated 2026-11-15)

Only runs that actually happened are listed. Raw data: `reports/zport/`, `experiments/ZPORT-00*/`.

## Device runs
| Device | What ran | Result |
|---|---|---|
| x86_64 emulator `medium_phone`, API 36 | `scripts/device-validate.sh emulator-5554 emu-x86_64 [--workbench-only]` | native suites + EVM Toolkit PASS (07:51, 13:33); Workbench Solidity PASS after two fixes (11:46, 13:36); zaudit CLI + Rust audit module PASS (13:33) |
| Samsung SM-A235F | nothing | not run (needs owner device gate + opt-in) |

## ZPORT-001 / 002 — libzevm (cast subset) — PASS on host and emulator
Device binary sha256 = host sha256 (`reports/zport/device-binaries-emu-x86_64.txt`).
| Suite | Host (ASan+UBSan) | Emulator x86_64 CLI |
|---|---|---|
| Keccak vs pycryptodome | 303/303 | 303/303 |
| ABI valid vs eth_abi 5.2.0 | 216/216 | 216/216 |
| ABI malformed accept/reject vs eth_abi strict | 309/309 | 309/309 |
| vs cast 1.9.0 calldata-decode | 204 agree, 0 semantic diffs, 12 cast failures (zero-arg calls) | same |
| Disassembly vs cast (29,394 insns, 73 rows) | 0 unexplained; 31 alias, 139 proposed-opcode, 37 truncated-PUSH render | same |
| Selectors vs solc (12 contracts) | P=R=1.0 (120/120), metadata solc 12/12 | same |
In-APK self-test (EVM Toolkit release APK): **840/840 PASS** (`reports/zport/selftest-emu-x86_64.json`).
Cold start (`am start -W`, 3 runs): 3463 / 3141 / 2784 ms → **misses** the 1500 ms budget on this loaded emulator
(host had ~1.5 GB free RAM); must be re-measured on the phone. APK 344 KB, no permissions.

## ZPORT-003 — offline Solidity compile
- Host: soljson 0.8.19/0.8.28 output is **byte-identical** to native solc for all 5 runtime artifacts (incl. metadata).
- Emulator: **FAILED** — compiler never initialised. Root cause (reproduced in headless Chromium): Chromium forbids
  synchronous WASM compilation *and* instantiation of > 8 MB modules on the main thread; soljson's old Emscripten
  build needs a synchronous instance. Fix implemented, verified in headless Chromium (ready + compile 619 ms, same
  10 findings as host): soljson runs in a Web Worker (`engines/solidity/webview/worker.js`); the WebView serves APK
  assets from `https://appassets.androidplatform.net/solc/` via `shouldInterceptRequest` (all else 404).
  Workbench rebuilt with the fix (release APK 6,884,719 B, contains `assets/solc/worker.js`).
- Emulator re-run 11:30: FAILED again, app process gone. Re-run 11:36 with crash capture found the cause:
  `SecurityException: application missing INTERNET permission` from `WebSettings.setBlockNetworkLoads(false)`.
  Fix: keep `blockNetworkLoads=true` (assets still served via `shouldInterceptRequest`).
- **Emulator run 11:46 (fresh boot, x86_64 API 36): PASS** (`reports/zport/solidity-emu-x86_64.json`,
  gate `harnesses/zport/check_solidity.py`). soljson 0.8.28 loaded in a Web Worker in **8.27 s**; VulnerableVault
  compiled + AST rules in **5.82 s + 50 ms**; 0 compiler errors; runtime 1,156 B, 9 functions; exactly the 8 expected
  AST rules (10 findings, identical to the host run) + 3 libzevm bytecode observations; app-process PSS peak 69 MB
  (the WebView renderer runs in a separate process and is not included). Cold start 6.5 s.
  Budget (load + compile ≤ 15 s): **met** (14.1 s) on the emulator. Phone not measured.

## ZPORT-004 — AST rule subset vs Slither 0.11.6 (host)
Tuning set (4 contracts): 20/20, P=R=1.0. Rules frozen (sha256 in `experiments/ZPORT-004/FROZEN-RULES.sha256`).
Held-out (2 contracts written after freeze): P=1.0, R=12/14. Misses: delegatecall controlled via `msg.data` in
fallback; selfdestruct via internal call (interprocedural). Device: same 10 findings on the emulator as on the host (11:46 run).

## ZPORT-005 — libFuzzer
Host 180 s ASan+UBSan: 262,176 execs, 0 crashes. Emulator 120 s: **604,454 execs (4,995/s), 5,487 new units, peak RSS 31 MB, 0 crashes**; repeat at 13:34: 540,357 execs, 0 crashes.

## ZPORT-006 — Rust engine (evmole 0.9.4)
Cross-compiled with rustup 1.95 + NDK linker (arm64 543 KB). Host and emulator: selectors P=R=1.0 (120/120),
argument types exact 114/120.

## ZPORT-009 — cargo-audit (ZIION "Audit") via rustsec — PASS on host and emulator
Engine rustsec 0.34.0 (commit e3cf3703 = cargo-audit v0.23.0), network feature disabled; advisory-db 4ef2df8e
(1,509 advisories). Reference: official cargo-audit 0.23.0 binary, `--no-fetch`. 13 lockfiles (9 real Web3 projects:
Foundry, Anchor, Agave/Solana, reth, near-cli-rs, evmole; 4 synthetic): **13/13 identical** vulnerability and
unmaintained/unsound/notice warning sets on host and on the x86_64 API 36 emulator CLI (`reports/zport/audit-*.json`);
malformed lockfile rejected by both. Real-world counts: foundry nightly-2023 56, agave v2.2.0 52, solana v1.14.29 47,
anchor v0.31.1 47, reth v1.0.0 45, foundry v1.9.0 8. Workbench "Rust audit" module (JNI, bundled DB extracted on first
use): sample → the same 6 advisories as the reference, 2.7 s including first DB extraction (`audit-app-emu-x86_64.json`).
Excluded by design: yanked-crate warnings (need the crates.io index). Sizes: zaudit arm64 CLI 1.19 MB, JNI 1.48 MB;
Workbench APK 6.9 → 11.0 MB (budget 12 MB).

## Workbench 0.2.0 — evmole in-app (ZPORT-006 follow-up) — PASS on emulator (16:33)
evmole 0.9.4 and the rustsec engine now share one JNI library (libzrust_jni.so, arm64 1.58 MB). Workbench in-app
self-test 852/852 incl. new evmole suite 12/12 (selector sets exact; argument types exact 114/120, same as the CLI
on host and emulator). Full regression on the same boot: native gates PASS, zaudit 13/13, fuzzing 635,839 execs /
0 crashes, EVM Toolkit self-test 840/840, Solidity PASS, Rust audit sample = reference (2.5 s). Workbench APK 11.2 MB.
Release: `releases/workbench-0.2.0/` (APK not committed; hash in SHA256SUMS).

## ZPORT-007 / 008
Host vs emulator outputs identical on every suite above. Performance budget partially measured (cold start, APK
size); Workbench memory/compile timing and phone battery/thermal not yet measured.

## Pipeline (`reports/pipeline-status.json`)
Re-evaluated 2026-11-15 (`python3 -I scripts/pipeline.py`; the existing ports are unchanged from the 2026-11-14 16:38 run):
foundry-cast-subset-0.1.0 **RELEASE_VALIDATED** (emulator only) → `releases/evm-toolkit-0.1.0/` (APK sha256
3219008458a7ccdce69dd4ce1f807e7c4369e1ccf590c3bfe13f458536b535fc); solc-soljson-0.8.28, slither-ast-subset-0.2.0 and
cargo-audit-rustsec-0.34.0 **APK_INTEGRATED** (ANDROID_TESTED passes on the 16:33 Workbench 0.2.0 emulator run; the
built APK is byte-identical to `releases/workbench-0.2.0/`, sha256 72e2c288…fe80a, so no fresh device run was needed).
zelf-native-inspector-0.1.0 **HOST_TESTED** (added 2026-11-15; its port.json does not declare CROSS_COMPILED yet, so the pipeline skips that stage, which is pending). None of the three Workbench ports has RELEASE_VALIDATED checks in its port.json yet, and releasing Workbench waits on the GPL-3.0
soljson licence decision.

## ZPORT-010 — Native Binary Inspector (zelf) — HOST gate PASS (host only)
Rust engine `engines/native/zelf` (object 0.37.3, Capstone 0.14 `full`, rustc-demangle 0.1.28; Android loader rules
ported from ANRF elfscan v3.2; Solana sBPF facts). Criteria were committed before the gated run
(`harnesses/zport/check_elf.py`, `ports/zelf-native-inspector-0.1.0/port.json`, `experiments/ZPORT-010/README.md`).
Fixes made on top of the found WIP before the gated run: Capstone `full` feature (diet mode gave empty mnemonics;
baseline 0/444), F-8 phdr-overrun check on the raw e_phnum (PN_XNUM), harness p_type enum merge, x86 Intel syntax.
- Gated run 1: **FAIL** on 2 sBPF disassembly rows (`reports/zport/elf-host-x86_64-run1.json`). Causes were a harness
  slot-parsing bug, zelf decoding past the end of .text, and unchecked address arithmetic on a wrapping PT_LOAD.
  All three were fixed, plus gate amendment 1: `program_headers_overflow.so` must give a structured error.
- Gated run 2 (`reports/zport/elf-host-x86_64.json`, `ELF GATES PASS`), 37 fixtures:
| Check | Result |
|---|---|
| Robustness (inspect ×2 + disasm per file, incl. 12 malformed) | 111/111 clean; malformed: 2 rejected (`huge-phnum`, `truncated-header`) + `not-elf.bin` rejected, 9 parsed with structured output |
| Structure vs pyelftools 0.33 (well-formed) | 25/25 |
| Android rules vs elfscan v3.2, minSdk 21 / 30 | 33/34 / 34/34; the miss is the documented `random-mutation-0` divergence (zelf keeps DT_GNU_HASH when `.dynstr` is out of bounds, like the loader) |
| Disassembly vs llvm-objdump 18 (arm64, arm/thumb, x86, x86-64) | 301/301 mnemonics, all addresses; no aliases needed |
| sBPF/eBPF instruction boundaries vs llvm-objdump | 139/139 (+ `program_headers_overflow` structured error as required) |
| Fuzz (cargo-fuzz, ASan on Rust + Capstone C, overflow checks, 480 s) | 138,251 execs in 481 s, 1,434 new units, peak RSS 500 MB, **0 crashes**, no sanitizer report (`reports/zport/fuzz-zelf-host.json`) |
Explained, not gated: malformed acceptance vs pyelftools 4/12. pyelftools rejects 6 files with bad section headers
that zelf parses (bionic never reads section headers), zelf rejects `huge-phnum` (F-8), and `random-mutation-5`
DT_NEEDED differs (an out-of-bounds `.dynamic` section, dropped by zelf and elfscan, streamed by pyelftools).
Not done (next pass): Android cross-compile, emulator/phone runs, Workbench module. Two SPL fixture binaries have no
recorded download source. Fixture binaries over ~100 KB are pinned by `fixtures/native/elf/MANIFEST.sha256` but not committed.

## Next actions
1. ZPORT-010: cross-compile zelf (aarch64/x86_64-linux-android), add CROSS_COMPILED/ANDROID_TESTED to its port.json, run `compare_elf.py --adb` on the emulator.
2. Phone (SM-A235F) run via the owner's device gate (Workbench + EVM Toolkit; cold start, compile timing, memory, thermal).
3. Owner decision on shipping GPL-3.0 soljson in Workbench before any Workbench release is published.
