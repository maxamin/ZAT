// ZPORT-003/004 compiler worker. soljson (old Emscripten, eager export binding) needs synchronous wasm
// instantiation, which Chromium forbids on the main thread for modules > 8 MB but allows in workers.
var Module = { onRuntimeInitialized: function () {
  self.zCompile = Module.cwrap('solidity_compile', 'string', ['string', 'number', 'number']);
  postMessage({ type: 'ready', version: Module.cwrap('solidity_version', 'string', [])() });
} };
importScripts('soljson.js', 'ast_rules.js');
onmessage = function (ev) {
  var m = ev.data;
  try {
    var t0 = Date.now();
    var out = JSON.parse(self.zCompile(m.input, 0, 0));
    var t1 = Date.now();
    var ast = ZAstRules.analyze(out, JSON.parse(m.texts));
    var t2 = Date.now();
    for (var p in (out.sources || {})) delete out.sources[p].ast;   // keep the bridge payload small
    postMessage({ type: 'result', id: m.id, json: JSON.stringify({ output: out, ast_rules: ast, compile_ms: t1 - t0, rules_ms: t2 - t1 }) });
  } catch (e) { postMessage({ type: 'error', id: m.id, error: String(e && e.stack || e) }); }
};
