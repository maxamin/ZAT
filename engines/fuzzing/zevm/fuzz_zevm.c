/* ZPORT-005: libFuzzer harness for libzevm. Input layout:
 *   byte 0      selects the entry point
 *   bytes 1..k  NUL-terminated signature (for ABI modes)
 *   rest        payload
 * Every result must be a well-formed {"ok":...} JSON object; crashes/leaks/UB are bugs. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "zevm.h"

static void check(char *j) {
    if (!j) return; /* OOM is allowed */
    if (strncmp(j, "{\"ok\":", 6) != 0) abort();
    size_t n = strlen(j);
    if (n == 0 || j[n - 1] != '}') abort();
    int depth = 0, instr = 0;
    for (size_t i = 0; i < n; i++) { /* cheap structural check: balanced braces/brackets outside strings */
        char c = j[i];
        if (instr) { if (c == '\\') i++; else if (c == '"') instr = 0; continue; }
        if (c == '"') instr = 1;
        else if (c == '{' || c == '[') depth++;
        else if (c == '}' || c == ']') { if (--depth < 0) abort(); }
        else if ((unsigned char)c < 0x20) abort();
    }
    if (depth != 0 || instr) abort();
    zevm_free(j);
}

static const char *SIGS[] = {"f(uint256)", "f(bytes)", "f(string[])", "f((uint8,bytes)[2][])", "f(address[3],bool)",
                             "f(int24,bytes7,(string,(uint256[],bytes)[]))"};

int LLVMFuzzerTestOneInput(const uint8_t *d, size_t n) {
    if (n < 1) return 0;
    uint8_t mode = d[0] % 6;
    const uint8_t *p = d + 1; size_t m = n - 1;
    if (mode == 0 || mode == 1) { /* fuzzed signature text + payload */
        const uint8_t *z = memchr(p, 0, m);
        if (!z) return 0;
        char *sig = strndup((const char *)p, (size_t)(z - p));
        size_t off = (size_t)(z - p) + 1;
        check(mode == 0 ? zevm_abi_decode_params(sig, p + off, m - off, 0) : zevm_signature_info(sig));
        free(sig);
    } else if (mode == 2) { /* fixed nested signatures, fuzzed payload, strict + lenient */
        if (m < 1) return 0;
        const char *s = SIGS[p[0] % (sizeof SIGS / sizeof *SIGS)];
        char tup[128]; strcpy(tup, s + 1); /* "(…)" */
        check(zevm_abi_decode_params(tup, p + 1, m - 1, 0));
        check(zevm_abi_decode_params(tup, p + 1, m - 1, ZEVM_ABI_LENIENT));
    } else if (mode == 3) check(zevm_disassemble(p, m));
    else if (mode == 4) check(zevm_analyze(p, m));
    else { uint8_t h[32]; zevm_keccak256(p, m, h); char hx[65]; zevm_hex_encode(h, 32, hx); if (strlen(hx) != 64) abort(); }
    return 0;
}
