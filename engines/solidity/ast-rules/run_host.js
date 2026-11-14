// host driver: node run_host.js <soljson.js> <evmVersion> <src.sol>... -> JSON findings (+ compile timing)
const fs = require('fs'), path = require('path');
const [,, sj, evm, ...srcs] = process.argv;
const soljson = require(path.resolve(sj));
const compile = soljson.cwrap('solidity_compile', 'string', ['string', 'number', 'number']);
const rules = require('./ast_rules.js');
const sources = {}, texts = {};
for (const s of srcs) { const k = path.basename(s); texts[k] = fs.readFileSync(s, 'utf8'); sources[k] = { content: texts[k] }; }
const t0 = Date.now();
const out = JSON.parse(compile(JSON.stringify({ language: 'Solidity', sources, settings: { evmVersion: evm,
  outputSelection: { '*': { '': ['ast'] } } } }), 0, 0));
const t1 = Date.now();
const res = rules.analyze(out, texts);
res.compile_ms = t1 - t0; res.rules_ms = Date.now() - t1;
res.errors = (out.errors || []).filter(e => e.severity === 'error').map(e => e.formattedMessage);
console.log(JSON.stringify(res));
