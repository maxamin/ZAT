#!/usr/bin/env python3
"""HOST_TESTED / ANDROID_TESTED gate for ZPORT-010 (zelf). Input: reports/zport/elf-<label>.json from compare_elf.py.
Criteria (fixed 2026-11-15 before the gated run; see experiments/ZPORT-010/README.md):
  G0 provenance : for host labels, the report's zelf_sha256 equals the current release binary.
  G1 robustness : 37 fixtures x {inspect 21, inspect 30, disasm entry} = 111/111 clean (exit 0, one JSON object, no panic).
  G2 structure  : all 25 well-formed fixtures agree with pyelftools on every compared field.
                  Malformed fixtures: reject or structured parse both pass G1; acceptance vs pyelftools is reported only.
  G3 rules      : every ELF64-LE row agrees with ANRF elfscan v3.2 at minSdk 21 and 30; where elfscan treats a file as
                  malformed/not ELF, zelf must reject it. Only the divergences listed in RULE_DIVERGENCES are allowed.
  G4 disasm     : non-BPF: every zelf instruction address is an llvm-objdump instruction address, and every mnemonic
                  difference is a pair listed in MNEMONIC_ALIASES. BPF/sBPF: every instruction boundary matches.
Usage: python3 -I harnesses/zport/check_elf.py reports/zport/elf-host-x86_64.json"""
import hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
RULE_DIVERGENCES = {
    # file: reason (intended; decided from the pre-gate baseline investigation)
    "malformed/random-mutation-0.so": "mutated .dynstr sh_size runs past EOF. elfscan then skips the whole .dynamic section; "
        "zelf (object crate) still reads the non-string tags, so DT_GNU_HASH is seen and gnu_hash_only_below_23 fires at minSdk 21. "
        "bionic reads DT_GNU_HASH through PT_DYNAMIC regardless of section headers, so zelf's finding matches the loader.",
}
MNEMONIC_ALIASES = {
    # (zelf/capstone, llvm-objdump): reason — every entry must say why the two spellings denote the same instruction
}
# Amendment 1 (2026-11-15, after gated run 1 failed; see experiments/ZPORT-010/README.md): fixtures whose entry the
# reference loader rejects get a structured disassembly error instead of an instruction comparison.
DISASM_EXPECTED_ERRORS = {
    "solana/program_headers_overflow.so": "sbpf 0.9.0 test ELF whose executable PT_LOAD vaddr+filesz wraps the 64-bit "
        "address space; sbpf rejects it (InvalidProgramHeader) and llvm-objdump 18 prints no instructions",
}
WELLFORMED, FIXTURES = 25, 37

def main(path):
    d = json.load(open(path))
    fails = []
    if d["label"].startswith("host"):
        cur = hashlib.sha256((ROOT / "engines/native/zelf/target/release/zelf").read_bytes()).hexdigest()
        if d.get("zelf_sha256") != cur: fails.append("G0 report not produced by the current release binary")
    rb = d["robustness"]
    if d["files"] != FIXTURES or rb["total"] != 3 * FIXTURES or rb["pass"] != rb["total"]:
        fails.append(f"G1 robustness {rb['pass']}/{rb['total']} (files {d['files']})")
    st = d["structure"]
    if st["wellformed_total"] != WELLFORMED or st["wellformed_agree"] != WELLFORMED:
        fails.append(f"G2 structure {st['wellformed_agree']}/{st['wellformed_total']}")
    for k in ("minSdk21", "minSdk30"):
        bad = [r["file"] for r in d["rules"][k]["rows"] if not r["agree"] and r["file"] not in RULE_DIVERGENCES]
        if bad: fails.append(f"G3 rules {k} unexplained: {bad}")
    unexplained, bpf_bad = [], []
    rows = {r["file"]: r for r in d["disasm"]["rows"]}
    for f in DISASM_EXPECTED_ERRORS:
        if f not in rows or not rows[f].get("zelf_error"): unexplained.append((f, "expected a structured disassembly error"))
    for r in d["disasm"]["rows"]:
        if r["file"] in DISASM_EXPECTED_ERRORS: continue
        if r.get("zelf_error"): unexplained.append((r["file"], r["zelf_error"])); continue
        if r["addr_match"] != r["instructions"]:
            (bpf_bad if r["mnemonic_match"] is None else unexplained).append((r["file"], "addresses", r["addr_match"], r["instructions"]))
        for addr, z, o in r.get("diffs", []):
            if (z, o) not in MNEMONIC_ALIASES: unexplained.append((r["file"], addr, z, o))
    if unexplained: fails.append(f"G4 disasm unexplained {len(unexplained)}: {unexplained[:8]}")
    if bpf_bad: fails.append(f"G4 BPF boundaries: {bpf_bad}")
    allowed = sorted({r["file"] for k in ("minSdk21", "minSdk30") for r in d["rules"][k]["rows"] if not r["agree"] and r["file"] in RULE_DIVERGENCES})
    summary = (f"robustness {rb['pass']}/{rb['total']}, structure {st['wellformed_agree']}/{st['wellformed_total']}, "
               + ", ".join(f"{k} {d['rules'][k]['agree']}/{d['rules'][k]['total']}" for k in ("minSdk21", "minSdk30"))
               + f" (documented divergences: {allowed}), mnemonics {d['disasm']['mnemonic_match']}/{d['disasm']['instructions']}, "
               f"BPF boundaries {d['disasm']['bpf_addr_match']}/{d['disasm']['bpf_instructions']}")
    print("ELF GATES", "PASS" if not fails else "FAIL", summary)
    for f in fails: print(" -", f)
    return 0 if not fails else 1

if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1]))
    except Exception as e:
        print("ELF GATES FAIL", type(e).__name__, e); sys.exit(1)
