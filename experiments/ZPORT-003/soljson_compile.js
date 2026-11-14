// ZPORT-003: compile fixture contracts with soljson (solc compiled to WASM/asm.js via Emscripten)
// usage: node soljson_compile.js <soljson.js> <evmVersion> <out.json> <src.sol>...
// Uses only the raw Emscripten exports (no npm 'solc' wrapper) — the same surface an Android
// JS/WASM engine would have to provide.
const fs = require('fs');
const path = require('path');
const [,, soljsonPath, evmVersion, outPath, ...srcs] = process.argv;
const t0 = process.hrtime.bigint();
const soljson = require(path.resolve(soljsonPath));
const compile = soljson.cwrap('solidity_compile', 'string', ['string', 'number', 'number']);
const version = soljson.cwrap('solidity_version', 'string', [])();
const tLoad = Number(process.hrtime.bigint() - t0) / 1e6;
const sources = {};
for (const s of srcs) sources['src/' + path.basename(s)] = { content: fs.readFileSync(s, 'utf8') };
const input = { language: 'Solidity', sources, settings: {
  optimizer: { enabled: true, runs: 200 }, evmVersion, metadata: { bytecodeHash: 'ipfs' },
  outputSelection: { '*': { '*': ['evm.bytecode.object', 'evm.deployedBytecode.object', 'evm.methodIdentifiers'] } } } };
const t1 = process.hrtime.bigint();
const out = JSON.parse(compile(JSON.stringify(input), 0, 0));
const tCompile = Number(process.hrtime.bigint() - t1) / 1e6;
const errs = (out.errors || []).filter(e => e.severity === 'error');
fs.writeFileSync(outPath, JSON.stringify({ version, evmVersion, load_ms: tLoad, compile_ms: tCompile,
  rss_mb: process.memoryUsage().rss / 1048576, errors: errs.map(e => e.formattedMessage), contracts: out.contracts || {} }));
console.log(JSON.stringify({ version, load_ms: Math.round(tLoad), compile_ms: Math.round(tCompile), rss_mb: Math.round(process.memoryUsage().rss / 1048576), errors: errs.length }));
