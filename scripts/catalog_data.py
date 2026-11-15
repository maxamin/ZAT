"""Hand-authored Android portability assessments (2026-11-14).

Keys are the tool names exactly as they appear as '## headings' in the ZIION docs
snapshot (sources/ziion-docs/*.md) or the 23.2 changelog. Fields:
  lang      primary implementation language(s)
  status    NATIVE_READY | NATIVE_ADAPTATION | EMBEDDED_RUNTIME | WASM_CANDIDATE |
            REIMPLEMENT_SUBSET | HYBRID_REQUIRED | ROOT_RESEARCH | BLOCKED | LICENSE_BLOCKED
  strategy  A..F letters from docs/PORTING-ARCHITECTURE.md, best first
  evidence  why the status was assigned (facts, not hopes)
  next      at least one concrete next action
  value     high | medium | low | out-of-scope (relevance to on-phone Web3 security work)
  repo      git URL used for version lookup (None if not a public git repo)
  apk_mb    rough APK size estimate for the proposed packaging (None = n/a)
  stage     pipeline stage reached (DISCOVERED .. RELEASE_VALIDATED / FAILED / BLOCKED / HYBRID_REQUIRED)
Statements about upstream maintenance status that could not be verified in this session are
phrased as "reported" and must be re-checked before they drive a decision.
"""

GH = "https://github.com/"

def t(lang, status, strategy, evidence, nxt, value, repo=None, apk_mb=None, stage="SOURCE_VERIFIED", **kw):
    d = dict(lang=lang, status=status, strategy=strategy, evidence=evidence, next=nxt, value=value,
             repo=(GH + repo) if repo and not repo.startswith("http") else repo, apk_mb=apk_mb, stage=stage)
    d.update(kw)
    return d

