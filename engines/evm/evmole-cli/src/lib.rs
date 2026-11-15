//! zport-evmole: evmole 0.9.4 wrapper producing compact JSON (used by the CLI and the zrust JNI library).
use std::time::Instant;

pub fn hex_decode(s: &str) -> Option<Vec<u8>> {
    let t = s.trim();
    let t = t.strip_prefix("0x").unwrap_or(t);
    if t.len() % 2 != 0 { return None; }
    (0..t.len()).step_by(2).map(|i| u8::from_str_radix(t.get(i..i + 2)?, 16).ok()).collect()
}

/// {"ok":true,"functions":[{"selector":"0x..","offset":N,"arguments":"(..)","mutability":".."}],"ms":F}
pub fn info_json(code: &[u8]) -> String {
    let t0 = Instant::now();
    let info = evmole::contract_info(
        evmole::ContractInfoArgs::new(code).with_selectors().with_arguments().with_state_mutability(),
    );
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    let mut s = String::from("{\"ok\":true,\"engine\":\"evmole 0.9.4\",\"functions\":[");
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
    s
}
