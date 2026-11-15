#!/usr/bin/env bash
# Device validation for ZPORT-001/002/003/004/005/006/007/008 on ONE authorized device/emulator.
# Touches only: /data/local/tmp/zport, packages research.ziionport.evmtoolkit + research.ziionport.workbench.
# Usage: scripts/device-validate.sh SERIAL LABEL [--keep|--workbench-only]
#  On a physical phone this must be run through the owner's device gate (see docs/BUILD-AND-TEST.md);
#  the script refuses physical devices unless ZPORT_ALLOW_PHYSICAL=1 is set.
set -euo pipefail
S=$1; L=$2; MODE=${3:-}
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
ADB="$HOME/Android/Sdk/platform-tools/adb -s $S"
OUT=reports/zport; mkdir -p "$OUT" "$OUT/screens"
R=/data/local/tmp/zport
log() { echo "[$(date +%T)] $*"; }
cleanup() {
  [[ "$MODE" == "--keep" ]] && return
  log "cleanup (apps + /data/local/tmp/zport; the emulator itself is never shut down here)"
  $ADB uninstall research.ziionport.evmtoolkit >/dev/null 2>&1 || true
  $ADB uninstall research.ziionport.workbench >/dev/null 2>&1 || true
  $ADB shell "rm -rf $R" >/dev/null 2>&1 || true
}

if [[ "$($ADB shell getprop ro.kernel.qemu 2>/dev/null | tr -d '\r')" != "1" && "${ZPORT_ALLOW_PHYSICAL:-0}" != "1" ]]; then
  echo "refusing: $S is not an emulator (set ZPORT_ALLOW_PHYSICAL=1 only via the owner's device gate)"; exit 2; fi
trap cleanup EXIT   # only armed after the emulator check
ABI=$($ADB shell getprop ro.product.cpu.abi | tr -d '\r')
API=$($ADB shell getprop ro.build.version.sdk | tr -d '\r')
MODEL=$($ADB shell getprop ro.product.model | tr -d '\r')
log "device $S abi=$ABI api=$API model=$MODEL"
case "$ABI" in arm64-v8a) RT=aarch64-linux-android;; x86_64) RT=x86_64-linux-android;; *) echo "unsupported abi $ABI"; exit 2;; esac

if [[ "$MODE" != "--workbench-only" ]]; then
# ---- native CLIs (ZPORT-001/002/005/006) ----
$ADB shell "mkdir -p $R"
$ADB push engines/evm/libzevm/build/$ABI/zevm $R/zevm >/dev/null
$ADB push engines/evm/evmole-cli/target/$RT/release/zport-evmole $R/zport-evmole >/dev/null
$ADB push engines/fuzzing/zevm/build/$ABI/fuzz_zevm $R/fuzz_zevm >/dev/null
$ADB shell "chmod 755 $R/zevm $R/zport-evmole $R/fuzz_zevm"
for f in zevm zport-evmole fuzz_zevm; do
  echo "$f $($ADB shell sha256sum $R/$f | awk '{print $1}') host=$(sha256sum engines/*/*/build/$ABI/$f engines/evm/evmole-cli/target/$RT/release/$f 2>/dev/null | awk '{print $1}' | head -1)"
done | tee "$OUT/device-binaries-$L.txt"
log "fixture suites via device CLI"
python3 -I harnesses/zport/run_fixtures.py --adb "$S" --remote $R/zevm --label "$L"
python3 -I harnesses/zport/check_gates.py "$OUT/results-$L.json" | tee "$OUT/gates-$L.txt"
python3 -I harnesses/zport/compare_evmole.py --adb "$S" --remote $R/zport-evmole --label "$L"
log "zaudit (cargo-audit engine) vs reference cargo-audit"
$ADB push engines/rust/zaudit/target/$RT/release/zaudit $R/zaudit >/dev/null && $ADB shell chmod 755 $R/zaudit
$ADB shell "mkdir -p $R/advisory-db"; $ADB push third_party/advisory-db/crates $R/advisory-db/ >/dev/null
python3 -I harnesses/zport/compare_audit.py --adb "$S" --remote $R/zaudit --db-remote $R/advisory-db --label "$L" || true

log "libFuzzer 120 s on device"
$ADB shell "mkdir -p $R/corpus $R/fuzzout"
$ADB push engines/fuzzing/zevm/corpus/. $R/corpus/ >/dev/null
$ADB shell "cd $R && ./fuzz_zevm -max_total_time=120 -rss_limit_mb=512 -max_len=8192 -print_final_stats=1 -artifact_prefix=fuzzout/ fuzzout corpus" > "$OUT/fuzz-$L.log" 2>&1 || true
tail -8 "$OUT/fuzz-$L.log"
$ADB shell "ls $R/fuzzout | grep -cE '^(crash|leak|timeout|oom)-'" > "$OUT/fuzz-$L.crashes" 2>/dev/null || echo 0 > "$OUT/fuzz-$L.crashes"

