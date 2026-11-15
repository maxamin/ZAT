//! zelf — Native Binary Inspector engine (ZPORT-010).
//!
//! * ELF parsing: `object` crate (32/64-bit, both endiannesses), bounds-checked, never panics on bad input.
//! * Hardening facts (checksec-style): PIE, NX stack, RELRO, BIND_NOW, stack protector, FORTIFY, 16 KB alignment.
//! * Android loader-compatibility rules: a port of ANRF `experiments/scanner/elfscan.py` rules v3.2 (validated
//!   against real bionic linkers, API 22–36). Evaluated for ELF64 LE only, exactly like the reference; the
//!   symbol-"floor" rule (needs per-API platform stub tables) is not ported.
//! * Solana sBPF programs (EM_BPF / EM_SBPF): version per anza-xyz/sbpf 0.9.0 `Executable::load`, imported
//!   syscalls, entrypoint, function and instruction counts.
//! * Disassembly: Capstone (arm64, arm/thumb, x86/x86-64, eBPF) at the entry point, a symbol, or an address.
use object::elf;
use object::read::elf::{Dyn, FileHeader, ProgramHeader, Rel, Rela, SectionHeader, Sym};
use object::Endianness;
use serde_json::{json, Value};

pub const MAX_INPUT: usize = 256 * 1024 * 1024;
pub const MAX_LISTED_SYMBOLS: usize = 2000;
pub const MAX_DISASM: usize = 4000;

const EI_CLASS: usize = 4;
const DT_RELR: i64 = 36;
const DT_ANDROID_RELR: i64 = 0x6fffe000;
const DT_ANDROID_REL: i64 = 0x6000000f;
const DT_ANDROID_RELA: i64 = 0x60000011;
const SHT_ANDROID_REL: u32 = 0x60000001;
const SHT_ANDROID_RELA: u32 = 0x60000002;
const EM_SBPF: u16 = 263;
const DF_STATIC_TLS: u64 = 0x10;
const SYSTEM_PATH_PREFIXES: [&str; 6] = ["/system/", "/vendor/", "/apex/", "/odm/", "/product/", "/system_ext/"];
// aarch64 TLS_DTPMOD64/DTPREL64/TPREL64/TLSDESC; x86_64 DTPMOD64/DTPOFF64/TPOFF64/TLSDESC (same set as ANRF)
const TLS_RELOC_TYPES: [u32; 8] = [1028, 1029, 1030, 1031, 16, 17, 18, 36];

fn machine_name(m: u16) -> &'static str {
    match m {
        elf::EM_AARCH64 => "aarch64",
        elf::EM_ARM => "arm",
        elf::EM_X86_64 => "x86_64",
        elf::EM_386 => "x86",
        elf::EM_RISCV => "riscv",
        elf::EM_BPF => "bpf (Solana sBPF legacy machine)",
        EM_SBPF => "sbpf",
        elf::EM_MIPS => "mips",
        _ => "other",
    }
}

fn android_abi(m: u16, is64: bool) -> Option<&'static str> {
    match (m, is64) {
        (elf::EM_AARCH64, true) => Some("arm64-v8a"),
        (elf::EM_ARM, false) => Some("armeabi-v7a"),
        (elf::EM_X86_64, true) => Some("x86_64"),
        (elf::EM_386, false) => Some("x86"),
        (elf::EM_RISCV, true) => Some("riscv64"),
        _ => None,
    }
}

fn demangle(name: &str) -> Option<String> {
    let d = rustc_demangle::try_demangle(name).ok()?;
    Some(format!("{d:#}"))
}

struct Sym0 {
    name: String,
    value: u64,
    size: u64,
    typ: u8,
    bind: u8,
    defined: bool,
}

