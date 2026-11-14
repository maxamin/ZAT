/* zevm — command-line front end for libzevm (host and Android ARM64 builds). */
#include "zevm.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int usage(void) {
    fprintf(stderr,
        "zevm %s\n"
        "usage: zevm sig <signature>\n"
        "       zevm decode [--lenient] <signature> <HEX|@file>\n"
        "       zevm params [--lenient] <(types)> <HEX|@file>\n"
        "       zevm disasm <HEX|@file>\n"
        "       zevm analyze <HEX|@file>\n"
        "       zevm keccak <HEX|@file> | zevm keccak --text <string>\n"
        "       zevm batch <file|->   (TAB-separated requests, JSON lines out)\n"
        "@file reads hex text from a file (@- = stdin); --raw-file reads binary.\n", zevm_version());
    return 2;
}

static char *slurp(const char *path, size_t *n) {
    FILE *f = strcmp(path, "-") ? fopen(path, "rb") : stdin;
    if (!f) return NULL;
    size_t cap = 1 << 16, len = 0;
    char *b = malloc(cap + 1);
    while (b) {
        size_t r = fread(b + len, 1, cap - len, f);
        len += r;
        if (len > 2 * (size_t)ZEVM_MAX_INPUT + 64) { free(b); b = NULL; break; }
        if (r == 0) break;
        if (len == cap) { char *nb = realloc(b, 2 * cap + 1); if (!nb) { free(b); b = NULL; break; } b = nb; cap *= 2; }
    }
    if (f != stdin) fclose(f);
    if (b) { b[len] = 0; *n = len; }
    return b;
}

/* returns heap buffer with decoded bytes */
static uint8_t *get_bytes(const char *arg, int raw, size_t *len) {
    size_t n = 0;
    char *txt = NULL;
    if (arg[0] == '@') { txt = slurp(arg + 1, &n); if (!txt) { fprintf(stderr, "cannot read %s\n", arg + 1); return NULL; } }
    if (raw) { *len = n; return (uint8_t *)txt; }
    const char *h = txt ? txt : arg;
    size_t cap = strlen(h) / 2 + 1;
    uint8_t *out = malloc(cap);
    long r = out ? zevm_hex_decode(h, out, cap) : -1;
    free(txt);
    if (r < 0) { free(out); fprintf(stderr, "malformed hex input\n"); return NULL; }
    *len = (size_t)r;
    return out;
}

static int emit(char *j) {
    if (!j) { fprintf(stderr, "out of memory\n"); return 3; }
    puts(j);
    int ok = strncmp(j, "{\"ok\":true", 10) == 0;
    zevm_free(j);
    return ok ? 0 : 1;
}

/* batch: one TAB-separated request per line, one JSON result per line.
 *   sig\tSIGNATURE | decode\tSIG\tHEX[\tlenient] | params\tTYPES\tHEX[\tlenient]
 *   disasm\tHEX | analyze\tHEX | keccak\tHEX                                  */
static int batch(const char *path) {
    size_t n; char *all = slurp(path, &n);
    if (!all) { fprintf(stderr, "cannot read %s\n", path); return 1; }
    char *save = NULL;
    for (char *line = strtok_r(all, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
        char *f[4] = {0}; int nf = 0;
        for (char *p = line; nf < 4;) { f[nf++] = p; char *t = strchr(p, '\t'); if (!t) break; *t = 0; p = t + 1; }
        size_t cr = strlen(f[nf - 1]); if (cr && f[nf - 1][cr - 1] == '\r') f[nf - 1][cr - 1] = 0;
        char *j = NULL;
        uint8_t *d = NULL; size_t dl = 0;
        const char *hex = (!strcmp(f[0], "decode") || !strcmp(f[0], "params")) ? (nf > 2 ? f[2] : NULL) : (nf > 1 ? f[1] : NULL);
        if (strcmp(f[0], "sig") && hex) {
            size_t cap = strlen(hex) / 2 + 1; d = malloc(cap);
            long r = d ? zevm_hex_decode(hex, d, cap) : -1;
            if (r < 0) { free(d); d = NULL; puts("{\"ok\":false,\"error\":\"malformed hex input\"}"); continue; }
            dl = (size_t)r;
        }
        uint32_t fl = (nf > 3 && !strcmp(f[3], "lenient")) ? ZEVM_ABI_LENIENT : 0;
        if (!strcmp(f[0], "sig") && nf > 1) j = zevm_signature_info(f[1]);
        else if (!strcmp(f[0], "decode") && d) j = zevm_abi_decode_calldata(f[1], d, dl, fl);
        else if (!strcmp(f[0], "params") && d) j = zevm_abi_decode_params(f[1], d, dl, fl);
        else if (!strcmp(f[0], "disasm") && d) j = zevm_disassemble(d, dl);
        else if (!strcmp(f[0], "analyze") && d) j = zevm_analyze(d, dl);
        else if (!strcmp(f[0], "keccak") && d) {
            uint8_t h[32]; char hx[65]; zevm_keccak256(d, dl, h); zevm_hex_encode(h, 32, hx);
            printf("{\"ok\":true,\"hash\":\"0x%s\"}\n", hx);
        } else puts("{\"ok\":false,\"error\":\"bad batch request\"}");
        if (j) { puts(j); zevm_free(j); }
        free(d);
    }
    free(all);
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "batch")) return batch(argv[2]);
    if (argc < 3) return usage();
    const char *cmd = argv[1];
    int ai = 2; uint32_t flags = 0; int raw = 0;
    while (ai < argc && argv[ai][0] == '-' && argv[ai][1] == '-') {
        if (!strcmp(argv[ai], "--lenient")) flags |= ZEVM_ABI_LENIENT;
        else if (!strcmp(argv[ai], "--raw-file")) raw = 1;
        else if (!strcmp(argv[ai], "--text")) break;
        else return usage();
        ai++;
    }
    size_t n = 0; uint8_t *d = NULL; int rc;
    if (!strcmp(cmd, "sig") && ai < argc) return emit(zevm_signature_info(argv[ai]));
    if (!strcmp(cmd, "keccak") && ai < argc) {
        uint8_t h[32]; char hx[65];
        if (!strcmp(argv[ai], "--text") && ai + 1 < argc) zevm_keccak256((const uint8_t *)argv[ai + 1], strlen(argv[ai + 1]), h);
        else { if (!(d = get_bytes(argv[ai], raw, &n))) return 1; zevm_keccak256(d, n, h); free(d); }
        zevm_hex_encode(h, 32, hx); printf("0x%s\n", hx);
        return 0;
    }
    if ((!strcmp(cmd, "decode") || !strcmp(cmd, "params")) && ai + 1 < argc) {
        if (!(d = get_bytes(argv[ai + 1], raw, &n))) return 1;
        rc = emit(cmd[0] == 'd' ? zevm_abi_decode_calldata(argv[ai], d, n, flags) : zevm_abi_decode_params(argv[ai], d, n, flags));
        free(d); return rc;
    }
    if ((!strcmp(cmd, "disasm") || !strcmp(cmd, "analyze")) && ai < argc) {
        if (!(d = get_bytes(argv[ai], raw, &n))) return 1;
        rc = emit(cmd[0] == 'd' ? zevm_disassemble(d, n) : zevm_analyze(d, n));
        free(d); return rc;
    }
    return usage();
}
