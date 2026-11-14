/* EVM bytecode disassembly and static analysis (legacy, non-EOF bytecode).
 * Opcode table follows the execution-specs through Osaka (CLZ, EIP-7939). */
#include "internal.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { F_FRONTIER, F_HOMESTEAD, F_BYZANTIUM, F_CONSTANTINOPLE, F_ISTANBUL, F_LONDON,
       F_PARIS, F_SHANGHAI, F_CANCUN, F_OSAKA, F_COUNT };
static const char *FORK_NAMES[F_COUNT] = {"frontier", "homestead", "byzantium", "constantinople", "istanbul",
                                          "london", "paris", "shanghai", "cancun", "osaka"};

typedef struct { const char *name; unsigned char imm, fork, known; } opinfo;
static opinfo OPS[256];

static void def(int op, const char *n, int fork) { OPS[op].name = n; OPS[op].fork = (unsigned char)fork; OPS[op].known = 1; }

static void init_ops_once(void) {
    static const char *A[] = {"STOP", "ADD", "MUL", "SUB", "DIV", "SDIV", "MOD", "SMOD", "ADDMOD", "MULMOD", "EXP", "SIGNEXTEND"};
    for (int i = 0; i < 12; i++) def(i, A[i], F_FRONTIER);
    static const char *C[] = {"LT", "GT", "SLT", "SGT", "EQ", "ISZERO", "AND", "OR", "XOR", "NOT", "BYTE"};
    for (int i = 0; i < 11; i++) def(0x10 + i, C[i], F_FRONTIER);
    def(0x1b, "SHL", F_CONSTANTINOPLE); def(0x1c, "SHR", F_CONSTANTINOPLE); def(0x1d, "SAR", F_CONSTANTINOPLE);
    def(0x1e, "CLZ", F_OSAKA);
    def(0x20, "KECCAK256", F_FRONTIER);
    static const char *E[] = {"ADDRESS", "BALANCE", "ORIGIN", "CALLER", "CALLVALUE", "CALLDATALOAD", "CALLDATASIZE",
                              "CALLDATACOPY", "CODESIZE", "CODECOPY", "GASPRICE", "EXTCODESIZE", "EXTCODECOPY"};
    for (int i = 0; i < 13; i++) def(0x30 + i, E[i], F_FRONTIER);
    def(0x3d, "RETURNDATASIZE", F_BYZANTIUM); def(0x3e, "RETURNDATACOPY", F_BYZANTIUM);
    def(0x3f, "EXTCODEHASH", F_CONSTANTINOPLE);
    static const char *B[] = {"BLOCKHASH", "COINBASE", "TIMESTAMP", "NUMBER", "PREVRANDAO", "GASLIMIT"};
    for (int i = 0; i < 6; i++) def(0x40 + i, B[i], F_FRONTIER);
    def(0x46, "CHAINID", F_ISTANBUL); def(0x47, "SELFBALANCE", F_ISTANBUL); def(0x48, "BASEFEE", F_LONDON);
    def(0x49, "BLOBHASH", F_CANCUN); def(0x4a, "BLOBBASEFEE", F_CANCUN);
    static const char *S[] = {"POP", "MLOAD", "MSTORE", "MSTORE8", "SLOAD", "SSTORE", "JUMP", "JUMPI", "PC", "MSIZE", "GAS", "JUMPDEST"};
    for (int i = 0; i < 12; i++) def(0x50 + i, S[i], F_FRONTIER);
    def(0x5c, "TLOAD", F_CANCUN); def(0x5d, "TSTORE", F_CANCUN); def(0x5e, "MCOPY", F_CANCUN);
    def(0x5f, "PUSH0", F_SHANGHAI);
    static char names[3][32][8];
    for (int i = 0; i < 32; i++) {
        snprintf(names[0][i], 8, "PUSH%d", i + 1);
        def(0x60 + i, names[0][i], F_FRONTIER); OPS[0x60 + i].imm = (unsigned char)(i + 1);
    }
    for (int i = 0; i < 16; i++) {
        snprintf(names[1][i], 8, "DUP%d", i + 1); def(0x80 + i, names[1][i], F_FRONTIER);
        snprintf(names[2][i], 8, "SWAP%d", i + 1); def(0x90 + i, names[2][i], F_FRONTIER);
    }
    static const char *L[] = {"LOG0", "LOG1", "LOG2", "LOG3", "LOG4"};
    for (int i = 0; i < 5; i++) def(0xa0 + i, L[i], F_FRONTIER);
    def(0xf0, "CREATE", F_FRONTIER); def(0xf1, "CALL", F_FRONTIER); def(0xf2, "CALLCODE", F_FRONTIER);
    def(0xf3, "RETURN", F_FRONTIER); def(0xf4, "DELEGATECALL", F_HOMESTEAD); def(0xf5, "CREATE2", F_CONSTANTINOPLE);
    def(0xfa, "STATICCALL", F_BYZANTIUM); def(0xfd, "REVERT", F_BYZANTIUM); def(0xfe, "INVALID", F_FRONTIER);
    def(0xff, "SELFDESTRUCT", F_FRONTIER);
}
static pthread_once_t ops_once = PTHREAD_ONCE_INIT;
static void init_ops(void) { pthread_once(&ops_once, init_ops_once); }