struct Facts {
    is64: bool,
    le: bool,
    e_type: u16,
    machine: u16,
    flags: u32,
    entry: u64,
    phdrs: Vec<(u32, u32, u64, u64, u64, u64, u64)>, // type, flags, offset, vaddr, filesz, memsz, align
    shdrs_ok: bool,
    sections: Vec<(String, u32, u64, u64, u64)>, // name, type, addr, offset, size
    needed: Vec<String>,
    soname: Option<String>,
    runpath: Option<String>,
    rpath: Option<String>,
    dflags: u64,
    dflags1: u64,
    textrel: bool,
    relr: bool,
    android_relr: bool,
    packed_rel: bool,
    init: bool,
    sysv_hash: bool,
    gnu_hash: bool,
    tls_relocs: u64,
    dynsyms: Vec<Sym0>,
    symtab_count: usize,
    symtab_funcs: Vec<Sym0>,
}

fn facts<E: FileHeader<Endian = Endianness>>(data: &[u8]) -> Result<Facts, String> {
    let h = E::parse(data).map_err(|e| format!("ELF header: {e}"))?;
    let endian = h.endian().map_err(|e| format!("ELF endianness: {e}"))?;
    // A program-header table running past EOF is malformed (bionic refuses it; ANRF v3.2 F-8). Checked on the raw
    // e_phnum, before `object` resolves PN_XNUM (0xffff) through section 0's sh_info: bionic has no PN_XNUM support
    // and rejects such a header, so resolving it would let a file the loader refuses be classified (ZPORT-010).
    // Applied to ELF32 too (the reference evaluates ELF64 LE only; bionic's check is class-independent).
    let phoff: u64 = h.e_phoff(endian).into();
    let phent = h.e_phentsize(endian) as u64;
    let phnum = h.e_phnum(endian) as u64;
    let want = if h.is_type_64() { 56 } else { 32 };
    if phent == want && phnum != 0 && phoff.checked_add(phnum * phent).is_none_or(|end| end > data.len() as u64) {
        return Err(format!("malformed: program header table overruns file (phoff={phoff} phnum={phnum} size={})", data.len()));
    }
    let phdrs = h.program_headers(endian, data).map_err(|e| format!("malformed: program headers: {e}"))?;
    let mut f = Facts {
        is64: h.is_type_64(),
        le: endian == Endianness::Little,
        e_type: h.e_type(endian),
        machine: h.e_machine(endian),
        flags: h.e_flags(endian),
        entry: h.e_entry(endian).into(),
        phdrs: phdrs
            .iter()
            .map(|p| (p.p_type(endian), p.p_flags(endian), p.p_offset(endian).into(), p.p_vaddr(endian).into(),
                      p.p_filesz(endian).into(), p.p_memsz(endian).into(), p.p_align(endian).into()))
            .collect(),
        shdrs_ok: false, sections: vec![], needed: vec![], soname: None, runpath: None, rpath: None,
        dflags: 0, dflags1: 0, textrel: false, relr: false, android_relr: false, packed_rel: false, init: false,
        sysv_hash: false, gnu_hash: false, tls_relocs: 0, dynsyms: vec![], symtab_count: 0, symtab_funcs: vec![],
    };
    let sections = match h.sections(endian, data) {
        Ok(s) if s.len() > 0 => s,
        _ => return Ok(f), // no / unusable section headers → "missing_section_headers"
    };
    f.shdrs_ok = true;
    let has_tls = f.phdrs.iter().any(|p| p.0 == elf::PT_TLS);
    for sh in sections.iter() {
        let name = sections.section_name(endian, sh).map(|n| String::from_utf8_lossy(n).into_owned()).unwrap_or_default();
        let t = sh.sh_type(endian);
        f.sections.push((name, t, sh.sh_addr(endian).into(), sh.sh_offset(endian).into(), sh.sh_size(endian).into()));
        if t == SHT_ANDROID_REL || t == SHT_ANDROID_RELA {
            f.packed_rel = true;
        }
        if t == elf::SHT_RELA && has_tls {
            if let Ok(Some((relas, _))) = sh.rela(endian, data) {
                f.tls_relocs += relas.iter().filter(|r| TLS_RELOC_TYPES.contains(&r.r_type(endian, false))).count() as u64;
            }
        }
        if t == elf::SHT_REL && has_tls {
            if let Ok(Some((rels, _))) = sh.rel(endian, data) {
                f.tls_relocs += rels.iter().filter(|r| TLS_RELOC_TYPES.contains(&r.r_type(endian))).count() as u64;
            }
        }
    }
    if let Ok(Some((dyns, link))) = sections.dynamic(endian, data) {
        let strings = sections.strings(endian, data, link).ok();
        let s = |d: &E::Dyn| -> Option<String> {
            strings.and_then(|st| d.string(endian, st).ok()).map(|b| String::from_utf8_lossy(b).into_owned())
        };
        for d in dyns {
            let tag: i64 = (d.d_tag(endian).into() as u64) as i64;
            let val: u64 = d.d_val(endian).into();
            match tag {
                0 => break,
                t if t == elf::DT_NEEDED as i64 => { if let Some(n) = s(d) { f.needed.push(n) } }
                t if t == elf::DT_SONAME as i64 => f.soname = s(d),
                t if t == elf::DT_RUNPATH as i64 => f.runpath = s(d),
                t if t == elf::DT_RPATH as i64 => f.rpath = s(d),
                t if t == elf::DT_TEXTREL as i64 => f.textrel = true,
                t if t == elf::DT_FLAGS as i64 => f.dflags = val,
                t if t == elf::DT_FLAGS_1 as i64 => f.dflags1 = val,
                t if t == elf::DT_HASH as i64 => f.sysv_hash = true,
                t if t == elf::DT_GNU_HASH as i64 => f.gnu_hash = true,
                t if t == elf::DT_INIT as i64 => f.init = true,
                DT_RELR => f.relr = true,
                DT_ANDROID_RELR => f.android_relr = true,
                DT_ANDROID_REL | DT_ANDROID_RELA => f.packed_rel = true,
                _ => {}
            }
        }
    }
    let read_syms = |kind: u32| -> Vec<Sym0> {
        let Ok(tab) = sections.symbols(endian, data, kind) else { return vec![] };
        tab.iter()
            .skip(1)
            .filter_map(|sym| {
                let name = tab.symbol_name(endian, sym).ok().map(|n| String::from_utf8_lossy(n).into_owned())?;
                if name.is_empty() { return None; }
                Some(Sym0 { name, value: sym.st_value(endian).into(), size: sym.st_size(endian).into(), typ: sym.st_type(),
                            bind: sym.st_bind(), defined: sym.st_shndx(endian) != elf::SHN_UNDEF })
            })
            .collect()
    };
    f.dynsyms = read_syms(elf::SHT_DYNSYM);
    let st = read_syms(elf::SHT_SYMTAB);
    f.symtab_count = st.len();
    f.symtab_funcs = st.into_iter().filter(|s| s.typ == elf::STT_FUNC && s.defined).collect();
    Ok(f)
}

