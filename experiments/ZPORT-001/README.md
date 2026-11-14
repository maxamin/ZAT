# ZPORT-001 — EVM ABI / calldata engine (libzevm, C11)
Upstream functionality reproduced: `cast calldata-decode`, `cast sig`, `cast keccak` (Foundry, VERIFIED-IN-ZIION).
Strategy F (clean subset reimplementation) packaged via B (JNI) and A (CLI).

Oracles (independent of libzevm): eth_abi 5.2.0 `decode(strict=True)` (fixture generation *and* expected values),
Foundry cast 1.9.0 `calldata-decode --json`, pycryptodome Keccak.

Success: (1) 100 % of valid fixtures decode to eth_abi's values; (2) accept/reject agrees with eth_abi strict on
100 % of malformed fixtures and accepted values match; (3) zero ASan/UBSan reports; (4) same results from the
arm64/x86_64 Android builds (CLI and in-APK self-test). Failure: any value mismatch on a valid fixture, or any
crash. Mismatches with cast are classified (representation vs semantic); semantic mismatches count as failure.
Fixtures: `fixtures/evm/abi/` (seed 20261114). Runner: `harnesses/zport/run_fixtures.py`.
