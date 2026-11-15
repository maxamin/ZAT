//! zport-evmole: one hex bytecode per input line -> one JSON object per output line.
use std::io::{self, BufRead, Write};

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
        match zport_evmole::hex_decode(&line) {
            Some(code) => writeln!(out, "{}", zport_evmole::info_json(&code)).unwrap(),
            None => writeln!(out, "{{\"ok\":false,\"error\":\"malformed hex\"}}").unwrap(),
        }
    }
}