fn parse(data: &[u8]) -> Result<Facts, String> {
    if data.len() > MAX_INPUT { return Err("input larger than 256 MiB".into()); }
    if data.len() < 16 || &data[..4] != b"\x7fELF" { return Err("not an ELF file".into()); }
    match data[EI_CLASS] {
        elf::ELFCLASS64 => facts::<elf::FileHeader64<Endianness>>(data),
        elf::ELFCLASS32 => facts::<elf::FileHeader32<Endianness>>(data),
        c => Err(format!("unknown ELF class {c}")),
    }
}

/// ANRF classify(): dyn_exec | static_exec | static_pie_exec | library
fn classify(f: &Facts) -> &'static str {
    if f.phdrs.iter().any(|p| p.0 == elf::PT_INTERP) { "dyn_exec" }
    else if f.e_type == elf::ET_EXEC { "static_exec" }
    else if f.dflags1 & elf::DF_1_PIE as u64 != 0 { "static_pie_exec" }
    else { "library" }
}

/// Port of ANRF elfscan.py v3.2 single-library rules (all except "floor" and cross-library "tls_mix").
fn android_rules(f: &Facts, min_sdk: u32) -> Value {
    if !(f.is64 && f.le) {
        return json!({"evaluated": false, "reason": "ANRF rules v3.2 cover ELF64 little-endian only"});
    }
    let base_api = 21u32;
    let floor_ref = min_sdk.max(base_api);
    let c = classify(f);
    let linker_loaded = c == "library" || c == "dyn_exec";
    let mut out: Vec<Value> = vec![];
    let loads: Vec<_> = f.phdrs.iter().filter(|p| p.0 == elf::PT_LOAD).collect();
    if loads.iter().any(|p| p.1 & elf::PF_W != 0 && p.1 & elf::PF_X != 0) { out.push(json!({"rule": "w_plus_e_segment"})); }
    if f.textrel || f.dflags & elf::DF_TEXTREL as u64 != 0 { out.push(json!({"rule": "textrel"})); }
    if !f.shdrs_ok { out.push(json!({"rule": "missing_section_headers"})); }
    let pt_tls = f.phdrs.iter().any(|p| p.0 == elf::PT_TLS);
    if c == "library" && f.dflags & DF_STATIC_TLS != 0 && pt_tls { out.push(json!({"rule": "static_tls_in_dlopened_lib"})); }
    let paths: Vec<&String> = f.needed.iter().filter(|n| n.contains('/')).collect();
    let bad: Vec<&&String> = paths.iter().filter(|n| !SYSTEM_PATH_PREFIXES.iter().any(|p| n.starts_with(p))).collect();
    if !bad.is_empty() { out.push(json!({"rule": "needed_with_path", "needed": bad, "fails_on": "API >= 23"})); }
    else if !paths.is_empty() { out.push(json!({"rule": "needed_system_path_info", "needed": paths})); }
    if c == "library" && f.soname.is_none() { out.push(json!({"rule": "library_without_soname"})); }
    if let Some(min_align) = loads.iter().map(|p| p.6).min() {
        if min_align < 0x4000 { out.push(json!({"rule": "load_align_below_16k", "align": min_align})); }
    }
    if pt_tls && floor_ref < 29 {
        if c == "dyn_exec" { out.push(json!({"rule": "elf_tls_below_29", "mode": "exec"})); }
        else if c == "library" && (f.tls_relocs > 0 || f.packed_rel) {
            out.push(json!({"rule": "elf_tls_below_29", "mode": "dlopen", "tls_relocs": f.tls_relocs, "packed_unknown": f.packed_rel}));
        } else if c == "library" { out.push(json!({"rule": "pt_tls_without_tls_relocs_info"})); }
    }
    for (has, lvl, rule) in [(f.relr, 30, "relr_below_30"), (f.android_relr, 28, "android_relr_below_28")] {
        if has && floor_ref < lvl && linker_loaded {
            if f.init { out.push(json!({"rule": "relr_self_applied_info", "tag": rule})); } else { out.push(json!({"rule": rule})); }
        }
    }
    if f.gnu_hash && !f.sysv_hash && floor_ref < 23 && linker_loaded { out.push(json!({"rule": "gnu_hash_only_below_23"})); }
    if f.packed_rel && floor_ref < 23 && linker_loaded { out.push(json!({"rule": "android_packed_relocs_below_23"})); }
    if let Some(rp) = &f.runpath { if floor_ref < 24 { out.push(json!({"rule": "runpath_below_24_info", "runpath": rp})); } }
    if c != "library" {
        let tls: Vec<u64> = f.phdrs.iter().filter(|p| p.0 == elf::PT_TLS).map(|p| p.6).collect();
        out.push(json!({"rule": "executable_in_lib", "kind": c, "tls_align": tls.first()}));
        if (c == "static_exec" || c == "static_pie_exec") && tls.first().is_some_and(|a| *a < 64) {
            out.push(json!({"rule": "static_exec_tls_underaligned", "tls_align": tls[0]}));
        }
    }
    json!({"evaluated": true, "rules_version": "ANRF elfscan v3.2 (port; floor/tls_mix not ported)", "class": c,
           "min_sdk": min_sdk, "floor_ref": floor_ref, "findings": out})
}

