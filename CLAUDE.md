# ziion-android-toolkit — instructions for Claude sessions

Research workstream porting ZIION's blockchain-security tooling to Android. Not an official ZIION release.

## Safety rules (inherited from ANRF CLAUDE.md; they do not expire)
- Only authorized targets: synthetic fixtures in fixtures/, the owner's devices, local emulators.
- Never root, flash, wipe, unlock or reconfigure the Galaxy A23 (SM-A235F). Phone runs only through the owner's
  device gate; `scripts/device-validate.sh` refuses physical devices unless ZPORT_ALLOW_PHYSICAL=1.
- No production keys, seed phrases, mainnet transactions, or RPC calls from the apps. Apps declare no permissions.
- Third-party source is reviewed before building; never run upstream install scripts (foundryup, curl|sh).
- Do not claim an EGM/Goldfish review ran unless the subagents actually ran (owner starts /egm:* skills).

## Shared machine
- Other Claude sessions work in sibling repos; check `ListAgents` and coordinate emulator/phone time with
  android-native-research-forge-* sessions. One emulator at a time (8 GB RAM); no emulator during big builds.
- Never write in ../android-re-web3-lab (owned by another session) or ../android-native-research-forge.
- Use the SDK adb (`~/Android/Sdk/platform-tools/adb`), rustup at `~/.cargo/bin`, NDK 27.3.13750724.

## Layout / entry points
- engines/evm/libzevm (C11 engine + CLI + JNI), engines/evm/evmole-cli (Rust), engines/solidity/{ast-rules,webview},
  engines/fuzzing/zevm (libFuzzer). android/ = Gradle root (zcore lib, standalone/evm-toolkit, workbench).
- Inventory: `python3 -I scripts/build_inventory.py [--refresh-versions]` (assessments in scripts/catalog_data.py).
- Gates: harnesses/zport/run_fixtures.py + check_gates.py; pipeline: scripts/pipeline.py; device: scripts/device-validate.sh.
- Report only artifact paths that exist; never present sample inputs as real findings.
