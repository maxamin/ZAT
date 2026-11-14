# Release roadmap (prioritised)

Ordering rule (from the brief): finish functional apps before opening new ports; group heavy shared dependencies
into common engines; each step must move one candidate to a verified decision or artifact.

| # | Item | Tools (ZIION-verified unless marked) | Engine / strategy | Gate to start |
|---|---|---|---|---|
| 1 | **EVM Toolkit 0.1** (done on host; device pending) | Foundry cast subset | libzevm, F+B | — |
| 2 | **Workbench 0.1**: Solidity compile + AST subset + bytecode | Remix/solc-select (soljson), Slither subset | D + F | ZPORT-003/004 host parity ✔ |
| 3 | **Done (ZPORT-009):** rustsec Cargo.lock audit in Workbench. Next: evmole JNI (args/mutability); bump Workbench to 0.2.0 and cut a release | cargo-audit ✔, evmole (extra) | B (Rust staticlib + C JNI shim) | — |
| 4 | Native Binary Inspector module: ELF/sBPF (Solana programs), rustc-demangle, Capstone ARM64/EVM | Rustfilt, Solana-cli subset, Capstone (extra) | B | reuse android-re-web3-lab ELF engine once its CLI is stable |
| 5 | WASM contract module: WABT objdump/validate/decompile | WABT | A/B (NDK CMake) | install SDK cmake package |
| 6 | Geth `evm` as a third EVM oracle + on-device bytecode runner | Geth | A (Go, GOOS=android) | — |
| 7 | Slither full detectors via embedded CPython 3.13 | Slither | C | APK budget ≤ 40 MB measured |
| 8 | Fuzzing module: on-device libFuzzer/Medusa over host-compiled artifacts | Fuzz/AFL.rs/Honggfuzz-rs, Medusa (extra) | A | ZPORT-005 device run |
| 9 | Companion (Strategy E) for HEVM/Echidna/Mythril/Halmos | HEVM, Echidna, Mythril | E | security design review (EGM) |
| 10 | Release artifacts: reproducible build check (two clean builds, identical APK hashes), licence decision | all | — | owner licence choice |

Explicitly not planned (see matrix for evidence): Docker-based tools, desktop GUIs (Ghidra GUI, Burp, ZAP,
VSCodium), sunset Truffle/Ganache, proprietary Soteria/ngrok, cloud/web/IoT metapackages (out of Web3 scope).
