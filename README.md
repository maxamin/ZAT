# ziion-android-toolkit

Research workstream: how much of **ZIION** (a BSD-3 blockchain-security VM, <https://www.ziion.org>) can run
*genuinely on-device* on Android — native ARM64 code, Rust, JNI and embedded WASM, not thin clients.
**Not an official ZIION release and not endorsed by the ZIION project.** Package namespace `research.ziionport.*`.

## Where things stand
| Output | Location |
|---|---|
| Verified ZIION inventory (145 entries from docs 23.2) + 18 external candidates | `docs/ZIION-TOOL-INVENTORY.md`, `manifests/ziion-tools.json`, `catalog/*.json` |
| Portability matrix (status, evidence, next action for every entry) | `docs/ZIION-ANDROID-PORTABILITY-MATRIX.md` |
| Native EVM engine (C11): ABI/calldata decode, Keccak, disassembler, analyzer | `engines/evm/libzevm` |
| Rust engines cross-compiled for Android: evmole 0.9.4, cargo-audit engine (rustsec 0.34.0) | `engines/evm/evmole-cli`, `engines/rust/zaudit` |
| On-device Solidity: soljson WASM + 10-rule AST subset | `engines/solidity/` |
| libFuzzer harness (host + Android) | `engines/fuzzing/zevm` |
| APKs: ZPort EVM Toolkit (standalone), ZPort Workbench (unified) | `android/` |
| Experiments ZPORT-001…009 + results | `experiments/`, `reports/zport/`, `docs/RESEARCH-RESULTS.md` |
| Porting pipeline + port manifests | `scripts/pipeline.py`, `ports/*/port.json` |

Start with `docs/RESEARCH-RESULTS.md`, then `docs/BUILD-AND-TEST.md`. Session rules: `CLAUDE.md`.