ASSESS = {
# ---------------- EVM tools ----------------
"Brownie": t("Python", "HYBRID_REQUIRED", "E,C",
    "Python framework that drives solc + a local dev chain (ganache/anvil) via web3.py; upstream README reports it is no longer actively maintained.",
    "No port. Cover its test/compile workflow through ZPORT-003 (solc) and a Foundry/anvil companion.", "low", "eth-brownie/brownie"),
"Certora-cli": t("Python (client) + JVM/SMT (prover)", "HYBRID_REQUIRED", "E",
    "certora-cli packages specs and submits them to a prover; the prover needs a JVM plus SMT solvers (z3/cvc5) and GBs of RAM.",
    "Companion-only: phone can author/inspect .spec files and view prover reports produced on the host.", "low", "Certora/CertoraProver"),
"Foundry": t("Rust", "NATIVE_ADAPTATION", "B,A,F",
    "cast/anvil/chisel are Rust on revm+alloy; forge additionally needs a native solc binary (svm downloads linux/mac builds only). "
    "Subset of cast (calldata-decode, sig, keccak, disassemble) re-implemented in C (libzevm) and validated against cast 1.9.0 in ZPORT-001/002.",
    "1) install rustup + aarch64-linux-android std and attempt `cargo build -p cast --target aarch64-linux-android` (ZPORT-006); "
    "2) keep libzevm as the light engine.", "high", "foundry-rs/foundry", 25, stage="RELEASE_VALIDATED",
    subset_port="engines/evm/libzevm (ZPORT-001, ZPORT-002)"),
"Ganache-cli": t("TypeScript/Node", "BLOCKED", "-",
    "Truffle Suite (incl. Ganache) was sunset by ConsenSys (announced 2023); anvil supersedes it.",
    "Do not port; point users to anvil (Foundry) on a companion or a future Rust anvil build.", "low", "trufflesuite/ganache", stage="BLOCKED"),
"Ganache UI": t("Electron", "BLOCKED", "-", "Electron desktop app, amd64 only in ZIION, product sunset.", "None.", "low",
    "trufflesuite/ganache-ui", stage="BLOCKED"),
"Geth (Go-Ethereum)": t("Go", "NATIVE_READY", "A,B",
    "Pure-Go code cross-compiles with GOOS=android GOARCH=arm64 (CGO optional). A full node is impractical on a phone, "
    "but cmd/evm (bytecode runner, disasm, state tests), rlpdump and abigen are small offline tools. Library LGPL-3.0, cmd/ GPL-3.0.",
    "Cross-compile cmd/evm for android/arm64 and run `evm disasm` + `evm run` on ZPORT-002 corpus as a third oracle.", "high",
    "ethereum/go-ethereum", 20),
"HEVM": t("Haskell + SMT", "HYBRID_REQUIRED", "E",
    "Haskell symbolic EVM; needs z3/cvc5/bitwuzla processes; GHC cross-compilation to Android is not supported in practice.",
    "Companion integration only (run on host, import its counterexamples into the APK report view).", "medium", "ethereum/hevm"),
"Remix IDE (Local)": t("TypeScript (web app) + soljson WASM", "WASM_CANDIDATE", "D,E",
    "Remix compiles in-browser with soljson (Emscripten). The compiler part is what matters on Android; the IDE UI is not needed.",
    "ZPORT-003: run soljson in a JS/WASM engine inside the APK, record supported versions and memory.", "high",
    "ethereum/remix-project", 15),
"Scribble": t("TypeScript/Node", "EMBEDDED_RUNTIME", "C,D",
    "Source-to-source instrumentation over the solc AST; needs solc (or solc-js). Pure JS otherwise.",
    "After ZPORT-003, test running scribble's bundled JS against soljson output in the same JS engine.", "medium", "Consensys/scribble"),
"Scribble-Generator": t("TypeScript/Node", "EMBEDDED_RUNTIME", "C",
    "ZIION docs point to the same Consensys/scribble repository; treated as part of Scribble.", "Merge with Scribble.", "low",
    "Consensys/scribble"),
"Solc-Select": t("Python", "REIMPLEMENT_SUBSET", "F",
    "Version manager that downloads solc release binaries; on Android the equivalent is a catalog of bundled/downloaded soljson builds.",
    "Implement a soljson version manager inside the Solidity module once ZPORT-003 picks the runtime.", "medium", "crytic/solc-select"),
"Truffle": t("TypeScript/Node", "BLOCKED", "-", "Sunset together with Ganache; superseded by Foundry/Hardhat.", "None.", "low",
    "trufflesuite/truffle", stage="BLOCKED"),
# ---------------- Automated EVM tools ----------------
"Manticore": t("Python + SMT", "HYBRID_REQUIRED", "E",
    "Symbolic execution engine requiring z3/yices processes and large memory; upstream reported unmaintained.",
    "Companion only.", "low", "trailofbits/manticore"),
"Mythril": t("Python + z3", "HYBRID_REQUIRED", "E,C",
    "Symbolic analysis with z3 Python bindings; z3 is C++ and could be cross-compiled, but CPython + z3 + laser state explosion exceeds a phone budget.",
    "Companion integration; optionally test z3 Android build separately (shared by Mythril/Halmos/HEVM).", "medium", "Consensys/mythril"),
"Slither": t("Python", "EMBEDDED_RUNTIME", "C,E",
    "Pure Python on top of solc's JSON AST (via crytic-compile). If the AST is produced by soljson in-app or imported, Slither's "
    "detectors need only CPython + a few pure-Python deps. AGPL-3.0: APK must ship source offer.",
    "Subset done as slither-ast-subset-0.2.0 (ZPORT-004: 10 frozen AST rules in JS over soljson's AST, held-out P=1.0 R=12/14; same findings "
    "on host and x86_64 emulator, in Workbench 0.2.0). Full Slither: embed CPython (python.org Android build or Chaquopy) and run its detectors.",
    "high", "crytic/slither", 35, stage="APK_INTEGRATED", subset_port="engines/solidity/ast-rules (ZPORT-004)"),
"Solgraph": t("JavaScript", "EMBEDDED_RUNTIME", "C,F",
    "Small JS tool using a Solidity parser to emit a DOT call graph; ISC license.",
    "Port with the Solidity Inspector's JS engine, or reimplement on the same parser.", "medium", "raineorshine/solgraph"),
# ---------------- EVM fuzzers ----------------
"Echidna": t("Haskell", "HYBRID_REQUIRED", "E",
    "Haskell; depends on hevm, crytic-compile and slither; amd64 only in ZIION.",
    "Companion; on-device fuzzing explored instead with NDK libFuzzer (ZPORT-005) and Medusa-style Go fuzzing.", "medium", "crytic/echidna"),
# ---------------- Protocol tools ----------------
"Algorand Sandbox": t("Docker compose", "BLOCKED", "-", "Requires Docker, unavailable on non-root Android.", "None.", "low",
    "algorand/sandbox", stage="BLOCKED"),
"Anchor-cli": t("TypeScript (Terra) / Rust (Solana)", "REIMPLEMENT_SUBSET", "F,E",
    "AMBIGUOUS: ZIION docs link Anchor-Protocol/anchorcli (a Terra CLI) while ZIION ships Solana tooling and a VSCodium 'Anchor' (Solana) extension. "
    "Solana Anchor needs the Solana BPF toolchain to build; IDL parsing and 8-byte discriminator (sha256('global:<name>')[:8]) decoding are small.",
    "Confirm which Anchor ZIION installs (needs a VM inventory); implement Anchor IDL + discriminator decoding in the Solana module.",
    "high", "Anchor-Protocol/anchorcli", verification_note="docs link may be wrong"),
"Chainbridge": t("Go", "HYBRID_REQUIRED", "E", "Cross-chain relayer that needs live chains.", "None for now.", "low", "ChainSafe/ChainBridge"),
"Kurtosis Client": t("Go + Docker", "BLOCKED", "-", "Orchestrates Docker/Kubernetes enclaves.", "None.", "low", None, stage="BLOCKED"),
"Near-cli": t("JavaScript (near-cli) / Rust (near-cli-rs)", "NATIVE_ADAPTATION", "B,A",
    "JS near-cli is superseded by Rust near-cli-rs; mostly an RPC client. Offline parts: key handling, Borsh tx decoding.",
    "Evaluate near-cli-rs offline subcommands after Rust Android toolchain exists.", "medium", "near/near-cli"),
"Polkadot": t("Rust", "REIMPLEMENT_SUBSET", "B",
    "Full node (RocksDB, wasmtime, networking) is impractical on a phone; SCALE decoding (parity-scale-codec) and metadata parsing are small Rust crates.",
    "Build a SCALE/extrinsic decoder engine from parity-scale-codec + frame-metadata for aarch64-linux-android.", "medium",
    "paritytech/polkadot-sdk", verification_note="docs repo paritytech/polkadot is archived into polkadot-sdk"),
"Polkadot-JS (Local)": t("TypeScript web app", "HYBRID_REQUIRED", "E", "Needs an RPC node; offline value limited to decoding.",
    "None beyond the SCALE decoder.", "low", "polkadot-js/apps"),
"Polygon-cli": t("Go", "NATIVE_READY", "A",
    "Go CLI (AGPL-3.0); many subcommands target live networks (load tests), some are offline (wallet/abi utilities).",
    "Cross-compile for android/arm64; list which subcommands work offline.", "low", "0xPolygon/polygon-cli"),
"Solana-cli": t("Rust", "NATIVE_ADAPTATION", "B,A,F",
    "Agave/solana CLI is an RPC client with offline pieces (keygen, transaction decode). On-device value is program (sBPF ELF) inspection, "
    "which the native ELF engine can cover.", "ZPORT-010 zelf (host gate passed): sBPF ELF facts + eBPF disassembly. Next: Android build, sBPF-specific opcodes, instruction-data decoding.",
    "high", "anza-xyz/agave"),
"Substrate Front End": t("React web app", "HYBRID_REQUIRED", "E", "Needs a node.", "None.", "low",
    "substrate-developer-hub/substrate-front-end-template"),
"Substrate Node Template": t("Rust", "BLOCKED", "-", "Node template; building/running a chain on-device is out of budget.", "None.", "low",
    "substrate-developer-hub/substrate-node-template", stage="BLOCKED"),
# ---------------- Rust tools ----------------
"Clippy": t("Rust (rustc driver)", "HYBRID_REQUIRED", "E", "Runs inside rustc; requires a full Rust toolchain/sysroot.",
    "Companion.", "medium", "rust-lang/rust-clippy"),
"Depdive": t("Rust", "HYBRID_REQUIRED", "E", "Part of diem/whackadep (reported archived); needs cargo + network.", "None.", "low", "diem/whackadep"),
"Expand": t("Rust", "HYBRID_REQUIRED", "E", "cargo-expand needs nightly rustc.", "Companion.", "low", "dtolnay/cargo-expand"),
"Fix": t("Rust", "HYBRID_REQUIRED", "E", "rustfix applies compiler suggestions; needs rustc.", "None.", "low", "rust-lang/rustfix"),
"Fmt": t("Rust", "HYBRID_REQUIRED", "E", "rustfmt links rustc_private crates (nightly).", "None.", "low", "rust-lang/rustfmt"),
"Generate": t("Rust", "NATIVE_ADAPTATION", "A", "cargo-generate is templating + git (libgit2); compiles but has little phone value.",
    "None.", "low", "cargo-generate/cargo-generate"),
"Rustfilt": t("Rust", "NATIVE_READY", "B",
    "Thin wrapper over rustc-demangle (pure Rust, no deps). Useful inside the Native Binary Inspector for Rust/Solana symbols.",
    "rustc-demangle 0.1.28 is linked into zelf (ZPORT-010, host gate passed). Next: Android cross-compile and Workbench module.", "medium",
    "luser/rustfilt", stage="HOST_TESTED", subset_port="engines/native/zelf (ZPORT-010)"),
"Spellcheck": t("Rust", "NATIVE_ADAPTATION", "A", "Needs hunspell/nlprule dictionaries; low value.", "None.", "low", "drahnr/cargo-spellcheck"),
"Sweep": t("Rust", "BLOCKED", "-", "Cleans cargo target dirs; meaningless without on-device cargo.", "None.", "low", "holmgr/cargo-sweep", stage="BLOCKED"),
# ---------------- Rust automated tools ----------------
"Audit": t("Rust", "NATIVE_READY", "B",
    "cargo-audit's core is the `rustsec` crate: parse Cargo.lock and match against the RustSec advisory DB (a git repo of TOML files). "
    "No compiler needed; DB can be bundled/updated as a snapshot.",
    "Done as ZPORT-009 (13/13 parity with cargo-audit 0.23.0 on host + emulator). Next: advisory-db update path (user-imported snapshot zip).", "high",
    "rustsec/rustsec", 4, stage="APK_INTEGRATED", subset_port="engines/rust/zaudit (ZPORT-009)"),
"Deny": t("Rust", "NATIVE_ADAPTATION", "B",
    "Needs `cargo metadata` output for the graph; license/advisory/ban checks themselves are library code.",
    "Accept host-generated metadata JSON as input; reuse rustsec DB from Audit.", "medium", "EmbarkStudios/cargo-deny"),
"DepGraph": t("Rust", "REIMPLEMENT_SUBSET", "F", "Uses cargo metadata; a Cargo.lock-only graph is a small reimplementation. GPL-3.0.",
    "Fold into the Audit module as a lockfile graph view.", "low", "jplatte/cargo-depgraph"),
"Geiger": t("Rust", "NATIVE_ADAPTATION", "B", "Counts `unsafe` via syn parsing; dependency resolution needs cargo metadata.",
    "Port the syn-based counter for a user-selected source tree.", "medium", "geiger-rs/cargo-geiger"),
"LLVM-Cov": t("Rust", "HYBRID_REQUIRED", "E", "Needs instrumented builds + llvm-profdata.", "None.", "low", "taiki-e/cargo-llvm-cov"),
"MIRI": t("Rust", "HYBRID_REQUIRED", "E",
    "Miri is a rustc-based interpreter (nightly). NOTE: ZIION docs link m-cat/cargo-deps under this heading (docs error).",
    "None.", "low", "rust-lang/miri", verification_note="docs link mismatch"),
"Outdated": t("Rust", "HYBRID_REQUIRED", "E", "Needs cargo + crates.io index.", "None.", "low", "kbknapp/cargo-outdated"),
"Siderophile": t("Rust + LLVM", "HYBRID_REQUIRED", "E", "Needs nightly rustc LLVM IR call graphs.", "None.", "low", "trailofbits/siderophile"),
"Soteria": t("closed binary", "LICENSE_BLOCKED", "-",
    "sec3 Soteria is distributed as a proprietary amd64 binary; no source, no redistribution grant found.", "None.", "medium", None,
    stage="BLOCKED"),
"Tarpaulin": t("Rust", "HYBRID_REQUIRED", "E", "Coverage via ptrace/LLVM on x86_64 Linux; amd64 only in ZIION.", "None.", "low", "xd009642/tarpaulin"),
"Tree": t("Rust", "REIMPLEMENT_SUBSET", "F", "cargo-tree is now built into cargo; lockfile tree view is trivial.", "Merge into Audit module.", "low",
    "sfackler/cargo-tree"),
# ---------------- Rust fuzzers ----------------
"AFL.rs": t("Rust + AFL++ (C)", "NATIVE_ADAPTATION", "A",
    "AFL++ itself builds for Android with the NDK; afl.rs needs instrumented cross-builds made on the host.",
    "After ZPORT-005 (libFuzzer), try an AFL++ persistent-mode harness of libzevm on device.", "medium", "rust-fuzz/afl.rs"),
"Fuzz": t("Rust + libFuzzer", "NATIVE_ADAPTATION", "A",
    "cargo-fuzz uses libFuzzer; the NDK ships libclang_rt.fuzzer for aarch64-android, so harnesses cross-built on the host can run on device.",
    "ZPORT-005 proves the C path first; then a Rust harness with --target aarch64-linux-android.", "high", "rust-fuzz/cargo-fuzz"),
"Honggfuzz-rs": t("Rust + honggfuzz (C)", "NATIVE_ADAPTATION", "A", "honggfuzz upstream documents Android support.",
    "Evaluate after ZPORT-005.", "medium", "rust-fuzz/honggfuzz-rs"),
# ---------------- Go tools ----------------
"ErrCheck": t("Go", "HYBRID_REQUIRED", "E,C", "go/analysis tools need `go list`, GOROOT sources and the module cache to type-check targets.",
    "Companion (or a future bundled GOROOT experiment shared by all Go linters).", "low", "kisielk/errcheck"),
"Go-Geiger": t("Go", "HYBRID_REQUIRED", "E", "Same go/packages requirement.", "Companion.", "low", "jlauinger/go-geiger"),
"Golangci-lint": t("Go", "HYBRID_REQUIRED", "E", "Meta-linter; needs Go toolchain; GPL-3.0.", "Companion.", "low", "golangci/golangci-lint"),
"GoSec": t("Go", "HYBRID_REQUIRED", "E", "Needs go/packages type info.", "Companion.", "medium", "securego/gosec"),
"Nancy": t("Go", "NATIVE_READY", "A", "Reads go.sum/go list output and queries Sonatype OSS Index (network service).",
    "Low priority: requires network and an external account; prefer offline OSV snapshot approach.", "low", "sonatype-nexus-community/nancy"),
"StaticCheck": t("Go", "HYBRID_REQUIRED", "E", "Needs Go toolchain.", "Companion.", "low", "dominikh/go-tools"),
"Unconvert": t("Go", "HYBRID_REQUIRED", "E", "Needs Go toolchain.", "Companion.", "low", "mdempsky/unconvert"),
# ---------------- Reverse engineering ----------------
"Delve": t("Go", "ROOT_RESEARCH", "A", "ptrace-based debugger; non-root Android can only attach to its own/debuggable processes.",
    "Evaluate on emulator (root shell) only; not in the non-root portfolio.", "low", "go-delve/delve"),
"GDB with GEF": t("C / Python", "ROOT_RESEARCH", "A", "GEF needs gdb with Python; attaching to other apps needs root or debuggable apps.",
    "Out of the non-root portfolio; LLDB from the NDK covers debuggable apps.", "low", "hugsy/gef"),
"Ghidra with WASM plugin": t("Java (Swing) + C++ decompiler", "NATIVE_ADAPTATION", "B,E",
    "Swing GUI cannot run on Android. The decompiler is a standalone C++ process with SLEIGH specs and can in principle be cross-compiled; "
    "headless analysis also needs the Java program DB.", "Long-term: cross-compile Ghidra's decompiler + one SLEIGH spec, feed it from the native engine.",
    "medium", "NationalSecurityAgency/ghidra"),
"Radare2": t("C", "NATIVE_READY", "A,B",
    "Upstream maintains Android build scripts and Termux packages it; LGPL-3.0 (dynamic linking).",
    "Build libr for aarch64-linux-android; use as cross-check disassembler for the Native Binary Inspector.", "high", "radareorg/radare2", 12),
"WebAssembly Binary Toolkit (WABT)": t("C++", "NATIVE_READY", "A,B",
    "CMake project with no external runtime deps; wasm-objdump/wasm-validate/wasm2wat are directly useful for CosmWasm, NEAR, ink! and Stylus contracts.",
    "Cross-compile with NDK CMake (needs SDK cmake package) and add a WASM contract module.", "high", "WebAssembly/wabt", 6),
"WASMdeC": t("C++", "NATIVE_ADAPTATION", "A", "Depends on binaryen; upstream inactive for years.", "Defer; WABT's wasm-decompile covers the need.", "low",
    "wwwg/wasmdec"),
# ---------------- General ----------------
"7-Zip": t("C/C++", "NATIVE_READY", "A", "p7zip/7-Zip build on Android.", "Not needed; Android libs suffice.", "out-of-scope", None),
"Chromium": t("C++", "BLOCKED", "-", "Android already has Chrome/WebView.", "None.", "out-of-scope", None, stage="BLOCKED"),
"Conda": t("Python", "BLOCKED", "-", "Package manager for the VM; no Android meaning.", "None.", "out-of-scope", "conda/conda", stage="BLOCKED"),
"cURL": t("C", "NATIVE_READY", "A", "Builds with NDK.", "Not needed.", "out-of-scope", "curl/curl"),
"Docker": t("Go", "BLOCKED", "-", "Needs kernel namespaces/cgroups and root.", "None.", "out-of-scope", "docker/cli", stage="BLOCKED"),
"Docker Compose": t("Go", "BLOCKED", "-", "Needs Docker.", "None.", "out-of-scope", "docker/compose", stage="BLOCKED"),
"Firefox": t("C++/Rust", "BLOCKED", "-", "Exists as an Android app already.", "None.", "out-of-scope", None, stage="BLOCKED"),
"Nano": t("C", "NATIVE_READY", "A", "Termux packages it.", "Not needed.", "out-of-scope", None),
"neoVIM": t("C/Lua", "NATIVE_READY", "A", "Termux packages it.", "Not needed.", "out-of-scope", "neovim/neovim"),
"Node.js": t("C++", "NATIVE_ADAPTATION", "C", "nodejs-mobile project embeds Node in Android apps; heavy (~30+ MB).",
    "Only if a JS-based tool cannot use the WebView JS engine.", "medium", "nodejs/node"),
"Pyenv": t("Shell", "BLOCKED", "-", "Version manager for the VM.", "None.", "out-of-scope", "pyenv/pyenv", stage="BLOCKED"),
"Python 3": t("C", "EMBEDDED_RUNTIME", "C",
    "CPython has official Android support (PEP 738, Python 3.13+); Chaquopy and python-for-android are alternatives.",
    "Measure an embedded CPython 3.13 build for ZPORT-004 (APK size, cold start, memory).", "high", "python/cpython", 20),
"VSCodium": t("Electron", "BLOCKED", "-", "Electron desktop editor.", "None.", "out-of-scope", "VSCodium/vscodium", stage="BLOCKED"),
}

