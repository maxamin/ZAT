#!/usr/bin/env python3
"""ZPORT-003 parity: soljson (WASM) vs native solc (forge artifacts), exact and metadata-stripped."""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
ZEVM = str(ROOT / "engines/evm/libzevm/build/host/zevm")
def strip(h):
    o = json.loads(subprocess.run([ZEVM, "analyze", h], capture_output=True, text=True).stdout)
    b = bytes.fromhex(h[2:] if h.startswith("0x") else h)
    md = (o.get("metadata") or {})
    return b[:md["offset"]] if md else b, (md.get("fields") or {})
res = {"cases": []}
for v, forge_dir in (("0.8.28", "out-0.8.28"), ("0.8.19", "out-0.8.19")):
    sj = json.load(open(Path(__file__).parent / f"out-{v}.json"))
    for src, cs in sj["contracts"].items():
        for name, c in cs.items():
            art = json.load(open(ROOT / f"fixtures/evm/contracts/{forge_dir}/{Path(src).name}/{name}.json"))
            for kind, key in (("runtime", "deployedBytecode"),):
                a = "0x" + c["evm"][key]["object"]; b = art[key]["object"]
                sa, ma = strip(a); sb, mb = strip(b)
                res["cases"].append({"solc": v, "contract": name, "kind": kind, "exact": a == b, "code_equal_without_metadata": sa == sb,
                    "metadata_solc": [ma.get("solc"), mb.get("solc")], "ipfs_differs": ma.get("ipfs") != mb.get("ipfs"),
                    "selectors_equal": sorted(c["evm"]["methodIdentifiers"].values()) == sorted(art["methodIdentifiers"].values())})
    res[f"timing_{v}"] = {k: sj[k] for k in ("load_ms", "compile_ms", "rss_mb", "version")}
print(json.dumps(res, indent=1))
