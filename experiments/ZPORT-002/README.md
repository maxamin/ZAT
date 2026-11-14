# ZPORT-002 — EVM bytecode disassembler / analyzer
Upstream functionality reproduced: `cast disassemble` (+ selector extraction, CBOR metadata, proxy/7702 shapes,
which cast does not provide). Opcode table: execution-specs through Osaka (incl. CLZ 0x1e).

Oracles: cast 1.9.0 disassemble (instruction boundaries, mnemonic, immediate); solc 0.8.19/0.8.28 artifacts
`methodIdentifiers` (selector ground truth) and compiler version (metadata check).

Success: identical instruction boundaries on 100 % of corpus rows; zero unexplained mnemonic/immediate diffs
(allowed, classified: PREVRANDAO/DIFFICULTY alias, revm-only proposed opcodes, truncated-PUSH rendering);
selector precision = recall = 1.0 on solc corpus; metadata solc version correct for all solc rows.
Known limits (not failure): Vyper / non-solc dispatchers, EOF containers, data sections disassembled as code.
