# ZPORT-010 — Native Binary Inspector (zelf) — host gate
Strategy B/A: Rust engine `engines/native/zelf` (object 0.37.3, capstone 0.14 with the `full` feature, rustc-demangle
0.1.28) behind a JSON CLI (`zelf inspect [--min-sdk N] FILE...`, `zelf disasm FILE entry|SYMBOL|0xADDR [N]`).
Android loader rules are a port of ANRF `experiments/scanner/elfscan.py` v3.2 (same owner), used read-only as oracle.
This pass is host only; cross-compile, emulator and APK work are the next pass (`ports/zelf-native-inspector-0.1.0`).

## Criteria (fixed 2026-11-15 before the gated run; encoded in `harnesses/zport/check_elf.py`)
- G0: the report was produced by the current release binary (sha256 recorded by the harness).
- G1 robustness: 37 fixtures × {inspect minSdk 21, inspect minSdk 30, disasm entry}, one process each → 111/111
  exit 0 with exactly one JSON object, no panic, no timeout. For malformed files a clean reject or a structured
  parse passes; a crash, panic or hang fails. This mirrors libzevm's malformed-input convention (strict reject, never crash).
- G2 structure: the 25 well-formed fixtures agree with pyelftools 0.33 on machine, type, entry, (p_type, p_align) list,
  DT_NEEDED, DT_SONAME, DT_RUNPATH, undefined dynsym set, exported ⊆ defined. Malformed acceptance vs pyelftools
  is reported, not gated: pyelftools rejects bad section headers, which bionic never reads.
- G3 rules: identical rule sets vs elfscan v3.2 at minSdk 21 and 30 on every ELF64-LE fixture; where elfscan calls a
  file malformed or not ELF, zelf must reject it. Allowed divergences are listed in the gate with reasons (one,
  `random-mutation-0`, found in the pre-gate baseline).
- G4 disassembly vs NDK llvm-objdump 18 (first 32 instructions at the entry; x86 in Intel syntax on both sides):
  all addresses match and every mnemonic difference is a listed alias with a reason. BPF/sBPF: llvm prints
  pseudo-C, so only instruction boundaries (incl. 16-byte lddw) are compared, and all must match.
- Fuzz: `scripts/fuzz-zelf-host.sh` (cargo-fuzz, ASan on Rust and the Capstone C code, seeds = fixtures) ≥ 300 s,
  0 crashes / sanitizer reports.

## Gated run 1 (2026-11-15) — FAIL, and amendment 1
`reports/zport/elf-host-x86_64-run1.json`: robustness 111/111, structure 25/25, rules 33/34 + 34/34 (the one miss is
the documented `random-mutation-0` divergence), mnemonics 301/301, BPF boundaries 136/143 → **FAIL** on G4 BPF:
- `callx_unaligned.so` (0/4): harness bug: llvm-objdump numbers BPF slots as floor(addr/8), and this .text starts at
  0x121; the harness multiplied the slot by 8. Also an engine bug: zelf decoded a 4th instruction past the end of
  the 24-byte .text (it stopped at the segment end). Fixed: slot comparison in the harness; zelf stops at the end
  of the containing PROGBITS section.
- `program_headers_overflow.so` (0/3): sbpf test ELF whose executable PT_LOAD wraps the 64-bit address space (sbpf
  rejects it); llvm-objdump prints nothing, and zelf decoded wrapped addresses using unchecked `u64` adds (an
  overflow panic with debug assertions). Fixed: checked mapping arithmetic, so zelf returns a structured error.
- Amendment 1 to the gate (criteria change after a failed run, made explicit here): `DISASM_EXPECTED_ERRORS` in
  check_elf.py requires that structured error for `program_headers_overflow.so` instead of an instruction comparison.
  No other criterion changed.

## Intended divergences from elfscan v3.2
- F-8 (phdr table past EOF) is checked on the raw e_phnum before the `object` crate resolves PN_XNUM (0xffff) via
  section 0; bionic does not support PN_XNUM, so `huge-phnum` is rejected like elfscan does. zelf also applies F-8 to
  ELF32 (elfscan evaluates ELF64 LE only).
- Files shorter than the 64-byte ELF64 header: elfscan reports them as non-ELF, zelf rejects with an error. Both mean
  "not loadable"; the harness counts it as agreement.
- An out-of-bounds `.dynstr` section: elfscan drops the whole `.dynamic` section, zelf keeps the non-string tags
  (`random-mutation-0` → extra `gnu_hash_only_below_23`). zelf matches the loader, which reads PT_DYNAMIC.

## Fixture provenance (`fixtures/native/elf/MANIFEST.sha256`, 37 files)
- `solana/` 13 sBPF test ELFs: byte-identical to anza-xyz/sbpf v0.9.0 `tests/elfs/` (commit 75d5bc80, Apache-2.0).
- `solana/spl_token_2022-5.0.2.so`, `solana/spl_account_compression-0.3.2.so`: Solana Program Library builds
  (Apache-2.0 upstream). **Download source not recorded**; hashes pinned in `solana/SHA256SUMS`. Re-derive before publishing.
- `android/zevm-*`, `libzevm_jni-arm64.so`, `libzrust_jni-arm64.so`, `zaudit-arm64`, `fuzz_zevm-arm64`: this repo's builds.
- `android/libc++_shared-*.so`: NDK 27.3.13750724 (Apache-2.0 with LLVM exception).
- `malformed/` (12): 10 corrupted copies of `android/libzevm_jni-arm64.so` plus `not-elf.bin` and `truncated-header.so`
  (the generator was not preserved; the hashes are the definition).
Only the small fixtures are committed (`solana/` test ELFs, `malformed/`, `zevm-*`, `libzevm_jni-arm64.so`); the larger
binaries (libc++ ×4, fuzz_zevm, zaudit, libzrust_jni, the two SPL programs) stay local and are pinned by the manifest.
