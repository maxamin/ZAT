# Compatibility

| Artifact | ABIs | minSdk / target | Notes |
|---|---|---|---|
| ZPort EVM Toolkit APK | arm64-v8a, x86_64 | 26 / 36 | no permissions; ~344 KB release |
| ZPort Workbench APK | arm64-v8a, x86_64 | 26 / 36 | WebView (Chromium ≥ 57 WASM) required for the Solidity module |
| `zevm` CLI | aarch64/x86_64-linux-android26, PIE, bionic only (libc, libdl) | API 26+ | 16 KB page aligned |
| `zport-evmole` | aarch64/x86_64-linux-android26 (Rust 1.95, NDK linker) | API 26+ | |
| `fuzz_zevm` | aarch64/x86_64-linux-android26, libFuzzer + trapping UBSan | API 26+ | ASan not used on device |

Target device: Samsung SM-A235F (Galaxy A23, Android 13 / API 33, arm64, non-root). Reference emulator: x86_64
`medium_phone` AVD. Validation status per device: see RESEARCH-RESULTS.md (only runs that actually happened are listed).