static void put_opname(zbuf *b, uint8_t op) {
    if (OPS[op].known) zb_json_str(b, OPS[op].name, strlen(OPS[op].name));
    else zb_printf(b, "\"UNKNOWN_0x%02x\"", op);
}

char *zevm_disassemble(const uint8_t *code, size_t len) {
    if (!code && len) return zevm_error_json("null argument");
    if (len > ZEVM_MAX_INPUT) return zevm_error_json("input too large");
    init_ops();
    zbuf b; zb_init(&b);
    zb_printf(&b, "{\"ok\":true,\"size\":%zu,\"instructions\":[", len);
    int trunc = 0;
    for (size_t pc = 0, k = 0; pc < len; k++) {
        uint8_t op = code[pc];
        if (k) zb_putc(&b, ',');
        zb_printf(&b, "{\"pc\":%zu,\"op\":", pc);
        put_opname(&b, op);
        zb_printf(&b, ",\"byte\":\"0x%02x\"", op);
        size_t n = OPS[op].imm;
        if (n) {
            size_t avail = len - pc - 1;
            size_t take = n < avail ? n : avail;
            zb_puts(&b, ",\"imm\":");
            zb_hex(&b, code + pc + 1, take);
            if (take < n) { zb_puts(&b, ",\"truncated\":true"); trunc = 1; }
        }
        zb_putc(&b, '}');
        if (b.oom) break;
        pc += 1 + n;
    }
    zb_printf(&b, "],\"truncated_push\":%s}", trunc ? "true" : "false");
    return zb_finish(&b);
}

/* ---------------- analysis ---------------- */

static void base58(zbuf *b, const uint8_t *d, size_t n) {
    static const char AL[] = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
    if (n > 64) return;
    uint8_t digits[96]; size_t nd = 0;
    for (size_t i = 0; i < n; i++) {
        unsigned carry = d[i];
        for (size_t j = 0; j < nd; j++) { carry += (unsigned)digits[j] << 8; digits[j] = (uint8_t)(carry % 58); carry /= 58; }
        while (carry) { digits[nd++] = (uint8_t)(carry % 58); carry /= 58; }
    }
    char out[140]; size_t o = 0;
    for (size_t i = 0; i < n && d[i] == 0; i++) out[o++] = '1';
    for (size_t j = nd; j-- > 0;) out[o++] = AL[digits[j]];
    zb_json_str(b, out, o);
}

typedef struct { const uint8_t *p, *end; } cbor;

/* reads major type and argument; returns -1 on error */
static int cbor_head(cbor *c, uint64_t *arg) {
    if (c->p >= c->end) return -1;
    uint8_t ib = *c->p++;
    int mt = ib >> 5, ai = ib & 31;
    if (ai < 24) *arg = (uint64_t)ai;
    else if (ai == 24) { if (c->end - c->p < 1) return -1; *arg = c->p[0]; c->p += 1; }
    else if (ai == 25) { if (c->end - c->p < 2) return -1; *arg = (uint64_t)c->p[0] << 8 | c->p[1]; c->p += 2; }
    else if (mt == 7 && (ai == 20 || ai == 21)) { *arg = (uint64_t)ai; }
    else return -1;
    return mt;
}

