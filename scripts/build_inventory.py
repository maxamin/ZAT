#!/usr/bin/env python3
"""Builds the ZIION tool inventory + Android portability matrix.

Inputs : sources/ziion-docs/*.md (snapshot of docs.ziion.org, see SHA256SUMS / FETCHED_AT)
         scripts/catalog_data.py   (hand-authored assessments)
         catalog/upstream-versions.json (cache; refreshed with --refresh-versions via `git ls-remote`)
Outputs: manifests/ziion-tools.json, catalog/{verified-tools,external-candidates,port-status}.json,
         docs/ZIION-TOOL-INVENTORY.md, docs/ZIION-ANDROID-PORTABILITY-MATRIX.md
Run with: python3 -I scripts/build_inventory.py [--refresh-versions]
"""
import argparse, concurrent.futures as cf, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import catalog_data as CD  # noqa: E402

DOCS = ROOT / "sources/ziion-docs"
CATS = ["protocol-tools", "evm-tools", "automated-evm-tools", "evm-fuzzers", "rust-tools", "rust-automated-tools",
        "rust-fuzzers", "go-tools", "reverse-engineering-tools", "cloud-audit-tools", "web-audit-tools", "iot-audit-tools",
        "general-tools", "vscodium-extensions"]
STATUSES = ["NATIVE_READY", "NATIVE_ADAPTATION", "EMBEDDED_RUNTIME", "WASM_CANDIDATE", "REIMPLEMENT_SUBSET",
            "HYBRID_REQUIRED", "ROOT_RESEARCH", "BLOCKED", "LICENSE_BLOCKED"]

def parse_docs():
    tools = []
    for cat in CATS:
        text = (DOCS / f"{cat}.md").read_text()
        for block in re.split(r"\n## ", text)[1:]:
            name = block.split("\n", 1)[0].replace("&#x20;", "").strip()
            def field(k):
                m = re.search(r"\*\*" + k + r"\*\*:\s*(.+)", block)
                return m.group(1).strip() if m else None
            site = field("Website") or ""
            m = re.search(r"<([^>]+)>|\((https?://[^)]+)\)", site)
            plats = (field("Platforms") or "").replace("*", "").rstrip(".")
            tools.append({"name": name, "category": cat, "docs_website": (m.group(1) or m.group(2)) if m else site,
                          "docs_author": field("Author"), "docs_license": field("License"), "docs_commands": field("Commands"),
                          "ziion_platforms": [p.strip() for p in plats.split(",") if p.strip()],
                          "description": block.split("\n", 2)[2].strip().split("\n")[0] if block.count("\n") > 1 else ""})
    return tools

