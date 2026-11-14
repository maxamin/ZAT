# ZPort EVM Toolkit 0.1.0 (research build — not an official ZIION release)
- Package: research.ziionport.evmtoolkit · minSdk 26 / targetSdk 36 · ABIs arm64-v8a, x86_64 · no permissions
- Signed with the local Android **debug** key (not for distribution).
- Upstream reference: Foundry cast v1.9.0 (subset: calldata-decode, sig, keccak, disassemble) — clean-room C engine libzevm 0.1.0.
- Implemented: ABI v2 calldata/param decode (strict + lenient), selector/topic, Keccak-256, disassembly (through Osaka),
  dispatcher selectors, jump-target checks, CBOR metadata (solc version, IPFS CIDv0), EIP-1167 / EIP-7702 detection,
  JSON (zport-report/v1) + SARIF export, on-device self-test.
- Missing: RPC/chain access, signing, ABI encoding, EOF, fixed/ufixed, Vyper dispatchers.
- Validation: host (ASan/UBSan) and x86_64 API 36 emulator — all gates PASS, in-app self-test 840/840
  (reports/zport/results-emu-x86_64.json, selftest-emu-x86_64.json). Physical SM-A235F: NOT validated.
- Known limitation: cold start 2.8–3.5 s on a memory-starved shared emulator (budget 1.5 s) — re-measure on phone.
