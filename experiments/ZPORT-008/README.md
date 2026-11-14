# ZPORT-008 — APK performance budget
Budgets fixed before device runs (SM-A235F / x86_64 emulator):
- EVM Toolkit release APK ≤ 2 MB; Workbench ≤ 12 MB.
- Cold start to first frame ≤ 1500 ms (`am start -W` TotalTime) on the emulator.
- Self-test (all suites, ~850 cases) ≤ 10 s; analyze of a 24 KB runtime ≤ 200 ms.
- Workbench: soljson load + first compile of VulnerableVault ≤ 15 s; app PSS during compile ≤ 400 MB.
Measurements: `am start -W`, self-test JSON timings, `dumpsys meminfo <pkg>`; battery/thermal only on the phone.
