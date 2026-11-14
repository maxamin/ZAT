#!/usr/bin/env python3
"""Deterministic pass/fail gate over a run_fixtures.py report (ZPORT-001/002 success criteria)."""
import json, sys
r = json.load(open(sys.argv[1]))["suites"]
fails = []
def need(c, msg):
    if not c: fails.append(msg)
need(r["keccak"]["pass"] == r["keccak"]["cases"], "keccak")
need(r["abi-valid"]["pass"] == r["abi-valid"]["cases"], "abi-valid")
need(r["abi-malformed"]["mismatch_count"] == 0, "abi-malformed")
need(r["abi-cast"]["disagree_count"] == 0, "abi-cast semantic disagreement")
need(not r["disasm"]["instruction_boundary_mismatch_rows"] and r["disasm"]["classes"]["other"] == 0, "disasm")
need(r["selectors"]["precision"] == 1.0 and r["selectors"]["recall"] == 1.0, "selectors")
need(all(x["ok"] is not None for x in r["robustness"]["results"]), "robustness")
print("GATES", "PASS" if not fails else "FAIL " + ",".join(fails))
sys.exit(1 if fails else 0)
