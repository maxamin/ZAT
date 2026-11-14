#!/usr/bin/env python3
"""ZPORT-004 parity: zport-ast-rules (JS, soljson AST) vs Slither 0.11.6 (host), per (detector, contract, function).
Only the 9 detectors the subset implements are compared; everything else Slither reports is listed as 'not covered'."""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "fixtures/evm/contracts/src")
SOLC = Path.home() / ".local/share/svm/0.8.28/solc-0.8.28"
SOLJSON = ROOT / ".tools/soljson/soljson-v0.8.28+commit.7893614a.js"
IMPL = ["tx-origin", "controlled-delegatecall", "suicidal", "unchecked-lowlevel", "unchecked-send", "reentrancy-eth", "reentrancy-benign",
        "timestamp", "weak-prng", "low-level-calls"]
def fn_name(sig): return sig.split("(")[0]
slither, not_cov = set(), {}
with tempfile.TemporaryDirectory() as td:
    for f in sorted(SRC.glob("*.sol")):
        shutil.copy(f, td)
        out = Path(td) / (f.stem + ".json")
        subprocess.run([str(ROOT / ".venv/bin/slither"), f.name, "--solc", str(SOLC), "--json", out.name],
                       cwd=td, capture_output=True, timeout=300)
        for r in json.load(open(out))["results"]["detectors"]:
            fns = [e for e in r["elements"] if e["type"] == "function"]
            for e in fns[:1]:
                key = (r["check"], e["type_specific_fields"]["parent"]["name"], fn_name(e["name"]))
                if r["check"] in IMPL: slither.add(key)
                else: not_cov.setdefault(r["check"], 0); not_cov[r["check"]] += 1
            if not fns and r["check"] not in IMPL: not_cov.setdefault(r["check"], 0); not_cov[r["check"]] += 1
z = json.loads(subprocess.run(["node", str(ROOT / "engines/solidity/ast-rules/run_host.js"), str(SOLJSON), "cancun",
                               *map(str, sorted(SRC.glob("*.sol")))], capture_output=True, text=True).stdout)
ours = {(f["rule"], f["contract"], f["function"]) for f in z["findings"]}
per = {}
for d in IMPL:
    s = {k for k in slither if k[0] == d}; o = {k for k in ours if k[0] == d}
    per[d] = {"slither": len(s), "zport": len(o), "tp": len(s & o), "missed": sorted(map(list, s - o)), "extra": sorted(map(list, o - s))}
tp = len(slither & ours)
rep = {"slither": "0.11.6", "solc": "0.8.28", "fixtures": [f.name for f in sorted(SRC.glob("*.sol"))], "implemented_detectors": IMPL,
       "tp": tp, "fp": len(ours - slither), "fn": len(slither - ours),
       "precision": round(tp / len(ours), 4) if ours else None, "recall": round(tp / len(slither), 4) if slither else None,
       "per_detector": per, "slither_detectors_not_covered": not_cov, "zport_timing_ms": {"compile": z["compile_ms"], "rules": z["rules_ms"]}}
(Path(__file__).parent / (sys.argv[2] if len(sys.argv) > 2 else "parity.json")).write_text(json.dumps(rep, indent=1) + "\n")
print(json.dumps({k: rep[k] for k in ("tp", "fp", "fn", "precision", "recall")}))
for d, v in per.items():
    if v["missed"] or v["extra"]: print(d, "missed", v["missed"], "extra", v["extra"])
print("not covered:", not_cov)
