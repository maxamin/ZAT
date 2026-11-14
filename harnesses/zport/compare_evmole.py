#!/usr/bin/env python3
"""ZPORT-006/007: evmole (Rust, cross-compiled) vs libzevm (C) vs solc ground truth on the runtime corpus.
Selectors compared as sets; evmole argument inference compared with the canonical ABI signature.
  compare_evmole.py --evmole PATH --label host        |  --adb SERIAL --remote /data/local/tmp/zport/zport-evmole --label emu"""
import argparse, json, os, subprocess, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser(); ap.add_argument("--evmole"); ap.add_argument("--adb"); ap.add_argument("--remote"); ap.add_argument("--label", required=True)
a = ap.parse_args()
rows = [json.loads(l) for l in open(ROOT / "fixtures/evm/bytecode/corpus.jsonl")]
rt = [r for r in rows if r["kind"] == "runtime"]
with tempfile.NamedTemporaryFile("w", delete=False) as f:
    f.write("\n".join(r["hex"] for r in rt) + "\n"); p = f.name
if a.adb:
    rd = os.path.dirname(a.remote)
    subprocess.run(["adb", "-s", a.adb, "push", p, f"{rd}/evmole-in.txt"], check=True, capture_output=True)
    out = subprocess.run(["adb", "-s", a.adb, "shell", f"{a.remote} {rd}/evmole-in.txt"], capture_output=True, text=True).stdout
else:
    out = subprocess.run([a.evmole, p], capture_output=True, text=True).stdout
os.unlink(p)
ev = [json.loads(l) for l in out.splitlines() if l.strip()]
assert len(ev) == len(rt), (len(ev), len(rt))
# signature map from forge artifacts: selector -> canonical arg list
sigs = {}
for art in (ROOT / "fixtures/evm/contracts").glob("out-*/*.sol/*.json"):
    for s, sel in json.load(open(art)).get("methodIdentifiers", {}).items():
        sigs["0x" + sel] = s[s.index("("):]
res = []; tp = fp = fn = 0; args_ok = args_n = 0; ms = 0.0
for r, e in zip(rt, ev):
    got = {f["selector"] for f in e["functions"]}; truth = set(r["selectors"])
    tp += len(got & truth); fp += len(got - truth); fn += len(truth - got); ms += e["ms"]
    mism = []
    for f in e["functions"]:
        if f["selector"] in truth:
            args_n += 1
            if f["arguments"] == sigs.get(f["selector"]): args_ok += 1
            else: mism.append([f["selector"], f["arguments"], sigs.get(f["selector"])])
    res.append({"id": r["id"], "truth": len(truth), "found": len(got), "missed": sorted(truth - got), "extra": sorted(got - truth), "arg_mismatches": mism})
rep = {"label": a.label, "evmole": "0.9.4", "contracts": len(rt), "tp": tp, "fp": fp, "fn": fn,
       "precision": round(tp / (tp + fp), 4) if tp + fp else None, "recall": round(tp / (tp + fn), 4) if tp + fn else None,
       "arguments_exact": f"{args_ok}/{args_n}", "total_ms": round(ms, 2), "per_contract": res}
(ROOT / f"reports/zport/evmole-{a.label}.json").write_text(json.dumps(rep, indent=1) + "\n")
print(json.dumps({k: v for k, v in rep.items() if k != "per_contract"}))