fn hardening(f: &Facts) -> Value {
    let has = |t: u32| f.phdrs.iter().any(|p| p.0 == t);
    let stack = f.phdrs.iter().find(|p| p.0 == elf::PT_GNU_STACK);
    let bind_now = f.dflags & elf::DF_BIND_NOW as u64 != 0 || f.dflags1 & elf::DF_1_NOW as u64 != 0;
    let names = |pred: &dyn Fn(&Sym0) -> bool| -> Vec<&str> { f.dynsyms.iter().filter(|s| pred(s)).map(|s| s.name.as_str()).collect() };
    let canary = names(&|s| s.name == "__stack_chk_fail" || s.name == "__stack_chk_guard");
    let mut fortify: Vec<&str> = names(&|s| !s.defined && s.name.starts_with("__") && s.name.ends_with("_chk") && s.name != "__stack_chk_fail");
    fortify.sort(); fortify.dedup();
    let min_align = f.phdrs.iter().filter(|p| p.0 == elf::PT_LOAD).map(|p| p.6).min();
    json!({
        "pie": f.e_type == elf::ET_DYN,
        "nx_stack": match stack { None => Value::from("missing PT_GNU_STACK"), Some(p) => Value::from(p.1 & elf::PF_X == 0) },
        "relro": if has(elf::PT_GNU_RELRO) { if bind_now { "full" } else { "partial" } } else { "none" },
        "bind_now": bind_now,
        "stack_protector": !canary.is_empty(),
        "fortify_imports": fortify.len(),
        "fortify_examples": fortify.iter().take(12).collect::<Vec<_>>(),
        "textrel": f.textrel || f.dflags & elf::DF_TEXTREL as u64 != 0,
        "rpath": f.rpath, "runpath": f.runpath,
        "min_load_align": min_align,
        "page16k_compatible": min_align.map(|a| a >= 0x4000),
        "stripped_symtab": f.symtab_count == 0,
    })
}