# Category-level defaults for the non-blockchain ZIION metapackages (cloud / web / IoT) and
# editor extensions. They are verified ZIION contents but outside this toolkit's Web3 focus;
# each still gets an honest status.
CATEGORY_DEFAULT = {
    "cloud-audit-tools": ("Go/Python cloud API clients", "HYBRID_REQUIRED", "E",
        "Cloud auditing needs provider credentials and network APIs; Go binaries would cross-compile but phone use adds credential risk.",
        "Out of scope for the Web3 portfolio; no action.", "out-of-scope"),
    "web-audit-tools": ("Go/Rust/Python network scanners", "HYBRID_REQUIRED", "E,A",
        "Active network testing tools; feasible as Go/Rust binaries but only appropriate against authorized targets, outside the Web3 portfolio.",
        "Out of scope; see per-tool notes for the few with offline value.", "out-of-scope"),
    "iot-audit-tools": ("mixed", "HYBRID_REQUIRED", "E",
        "Mobile/IoT testing tools; several need root (Frida, Wireshark capture) or a server (MobSF).",
        "Covered by the separate Android research repos; see per-tool notes.", "out-of-scope"),
    "vscodium-extensions": ("TypeScript (VS Code extension)", "BLOCKED", "-",
        "Editor extensions; there is no VSCodium on Android. Useful functionality is re-homed in APK modules where noted.",
        "None as extensions.", "out-of-scope"),
}

