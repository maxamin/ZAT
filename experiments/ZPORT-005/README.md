# ZPORT-005 — Native fuzzing viability (libFuzzer on Android)
Target: libzevm (all entry points) via `engines/fuzzing/zevm/fuzz_zevm.c`; output JSON is structurally checked.
Host: clang libFuzzer + ASan + UBSan. Android: NDK r27d libclang_rt.fuzzer, trapping UBSan (no ASan runtime on device).
Budget: host 180 s; device 120 s per ABI, `-rss_limit_mb=512`, max_len 8192, seeded from fixtures.
Success: harness runs on device, reports exec/s and coverage, no crash; any crash is triaged and fixed with a
regression fixture. Failure: harness cannot start (linker/permission) or device thermal/battery gate trips.