# ---- EVM Toolkit APK (ZPORT-001/002/007/008) ----
APK=android/standalone/evm-toolkit/build/outputs/apk/release/evm-toolkit-release.apk
P=research.ziionport.evmtoolkit
log "install $APK"
$ADB install -r "$APK" >/dev/null
$ADB shell "dumpsys package $P | grep -E 'versionName|requested permissions|granted=true' | head" > "$OUT/package-$L.txt" || true
for i in 1 2 3; do $ADB shell am force-stop $P; sleep 1; $ADB shell am start -W -n $P/.MainActivity | grep -E "TotalTime|WaitTime" ; done | tee "$OUT/coldstart-$L.txt"
$ADB exec-out screencap -p > "$OUT/screens/evm-toolkit-home-$L.png"
$ADB shell am force-stop $P
$ADB shell rm -f /sdcard/Android/data/$P/files/selftest.json || true
$ADB shell am start -n $P/.MainActivity --es module selftest --ez selftest true >/dev/null
for i in $(seq 1 60); do sleep 2; $ADB shell "test -f /sdcard/Android/data/$P/files/selftest.json" && break; done
sleep 1
$ADB shell cat /sdcard/Android/data/$P/files/selftest.json > "$OUT/selftest-$L.json"
python3 -I harnesses/zport/check_selftest.py "$OUT/selftest-$L.json" | tee -a "$OUT/gates-$L.txt"
$ADB exec-out screencap -p > "$OUT/screens/evm-toolkit-selftest-$L.png"
$ADB shell dumpsys meminfo $P | grep -E "TOTAL PSS|TOTAL:|Native Heap" | head -3 > "$OUT/meminfo-evm-$L.txt" || true

fi
# ---- Workbench APK (ZPORT-003/004/008) ----
WAPK=android/workbench/build/outputs/apk/release/workbench-release.apk
W=research.ziionport.workbench
log "install $WAPK"
$ADB install -r "$WAPK" >/dev/null
$ADB logcat -c || true
$ADB shell rm -f /sdcard/Android/data/$W/files/solidity-autorun.json || true
$ADB shell am force-stop $W
$ADB shell am start -W -n $W/.MainActivity --ez solidity_autorun true | grep -E "TotalTime" | tee "$OUT/coldstart-workbench-$L.txt"
PEAK=0
for i in $(seq 1 90); do
  sleep 2
  PSS=$($ADB shell dumpsys meminfo $W 2>/dev/null | awk '/TOTAL PSS:/{print $3; exit} /TOTAL:/{print $2; exit}' | tr -d '\r')
  [[ -n "$PSS" && "$PSS" -gt "$PEAK" ]] && PEAK=$PSS
  $ADB shell "test -f /sdcard/Android/data/$W/files/solidity-autorun.json" && break
done
sleep 1
echo "peak_pss_kb=$PEAK" > "$OUT/meminfo-workbench-$L.txt"
$ADB shell cat /sdcard/Android/data/$W/files/solidity-autorun.json > "$OUT/solidity-$L.json" || echo "solidity autorun produced no report"
$ADB logcat -d | grep -E "ZPortSolc|AndroidRuntime|FATAL|research.ziionport|chromium|lowmemorykiller|Killing|ANR in|webview" | tail -200 > "$OUT/solidity-logcat-$L.txt" || true
$ADB shell dumpsys activity exit-info $W 2>/dev/null | head -40 > "$OUT/solidity-exitinfo-$L.txt" || true
$ADB exec-out screencap -p > "$OUT/screens/workbench-solidity-$L.png"

# ---- Workbench Rust audit module (ZPORT-009) ----
$ADB shell am force-stop $W
$ADB shell rm -f /sdcard/Android/data/$W/files/audit-autorun.json || true
$ADB shell am start -n $W/.MainActivity --es module rustaudit --ez audit_autorun true >/dev/null
for i in $(seq 1 60); do sleep 2; $ADB shell "test -f /sdcard/Android/data/$W/files/audit-autorun.json" && break; done
$ADB shell cat /sdcard/Android/data/$W/files/audit-autorun.json > "$OUT/audit-app-$L.json" || echo "audit autorun produced no report"
$ADB exec-out screencap -p > "$OUT/screens/workbench-audit-$L.png"

# ---- Workbench self-test (adds the in-app evmole suite) ----
$ADB shell am force-stop $W
$ADB shell rm -f /sdcard/Android/data/$W/files/selftest.json || true
$ADB shell am start -n $W/.MainActivity --es module selftest --ez selftest true >/dev/null
for i in $(seq 1 60); do sleep 2; $ADB shell "test -f /sdcard/Android/data/$W/files/selftest.json" && break; done
sleep 1
$ADB shell cat /sdcard/Android/data/$W/files/selftest.json > "$OUT/selftest-workbench-$L.json" || echo "workbench selftest produced no report"
python3 -I harnesses/zport/check_selftest.py "$OUT/selftest-workbench-$L.json" | tee -a "$OUT/gates-$L.txt" || true

log "done: $OUT/*-$L.*"
