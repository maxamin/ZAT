# Porting architecture

## Strategies (evaluated per tool, best first)
| Code | Strategy | Used by |
|---|---|---|
| A | Native Android executable (NDK clang / Rust `*-linux-android` / Go `GOOS=android`) | `zevm` CLI, `zport-evmole`, `fuzz_zevm` |
| B | Library core + JNI/FFI, UI in Kotlin | `libzevm_jni.so` in every APK |
| C | Embedded language runtime (CPython, Node, JVM-on-ART) | planned: Slither (ZPORT-004 full) |
| D | WebAssembly in the system WebView (V8) | soljson 0.8.28 + AST rules in the Workbench |
| E | Hybrid: APK + user-controlled companion (authenticated, explicit, no remote shell) | designed only; symbolic/fuzzing tools |
| F | Android-specific clean-room subset, validated against upstream fixtures | libzevm (cast subset), AST rules (Slither subset) |

## Layers
```
 APKs ─ android/standalone/evm-toolkit ─┐        ┌─ android/workbench (all modules)
                                        ▼        ▼
 zcore (Kotlin): HostActivity + ToolModule UI kit, SAF import/export, zport-report/v1, SARIF 2.1.0, SelfTest
        │ JNI                                   │ WebView (network blocked, JS bridge = ready/result/error only)
 libzevm (C11) ─ keccak, ABI decode, disasm,    soljson (upstream WASM) + engines/solidity/ast-rules (JS)
                 analyze                         │
 CLIs for parity on device: zevm, zport-evmole (Rust), fuzz_zevm (libFuzzer)
```
Separation required by the brief: analysis engines (C/Rust/JS) never touch files or UI; file handling is SAF in
`HostActivity`; report generation is `zcore/Report.kt`; execution mode is always shown (`LOCAL • native <abi>`).

## Common report schema `zport-report/v1`
`schema, generated_at, tool{app,app_version,module,engine,engine_version}, execution{mode,abi,android_api,device,duration_ms},
input{operation,source,size,sha256,params}, synthetic_input, result{raw engine JSON}, findings[{rule,level,message,pc?,file?,line?}], disclaimer`.
`synthetic_input=true` whenever the input came from a built-in sample and was not edited. SARIF export maps
findings to `byteOffset` (bytecode) or `startLine` (Solidity).

## Companion design (Strategy E, not yet implemented)
For HEVM/Echidna/Mythril/Halmos/full Slither: the APK pairs with a companion on the owner's Kali/Debian host over
mutually authenticated TLS (pairing QR with a one-time key), sends *job descriptions* naming one allow-listed tool
and fixture inputs (never shell strings), shows a REMOTE badge on every result, and the companion runs each job in
a bubblewrap sandbox without network. No unrestricted shell, no reverse connections.

## Pipeline
`scripts/pipeline.py` walks `ports/*/port.json`; each stage has deterministic shell checks; the first failing stage
is recorded as `FAILED@STAGE`; results in `reports/pipeline-status.json`. Blocked/hybrid tools are tracked in
`catalog/port-status.json` (generated from `scripts/catalog_data.py`).
