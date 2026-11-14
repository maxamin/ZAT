#!/usr/bin/env python3
"""ZPORT-001/002 fixture runner: executes libzevm (host binary or Android device via
adb) in batch mode and compares against pre-generated oracle files. Stdlib only.

  run_fixtures.py --zevm engines/evm/libzevm/build/host/zevm --label host-x86_64
  run_fixtures.py --adb SERIAL --remote /data/local/tmp/zport/zevm --label emu-x86_64
"""
import argparse, json, os, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FX = ROOT / "fixtures/evm"

def jl(p): return [json.loads(l) for l in open(p) if l.strip()]

class Exec:
    def __init__(self, a):
        self.a = a
    def batch(self, lines):
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".tsv") as f:
            f.write("\n".join(lines) + "\n"); path = f.name
        t0 = time.monotonic()
        try:
            if self.a.adb:
                rdir = os.path.dirname(self.a.remote)
                subprocess.run(["adb", "-s", self.a.adb, "push", path, f"{rdir}/batch.tsv"], check=True, capture_output=True)
                p = subprocess.run(["adb", "-s", self.a.adb, "shell", f"{self.a.remote} batch {rdir}/batch.tsv"],
                                   capture_output=True, text=True, timeout=900)
            else:
                p = subprocess.run([self.a.zevm, "batch", path], capture_output=True, text=True, timeout=900)
        finally:
            os.unlink(path)
        dt = time.monotonic() - t0
        out = [l for l in p.stdout.splitlines() if l.strip()]
        if len(out) != len(lines):
            raise SystemExit(f"batch returned {len(out)} lines for {len(lines)} requests; rc={p.returncode} stderr={p.stderr[-500:]}")
        return [json.loads(l) for l in out], dt

def lower_addr(v):
    """semantic normal form: addresses lower-case, integers as decimal strings
    (cast emits small uints as JSON numbers, libzevm always as strings)."""
    if isinstance(v, list): return [lower_addr(x) for x in v]
    if isinstance(v, bool): return v
    if isinstance(v, int): return str(v)
    if isinstance(v, str) and v.startswith("0x") and len(v) == 42: return v.lower()
    return v

# Naming differences that are not semantic. revm (cast 1.9.0) still prints the
# pre-Merge name for 0x44 and already knows opcodes from not-yet-activated EIPs.
ALIASES = {("PREVRANDAO", "DIFFICULTY")}
FUTURE = {"SLOTNUM": "EIP-7843 (proposed, Amsterdam)", "DUPN": "EIP-8024 (proposed)", "SWAPN": "EIP-8024 (proposed)",
          "EXCHANGE": "EIP-8024 (proposed)"}

def suite_keccak(ex):
    rows = jl(FX / "keccak.jsonl")
    res, dt = ex.batch([f"keccak\t{r['hex']}" for r in rows])
    bad = [r["len"] for r, o in zip(rows, res) if o.get("hash") != r["keccak"]]
    return {"cases": len(rows), "pass": len(rows) - len(bad), "fail_ids": bad[:20], "seconds": round(dt, 3)}

def suite_abi_valid(ex):
    rows = jl(FX / "abi/valid.jsonl")
    res, dt = ex.batch([f"decode\t{r['sig']}\t{r['calldata']}" for r in rows])
    fails = []
    for r, o in zip(rows, res):
        if not o.get("ok") or o.get("values") != r["expected"] or o.get("selector") != r["selector"]:
            fails.append({"id": r["id"], "got": o if not o.get("ok") else "value mismatch"})
    return {"cases": len(rows), "pass": len(rows) - len(fails), "fails": fails[:20], "seconds": round(dt, 3)}

