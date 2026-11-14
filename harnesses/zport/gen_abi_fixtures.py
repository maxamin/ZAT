#!/usr/bin/env python3
"""ZPORT-001 fixture generator.

Generates deterministic (seeded) ABI calldata fixtures. Encoding AND the
expected decode come from eth_abi (independent reference implementation);
libzevm never participates in fixture generation.

Outputs (JSON lines):
  fixtures/evm/abi/valid.jsonl      sig, calldata, expected values
  fixtures/evm/abi/malformed.jsonl  sig, calldata, mutation, oracle_accepts
"""
import argparse, json, random, sys
from pathlib import Path
from eth_abi import encode, decode
from eth_abi.exceptions import DecodingError
from eth_utils import keccak

SIGS = [
    "transfer(address,uint256)",
    "approve(address,uint256)",
    "transferFrom(address,address,uint256)",
    "multicall(bytes[])",
    "swapExactTokensForTokens(uint256,uint256,address[],address,uint256)",
    "execute((address,uint256,bytes)[])",
    "permit(address,address,uint256,uint256,uint8,bytes32,bytes32)",
    "setApprovalForAll(address,bool)",
    "f(uint8,uint16,uint24,uint32,uint64,uint128,uint160,uint248)",
    "g(int8,int16,int32,int64,int128,int256,int40,int104)",
    "h(bytes1,bytes2,bytes4,bytes8,bytes16,bytes20,bytes31,bytes32)",
    "s(string,string[],bytes)",
    "nested(uint256[][],string[2][],(uint8,(bool,bytes)[])[])",
    "fixedArr(address[3],uint256[2][2],bool[1])",
    "dynInStatic((string,uint256)[2],bytes[3])",
    "emptyArgs()",
    "deep(((((uint256)))))",
    "mix(bool,int256,bytes,(address,string[],int8[2]),uint256[])",
]

def canon_types(sig):
    inner = sig[sig.index("("):]
    return inner

def split_types(t):
    """split top-level '(a,b,(c,d))' -> ['a','b','(c,d)']"""
    assert t[0] == "(" and t[-1] == ")"
    out, depth, cur = [], 0, ""
    for ch in t[1:-1]:
        if ch == "," and depth == 0:
            out.append(cur); cur = ""; continue
        depth += ch == "("; depth -= ch == ")"
        cur += ch
    if cur: out.append(cur)
    return out

def gen(rng, t, depth=0):
    if t.endswith("]"):
        base, n = t[:t.rindex("[")], t[t.rindex("[")+1:-1]
        k = int(n) if n else rng.choice([0, 1, 2, 3, 5])
        return [gen(rng, base, depth+1) for _ in range(k)]
    if t.startswith("("):
        return tuple(gen(rng, x, depth+1) for x in split_types(t))
    if t == "address":
        return "0x" + bytes(rng.getrandbits(8) for _ in range(20)).hex()
    if t == "bool":
        return rng.random() < 0.5
    if t == "string":
        return rng.choice(["", "hello", "ünïcødé ✓ 🦊", "a" * 33, "\x00ctrl\n\"q\"", "x" * 64])
    if t == "bytes":
        return bytes(rng.getrandbits(8) for _ in range(rng.choice([0, 1, 31, 32, 33, 100])))
    if t.startswith("bytes"):
        return bytes(rng.getrandbits(8) for _ in range(int(t[5:])))
    if t.startswith("uint"):
        m = int(t[4:] or 256)
        return rng.choice([0, 1, (1 << m) - 1, rng.getrandbits(m)])
    if t.startswith("int"):
        m = int(t[3:] or 256)
        return rng.choice([0, -1, (1 << (m-1)) - 1, -(1 << (m-1)), rng.getrandbits(m-1) * rng.choice([1, -1])])
    raise ValueError(t)

def norm(v):
    if isinstance(v, bool): return v
    if isinstance(v, int): return str(v)
    if isinstance(v, (bytes, bytearray)): return "0x" + bytes(v).hex()
    if isinstance(v, str): return v.lower() if v.startswith("0x") and len(v) == 42 else v
    if isinstance(v, (list, tuple)): return [norm(x) for x in v]
    raise TypeError(type(v))

def oracle_decode(types, payload):
    try:
        return True, norm(list(decode(types, payload, strict=True)))
    except (DecodingError, Exception) as e:  # eth_abi raises several types
        return False, f"{type(e).__name__}: {e}"[:200]

def mutations(rng, payload):
    b = bytearray(payload)
    out = []
    if len(b) >= 1: out.append(("truncate-1", bytes(b[:-1])))
    if len(b) >= 32: out.append(("truncate-32", bytes(b[:-32])))
    if len(b) >= 32:
        w = rng.randrange(len(b) // 32) * 32
        m = bytearray(b); m[w] ^= 0x80; out.append((f"flip-high-bit-word{w//32}", bytes(m)))
        m = bytearray(b); m[w:w+32] = (2**255 + 7).to_bytes(32, "big"); out.append((f"huge-word{w//32}", bytes(m)))
        m = bytearray(b); m[w+31] ^= 0x01; out.append((f"flip-low-bit-word{w//32}", bytes(m)))
    out.append(("append-garbage", bytes(b) + b"\xff" * 7))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "fixtures/evm/abi"))
    ap.add_argument("--seed", type=int, default=20261114)
    ap.add_argument("--per-sig", type=int, default=12)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    nv = nm = 0
    with open(out / "valid.jsonl", "w") as fv, open(out / "malformed.jsonl", "w") as fm:
        for sig in SIGS:
            types = split_types(canon_types(sig)) if canon_types(sig) != "()" else []
            sel = keccak(text=sig)[:4]
            for i in range(a.per_sig):
                vals = [gen(rng, t) for t in types]
                payload = encode(types, vals)
                ok, exp = oracle_decode(types, payload)
                assert ok, (sig, exp)
                fv.write(json.dumps({"id": f"{sig}#{i}", "sig": sig, "selector": "0x"+sel.hex(),
                                     "calldata": "0x" + (sel + payload).hex(), "expected": exp}) + "\n"); nv += 1
                if i < 3:
                    for name, mp in mutations(rng, payload):
                        ok2, res = oracle_decode(types, mp)
                        fm.write(json.dumps({"id": f"{sig}#{i}:{name}", "sig": sig, "mutation": name,
                                             "calldata": "0x" + (sel + mp).hex(), "oracle_accepts": ok2,
                                             "oracle_result": res}) + "\n"); nm += 1
    meta = {"generator": "harnesses/zport/gen_abi_fixtures.py", "seed": a.seed, "oracle": "eth_abi 5.2.0 decode(strict=True)",
            "valid": nv, "malformed": nm, "signatures": SIGS}
    (out / "META.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta))

if __name__ == "__main__":
    main()
