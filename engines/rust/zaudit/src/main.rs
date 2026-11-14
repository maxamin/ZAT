//! zaudit CLI: `zaudit <advisory-db-dir> <Cargo.lock>...` → one JSON line per lockfile.
use std::path::Path;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.len() < 2 {
        eprintln!("usage: zaudit <advisory-db-dir> <Cargo.lock>...");
        std::process::exit(2);
    }
    let t0 = std::time::Instant::now();
    let db = match zaudit::open_db(Path::new(&args[0])) {
        Ok(d) => d,
        Err(e) => {
            println!("{}", serde_json::json!({"ok": false, "error": e}));
            std::process::exit(1);
        }
    };
    eprintln!("db loaded in {} ms", t0.elapsed().as_millis());
    for f in &args[1..] {
        let t = std::time::Instant::now();
        let out = match std::fs::read(f) {
            Ok(b) if b.len() > zaudit::MAX_LOCKFILE => serde_json::json!({"ok": false, "error": "lockfile larger than 16 MiB"}).to_string(),
            Ok(b) => match String::from_utf8(b) {
                Ok(s) => zaudit::audit_with(&db, &s),
                Err(_) => serde_json::json!({"ok": false, "error": "lockfile is not valid UTF-8"}).to_string(),
            },
            Err(e) => serde_json::json!({"ok": false, "error": format!("read {f}: {e}")}).to_string(),
        };
        println!("{out}");
        eprintln!("{f}: {} ms", t.elapsed().as_millis());
    }
}