/* Solidity-style CBOR metadata trailer. Writes "metadata":{...} or null. */
static int parse_metadata(zbuf *b, const uint8_t *code, size_t len, size_t *code_end) {
    *code_end = len;
    if (len < 2) return 0;
    size_t L = (size_t)code[len - 2] << 8 | code[len - 1];
    if (L < 1 || L + 2 > len) return 0;
    cbor c = {code + len - 2 - L, code + len - 2};
    uint64_t n;
    if (cbor_head(&c, &n) != 5 || n == 0 || n > 16) return 0;
    zbuf m; zb_init(&m);
    zb_puts(&m, "{");
    for (uint64_t i = 0; i < n; i++) {
        uint64_t kl, vl;
        if (cbor_head(&c, &kl) != 3 || kl > 32 || (uint64_t)(c.end - c.p) < kl) goto bad;
        const char *key = (const char *)c.p; c.p += kl;
        if (i) zb_putc(&m, ',');
        zb_json_str(&m, key, (size_t)kl);
        zb_putc(&m, ':');
        int mt = cbor_head(&c, &vl);
        if (mt == 2 || mt == 3) {
            if ((uint64_t)(c.end - c.p) < vl) goto bad;
            const uint8_t *v = c.p; c.p += vl;
            if (mt == 3) { if (!utf8_valid(v, (size_t)vl)) goto bad; zb_json_str(&m, (const char *)v, (size_t)vl); }
            else if (kl == 4 && !memcmp(key, "solc", 4) && vl == 3) zb_printf(&m, "\"%u.%u.%u\"", v[0], v[1], v[2]);
            else if (kl == 4 && !memcmp(key, "ipfs", 4) && vl == 34) {
                zb_puts(&m, "{\"multihash\":"); zb_hex(&m, v, 34); zb_puts(&m, ",\"cidv0\":"); base58(&m, v, 34); zb_puts(&m, "}");
            } else zb_hex(&m, v, (size_t)vl);
        } else if (mt == 7) zb_puts(&m, vl == 21 ? "true" : "false");
        else if (mt == 0) zb_printf(&m, "%llu", (unsigned long long)vl);
        else goto bad;
    }
    if (c.p != c.end) goto bad;
    zb_puts(&m, "}");
    if (m.oom) goto bad;
    zb_puts(b, ",\"metadata\":{\"offset\":");
    zb_printf(b, "%zu,\"length\":%zu,\"fields\":", len - 2 - L, L + 2);
    zb_putn(b, m.p, m.len);
    zb_putc(b, '}');
    zb_free(&m);
    *code_end = len - 2 - L;
    return 1;
bad:
    zb_free(&m);
    return 0;
}

typedef struct { size_t pc; uint8_t op; size_t imm_len; const uint8_t *imm; } insn;

static int imm_to_size(const insn *x, size_t *v) {
    if (x->imm_len > 8) { for (size_t i = 0; i + 8 < x->imm_len; i++) if (x->imm[i]) return 0; }
    uint64_t r = 0;
    for (size_t i = 0; i < x->imm_len; i++) r = r << 8 | x->imm[i];
    *v = (size_t)r;
    return r <= (uint64_t)ZEVM_MAX_INPUT;
}

