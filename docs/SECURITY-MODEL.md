# Security model

## App sandbox posture
- No `<uses-permission>` in any APK (verified with `aapt2 dump badging`); no INTERNET → no RPC, telemetry or downloads.
- Files only through the Storage Access Framework picker the user operates; import capped at 16 MiB.
- `android:allowBackup="false"`; native libs stored uncompressed and 16 KB aligned.
- WebView (Workbench only): loads `file:///android_asset/solc/runner.html`; `blockNetworkLoads=true`,
  file/content access off, universal file-URL access off; the JS bridge exposes only `ready/result/error`
  callbacks (strings in, nothing callable from JS that touches files or the device).
- Imported content is data: no file or contract can trigger host commands; there is no companion yet.

## Engine hardening
- libzevm: every read bounds-checked; nesting ≤ 32; ≤ 2^20 decoded values; inputs ≤ 16 MiB; offsets/lengths must fit
  in 64 bits and in the buffer; built with `-Wall -Wextra -Werror`, stack protector, FORTIFY, full RELRO, BIND_NOW.
- Tested under ASan+UBSan on all fixtures and 262 k host libFuzzer executions (ZPORT-005), plus device fuzzing.

## Research ethics / data
- All contracts, keys and transactions in fixtures/ are synthetic; intentionally vulnerable contracts are marked
  "never deploy". No seed phrases or private keys are ever requested by the apps.
- Package namespace `research.ziionport.*`; apps state they are not official ZIION releases.

## Licensing (must be resolved before any distribution beyond the owner's devices)
- soljson (GPL-3.0) ships inside the Workbench APK: distributing that APK requires GPL-3.0 compliance for that
  component (licence text + source offer). Original repo code has no licence yet (see LICENSE).
- AGPL-3.0 tools (Slither, Echidna, Manticore, polygon-cli) are only used as host oracles; bundling any of them
  (C strategy) would require AGPL compliance for the APK.
- Semgrep Registry rules are under the Semgrep Rules License — do not bundle without review.
- Proprietary: Soteria, Burp Suite, ngrok v2+ → LICENSE_BLOCKED.