fn solana(f: &Facts) -> Option<Value> {
    if f.machine != elf::EM_BPF && f.machine != EM_SBPF { return None; }
    // anza-xyz/sbpf 0.9.0 Executable::load: e_flags 0..=3 => V0..V3, anything else => Reserved
    let version = match f.flags { 0 => "v0", 1 => "v1", 2 => "v2", 3 => "v3", _ => "reserved" };
    let mut imports: Vec<&str> = f.dynsyms.iter().filter(|s| !s.defined).map(|s| s.name.as_str()).collect();
    imports.sort(); imports.dedup();
    let text = f.sections.iter().find(|s| s.0 == ".text");
    let funcs = f.dynsyms.iter().filter(|s| s.defined && s.typ == elf::STT_FUNC).count() + f.symtab_funcs.len();
    let entry_sym = f.dynsyms.iter().chain(f.symtab_funcs.iter()).find(|s| s.name == "entrypoint" && s.defined).map(|s| s.value);
    Some(json!({
        "sbpf_version": version, "e_flags": f.flags,
        "machine": if f.machine == EM_SBPF { "EM_SBPF (263)" } else { "EM_BPF (247)" },
        "syscall_imports": imports, "syscall_import_count": imports.len(),
        "entrypoint_symbol": entry_sym, "e_entry": f.entry,
        "text_size": text.map(|t| t.4), "instruction_slots": text.map(|t| t.4 / 8),
        "rodata_size": f.sections.iter().find(|s| s.0 == ".rodata").map(|s| s.4),
        "function_symbols": funcs,
    }))
}

fn type_name(t: u16) -> &'static str {
    match t { elf::ET_REL => "REL", elf::ET_EXEC => "EXEC", elf::ET_DYN => "DYN", elf::ET_CORE => "CORE", _ => "other" }
}

