# ZPort Workbench 0.2.0 (research build — not an official ZIION release)
- Package research.ziionport.workbench (versionCode 2) · minSdk 26 / target 36 · arm64-v8a, x86_64 · no permissions · debug-key signed.
- New since 0.1.0:
  - **Rust audit** (ZIION "Audit" = cargo-audit): offline Cargo.lock audit with rustsec 0.34.0 (cargo-audit 0.23.0 engine)
    and a bundled RustSec advisory-db snapshot 4ef2df8e (CC0-1.0). Yanked-crate checks not performed (need crates.io).
  - **Infer ABI (evmole 0.9.4)** in Bytecode: selectors, argument types, state mutability (heuristic inference).
  - One Rust JNI library (libzrust_jni.so) for both; in-app self-test gains an evmole suite.
- Unchanged: Solidity (soljson 0.8.28 in a Web Worker + 10 AST rules), Calldata, Bytecode, Sig/Keccak (libzevm).
- Validated on the x86_64 API 36 emulator (2026-11-14 16:33): native gates PASS; zaudit 13/13 vs cargo-audit; app
  self-test 852/852 incl. evmole 12/12 (arguments exact 114/120, informational); Solidity PASS; Rust audit sample = reference.
  SM-A235F: NOT validated.
- **Licensing:** bundles soljson (GPL-3.0). Do not distribute beyond the owner's devices until the licence decision and
  GPL-3.0 compliance are done (see LICENSE, docs/SECURITY-MODEL.md). evmole MIT; rustsec Apache-2.0 OR MIT.
