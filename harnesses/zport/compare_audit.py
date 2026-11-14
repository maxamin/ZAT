#!/usr/bin/env python3
"""ZPORT-009: zaudit (rustsec offline, host or Android) vs reference cargo-audit 0.23.0 (official binary).
Compared per lockfile: set of (advisory id, package, version) for vulnerabilities, and for each informational
warning kind except `yanked` (needs the crates.io index; host-state dependent, impossible offline).
  compare_audit.py --zaudit PATH --label host
  compare_audit.py --adb SERIAL --remote /data/local/tmp/zport/zaudit --db-remote /data/local/tmp/zport/advisory-db --label emu"""
import argparse, json, os, subprocess, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
LOCKS = sorted((ROOT / "fixtures/rust/lockfiles").glob("*.lock"))
DB = ROOT / "third_party/advisory-db"
CA = ROOT / ".tools/cargo-audit-0.23.0/cargo-audit"
ap = argparse.ArgumentParser(); ap.add_argument("--zaudit"); ap.add_argument("--adb"); ap.add_argument("--remote")
ap.add_argument("--db-remote"); ap.add_argument("--label", required=True); a = ap.parse_args()

def key_sets(rep):
    v = {(x["advisory"]["id"], x["package"]["name"], x["package"]["version"]) for x in rep["vulnerabilities"]["list"]}
    w = {k: {(x["advisory"]["id"] if x.get("advisory") else None, x["package"]["name"], x["package"]["version"]) for x in lst}
         for k, lst in rep.get("warnings", {}).items() if k != "yanked"}
    return v, w

ref = {}
for f in LOCKS:
    p = subprocess.run([str(CA), "audit", "--db", str(DB), "--no-fetch", "--file", str(f), "--json"], capture_output=True, text=True)
    try: ref[f.name] = json.loads(p.stdout)
    except json.JSONDecodeError: ref[f.name] = None   # reference rejected the file
t0 = time.monotonic()
if a.adb:
    rd = os.path.dirname(a.remote)
    subprocess.run(["adb", "-s", a.adb, "shell", f"mkdir -p {rd}/locks"], check=True)
    for f in LOCKS: subprocess.run(["adb", "-s", a.adb, "push", str(f), f"{rd}/locks/"], check=True, capture_output=True)
    p = subprocess.run(["adb", "-s", a.adb, "shell", f"{a.remote} {a.db_remote} " + " ".join(f"{rd}/locks/{f.name}" for f in LOCKS)],
                       capture_output=True, text=True)
else:
    p = subprocess.run([a.zaudit, str(DB)] + [str(f) for f in LOCKS], capture_output=True, text=True)
wall = time.monotonic() - t0
outs = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
assert len(outs) == len(LOCKS), (len(outs), p.stderr[-500:])
rows, agree = [], 0
for f, o in zip(LOCKS, outs):
    r = ref[f.name]
    if r is None:
        ok = not o["ok"]; rows.append({"lockfile": f.name, "reference": "rejected", "zaudit": "rejected" if not o["ok"] else "accepted", "agree": ok})
    elif not o["ok"]:
        ok = False; rows.append({"lockfile": f.name, "reference": "accepted", "zaudit_error": o["error"], "agree": False})
    else:
        rv, rw = key_sets(r); zv, zw = key_sets(o["report"])
        ok = rv == zv and rw == zw
        rows.append({"lockfile": f.name, "vulns_ref": len(rv), "vulns_zaudit": len(zv), "warnings_ref": {k: len(x) for k, x in rw.items()},
                     "warnings_zaudit": {k: len(x) for k, x in zw.items()}, "only_ref": sorted(map(list, rv - zv))[:10],
                     "only_zaudit": sorted(map(list, zv - rv))[:10], "agree": ok})
    agree += ok
rep = {"label": a.label, "reference": "cargo-audit 0.23.0 (official x86_64 binary, sha256 b7799353…fb59)", "engine": "zaudit 0.1.0 / rustsec 0.34.0",
       "advisory_db_commit": "4ef2df8e806a65e2f1ecc14f56f51249062b23d6", "lockfiles": len(LOCKS), "agree": agree,
       "wall_seconds": round(wall, 2), "stderr_tail": p.stderr[-600:], "rows": rows}
(ROOT / f"reports/zport/audit-{a.label}.json").write_text(json.dumps(rep, indent=1) + "\n")
print(json.dumps({k: v for k, v in rep.items() if k not in ("rows", "stderr_tail")}))
for r in rows:
    print(("OK  " if r["agree"] else "DIFF"), r["lockfile"], r.get("vulns_ref", r.get("reference")), r.get("vulns_zaudit", r.get("zaudit", r.get("zaudit_error"))))