char *zevm_analyze(const uint8_t *code, size_t len) {
    if (!code && len) return zevm_error_json("null argument");
    if (len > ZEVM_MAX_INPUT) return zevm_error_json("input too large");
    init_ops();
    zbuf b; zb_init(&b);
    zb_printf(&b, "{\"ok\":true,\"size\":%zu", len);

    uint8_t h[32]; zevm_keccak256(code, len, h);
    zb_puts(&b, ",\"codehash\":"); zb_hex(&b, h, 32);

    /* well-known fixed shapes first */
    static const uint8_t P1167_PRE[10] = {0x36, 0x3d, 0x3d, 0x37, 0x3d, 0x3d, 0x3d, 0x36, 0x3d, 0x73};
    static const uint8_t P1167_POST[15] = {0x5a, 0xf4, 0x3d, 0x82, 0x80, 0x3e, 0x90, 0x3d, 0x91, 0x60, 0x2b, 0x57, 0xfd, 0x5b, 0xf3};
    zb_puts(&b, ",\"pattern\":");
    if (len == 23 && code[0] == 0xef && code[1] == 0x01 && code[2] == 0x00) {
        zb_puts(&b, "{\"kind\":\"eip7702-delegation\",\"target\":"); zb_hex(&b, code + 3, 20); zb_puts(&b, "}");
    } else if (len == 45 && !memcmp(code, P1167_PRE, 10) && !memcmp(code + 30, P1167_POST, 15)) {
        zb_puts(&b, "{\"kind\":\"eip1167-minimal-proxy\",\"implementation\":"); zb_hex(&b, code + 10, 20); zb_puts(&b, "}");
    } else if (len >= 2 && code[0] == 0xef && code[1] == 0x00) {
        zb_puts(&b, "{\"kind\":\"eof-container\",\"note\":\"EOF (EIP-3540) is not analysed by this engine\"}");
    } else zb_puts(&b, "null");

    size_t code_end;
    if (!parse_metadata(&b, code, len, &code_end)) zb_puts(&b, ",\"metadata\":null");

    /* linear sweep over the code region */
    size_t cap = code_end ? code_end : 1;
    insn *ins = malloc(cap * sizeof *ins);
    uint8_t *isdest = calloc(code_end ? code_end : 1, 1);
    if (!ins || !isdest) { free(ins); free(isdest); zb_free(&b); return NULL; }
    size_t ni = 0;
    size_t counts[256]; memset(counts, 0, sizeof counts);
    int max_fork = F_FRONTIER; size_t unknown = 0; int trunc = 0;
    for (size_t pc = 0; pc < code_end;) {
        uint8_t op = code[pc];
        insn *x = &ins[ni++];
        x->pc = pc; x->op = op; x->imm = code + pc + 1;
        size_t n = OPS[op].imm, avail = code_end - pc - 1;
        x->imm_len = n < avail ? n : avail;
        if (x->imm_len < n) trunc = 1;
        counts[op]++;
        if (!OPS[op].known) unknown++;
        else if (OPS[op].fork > max_fork) max_fork = OPS[op].fork;
        if (op == 0x5b) isdest[pc] = 1;
        pc += 1 + n;
    }
    zb_printf(&b, ",\"code_size\":%zu,\"instruction_count\":%zu,\"unknown_opcodes\":%zu,\"truncated_push\":%s",
              code_end, ni, unknown, trunc ? "true" : "false");
    zb_printf(&b, ",\"min_fork\":\"%s\"", FORK_NAMES[max_fork]);

    /* fork-gated opcodes actually present */
    zb_puts(&b, ",\"fork_features\":[");
    int first = 1;
    for (int op = 0; op < 256; op++)
        if (counts[op] && OPS[op].known && OPS[op].fork > F_FRONTIER) {
            if (!first) { zb_putc(&b, ','); } first = 0;
            zb_printf(&b, "{\"op\":\"%s\",\"fork\":\"%s\",\"count\":%zu}", OPS[op].name, FORK_NAMES[OPS[op].fork], counts[op]);
        }
    zb_puts(&b, "]");

    /* security-relevant opcodes with first occurrences */
    static const uint8_t NOTABLE[] = {0xff, 0xf4, 0xf2, 0xf5, 0xf0, 0x32, 0x5d, 0xf1, 0xfa, 0x55};
    zb_puts(&b, ",\"notable_opcodes\":[");
    first = 1;
    for (size_t k = 0; k < sizeof NOTABLE; k++) {
        uint8_t op = NOTABLE[k];
        if (!counts[op]) continue;
        if (!first) { zb_putc(&b, ','); } first = 0;
        zb_printf(&b, "{\"op\":\"%s\",\"count\":%zu,\"pcs\":[", OPS[op].name, counts[op]);
        size_t shown = 0;
        for (size_t i = 0; i < ni && shown < 16; i++) if (ins[i].op == op) zb_printf(&b, "%s%zu", shown++ ? "," : "", ins[i].pc);
        zb_puts(&b, "]}");
    }
    zb_puts(&b, "]");

    /* dispatcher selectors: [DUP1|DUP2]? PUSH4 sel [DUP2]? EQ PUSHn dest JUMPI */
    zb_puts(&b, ",\"selectors\":[");
    size_t nsel = 0;
    enum { SEL_CAP = 4096 };
    static __thread uint32_t seen[SEL_CAP];
    size_t nseen = 0;
    for (size_t i = 0; i < ni; i++) {
        if (ins[i].op != 0x63 || ins[i].imm_len != 4) continue;
        size_t j = i + 1;
        if (j < ni && ins[j].op == 0x81) j++;
        if (j + 2 >= ni || ins[j].op != 0x14) continue;
        const insn *pd = &ins[j + 1], *ji = &ins[j + 2];
        if (pd->op < 0x60 || pd->op > 0x7f || ji->op != 0x57) continue;
        const uint8_t *s = ins[i].imm;
        uint32_t sv = (uint32_t)s[0] << 24 | (uint32_t)s[1] << 16 | (uint32_t)s[2] << 8 | s[3];
        int dup = 0;
        for (size_t k = 0; k < nseen; k++) if (seen[k] == sv) { dup = 1; break; }
        if (dup) continue;
        if (nseen == SEL_CAP) break;
        seen[nseen++] = sv;
        size_t dest = 0;
        int dv = imm_to_size(pd, &dest) && dest < code_end && isdest[dest];
        if (nsel++) zb_putc(&b, ',');
        zb_puts(&b, "{\"selector\":"); zb_hex(&b, s, 4);
        zb_printf(&b, ",\"pc\":%zu,\"target\":%zu,\"target_valid\":%s}", ins[i].pc, dest, dv ? "true" : "false");
        if (b.oom) break;
    }
    zb_printf(&b, "],\"selector_count\":%zu", nsel);

    /* jumpdests, blocks, static jumps */
    size_t ndest = 0, blocks = ni ? 1 : 0, sj = 0, sj_bad = 0;
    for (size_t i = 0; i < ni; i++) {
        uint8_t op = ins[i].op;
        if (op == 0x5b) { ndest++; if (i) { uint8_t p = ins[i - 1].op; if (!(p == 0x56 || p == 0x57 || p == 0x00 || p == 0xf3 || p == 0xfd || p == 0xfe || p == 0xff)) blocks++; } }
        if ((op == 0x56 || op == 0x57 || op == 0x00 || op == 0xf3 || op == 0xfd || op == 0xfe || op == 0xff) && i + 1 < ni) blocks++;
    }
    zb_printf(&b, ",\"jumpdest_count\":%zu,\"basic_blocks\":%zu", ndest, blocks);
    zb_puts(&b, ",\"invalid_static_jumps\":[");
    for (size_t i = 1; i < ni; i++) {
        if (ins[i].op != 0x56 && ins[i].op != 0x57) continue;
        const insn *p = &ins[i - 1];
        if (p->op < 0x60 || p->op > 0x7f) continue;
        sj++;
        size_t t = 0;
        int ok = imm_to_size(p, &t) && t < code_end && isdest[t];
        if (!ok) { if (sj_bad < 64) zb_printf(&b, "%s{\"pc\":%zu,\"target\":%zu}", sj_bad ? "," : "", ins[i].pc, t); sj_bad++; }
    }
    zb_printf(&b, "],\"static_jumps\":%zu,\"invalid_static_jump_count\":%zu", sj, sj_bad);

    zb_puts(&b, ",\"opcode_histogram\":{");
    first = 1;
    for (int op = 0; op < 256; op++) if (counts[op]) {
        if (!first) { zb_putc(&b, ','); } first = 0;
        put_opname(&b, (uint8_t)op);
        zb_printf(&b, ":%zu", counts[op]);
    }
    zb_puts(&b, "}}");
    free(ins); free(isdest);
    return zb_finish(&b);
}