OVERRIDES = {  # per-tool tweaks inside defaulted categories
    "GitLeaks": t("Go", "NATIVE_READY", "A,F",
        "Offline secret scanning (private keys, mnemonics, API keys) over user-selected files; pure Go, MIT. Relevant to Web3 key leakage.",
        "Cross-compile and evaluate its rule set against a synthetic secrets fixture; or reuse rules in a native scanner.", "medium",
        "gitleaks/gitleaks", 10),
    "Burp Suite Community": t("Java (Swing)", "LICENSE_BLOCKED", "-",
        "Proprietary PortSwigger licence; desktop Swing UI.", "None.", "out-of-scope", None, stage="BLOCKED"),
    "nGrok": t("Go", "LICENSE_BLOCKED", "-", "Open-source v1 is archived; current ngrok agent is proprietary.", "None.", "out-of-scope",
        "inconshreveable/ngrok", stage="BLOCKED"),
    "Nmap": t("C/C++", "NATIVE_ADAPTATION", "A",
        "Builds for Android (non-root: connect scans only). Nmap Public Source License restricts redistribution in some products; needs licence review.",
        "Out of scope.", "out-of-scope", "nmap/nmap"),
    "FeroxBuster": t("Rust", "NATIVE_READY", "A", "Rust HTTP content discovery; active scanning tool.", "Out of scope.", "out-of-scope", "epi052/feroxbuster"),
    "APKTool": t("Java", "EMBEDDED_RUNTIME", "C,B",
        "smali/baksmali run on ART; apktool also shells out to aapt2. DEX/AXML parsing already exists in android-re-web3-lab's Kotlin engine.",
        "Reuse android-re-web3-lab engine (apk/dex/axml) once its CLI is stable instead of porting apktool.", "medium", "iBotPeaches/Apktool"),
    "JADX CLI & GUI": t("Java", "EMBEDDED_RUNTIME", "C",
        "jadx-core is JVM code; running on ART needs checking (java.nio/ASM usage). GUI is Swing (blocked).",
        "Spike: load jadx-core in an ART test app on the emulator with a small DEX.", "medium", "skylot/jadx"),
    "BinWalk": t("Rust (v3)", "NATIVE_ADAPTATION", "A",
        "binwalk v3 is a Rust rewrite; signature scanning is offline, extraction shells out to external tools.",
        "Out of the Web3 scope; possible native binary module add-on.", "low", "ReFirmLabs/binwalk"),
    "Frida & Frida-Tools": t("C/JS", "ROOT_RESEARCH", "A",
        "frida-server for other processes needs root; Gadget can be embedded into apps you repackage.", "Root-research track only.", "low", "frida/frida"),
    "WireShark": t("C", "ROOT_RESEARCH", "A,B",
        "Capture requires root (or VpnService); offline pcap dissection (libwireshark) is a large GPL-2.0 port.", "None.", "out-of-scope",
        None),
    "Mosquitto": t("C", "NATIVE_READY", "A", "Small C broker/client.", "Out of scope.", "out-of-scope", "eclipse/mosquitto"),
    "ADB": t("C++", "NATIVE_ADAPTATION", "A", "On-device adb client exists (Termux android-tools); wireless-debugging pairing works non-root.",
        "Out of scope.", "out-of-scope", None),
    "FirmWalker": t("Shell", "EMBEDDED_RUNTIME", "C",
        "Shell script; ZIION docs link points to go-delve/delve (docs error). Real upstream: craigz28/firmwalker.", "None.", "out-of-scope",
        "craigz28/firmwalker", verification_note="docs link mismatch"),
    "Solidity Visual Developer": t("TypeScript", "REIMPLEMENT_SUBSET", "F",
        "Editor extension (GPL-3.0); its Solidity outline/semantic highlighting is re-homed as the Solidity Inspector module.",
        "Feature reference only for the Solidity Inspector.", "medium", "Consensys/vscode-solidity-auditor"),
    "Rust-Analyzer": t("Rust", "NATIVE_ADAPTATION", "A", "LSP server; needs a Rust sysroot for useful analysis.", "None.", "low",
        "rust-lang/rust-analyzer"),
}

