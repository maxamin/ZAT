#!/bin/sh
# ZPORT-010 bounded host fuzzing of zelf: cargo-fuzz (nightly) with ASan on the Rust code and, via CFLAGS, on the
# bundled Capstone C sources, with debug assertions + overflow checks (-a). Seeds: the 37 ELF fixtures. One process, SECONDS of wall time (default 480 = 8 CPU-min).
# Writes reports/zport/fuzz-zelf-host.json and .log. Usage: scripts/fuzz-zelf-host.sh [SECONDS]
set -eu
T="${1:-480}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FZ="$ROOT/engines/native/zelf/fuzz"
CORPUS="$FZ/corpus/inspect_disasm"; ART="$FZ/artifacts/inspect_disasm"
mkdir -p "$CORPUS" "$ART"
find "$ROOT/fixtures/native/elf" -mindepth 2 -type f ! -name SHA256SUMS -exec cp -n {} "$CORPUS/" \;
cd "$FZ"
export PATH="$HOME/.cargo/bin:$PATH" CARGO_NET_OFFLINE=true
CFLAGS="-fsanitize=address -fno-omit-frame-pointer" CARGO_BUILD_JOBS=2 cargo +nightly-2026-11-06 fuzz build -O -a inspect_disasm
LOG="$ROOT/reports/zport/fuzz-zelf-host.log"
set +e
cargo +nightly-2026-11-06 fuzz run -O -a inspect_disasm "$CORPUS" -- -max_total_time="$T" -rss_limit_mb=1536 \
  -max_len=262144 -timeout=20 -print_final_stats=1 > "$LOG" 2>&1
RC=$?
set -e
python3 -I - "$LOG" "$ART" "$RC" "$T" <<'EOF'
import json, os, re, sys
log, art, rc, t = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
s = open(log, errors="replace").read()
execs = re.findall(r"stat::number_of_executed_units:\s*(\d+)", s)
peak = re.findall(r"stat::peak_rss_mb:\s*(\d+)", s)
newu = re.findall(r"stat::new_units_added:\s*(\d+)", s)
crashes = sorted(f for f in os.listdir(art) if f.startswith(("crash-", "leak-", "timeout-", "oom-")))
out = {"engine": "zelf 0.1.0", "fuzzer": "cargo-fuzz/libFuzzer, ASan (Rust + Capstone C)", "seconds": t, "exit": rc,
       "execs": int(execs[-1]) if execs else 0, "new_units": int(newu[-1]) if newu else 0,
       "peak_rss_mb": int(peak[-1]) if peak else None, "crashes": len(crashes) + (1 if rc not in (0,) and not crashes else 0),
       "artifacts": crashes, "sanitizer_report": "ERROR: AddressSanitizer" in s or "panicked" in s}
json.dump(out, open(os.path.join(os.path.dirname(log), "fuzz-zelf-host.json"), "w"), indent=1)
print(json.dumps(out))
EOF