/// Full inspection report as JSON. `min_sdk` drives the Android rule thresholds (ANRF `floor_ref`).
pub fn inspect(data: &[u8], min_sdk: u32) -> Value {
    let f = match parse(data) {
        Ok(f) => f,
        Err(e) => return json!({"ok": false, "error": e}),
    };
    let exported: Vec<&Sym0> = f.dynsyms.iter()
        .filter(|s| s.defined && (s.bind == elf::STB_GLOBAL || s.bind == elf::STB_WEAK))
        .collect();
    let imports: Vec<&Sym0> = f.dynsyms.iter().filter(|s| !s.defined).collect();
    let sym_json = |s: &Sym0| {
        let mut v = json!({"name": s.name, "value": s.value, "size": s.size,
                           "type": match s.typ { elf::STT_FUNC => "func", elf::STT_OBJECT => "object", elf::STT_TLS => "tls", _ => "other" },
                           "bind": match s.bind { elf::STB_GLOBAL => "global", elf::STB_WEAK => "weak", elf::STB_LOCAL => "local", _ => "other" }});
        if let Some(d) = demangle(&s.name) { v["demangled"] = Value::from(d); }
        v
    };
    let rust_syms = f.dynsyms.iter().chain(f.symtab_funcs.iter()).filter(|s| demangle(&s.name).is_some()).count();
    json!({
        "ok": true,
        "engine": "zelf 0.1.0 (object, rustc-demangle, capstone)",
        "header": {"class": if f.is64 { "ELF64" } else { "ELF32" }, "endian": if f.le { "little" } else { "big" },
                   "type": type_name(f.e_type), "machine": f.machine, "machine_name": machine_name(f.machine),
                   "android_abi": android_abi(f.machine, f.is64), "e_flags": f.flags, "entry": f.entry},
        "program_headers": f.phdrs.iter().map(|p| json!({"type": p.0, "flags": p.1, "offset": p.2, "vaddr": p.3,
                           "filesz": p.4, "memsz": p.5, "align": p.6})).collect::<Vec<_>>(),
        "section_count": f.sections.len(),
        "sections": f.sections.iter().take(400).map(|s| json!({"name": s.0, "type": s.1, "addr": s.2, "offset": s.3, "size": s.4})).collect::<Vec<_>>(),
        "dynamic": {"needed": f.needed, "soname": f.soname, "runpath": f.runpath, "rpath": f.rpath, "flags": f.dflags,
                    "flags_1": f.dflags1, "relr": f.relr, "android_relr": f.android_relr, "android_packed_relocs": f.packed_rel,
                    "gnu_hash": f.gnu_hash, "sysv_hash": f.sysv_hash, "init": f.init},
        "exported_count": exported.len(),
        "exported": exported.iter().take(MAX_LISTED_SYMBOLS).map(|s| sym_json(s)).collect::<Vec<_>>(),
        "import_count": imports.len(),
        "imports": imports.iter().take(MAX_LISTED_SYMBOLS).map(|s| s.name.as_str()).collect::<Vec<_>>(),
        "symtab_symbols": f.symtab_count,
        "rust_mangled_symbols": rust_syms,
        "hardening": hardening(&f),
        "android_rules": android_rules(&f, min_sdk),
        "solana": solana(&f),
    })
}

fn vaddr_to_offset(f: &Facts, va: u64) -> Option<(usize, usize)> {
    // Checked arithmetic throughout: a segment or section whose vaddr + size wraps the address space is invalid
    // (sbpf rejects it as InvalidProgramHeader; bionic as well) and maps nothing.
    for p in f.phdrs.iter().filter(|p| p.0 == elf::PT_LOAD) {
        let Some(end) = p.3.checked_add(p.4) else { continue };
        if va >= p.3 && va < end {
            let off = p.2.checked_add(va - p.3)?;
            return Some((usize::try_from(off).ok()?, usize::try_from(end - va).ok()?));
        }
    }
    // relocatable objects / BPF programs addressed by section
    for s in f.sections.iter().filter(|s| s.1 == elf::SHT_PROGBITS && s.2 != 0) {
        let Some(end) = s.2.checked_add(s.4) else { continue };
        if va >= s.2 && va < end {
            let off = s.3.checked_add(va - s.2)?;
            return Some((usize::try_from(off).ok()?, usize::try_from(end - va).ok()?));
        }
    }
    None
}

