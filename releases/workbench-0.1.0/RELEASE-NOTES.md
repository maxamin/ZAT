# ZPort Workbench 0.1.0 (research build — not an official ZIION release)
- Package research.ziionport.workbench · minSdk 26 / target 36 · arm64-v8a, x86_64 · no permissions · debug-key signed.
- Modules: Solidity (soljson 0.8.28 WASM in a Web Worker inside a network-blocked WebView + 10-rule AST subset +
  libzevm bytecode analysis), Calldata, Bytecode, Sig/Keccak, Self-test, About. Shared zport-report/v1 + SARIF.
- Validated: x86_64 API 36 emulator (reports/zport/solidity-emu-x86_64.json). SM-A235F: NOT validated.
- Not equivalent to Slither: 10 narrow rules; held-out recall 12/14 vs Slither 0.11.6 (experiments/ZPORT-004).
- **Licensing:** contains soljson (ethereum/solidity, GPL-3.0, unmodified, sha256 72ef580a…e146 of the .js asset).
  Do not distribute beyond the owner's devices until the repository licence decision and GPL-3.0 compliance
  (licence text + corresponding source offer) are done. See LICENSE and docs/SECURITY-MODEL.md.