def ls_remote_latest(url):
    try:
        p = subprocess.run(["git", "ls-remote", "--tags", "--refs", url], capture_output=True, text=True, timeout=40,
                           env={"GIT_TERMINAL_PROMPT": "0", "PATH": "/usr/bin:/bin"})
        if p.returncode: return {"error": p.stderr.strip()[-120:]}
        tags = [l.split("refs/tags/")[1] for l in p.stdout.splitlines() if "refs/tags/" in l]
        def key(tg):
            nums = re.findall(r"\d+", tg)
            pre = bool(re.search(r"(rc|alpha|beta|nightly|pre|dev)", tg, re.I))
            return (not pre, [int(n) for n in nums[:4]] if nums else [-1])
        sem = [tg for tg in tags if re.search(r"\d+\.\d+", tg)]
        best = max(sem or tags, key=key) if tags else None
        return {"latest_tag": best, "tag_count": len(tags)}
    except Exception as e:
        return {"error": str(e)[:120]}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--refresh-versions", action="store_true"); a = ap.parse_args()
    fetched = (DOCS / "FETCHED_AT").read_text().strip()
    docs = parse_docs()
    names = {d["name"] for d in docs}
    rows = []
    for d in docs:
        ass = CD.OVERRIDES.get(d["name"]) or CD.ASSESS.get(d["name"])
        if ass is None:
            lang, st, strat, ev, nx, val = CD.CATEGORY_DEFAULT[d["category"]]
            ass = CD.t(lang, st, strat, ev, nx, val, None)
            ass["assessment"] = "category-default"
        else:
            ass = dict(ass); ass["assessment"] = "per-tool"
        if ass.get("repo") is None and "github.com/" in (d["docs_website"] or ""):
            ass["repo"] = d["docs_website"].split("/tree/")[0]
        rows.append({**d, **ass, "ziion_inclusion": "VERIFIED-IN-ZIION",
                     "inclusion_evidence": f"docs.ziion.org/discover-the-tools/{d['category']} (snapshot {fetched})"})
    for name, ass in CD.CHANGELOG_ONLY.items():
        rows.append({"name": name, "category": "changelog-23.2", "ziion_platforms": [], **ass, "assessment": "per-tool",
                     "ziion_inclusion": "VERIFIED-IN-ZIION", "inclusion_evidence": f"docs.ziion.org/misc/changelog (ZIION 23.2; snapshot {fetched})"})
    ext = [{"name": n, "category": "external", **ass, "assessment": "per-tool", "ziion_inclusion": "ADDITIONAL-CANDIDATE",
            "inclusion_evidence": "named in the porting brief; not listed in ZIION docs"} for n, ass in CD.EXTERNAL.items()]
    unused = set(CD.ASSESS) - names
    if unused: sys.exit(f"assessments without a docs entry: {sorted(unused)}")

    cache_p = ROOT / "catalog/upstream-versions.json"
    cache = json.loads(cache_p.read_text()) if cache_p.exists() else {}
    if a.refresh_versions:
        urls = sorted({r["repo"] for r in rows + ext if r.get("repo") and "github.com" in r["repo"]})
        with cf.ThreadPoolExecutor(8) as ex:
            for u, res in zip(urls, ex.map(ls_remote_latest, urls)):
                cache[u] = res
        cache_p.write_text(json.dumps(cache, indent=1, sort_keys=True) + "\n")
    for r in rows + ext:
        v = cache.get(r.get("repo") or "", {})
        r["upstream_latest_tag"] = v.get("latest_tag")
        if v.get("error"): r["upstream_lookup_error"] = v["error"]
        assert r["status"] in STATUSES, (r["name"], r["status"])

    meta = {"generated_by": "scripts/build_inventory.py", "docs_snapshot": fetched, "ziion_release_documented": "23.2",
            "vm_image_inspected": False,
            "caveat": "Inclusion is verified against official ZIION documentation only; no ZIION VM image or package database was inspected in this session. Docs may differ from a given VM build.",
            "counts": {"verified": len(rows), "external": len(ext)}}
    (ROOT / "manifests/ziion-tools.json").write_text(json.dumps({"meta": meta, "tools": rows + ext}, indent=1) + "\n")
    (ROOT / "catalog/verified-tools.json").write_text(json.dumps({"meta": meta, "tools": rows}, indent=1) + "\n")
    (ROOT / "catalog/external-candidates.json").write_text(json.dumps({"meta": meta, "tools": ext}, indent=1) + "\n")
    (ROOT / "catalog/port-status.json").write_text(json.dumps({"meta": meta, "status": [
        {"name": r["name"], "inclusion": r["ziion_inclusion"], "status": r["status"], "stage": r["stage"], "value": r["value"],
         "next": r["next"], **({"subset_port": r["subset_port"]} if r.get("subset_port") else {})} for r in rows + ext]}, indent=1) + "\n")

    # ---------- markdown ----------
    def md_escape(s): return (s or "").replace("|", "\\|").replace("\n", " ")
    inv = [f"# ZIION tool inventory\n\nGenerated by `scripts/build_inventory.py` from a snapshot of the official ZIION documentation "
           f"(`sources/ziion-docs/`, fetched {fetched}, documented release **ZIION 23.2**). Do not edit by hand.\n",
           "## Verification method and limits\n",
           "- **VERIFIED-IN-ZIION**: the tool has a section on a docs.ziion.org *Discover the tools* page or is named in the 23.2 changelog.",
           "- **ADDITIONAL-CANDIDATE**: named in the porting brief, not found in ZIION docs. Never presented as ZIION-bundled.",
           "- **NOT-VERIFIED**: reserved for tools seen only in third-party sources; none are used in this inventory.",
           "- No ZIION VM image was available locally, so no package database or installed-files inventory was read. "
           "The `ziion-os/ziion-docker` repository (commit 1dcc05e, 2023-06-29) holds only dotfiles; its `.profile` PATH confirms "
           "install locations for Foundry (`~/.foundry/bin`), Solana (`~/.solana/bin`), Anchor version manager (`~/.avm/bin`), "
           "Soteria (`~/.soteria/bin`), Go and Yarn, and its os-release names `ZIION 23.2`.",
           "- Upstream version = newest semver-like git tag from `git ls-remote` (cached in `catalog/upstream-versions.json`); "
           "for monorepos the newest tag may belong to a sub-package.",
           "- Docs inconsistencies found: *Anchor-cli* links the Terra `Anchor-Protocol/anchorcli` rather than Solana Anchor; "
           "*MIRI* links `m-cat/cargo-deps`; *FirmWalker* links `go-delve/delve`; *Polkadot* links the archived `paritytech/polkadot`.\n",
           f"Totals: {len(rows)} verified entries, {len(ext)} additional candidates.\n"]
    by = {}
    for r in rows: by.setdefault(r["category"], []).append(r)
    for cat, rs in by.items():
        inv.append(f"## {cat}\n\n| Tool | Upstream | Docs licence | ZIION platforms | Language | Upstream latest tag |\n|---|---|---|---|---|---|")
        for r in rs:
            inv.append(f"| {md_escape(r['name'])} | {md_escape(r.get('repo') or r.get('docs_website') or '')} | {md_escape(r.get('docs_license'))} | "
                       f"{', '.join(r.get('ziion_platforms') or [])} | {md_escape(r['lang'])} | {md_escape(r.get('upstream_latest_tag') or r.get('upstream_lookup_error') or '-')} |")
        inv.append("")
    inv.append("## Additional candidates (not ZIION-verified)\n\n| Tool | Upstream | Language | Upstream latest tag |\n|---|---|---|---|")
    for r in ext:
        inv.append(f"| {md_escape(r['name'])} | {md_escape(r.get('repo') or '-')} | {md_escape(r['lang'])} | {md_escape(r.get('upstream_latest_tag') or '-')} |")
    (ROOT / "docs/ZIION-TOOL-INVENTORY.md").write_text("\n".join(inv) + "\n")

    order = {"high": 0, "medium": 1, "low": 2, "out-of-scope": 3}
    mx = [f"# ZIION → Android portability matrix\n\nGenerated by `scripts/build_inventory.py`; assessments live in `scripts/catalog_data.py`. "
          "Strategies: A native binary, B library + JNI/FFI, C embedded runtime, D WebAssembly, E hybrid with a user-controlled companion, "
          "F Android-specific subset reimplementation (see `docs/PORTING-ARCHITECTURE.md`).\n",
          "## Status summary\n\n| Status | Verified | External |\n|---|---|---|"]
    for s in STATUSES:
        mx.append(f"| {s} | {sum(r['status'] == s for r in rows)} | {sum(r['status'] == s for r in ext)} |")
    mx.append("\n## Per-tool matrix (sorted by Web3 value)\n\n| Tool | Inclusion | Value | Status | Strategy | Stage | Est. APK MB | Evidence | Next action |\n|---|---|---|---|---|---|---|---|---|")
    for r in sorted(rows + ext, key=lambda r: (order[r["value"]], r["status"], r["name"].lower())):
        mx.append(f"| {md_escape(r['name'])} | {r['ziion_inclusion'].replace('VERIFIED-IN-ZIION', 'ZIION').replace('ADDITIONAL-CANDIDATE', 'extra')} | {r['value']} | "
                  f"{r['status']} | {r['strategy']} | {r['stage']} | {r.get('apk_mb') or '-'} | {md_escape(r['evidence'])}"
                  f"{' *(category default)*' if r.get('assessment') == 'category-default' else ''} | {md_escape(r['next'])} |")
    (ROOT / "docs/ZIION-ANDROID-PORTABILITY-MATRIX.md").write_text("\n".join(mx) + "\n")
    print(json.dumps(meta["counts"]), "statuses:", {s: sum(r["status"] == s for r in rows + ext) for s in STATUSES})

main()
