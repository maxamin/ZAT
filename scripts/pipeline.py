#!/usr/bin/env python3
"""Porting pipeline: runs each port's per-stage checks in order and records the furthest stage reached.
Stages: DISCOVERED → SOURCE_VERIFIED → LICENSE_CHECKED → DEPENDENCIES_RESOLVED → CROSS_COMPILED → HOST_TESTED →
ANDROID_TESTED → APK_INTEGRATED → RELEASE_VALIDATED. A failing stage stops the port and is recorded as FAILED@<stage>.
Stages a port does not declare are skipped (e.g. WASM ports have no CROSS_COMPILED step).
Usage: python3 -I scripts/pipeline.py [port-dir ...]"""
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
ORDER = ["SOURCE_VERIFIED", "LICENSE_CHECKED", "DEPENDENCIES_RESOLVED", "CROSS_COMPILED", "HOST_TESTED",
         "ANDROID_TESTED", "APK_INTEGRATED", "RELEASE_VALIDATED"]
results = {}
for pd in (sys.argv[1:] or sorted(str(p) for p in (ROOT / "ports").iterdir() if (p / "port.json").exists())):
    m = json.load(open(Path(pd) / "port.json"))
    reached, log = "DISCOVERED", []
    for st in ORDER:
        cmds = m["stages"].get(st)
        if cmds is None: continue
        ok = True
        for c in cmds:
            p = subprocess.run(c, shell=True, cwd=ROOT, capture_output=True, text=True, timeout=1800)
            log.append({"stage": st, "cmd": c, "rc": p.returncode, "tail": (p.stdout + p.stderr)[-300:]})
            if p.returncode: ok = False; break
        if not ok: reached = f"FAILED@{st} (last passed: {reached})"; break
        reached = st
    results[f"{m['port']}-{m['version']}"] = {"stage": reached, "log": log}
    print(f"{m['port']}-{m['version']}: {reached}")
out = ROOT / "reports/pipeline-status.json"
out.write_text(json.dumps({"when": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "ports": results}, indent=1) + "\n")