/// Bytes left in the PROGBITS section containing `va`, if any: disassembly stops at the end of the code section
/// instead of running on into whatever else the segment maps.
fn section_remaining(f: &Facts, va: u64) -> Option<usize> {
    f.sections.iter().filter(|s| s.1 == elf::SHT_PROGBITS && s.2 != 0)
        .find_map(|s| s.2.checked_add(s.4).filter(|end| va >= s.2 && va < *end).map(|end| (end - va) as usize))
}

pub fn disasm(data: &[u8], target: &str, count: usize) -> Value {
    use capstone::prelude::*;
    let f = match parse(data) { Ok(f) => f, Err(e) => return json!({"ok": false, "error": e}) };
    let count = count.clamp(1, MAX_DISASM);
    let mut thumb = false;
    let addr: u64 = if target == "entry" {
        if f.entry != 0 { f.entry } else {
            // shared objects: fall back to the first exported function
            match f.dynsyms.iter().filter(|s| s.defined && s.typ == elf::STT_FUNC).min_by_key(|s| s.value) {
                Some(s) => s.value, None => return json!({"ok": false, "error": "no entry point and no exported function"}),
            }
        }
    } else if let Some(h) = target.strip_prefix("0x") {
        match u64::from_str_radix(h, 16) { Ok(v) => v, Err(_) => return json!({"ok": false, "error": "bad address"}) }
    } else {
        match f.dynsyms.iter().chain(f.symtab_funcs.iter()).find(|s| s.defined && (s.name == target || demangle(&s.name).as_deref() == Some(target))) {
            Some(s) => s.value,
            None => return json!({"ok": false, "error": format!("symbol not found: {target}")}),
        }
    };
    let mut a = addr;
    if f.machine == elf::EM_ARM && a & 1 == 1 { thumb = true; a &= !1; }
    let Some((off, avail)) = vaddr_to_offset(&f, a) else { return json!({"ok": false, "error": format!("address 0x{a:x} not mapped by a valid PT_LOAD segment or section")}) };
    if off >= data.len() { return json!({"ok": false, "error": "address maps outside the file"}); }
    let avail = section_remaining(&f, a).map_or(avail, |r| r.min(avail));
    let end = data.len().min(off.saturating_add(avail)).min(off.saturating_add(count * 16));
    let code = &data[off..end];
    let cs = match f.machine {
        elf::EM_AARCH64 => Capstone::new().arm64().mode(arch::arm64::ArchMode::Arm).build(),
        elf::EM_ARM => Capstone::new().arm().mode(if thumb { arch::arm::ArchMode::Thumb } else { arch::arm::ArchMode::Arm }).build(),
        elf::EM_X86_64 => Capstone::new().x86().mode(arch::x86::ArchMode::Mode64).build(),
        elf::EM_386 => Capstone::new().x86().mode(arch::x86::ArchMode::Mode32).build(),
        elf::EM_BPF | EM_SBPF => Capstone::new().bpf().mode(arch::bpf::ArchMode::Ebpf).build(),
        m => return json!({"ok": false, "error": format!("no disassembler for machine {m}")}),
    };
    let cs = match cs { Ok(c) => c, Err(e) => return json!({"ok": false, "error": format!("capstone: {e}")}) };
    let insns = match cs.disasm_count(code, a, count) { Ok(i) => i, Err(e) => return json!({"ok": false, "error": format!("capstone: {e}")}) };
    let list: Vec<Value> = insns.iter().map(|i| json!({
        "addr": i.address(), "bytes": i.bytes().iter().map(|b| format!("{b:02x}")).collect::<String>(),
        "mnemonic": i.mnemonic().unwrap_or(""), "operands": i.op_str().unwrap_or("")})).collect();
    json!({"ok": true, "engine": "capstone (via capstone-rs 0.14)", "machine": machine_name(f.machine), "thumb": thumb,
           "address": a, "file_offset": off, "count": list.len(), "instructions": list,
           "note": if f.machine == elf::EM_BPF || f.machine == EM_SBPF { "decoded as generic eBPF; sBPF-specific opcodes may be shown as invalid or with eBPF semantics" } else { "" }})
}