def suite_abi_cast(ex):
    rows = {r["id"]: r for r in jl(FX / "abi/valid.jsonl")}
    cast = jl(FX / "abi/cast-oracle.jsonl")
    ids = [c["id"] for c in cast]
    res, dt = ex.batch([f"decode\t{rows[i]['sig']}\t{rows[i]['calldata']}" for i in ids])
    agree, disagree, cast_failed = 0, [], []
    for c, o in zip(cast, res):
        if c["rc"] != 0 or c["data"] is None:
            cast_failed.append({"id": c["id"], "cast_error": c["stderr"].strip()[-160:], "zevm_ok": o.get("ok"),
                                "zevm_matches_eth_abi": o.get("values") == rows[c["id"]]["expected"]}); continue
        if lower_addr(c["data"]) == lower_addr(o.get("values")): agree += 1
        else: disagree.append({"id": c["id"], "cast": c["data"], "zevm": o.get("values")})
    return {"cases": len(cast), "agree": agree, "disagree": disagree[:10], "disagree_count": len(disagree),
            "cast_failed_count": len(cast_failed), "cast_failed": cast_failed[:12], "seconds": round(dt, 3)}

def suite_abi_malformed(ex):
    rows = jl(FX / "abi/malformed.jsonl")
    res, dt = ex.batch([f"decode\t{r['sig']}\t{r['calldata']}" for r in rows])
    agree, mism = 0, []
    for r, o in zip(rows, res):
        z = bool(o.get("ok"))
        if z == r["oracle_accepts"] and (not z or o.get("values") == r["oracle_result"]): agree += 1
        else: mism.append({"id": r["id"], "oracle_accepts": r["oracle_accepts"], "zevm_ok": z,
                           "oracle": r["oracle_result"] if not r["oracle_accepts"] else "values",
                           "zevm": o.get("error", "values")})
    acc = sum(r["oracle_accepts"] for r in rows)
    return {"cases": len(rows), "oracle_accepts": acc, "oracle_rejects": len(rows) - acc, "agree": agree,
            "mismatch_count": len(mism), "mismatches": mism[:25], "seconds": round(dt, 3)}

def suite_disasm(ex):
    corpus = jl(FX / "bytecode/corpus.jsonl")
    cast = {c["id"]: c for c in jl(FX / "bytecode/cast-disasm.jsonl")}
    res, dt = ex.batch([f"disasm\t{r['hex']}" for r in corpus])
    cls = {"exact": 0, "alias": 0, "future_opcode_unknown_to_zevm": 0, "truncated_push_rendering": 0, "other": 0}
    other = []; boundary_mismatch_rows = []
    for r, o in zip(corpus, res):
        z = o.get("instructions", [])
        c = cast[r["id"]]["insns"]
        if [i["pc"] for i in z] != [i[0] for i in c]: boundary_mismatch_rows.append(r["id"])
        for zi, ci in zip(z, c):
            zop = zi["op"]
            if zop.startswith("UNKNOWN_0x"): zop = "UNKNOWN(0x" + zop[10:].upper() + ")"
            zimm, cimm = zi.get("imm"), ci[2]
            if zi["pc"] != ci[0]: k = "other"
            elif zi.get("truncated"): k = "truncated_push_rendering" if (zop == ci[1] and cimm is None) else "other"
            elif zop == ci[1] and ((zimm is None and cimm is None) or (zimm and cimm and int(zimm, 16) == int(cimm, 16))): k = "exact"
            elif (zop, ci[1]) in ALIASES: k = "alias"
            elif zop.startswith("UNKNOWN(") and ci[1] in FUTURE: k = "future_opcode_unknown_to_zevm"
            else: k = "other"
            cls[k] += 1
            if k == "other" and len(other) < 25: other.append({"id": r["id"], "zevm": zi, "cast": ci})
    return {"rows": len(corpus), "instruction_boundary_mismatch_rows": boundary_mismatch_rows, "classes": cls,
            "other_diffs": other, "future_opcodes": FUTURE, "seconds": round(dt, 3)}

