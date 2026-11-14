/* ZPORT-004: on-device Solidity AST checks (clean-room subset inspired by Slither detector names).
 * Input: solc standard-JSON *output* (with sources[*].ast). Output: findings.
 * Runs unchanged under Node (host tests) and in an Android WebView (V8) next to soljson.
 * This is NOT Slither: it implements 9 narrow syntactic rules and is validated against
 * Slither 0.11.6 on fixtures (experiments/ZPORT-004). Missing: data-flow, inheritance-aware
 * protection analysis, cross-function reentrancy, every other Slither detector. */
(function (root) {
  'use strict';
  var RULES = {
    'tx-origin': 'tx.origin used in an authorization condition',
    'controlled-delegatecall': 'delegatecall whose target or data comes from a function parameter (reported even when access-controlled, as Slither does)',
    'suicidal': 'selfdestruct reachable from an unprotected public/external function',
    'unchecked-lowlevel': 'return value of low-level call discarded',
    'unchecked-send': 'return value of send() discarded',
    'reentrancy-eth': 'state variable read before and written after an external call that sends ether',
    'reentrancy-benign': 'state variable written (not read before) after an external call that sends ether',
    'timestamp': 'block.timestamp used in a comparison',
    'weak-prng': 'modulo over block.timestamp/number/blockhash',
    'low-level-calls': 'low-level call/delegatecall/staticcall used'
  };
  var CMP = { '==': 1, '!=': 1, '<': 1, '>': 1, '<=': 1, '>=': 1 };

  function walk(n, fn, parent) {
    if (!n || typeof n !== 'object') return;
    if (Array.isArray(n)) { for (var i = 0; i < n.length; i++) walk(n[i], fn, parent); return; }
    if (n.nodeType) fn(n, parent);
    for (var k in n) if (k !== 'typeDescriptions' && n[k] && typeof n[k] === 'object') walk(n[k], fn, n.nodeType ? n : parent);
  }
  function any(n, pred) { var hit = false; walk(n, function (x) { if (!hit && pred(x)) hit = true; }); return hit; }
  function isMember(n, base, member) {
    return n.nodeType === 'MemberAccess' && n.memberName === member && n.expression &&
      n.expression.nodeType === 'Identifier' && n.expression.name === base;
  }
  function calleeMember(call) { // FunctionCall -> MemberAccess (through FunctionCallOptions)
    var e = call.expression;
    if (e && e.nodeType === 'FunctionCallOptions') e = e.expression;
    return e && e.nodeType === 'MemberAccess' ? e : null;
  }
  function callValue(call) {
    var e = call.expression;
    return e && e.nodeType === 'FunctionCallOptions' && (e.names || []).indexOf('value') >= 0;
  }
  function start(n) { return parseInt(String(n.src || '0').split(':')[0], 10); }
  function line(src, text) {
    if (!text) return null;
    var off = parseInt(String(src).split(':')[0], 10), l = 1;
    for (var i = 0; i < off && i < text.length; i++) if (text.charCodeAt(i) === 10) l++;
    return l;
  }

  function analyze(output, sourceTexts) {
    sourceTexts = sourceTexts || {};
    var findings = [], decl = {};
    var sources = output.sources || {};
    Object.keys(sources).forEach(function (p) { walk(sources[p].ast, function (n) { if (n.id !== undefined) decl[n.id] = n; }); });
    function isState(id) { var d = decl[id]; return d && d.nodeType === 'VariableDeclaration' && d.stateVariable && d.mutability === 'mutable'; }
    function senderCheck(n) { // require/if/modifier comparing msg.sender
      return any(n, function (x) {
        return x.nodeType === 'BinaryOperation' && (x.operator === '==' || x.operator === '!=') &&
          (any(x.leftExpression, function (y) { return isMember(y, 'msg', 'sender'); }) ||
           any(x.rightExpression, function (y) { return isMember(y, 'msg', 'sender'); }));
      });
    }
    function isProtected(fn) {
      if (fn.visibility === 'internal' || fn.visibility === 'private') return true;
      var mods = fn.modifiers || [];
      for (var i = 0; i < mods.length; i++) {
        var m = decl[mods[i].modifierName && mods[i].modifierName.referencedDeclaration];
        if (m && senderCheck(m.body)) return true;
      }
      return senderCheck(fn.body);
    }
    function conditionOf(n, parent) { return parent; }

    Object.keys(sources).forEach(function (path) {
      var text = sourceTexts[path];
      walk(sources[path].ast, function (c) {
        if (c.nodeType !== 'ContractDefinition') return;
        (c.nodes || []).forEach(function (fn) {
          if (fn.nodeType !== 'FunctionDefinition' || !fn.body) return;
          var fname = fn.kind === 'function' ? fn.name : fn.kind;
          var params = {}; ((fn.parameters || {}).parameters || []).forEach(function (p) { params[p.id] = 1; });
          function add(rule, node) {
            findings.push({ rule: rule, contract: c.name, function: fname, message: RULES[rule], file: path,
              src: node.src, line: line(node.src, text) });
          }
          var prot = null; function protectedFn() { if (prot === null) prot = isProtected(fn); return prot; }
          var ethCalls = [], seen = {};
          function once(rule, node) { if (!seen[rule]) { seen[rule] = 1; add(rule, node); } }

          walk(fn.body, function (n, parent) {
            // condition contexts: require/assert args, if/while conditions
            if (n.nodeType === 'FunctionCall' && n.expression && n.expression.nodeType === 'Identifier' &&
                (n.expression.name === 'require' || n.expression.name === 'assert')) checkCond(n.arguments && n.arguments[0]);
            if (n.nodeType === 'IfStatement' || n.nodeType === 'WhileStatement') checkCond(n.condition);
            if (n.nodeType === 'BinaryOperation' && CMP[n.operator] &&
                any(n, function (y) { return isMember(y, 'block', 'timestamp'); })) once('timestamp', n);
            if (n.nodeType === 'BinaryOperation' && n.operator === '%' &&
                any(n, function (y) { return isMember(y, 'block', 'timestamp') || isMember(y, 'block', 'number') ||
                  (y.nodeType === 'Identifier' && y.name === 'blockhash'); })) once('weak-prng', n);
            if (n.nodeType === 'FunctionCall') {
              var m = calleeMember(n);
              if (n.expression.nodeType === 'Identifier' && (n.expression.name === 'selfdestruct' || n.expression.name === 'suicide') &&
                  (fn.visibility === 'public' || fn.visibility === 'external') && !protectedFn()) once('suicidal', n);
              if (m && (m.memberName === 'call' || m.memberName === 'delegatecall' || m.memberName === 'staticcall')) {
                once('low-level-calls', n);
                if (parent && parent.nodeType === 'ExpressionStatement') once('unchecked-lowlevel', n);
                if (callValue(n)) ethCalls.push(start(n));
              }
              if (m && m.memberName === 'send' && parent && parent.nodeType === 'ExpressionStatement') once('unchecked-send', n);
              if (m && m.memberName === 'delegatecall') {
                var fromParam = function (e) { return any(e, function (y) { return y.nodeType === 'Identifier' && params[y.referencedDeclaration]; }); };
                if (fromParam(m.expression) || (n.arguments || []).some(fromParam)) once('controlled-delegatecall', n);
              }
            }
          });
          // reentrancy: state write positioned after an ether-sending external call; "eth" when the same
          // state variable was also read before that call (Slither's distinction), otherwise "benign"
          if (ethCalls.length) {
            var first = Math.min.apply(null, ethCalls), readBefore = {}, lhsIds = {};
            walk(fn.body, function (n) {
              if (n.nodeType === 'Assignment') { var l = n.leftHandSide; while (l && (l.nodeType === 'IndexAccess' || l.nodeType === 'MemberAccess')) l = l.baseExpression || l.expression; if (l && l.id !== undefined && n.operator === '=') lhsIds[l.id] = 1; }
            });
            walk(fn.body, function (n) {
              if (n.nodeType === 'Identifier' && start(n) < first && isState(n.referencedDeclaration) && !lhsIds[n.id]) readBefore[n.referencedDeclaration] = 1;
            });
            walk(fn.body, function (n) {
              if (n.nodeType !== 'Assignment' || start(n) <= first) return;
              var lhs = n.leftHandSide;
              while (lhs && (lhs.nodeType === 'IndexAccess' || lhs.nodeType === 'MemberAccess')) lhs = lhs.baseExpression || lhs.expression;
              if (!(lhs && lhs.nodeType === 'Identifier' && isState(lhs.referencedDeclaration))) return;
              once(readBefore[lhs.referencedDeclaration] ? 'reentrancy-eth' : 'reentrancy-benign', n);
            });
          }
          function checkCond(cond) {
            if (!cond) return;
            walk(cond, function (x) {
              if (x.nodeType === 'BinaryOperation' && (x.operator === '==' || x.operator === '!=')) {
                var l = any(x.leftExpression, function (y) { return isMember(y, 'tx', 'origin'); });
                var r = any(x.rightExpression, function (y) { return isMember(y, 'tx', 'origin'); });
                var vsSender = any(l ? x.rightExpression : x.leftExpression, function (y) { return isMember(y, 'msg', 'sender'); });
                if ((l || r) && !vsSender) once('tx-origin', x);
              }
            });
          }
        });
      });
    });
    return { engine: 'zport-ast-rules', version: '0.2.0', rules: RULES, findings: findings };
  }
  var api = { analyze: analyze, RULES: RULES, VERSION: '0.2.0' };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.ZAstRules = api;
})(this);