# ZIION 23.2 changelog items that have no '## heading' on the category pages.
CHANGELOG_ONLY = {
    "ziion-cli": t("unknown", "BLOCKED", "-", "ZIION's own installer/updater for cargo tools and an arm64 solc-select; VM-specific.",
        "None (VM management tool).", "out-of-scope", None, stage="BLOCKED"),
    "FoxyProxy Extension for FireFox": t("JavaScript (browser ext.)", "BLOCKED", "-", "Desktop Firefox extension.", "None.", "out-of-scope",
        None, stage="BLOCKED"),
}

# External candidates named in the brief. NOT verified as ZIION contents.
EXTERNAL = {
    "Aderyn": t("Rust", "NATIVE_ADAPTATION", "B,E", "Rust static analyzer over solc AST (needs solc output); MIT/Apache per upstream (verify).",
        "After Rust Android toolchain: build its core against imported solc JSON.", "high", "Cyfrin/aderyn"),
    "Halmos": t("Python + z3", "HYBRID_REQUIRED", "E", "Symbolic testing for Foundry tests; z3-heavy.", "Companion.", "medium", "a16z/halmos"),
    "Medusa": t("Go", "NATIVE_ADAPTATION", "A,E",
        "Go fuzzer on a geth fork; compilation via crytic-compile/solc must happen on a host, but the EVM fuzz loop is pure Go.",
        "Cross-compile with host-precompiled artifacts as input; compare with ZPORT-005.", "high", "crytic/medusa"),
    "solc": t("C++", "NATIVE_ADAPTATION", "A,D",
        "C++17 + Boost; Z3/CVC5 optional (SMTChecker). Also published as soljson (Emscripten WASM).",
        "soljson 0.8.28 runs in the Workbench WebView worker (ZPORT-003: byte-identical to native solc on host; emulator PASS, load+compile "
        "14.1 s). Next: phone timing; NDK build of solc only if soljson is too slow. GPL-3.0 licence decision pending with the owner.",
        "high", "ethereum/solidity", stage="APK_INTEGRATED", subset_port="engines/solidity/webview (ZPORT-003, soljson 0.8.28)"),
    "Solhint": t("JavaScript", "EMBEDDED_RUNTIME", "C", "JS linter over @solidity-parser/parser.", "Run in the in-APK JS engine with ZPORT-003.", "medium",
        "protofire/solhint"),
    "Surya": t("JavaScript", "EMBEDDED_RUNTIME", "C,F", "JS; call graphs/inheritance/function summaries via solidity-parser.", "Same JS engine path.", "medium",
        "Consensys/surya"),
    "Semgrep (smart-contract rules)": t("OCaml + Python", "HYBRID_REQUIRED", "E",
        "semgrep-core is OCaml (no practical Android cross-build path found); Semgrep Registry rules use the Semgrep Rules License, which restricts redistribution.",
        "Companion; licence review before bundling any rules.", "medium", "semgrep/semgrep"),
    "Trident": t("Rust", "HYBRID_REQUIRED", "E", "Solana Anchor fuzzer; needs the Solana toolchain.", "Companion.", "medium", "Ackee-Blockchain/trident"),
    "Move tooling (move-disassembler)": t("Rust", "NATIVE_ADAPTATION", "B", "Move bytecode deserializer/disassembler crates are small Rust libraries.",
        "Candidate for a Move bytecode module after ZPORT-006.", "medium", "move-language/move"),
    "Cosmos SDK tooling": t("Go", "REIMPLEMENT_SUBSET", "B,F", "Protobuf tx decoding; CosmWasm contracts are WASM (see WABT).", "Defer.", "low", "cosmos/cosmos-sdk"),
    "rust-bitcoin": t("Rust", "NATIVE_READY", "B", "Pure-Rust tx/script/PSBT parsing, no_std-capable.", "Bitcoin tx/script decoder module.", "medium",
        "rust-bitcoin/rust-bitcoin"),
    "Capstone": t("C", "NATIVE_READY", "B", "BSD-3; Android builds supported; includes an EVM architecture module.",
        "Capstone 0.14 (full) is zelf's disassembler (ZPORT-010 host gate: 301/301 mnemonics vs llvm-objdump 18 on arm64/arm/x86/x86-64). "
        "Next: Android cross-compile; also usable as a fourth EVM disassembly oracle.", "high", "capstone-engine/capstone", 4,
        stage="HOST_TESTED", subset_port="engines/native/zelf (ZPORT-010)"),
    "Rizin": t("C", "NATIVE_READY", "A,B", "radare2 fork, Meson build, LGPL-3.0.", "Alternative to radare2.", "medium", "rizinorg/rizin"),
    "YARA": t("C", "NATIVE_READY", "B", "BSD-3; small C library; YARA-X is a Rust rewrite.", "Wallet-drainer / malware rule scanning over APKs and files.",
        "high", "VirusTotal/yara", 3),
    "LLVM tools": t("C++", "NATIVE_ADAPTATION", "A", "llvm-objdump/readobj could be built for Android but are large.", "Prefer libzelf + Capstone.", "low",
        "llvm/llvm-project"),
    "libFuzzer (NDK)": t("C++", "NATIVE_READY", "A", "NDK r27 ships libclang_rt.fuzzer-aarch64-android.a.", "ZPORT-005.", "high", None, stage="DEPENDENCIES_RESOLVED"),
    "evmole": t("Rust", "NATIVE_READY", "B", "Selector/argument/state-mutability extraction from EVM bytecode; MIT.",
        "Use as an independent selector oracle beyond solc artifacts (covers non-solc dispatchers).", "high", "cdump/evmole"),
    "heimdall-rs": t("Rust", "NATIVE_ADAPTATION", "B", "EVM decompiler/disassembler toolkit; heavier dependency tree.", "Evaluate after ZPORT-006.", "medium",
        "Jon-Becker/heimdall-rs"),
}