def suite_selectors(ex):
    corpus = [r for r in jl(FX / "bytecode/corpus.jsonl") if r["kind"] == "runtime"]
    res, dt = ex.batch([f"analyze\t{r['hex']}" for r in corpus])
    out = []; tp = fp = fn = 0; meta_ok = 0; meta_n = 0
    for r, o in zip(corpus, res):
        got = sorted(s["selector"] for s in o.get("selectors", []))
        truth = r["selectors"]
        t, g = set(truth), set(got)
        tp += len(t & g); fp += len(g - t); fn += len(t - g)
        md = (o.get("metadata") or {}).get("fields", {})
        meta_n += 1
        solc_ok = bool(r.get("solc")) and r["solc"].startswith(str(md.get("solc", "?")))
        meta_ok += solc_ok
        bad_targets = [s for s in o.get("selectors", []) if not s["target_valid"]]
        out.append({"id": r["id"], "truth": len(t), "found": len(g), "missed": sorted(t - g), "extra": sorted(g - t),
                    "metadata_solc": md.get("solc"), "artifact_solc": r.get("solc"), "solc_match": solc_ok,
                    "invalid_targets": len(bad_targets), "min_fork": o.get("min_fork"),
                    "invalid_static_jumps": o.get("invalid_static_jump_count")})
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec = tp / (tp + fn) if tp + fn else 1.0
    return {"contracts": len(corpus), "tp": tp, "fp": fp, "fn": fn, "precision": round(prec, 4), "recall": round(rec, 4),
            "metadata_solc_match": f"{meta_ok}/{meta_n}", "per_contract": out, "seconds": round(dt, 3)}

def suite_robustness(ex):
    """malformed inputs must yield ok:false JSON, never a crash/hang (exit status checked by batch line count)."""
    lines = ["decode\tf(uint256\t0x00", "decode\t(\t0x", "decode\tf(uint256[99999999999])\t0x00000000",
             "params\t(bytes)\t" + "00" * 31 + "20" + "ff" * 32, "params\t(uint256[])\t" + "00" * 31 + "20" + "00" * 24 + "ffffffffffffffff",
             "params\t(" + "(" * 40 + "uint8" + ")" * 40 + ")\t00", "decode\tf(fixed128x18)\t0x00",
             "params\t(string)\t" + "00" * 31 + "20" + "00" * 31 + "02" + "c328" + "00" * 30,
             "disasm\t7f", "analyze\t" + "00" * 2 + "ffff", "analyze\tzz", "params\t(()[])\t" + "00" * 31 + "20" + "00" * 29 + "0fffff"]
    res, dt = ex.batch(lines)
    return {"cases": len(lines), "results": [{"req": l[:60], "ok": o.get("ok"), "error": o.get("error")} for l, o in zip(lines, res)],
            "seconds": round(dt, 3)}

SUITES = {"keccak": suite_keccak, "abi-valid": suite_abi_valid, "abi-cast": suite_abi_cast, "abi-malformed": suite_abi_malformed,
          "disasm": suite_disasm, "selectors": suite_selectors, "robustness": suite_robustness}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zevm"); ap.add_argument("--adb"); ap.add_argument("--remote", default="/data/local/tmp/zport/zevm")
    ap.add_argument("--label", required=True); ap.add_argument("--suites", default=",".join(SUITES))
    ap.add_argument("--out", default=str(ROOT / "reports/zport"))
    a = ap.parse_args()
    if not (a.zevm or a.adb): ap.error("--zevm or --adb required")
    ex = Exec(a)
    rep = {"label": a.label, "when": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "target": a.adb or a.zevm, "suites": {}}
    for s in a.suites.split(","):
        rep["suites"][s] = SUITES[s](ex)
        print(s, json.dumps({k: v for k, v in rep["suites"][s].items() if not isinstance(v, list)}))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    p = Path(a.out) / f"results-{a.label}.json"
    p.write_text(json.dumps(rep, indent=1) + "\n")
    print("report:", p.relative_to(ROOT))

main()
