#!/usr/bin/env python3
"""ZPORT-010 parity: zelf (Rust, host or Android) vs independent references. Gate: harnesses/zport/check_elf.py.
  R. robustness : every fixture x {inspect minSdk21, inspect minSdk30, disasm entry}, one process each: exit 0,
                  exactly one JSON object with a boolean "ok", no panic text, no timeout.
  A. structure  : pyelftools 0.33 — header, program headers, dynamic tags, dynsym defined/undefined sets
  B. rules      : ANRF experiments/scanner/elfscan.py v3.2 (imported read-only) at minSdk 21 and 30
  C. disassembly: NDK llvm-objdump 18 — addresses + mnemonics of the first 32 instructions at the entry
                  (x86 in Intel syntax on both sides; BPF/sBPF: instruction boundaries only, llvm prints pseudo-C)
Malformed files: a clean reject ({"ok":false,"error":...}) or a structured parse passes robustness; acceptance
agreement with pyelftools is reported, not gated (pyelftools rejects bad section headers, which bionic ignores).
Run with -B so importing elfscan never writes bytecode into the ANRF repo:
  .venv/bin/python -I -B harnesses/zport/compare_elf.py --zelf engines/native/zelf/target/release/zelf --label host-x86_64
  .venv/bin/python -I -B harnesses/zport/compare_elf.py --adb SERIAL --remote /data/local/tmp/zport/zelf --label emu-x86_64"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path.home() / "WonderProjects/android-native-research-forge/experiments/scanner"))
import elfscan  # ANRF rules v3.2 (read-only reuse)
from elftools.elf.elffile import ELFFile
from elftools.elf.dynamic import DynamicSection
from elftools.elf.sections import SymbolTableSection
from elftools.elf import enums as E

OBJDUMP = str(Path.home() / "Android/Sdk/ndk/27.3.13750724/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-objdump")
ADB = str(Path.home() / "Android/Sdk/platform-tools/adb")
FILES = sorted(p for d in ("android", "solana", "malformed") for p in (ROOT / "fixtures/native/elf" / d).iterdir() if p.name != "SHA256SUMS")
NOT_PORTED = {"floor", "tls_mix", "wrong_class_or_machine"}
# pyelftools splits p_type names over per-architecture enums; merge them back into numbers.
PTYPE = {}
for enum in (E.ENUM_P_TYPE_BASE, E.ENUM_P_TYPE_ARM, E.ENUM_P_TYPE_AARCH64, E.ENUM_P_TYPE_MIPS, E.ENUM_P_TYPE_RISCV):
    PTYPE.update({k: v for k, v in enum.items() if isinstance(v, int)})
ap = argparse.ArgumentParser(); ap.add_argument("--zelf"); ap.add_argument("--adb"); ap.add_argument("--remote"); ap.add_argument("--label", required=True)
a = ap.parse_args()

def run_zelf(args_list):
    try:
        if a.adb:
            return subprocess.run([ADB, "-s", a.adb, "shell", " ".join([a.remote] + args_list) + "; echo __rc=$?"],
                                  capture_output=True, text=True, timeout=300)
        return subprocess.run([a.zelf] + args_list, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None

def remote(p):
    return f"{os.path.dirname(a.remote)}/elf/{p.parent.name}/{p.name}" if a.adb else str(p)

if a.adb:
    rd = os.path.dirname(a.remote)
    for d in ("android", "solana", "malformed"):
        subprocess.run([ADB, "-s", a.adb, "shell", f"mkdir -p {rd}/elf/{d}"], check=True)
        subprocess.run([ADB, "-s", a.adb, "push", str(ROOT / "fixtures/native/elf" / d) + "/.", f"{rd}/elf/{d}/"], check=True, capture_output=True)

def invoke(args_list):
    """One zelf process → (parsed JSON or None, robustness verdict dict)."""
    p = run_zelf(args_list)
    if p is None:
        return None, {"ok": False, "why": "timeout"}
    out, rc = p.stdout, p.returncode
    if a.adb:  # adb shell's own rc is unreliable; take the echoed one
        lines = out.splitlines()
        rcl = [l for l in lines if l.startswith("__rc=")]
        rc = int(rcl[-1][5:]) if rcl else -999
        out = "\n".join(l for l in lines if not l.startswith("__rc="))
    lines = [l for l in out.splitlines() if l.strip()]
    v = None
    try:
        v = json.loads(lines[0]) if len(lines) == 1 else None
    except json.JSONDecodeError:
        pass
    why = []
    if rc != 0: why.append(f"exit {rc}")
    if v is None or not isinstance(v.get("ok"), bool): why.append("not exactly one JSON object with boolean ok")
    if "panicked" in p.stderr or "RUST_BACKTRACE" in p.stderr: why.append("panic")
    return v, {"ok": not why, "why": "; ".join(why)}

rep = {"label": a.label, "files": len(FILES), "robustness": {}, "structure": {}, "rules": {}, "disasm": {}, "malformed": []}
if a.zelf:
    rep["zelf_sha256"] = hashlib.sha256(Path(a.zelf).read_bytes()).hexdigest()
z21, z30, zd, rob_rows = [], [], [], []
for f in FILES:
    r = {"file": f"{f.parent.name}/{f.name}"}
    for key, args_list, sink in (("inspect21", ["inspect", "--min-sdk", "21", remote(f)], z21),
                                 ("inspect30", ["inspect", "--min-sdk", "30", remote(f)], z30),
                                 ("disasm", ["disasm", remote(f), "entry", "32"], zd)):
        v, verdict = invoke(args_list)
        sink.append(v if v is not None else {"ok": False, "error": "no output"})
        r[key] = verdict
    rob_rows.append(r)
rob_ok = sum(r[k]["ok"] for r in rob_rows for k in ("inspect21", "inspect30", "disasm"))
rep["robustness"] = {"pass": rob_ok, "total": 3 * len(FILES), "rows": rob_rows}

# ---- A. structure vs pyelftools ----
def oracle_structure(path):
    try:
        with open(path, "rb") as fh:
            e = ELFFile(fh)
            h = e.header
            r = {"machine": E.ENUM_E_MACHINE.get(h["e_machine"], h["e_machine"]) if isinstance(h["e_machine"], str) else h["e_machine"],
                 "type": h["e_type"].replace("ET_", ""), "entry": h["e_entry"],
                 "phdrs": [(PTYPE.get(s["p_type"], s["p_type"]), s["p_align"]) for s in e.iter_segments()],
                 "needed": [], "soname": None, "runpath": None, "defined": set(), "undefined": set()}
            for s in e.iter_sections():
                if isinstance(s, DynamicSection) and s["sh_type"] == "SHT_DYNAMIC":
                    for t in s.iter_tags():
                        if t.entry.d_tag == "DT_NEEDED": r["needed"].append(t.needed)
                        elif t.entry.d_tag == "DT_SONAME": r["soname"] = t.soname
                        elif t.entry.d_tag == "DT_RUNPATH": r["runpath"] = t.runpath
                elif isinstance(s, SymbolTableSection) and s["sh_type"] == "SHT_DYNSYM":
                    for i, sym in enumerate(s.iter_symbols()):
                        if i == 0 or not sym.name: continue
                        (r["undefined"] if sym["st_shndx"] == "SHN_UNDEF" else r["defined"]).add(sym.name)
            return r
    except Exception as ex:
        return {"error": f"{type(ex).__name__}: {str(ex)[:120]}"}

st_rows = []
for f, z in zip(FILES, z21):
    name, group = f"{f.parent.name}/{f.name}", f.parent.name
    o = oracle_structure(f)
    if "error" in o or not z["ok"]:
        row = {"file": name, "group": group, "oracle": "rejected" if "error" in o else "accepted",
               "zelf": "rejected" if not z["ok"] else "accepted", "oracle_error": o.get("error"), "zelf_error": z.get("error")}
        row["agree"] = row["oracle"] == row["zelf"]
    else:
        zd_, zh = z["dynamic"], z["header"]
        zdef = {s["name"] for s in z["exported"]}
        # zelf lists exported = defined GLOBAL/WEAK; pyelftools gives all defined → compare as a subset.
        checks = {
            "machine": zh["machine"] == o["machine"], "type": zh["type"] == o["type"], "entry": zh["entry"] == o["entry"],
            "phdrs": [(p["type"], p["align"]) for p in z["program_headers"]] == o["phdrs"],
            "needed": zd_["needed"] == o["needed"], "soname": zd_["soname"] == o["soname"], "runpath": zd_["runpath"] == o["runpath"],
            "undefined": set(z["imports"]) == o["undefined"] if z["import_count"] <= 2000 else True,
            "exported_subset": zdef <= o["defined"],
        }
        row = {"file": name, "group": group, "oracle": "accepted", "zelf": "accepted",
               "agree": all(checks.values()), "failed": [k for k, v in checks.items() if not v]}
    st_rows.append(row)
wf = [r for r in st_rows if r["group"] != "malformed"]
rep["structure"] = {"wellformed_agree": sum(r["agree"] for r in wf), "wellformed_total": len(wf),
                    "malformed_agree": sum(r["agree"] for r in st_rows if r["group"] == "malformed"),
                    "malformed_total": len(st_rows) - len(wf), "rows": st_rows}
for f, z in zip(FILES, z21):
    if f.parent.name == "malformed":
        rep["malformed"].append({"file": f.name, "zelf": "rejected" if not z["ok"] else "parsed", "error": z.get("error")})

# ---- B. Android rules vs ANRF elfscan v3.2 ----
def oracle_rules(path, min_sdk):
    b = path.read_bytes()
    if len(b) < 20 or b[:4] != b"\x7fELF":
        return None
    if b[4] != 2 or b[5] != 1:
        return None  # not ELF64 LE → neither side evaluates rules
    machine = int.from_bytes(b[18:20], "little")
    abi = {183: "arm64-v8a", 62: "x86_64", 247: "bpf", 263: "sbpf"}.get(machine, "other")
    with tempfile.NamedTemporaryFile(suffix=".apk", delete=False) as t:
        with zipfile.ZipFile(t, "w") as zz: zz.writestr(f"lib/{abi}/{path.name}", b)
        tp = t.name
    try:
        res = elfscan.scan_apk(tp, min_sdk, ({}, set(), 21), prefix=f"lib/{abi}/", machine=machine)
    finally:
        os.unlink(tp)
    if res["errors"]:
        return {"malformed": res["errors"]}
    if res["non_elf"]:
        return {"malformed": ["not an ELF for elfscan (shorter than the 64-byte ELF64 header)"]}
    return sorted({f["rule"] for f in res["findings"] if f["rule"] not in NOT_PORTED})

for min_sdk, zz in ((21, z21), (30, z30)):
    rows = []
    for f, z in zip(FILES, zz):
        o = oracle_rules(f, min_sdk)
        if o is None:
            continue
        name = f"{f.parent.name}/{f.name}"
        if isinstance(o, dict):  # loader-refused → zelf must reject
            rows.append({"file": name, "anrf": "malformed", "anrf_reason": o["malformed"], "zelf": z.get("error", "parsed"), "agree": not z["ok"]})
        else:
            got = sorted({x["rule"] for x in z["android_rules"].get("findings", [])}) if z["ok"] else ["<rejected: %s>" % z["error"]]
            rows.append({"file": name, "anrf": o, "zelf": got, "agree": got == o})
    rep["rules"][f"minSdk{min_sdk}"] = {"agree": sum(r["agree"] for r in rows), "total": len(rows), "rows": rows}

# ---- C. disassembly vs llvm-objdump ----
TRIPLE = {183: "aarch64", 62: "x86_64", 40: "armv7", 3: "i386", 247: "bpfel", 263: "bpfel"}
BPF = (247, 263)
dis_rows, ins_total, ins_same, bpf_total, bpf_same = [], 0, 0, 0, 0
for f, z, d in zip(FILES, z21, zd):
    if not z["ok"] or f.parent.name == "malformed" or z["header"]["machine"] not in TRIPLE: continue
    name = f"{f.parent.name}/{f.name}"
    if not d.get("ok"):
        dis_rows.append({"file": name, "zelf_error": d.get("error")}); continue
    ins = d["instructions"]
    if not ins: continue
    mach = z["header"]["machine"]
    start, stop = ins[0]["addr"], ins[-1]["addr"] + len(ins[-1]["bytes"]) // 2
    args = [OBJDUMP, "-d", f"--start-address={start}", f"--stop-address={stop}", "--no-show-raw-insn", f"--triple={TRIPLE[mach]}"]
    if mach == 40 and d.get("thumb"): args[-1] = "--triple=thumbv7"
    if mach in (62, 3): args.append("--x86-asm-syntax=intel")
    od = subprocess.run(args + [str(f)], capture_output=True, text=True).stdout
    ref = {}
    for line in od.splitlines():
        s = line.strip()
        if ":" not in s or s.endswith(">:"): continue
        addr_s, rest = s.split(":", 1)
        try:
            # llvm-objdump numbers BPF instructions by 8-byte slot floor(addr / 8) (decimal; an unaligned .text
            # such as sbpf's callx_unaligned keeps the floor), everything else by hex address
            addr = int(addr_s, 10) if mach in BPF else int(addr_s, 16)
        except ValueError:
            continue
        ref[addr] = rest.split()[0].lower() if rest.split() else ""
    key = (lambda i: i["addr"] // 8) if mach in BPF else (lambda i: i["addr"])
    same_addr = sum(1 for i in ins if key(i) in ref)
    row = {"file": name, "machine": d["machine"], "instructions": len(ins), "addr_match": same_addr, "reference_instructions": len(ref)}
    if mach in BPF:
        bpf_total += len(ins); bpf_same += same_addr
        row["mnemonic_match"] = None
        row["addr_diff"] = [hex(i["addr"]) for i in ins if key(i) not in ref][:6]
    else:
        pairs = [[hex(i["addr"]), i["mnemonic"].lower(), ref.get(i["addr"])] for i in ins]
        same_mn = sum(1 for p in pairs if p[1] == p[2])
        ins_total += len(ins); ins_same += same_mn
        row["mnemonic_match"] = same_mn
        row["diffs"] = [p for p in pairs if p[1] != p[2]]
    dis_rows.append(row)
rep["disasm"] = {"instructions": ins_total, "mnemonic_match": ins_same, "bpf_instructions": bpf_total,
                 "bpf_addr_match": bpf_same, "rows": dis_rows}

(ROOT / f"reports/zport/elf-{a.label}.json").write_text(json.dumps(rep, indent=1, default=list) + "\n")
s = rep["structure"]
print(json.dumps({"label": a.label, "files": len(FILES), "robustness": f"{rob_ok}/{3 * len(FILES)}",
                  "structure_wellformed": f"{s['wellformed_agree']}/{s['wellformed_total']}",
                  "structure_malformed_acceptance": f"{s['malformed_agree']}/{s['malformed_total']}",
                  **{k: f"{v['agree']}/{v['total']}" for k, v in rep["rules"].items()},
                  "disasm_mnemonics": f"{ins_same}/{ins_total}", "bpf_boundaries": f"{bpf_same}/{bpf_total}"}))
for r in rob_rows:
    for k in ("inspect21", "inspect30", "disasm"):
        if not r[k]["ok"]: print("ROBUSTNESS FAIL", r["file"], k, r[k]["why"])
for r in st_rows:
    if not r["agree"]: print("STRUCT DIFF", r)
for k, v in rep["rules"].items():
    for r in v["rows"]:
        if not r["agree"]: print("RULE DIFF", k, r)
for r in dis_rows:
    if r.get("zelf_error") or r["addr_match"] != r["instructions"] or r.get("diffs"):
        print("DISASM", r["file"], r.get("machine"), r.get("zelf_error", ""), f"addr {r.get('addr_match')}/{r.get('instructions')}",
              "mn", r.get("mnemonic_match"), (r.get("diffs") or r.get("addr_diff") or [])[:4])
