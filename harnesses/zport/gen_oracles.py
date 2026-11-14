#!/usr/bin/env python3
"""Generate secondary-oracle files on the HOST so Android runs can be compared offline.
  fixtures/evm/keccak.jsonl            eth_utils.keccak (pycryptodome) over boundary lengths
  fixtures/evm/abi/cast-oracle.jsonl   Foundry `cast calldata-decode --json` per valid fixture
  fixtures/evm/bytecode/cast-disasm.jsonl  Foundry `cast disassemble` per corpus row
"""
import json, random, subprocess, sys
from pathlib import Path
from eth_utils import keccak

ROOT = Path(__file__).resolve().parents[2]
CAST = str(ROOT / ".tools/foundry-v1.9.0/cast")

def run(args):
    p = subprocess.run([CAST] + args, capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout, p.stderr

def main():
    rng = random.Random(7)
    with open(ROOT / "fixtures/evm/keccak.jsonl", "w") as f:
        for n in list(range(0, 300)) + [1000, 4096, 65537]:
            d = bytes(rng.getrandbits(8) for _ in range(n))
            f.write(json.dumps({"len": n, "hex": "0x" + d.hex(), "keccak": "0x" + keccak(d).hex()}) + "\n")
    ver = run(["--version"])[1].splitlines()[0]
    with open(ROOT / "fixtures/evm/abi/valid.jsonl") as fi, open(ROOT / "fixtures/evm/abi/cast-oracle.jsonl", "w") as fo:
        for line in fi:
            r = json.loads(line)
            rc, out, err = run(["calldata-decode", "--json", r["sig"], r["calldata"]])
            try: data = json.loads(out)["data"] if rc == 0 else None
            except Exception: data = None
            fo.write(json.dumps({"id": r["id"], "rc": rc, "data": data, "stderr": err[-300:] if rc else ""}) + "\n")
    with open(ROOT / "fixtures/evm/bytecode/corpus.jsonl") as fi, open(ROOT / "fixtures/evm/bytecode/cast-disasm.jsonl", "w") as fo:
        for line in fi:
            r = json.loads(line)
            if r["hex"] in ("0x", ""):
                fo.write(json.dumps({"id": r["id"], "rc": 0, "insns": []}) + "\n"); continue
            rc, out, err = run(["disassemble", r["hex"]])
            insns = []
            for l in out.splitlines():
                if not l.strip(): continue
                pc, rest = l.split(":", 1)
                parts = rest.split()
                insns.append([int(pc, 16), parts[0], parts[1].lower() if len(parts) > 1 else None])
            fo.write(json.dumps({"id": r["id"], "rc": rc, "insns": insns, "stderr": err[-300:] if rc else ""}) + "\n")
    (ROOT / "fixtures/evm/ORACLES.json").write_text(json.dumps({
        "cast": ver, "cast_sha256_tarball": "8d17599b42e3139f1a9c171be3798c4ed8e743ae17b84cc3435e57bf2a51ae99",
        "eth_abi": "5.2.0", "keccak": "eth_utils 6.0.0 / pycryptodome"}, indent=2) + "\n")
    print("oracles written;", ver)

main()
