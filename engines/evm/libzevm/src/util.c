#include "internal.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void zevm_free(void *p) { free(p); }
const char *zevm_version(void) { return ZEVM_VERSION; }

void zb_init(zbuf *b) { b->p = NULL; b->len = b->cap = 0; b->oom = 0; }

static int zb_reserve(zbuf *b, size_t extra) {
    if (b->oom) return 0;
    if (extra > ((size_t)-1) / 2 - b->len) { b->oom = 1; return 0; }
    size_t need = b->len + extra + 1;
    if (need <= b->cap) return 1;
    size_t nc = b->cap ? b->cap : 256;
    while (nc < need) nc *= 2;
    char *np = realloc(b->p, nc);
    if (!np) { b->oom = 1; return 0; }
    b->p = np; b->cap = nc;
    return 1;
}

void zb_putn(zbuf *b, const char *s, size_t n) {
    if (!zb_reserve(b, n)) return;
    memcpy(b->p + b->len, s, n);
    b->len += n;
    b->p[b->len] = 0;
}
void zb_putc(zbuf *b, char c) { zb_putn(b, &c, 1); }
void zb_puts(zbuf *b, const char *s) { zb_putn(b, s, strlen(s)); }

void zb_printf(zbuf *b, const char *fmt, ...) {
    char tmp[512];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(tmp, sizeof tmp, fmt, ap);
    va_end(ap);
    if (n < 0) { b->oom = 1; return; }
    if ((size_t)n < sizeof tmp) { zb_putn(b, tmp, (size_t)n); return; }
    if (!zb_reserve(b, (size_t)n)) return;
    va_start(ap, fmt);
    vsnprintf(b->p + b->len, (size_t)n + 1, fmt, ap);
    va_end(ap);
    b->len += (size_t)n;
}

void zb_json_str(zbuf *b, const char *s, size_t n) {
    static const char hx[] = "0123456789abcdef";
    zb_putc(b, '"');
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        switch (c) {
        case '"': zb_puts(b, "\\\""); break;
        case '\\': zb_puts(b, "\\\\"); break;
        case '\n': zb_puts(b, "\\n"); break;
        case '\r': zb_puts(b, "\\r"); break;
        case '\t': zb_puts(b, "\\t"); break;
        default:
            if (c < 0x20 || c == 0x7f) {
                char e[7] = {'\\', 'u', '0', '0', hx[c >> 4], hx[c & 15], 0};
                zb_puts(b, e);
            } else zb_putc(b, (char)c);
        }
    }
    zb_putc(b, '"');
}

void zevm_hex_encode(const uint8_t *in, size_t len, char *out) {
    static const char hx[] = "0123456789abcdef";
    for (size_t i = 0; i < len; i++) { out[2 * i] = hx[in[i] >> 4]; out[2 * i + 1] = hx[in[i] & 15]; }
    out[2 * len] = 0;
}

void zb_hex(zbuf *b, const uint8_t *d, size_t n) {
    static const char hx[] = "0123456789abcdef";
    if (n > ((size_t)-1) / 4) { b->oom = 1; return; }
    if (!zb_reserve(b, 2 * n + 4)) return;
    char *o = b->p + b->len;
    *o++ = '"'; *o++ = '0'; *o++ = 'x';
    for (size_t i = 0; i < n; i++) { *o++ = hx[d[i] >> 4]; *o++ = hx[d[i] & 15]; }
    *o++ = '"';
    b->len += 2 * n + 4;
    b->p[b->len] = 0;
}

char *zb_finish(zbuf *b) {
    if (b->oom) { zb_free(b); return NULL; }
    if (!b->p) { zb_reserve(b, 0); if (b->oom) return NULL; b->p[0] = 0; }
    char *r = b->p; b->p = NULL;
    return r;
}
void zb_free(zbuf *b) { free(b->p); b->p = NULL; b->len = b->cap = 0; }

char *zevm_error_json(const char *fmt, ...) {
    char msg[512];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(msg, sizeof msg, fmt, ap);
    va_end(ap);
    zbuf b; zb_init(&b);
    zb_puts(&b, "{\"ok\":false,\"error\":");
    zb_json_str(&b, msg, strlen(msg));
    zb_puts(&b, "}");
    return zb_finish(&b);
}

static int hexval(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

long zevm_hex_decode(const char *hex, uint8_t *out, size_t out_cap) {
    if (!hex) return -1;
    const char *p = hex;
    while (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r') p++;
    if (p[0] == '0' && (p[1] == 'x' || p[1] == 'X')) p += 2;
    size_t n = 0;
    int hi = -1;
    for (; *p; p++) {
        int c = (unsigned char)*p;
        if (c == ' ' || c == '\t' || c == '\n' || c == '\r') continue;
        int v = hexval(c);
        if (v < 0) return -1;
        if (hi < 0) hi = v;
        else {
            if (n >= out_cap) return -1;
            out[n++] = (uint8_t)(hi << 4 | v);
            hi = -1;
        }
    }
    if (hi >= 0) return -1; /* odd number of digits */
    if (n > (size_t)0x7fffffff) return -1;
    return (long)n;
}

void u256_to_dec(const uint8_t w[32], char *out) {
    uint8_t t[32];
    memcpy(t, w, 32);
    char rev[80];
    int n = 0;
    for (;;) {
        int zero = 1;
        unsigned rem = 0;
        for (int i = 0; i < 32; i++) {
            unsigned cur = (rem << 8) | t[i];
            t[i] = (uint8_t)(cur / 10);
            rem = cur % 10;
            if (t[i]) zero = 0;
        }
        rev[n++] = (char)('0' + rem);
        if (zero) break;
    }
    for (int i = 0; i < n; i++) out[i] = rev[n - 1 - i];
    out[n] = 0;
}

int utf8_valid(const uint8_t *s, size_t n) {
    size_t i = 0;
    while (i < n) {
        uint8_t c = s[i];
        if (c < 0x80) { i++; continue; }
        size_t k; uint32_t cp, min;
        if ((c & 0xe0) == 0xc0) { k = 1; cp = c & 0x1f; min = 0x80; }
        else if ((c & 0xf0) == 0xe0) { k = 2; cp = c & 0x0f; min = 0x800; }
        else if ((c & 0xf8) == 0xf0) { k = 3; cp = c & 0x07; min = 0x10000; }
        else return 0;
        if (n - i <= k) return 0; /* need k continuation bytes after s[i] */
        for (size_t j = 1; j <= k; j++) {
            if ((s[i + j] & 0xc0) != 0x80) return 0;
            cp = cp << 6 | (s[i + j] & 0x3f);
        }
        if (cp < min || cp > 0x10ffff || (cp >= 0xd800 && cp <= 0xdfff)) return 0;
        i += k + 1;
    }
    return 1;
}
