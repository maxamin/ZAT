//! zelf CLI: `zelf inspect [--min-sdk N] FILE...` (one JSON line per file)
//!           `zelf disasm FILE TARGET [COUNT]`   (TARGET = entry | symbol | 0xADDR)
fn read(path: &str) -> Result<Vec<u8>, String> {
    let meta = std::fs::metadata(path).map_err(|e| format!("{path}: {e}"))?;
    if meta.len() as usize > zelf::MAX_INPUT { return Err(format!("{path}: larger than 256 MiB")); }
    std::fs::read(path).map_err(|e| format!("{path}: {e}"))
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a.first().map(String::as_str) {
        Some("inspect") => {
            let mut min_sdk = 21u32;
            let mut files = vec![];
            let mut i = 1;
            while i < a.len() {
                if a[i] == "--min-sdk" && i + 1 < a.len() { min_sdk = a[i + 1].parse().unwrap_or(21); i += 2; continue; }
                files.push(a[i].clone()); i += 1;
            }
            for f in files {
                let v = match read(&f) { Ok(b) => zelf::inspect(&b, min_sdk), Err(e) => serde_json::json!({"ok": false, "error": e}) };
                println!("{v}");
            }
        }
        Some("disasm") if a.len() >= 3 => {
            let n = a.get(3).and_then(|s| s.parse().ok()).unwrap_or(32);
            let v = match read(&a[1]) { Ok(b) => zelf::disasm(&b, &a[2], n), Err(e) => serde_json::json!({"ok": false, "error": e}) };
            println!("{v}");
        }
        _ => { eprintln!("usage: zelf inspect [--min-sdk N] FILE... | zelf disasm FILE entry|SYMBOL|0xADDR [COUNT]"); std::process::exit(2); }
    }
}
