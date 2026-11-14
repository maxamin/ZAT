//! zport-evmole: one hex bytecode per input line -> one JSON object per output line.
//! Output: {"ok":true,"functions":[{"selector":"0x..","offset":N,"arguments":"(..)","mutability":".."}],"ms":F}
use std::io::{self, BufRead, Write};
use std::time::Instant;

fn hex_decode(s: &str) -> Option<Vec<u8>> {
    let t = s.trim();
    let t = t.strip_prefix("0x").unwrap_or(t);
    if t.len() % 2 != 0 { return None; }
    (0..t.len()).step_by(2).map(|i| u8::from_str_radix(&t[i..i + 2], 16).ok()).collect()
}

fn main() {
    let path = std::env::args().nth(1);
    let input: Box<dyn BufRead> = match path.as_deref() {
        Some("-") | None => Box::new(io::BufReader::new(io::stdin())),
        Some(p) => Box::new(io::BufReader::new(std::fs::File::open(p).expect("open input"))),
    };
    let out = io::stdout();
    let mut out = out.lock();
    for line in input.lines() {
        let line = line.expect("read line");
        let Some(code) = hex_decode(&line) else {
            writeln!(out, "{{\"ok\":false,\"error\":\"malformed hex\"}}").unwrap();
            continue;
        };
        let t0 = Instant::now();
        let info = evmole::contract_info(
            evmole::ContractInfoArgs::new(&code).with_selectors().with_arguments().with_state_mutability(),
        );
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        let mut s = String::from("{\"ok\":true,\"functions\":[");
        for (i, f) in info.functions.unwrap_or_default().iter().enumerate() {
            if i > 0 { s.push(','); }
            let sel: String = f.selector.iter().map(|b| format!("{b:02x}")).collect();
            let args = f.arguments.as_ref().map(|a| {
                let v: Vec<String> = a.iter().map(|t| t.sol_type_name().to_string()).collect();
                format!("({})", v.join(","))
            });
            let mutab = f.state_mutability.map(|m| format!("{m:?}").to_lowercase());
            s.push_str(&format!(
                "{{\"selector\":\"0x{sel}\",\"offset\":{},\"arguments\":{},\"mutability\":{}}}",
                f.bytecode_offset,
                args.map(|a| format!("\"{a}\"")).unwrap_or_else(|| "null".into()),
                mutab.map(|m| format!("\"{m}\"")).unwrap_or_else(|| "null".into()),
            ));
        }
        s.push_str(&format!("],\"ms\":{ms:.3}}}"));
        writeln!(out, "{s}").unwrap();
    }
}
