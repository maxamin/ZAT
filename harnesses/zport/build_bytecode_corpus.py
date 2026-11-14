#!/usr/bin/env python3
"""ZPORT-002 corpus builder: compiled fixtures (forge/solc artifacts) + synthetic edge cases.
Ground truth for selectors = solc's methodIdentifiers in the forge artifact."""
import json, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CDIR = ROOT / "fixtures/evm/contracts"
OUT = ROOT / "fixtures/evm/bytecode/corpus.jsonl"

def main():
    rows = []
    for out in sorted(CDIR.glob("out-*")):
        variant = out.name[4:]
        for art in sorted(out.glob("*.sol/*.json")):
            j = json.loads(art.read_text())
            name = art.stem
            mids = j.get("methodIdentifiers", {})
            meta = j.get("metadata", {})
            solc = (meta.get("compiler") or {}).get("version") if isinstance(meta, dict) else None
            for kind, key in (("runtime", "deployedBytecode"), ("creation", "bytecode")):
                hexs = j[key]["object"]
                if hexs in ("0x", ""): continue
                rows.append({"id": f"{variant}/{name}/{kind}", "kind": kind, "source": "solc", "variant": variant,
                             "solc": solc, "hex": hexs,
                             "selectors": sorted("0x" + v for v in mids.values()) if kind == "runtime" else None})
    rng = random.Random(1114)
    synth = {
        "all-opcodes-ascending": bytes(range(256)),
        "truncated-push32": bytes([0x60, 0x01, 0x7f]) + b"\xaa" * 5,
        "truncated-push1-at-end": bytes([0x5b, 0x60]),
        "jumpdest-inside-push": bytes([0x61, 0x5b, 0x5b, 0x5b, 0x60, 0x02, 0x56]),
        "push0-clz-tstore": bytes([0x5f, 0x1e, 0x5f, 0x5d, 0x5f, 0x5c, 0x5e, 0x00]),
        "eip1167": bytes.fromhex("363d3d373d3d3d363d73" + "be" * 20 + "5af43d82803e903d91602b57fd5bf3"),
        "eip7702-designator": bytes.fromhex("ef0100" + "11" * 20),
        "empty": b"",
        "single-invalid": b"\xfe",
    }
    for i in range(40):
        synth[f"random-{i}"] = bytes(rng.getrandbits(8) for _ in range(rng.choice([1, 7, 33, 100, 513, 2048])))
    for k, v in synth.items():
        rows.append({"id": f"synthetic/{k}", "kind": "synthetic", "source": "seeded", "hex": "0x" + v.hex(), "selectors": None})
    OUT.write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"{len(rows)} corpus rows -> {OUT.relative_to(ROOT)}")

main()
