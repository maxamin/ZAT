#!/usr/bin/env python3
"""ANDROID_TESTED gate for the Workbench Solidity ports: the device autorun report must exist, be a valid
zport-report/v1, have compiled without errors, and report the AST rules expected for VulnerableVault (host run)."""
import json, sys
EXPECTED = {"reentrancy-eth", "tx-origin", "controlled-delegatecall", "suicidal", "unchecked-lowlevel", "timestamp", "weak-prng", "low-level-calls"}
try:
    d = json.load(open(sys.argv[1]))
    res = d["result"]
    errs = [e for e in res.get("errors", []) if e.get("severity") == "error"]
    rules = {f["rule"] for f in res["ast_rules"]["findings"]}
    ok = d.get("schema") == "zport-report/v1" and not errs and rules == EXPECTED
    print("SOLIDITY", "PASS" if ok else "FAIL", sorted(rules), "errors", len(errs))
    sys.exit(0 if ok else 1)
except Exception as e:
    print("SOLIDITY FAIL", type(e).__name__, e); sys.exit(1)
