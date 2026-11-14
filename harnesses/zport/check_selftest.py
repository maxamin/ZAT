#!/usr/bin/env python3
import json, sys
d = json.load(open(sys.argv[1]))
print("SELFTEST", "PASS" if d.get("all_pass") else "FAIL", [(s["name"], s["pass"], s["cases"]) for s in d["suites"]])
sys.exit(0 if d.get("all_pass") else 1)
