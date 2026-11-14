/* Solidity contract ABI v2 decoder driven by a textual signature.
 * Spec: https://docs.soliditylang.org/en/latest/abi-spec.html
 * Supported: uint<M>, int<M>, address, bool, bytes<M>, bytes, string,
 * function (as bytes24), T[k], T[], tuples (nested). Not supported: fixed/ufixed. */
#include "internal.h"
#include <ctype.h>
#include <stdlib.h>
#include <string.h>

typedef enum { T_UINT, T_INT, T_ADDR, T_BOOL, T_BYTESN, T_FUNC, T_BYTES, T_STRING, T_ADYN, T_AFIX, T_TUPLE } kind_t;

typedef struct atype {
    kind_t k;
    unsigned m;           /* bits for int/uint, size for bytesN */
    size_t n;             /* fixed array length / tuple arity */
    struct atype *elem;   /* arrays */
    struct atype **kids;  /* tuples */
} atype;

static void type_free(atype *t) {
    if (!t) return;
    type_free(t->elem);
    for (size_t i = 0; i < t->n && t->k == T_TUPLE; i++) type_free(t->kids[i]);
    free(t->kids);
    free(t);
}

typedef struct { const char *s; size_t i, len; char err[160]; } parser;

static void skip_ws(parser *p) { while (p->i < p->len && isspace((unsigned char)p->s[p->i])) p->i++; }
static int is_id0(int c) { return isalpha(c) || c == '_' || c == '$'; }
static int is_id(int c) { return isalnum(c) || c == '_' || c == '$'; }

static atype *parse_type(parser *p, unsigned depth);

static atype *mk(kind_t k) { atype *t = calloc(1, sizeof *t); if (t) t->k = k; return t; }

/* parses "( T [name], T [name] ... )" — p->i at '(' */
static atype *parse_tuple(parser *p, unsigned depth) {
    atype *t = mk(T_TUPLE);
    if (!t) { snprintf(p->err, sizeof p->err, "out of memory"); return NULL; }
    p->i++; /* ( */
    skip_ws(p);
    if (p->i < p->len && p->s[p->i] == ')') { p->i++; return t; }
    for (;;) {
        atype *c = parse_type(p, depth + 1);
        if (!c) { type_free(t); return NULL; }
        atype **nk = realloc(t->kids, (t->n + 1) * sizeof *nk);
        if (!nk) { type_free(c); type_free(t); snprintf(p->err, sizeof p->err, "out of memory"); return NULL; }
        t->kids = nk; t->kids[t->n++] = c;
        /* optional parameter name / data location words, each preceded by
         * whitespace, e.g. "uint256[] calldata amounts" */
        for (int w = 0; w < 3; w++) {
            size_t before = p->i;
            skip_ws(p);
            if (p->i == before || p->i >= p->len || !is_id0((unsigned char)p->s[p->i])) break;
            while (p->i < p->len && is_id((unsigned char)p->s[p->i])) p->i++;
        }
        skip_ws(p);
        if (p->i >= p->len) { snprintf(p->err, sizeof p->err, "unterminated tuple"); type_free(t); return NULL; }
        if (p->s[p->i] == ',') { p->i++; skip_ws(p); continue; }
        if (p->s[p->i] == ')') { p->i++; return t; }
        snprintf(p->err, sizeof p->err, "unexpected '%c' at %zu", p->s[p->i], p->i);
        type_free(t); return NULL;
    }
}

static int parse_uint_suffix(parser *p, unsigned *out, int *present) {
    unsigned v = 0; size_t st = p->i;
    while (p->i < p->len && isdigit((unsigned char)p->s[p->i])) {
        if (v > 100000) return 0;
        v = v * 10 + (unsigned)(p->s[p->i] - '0');
        p->i++;
    }
    *present = p->i > st;
    if (*present && p->s[st] == '0' && p->i - st > 1) return 0; /* no leading zeros */
    *out = v;
    return 1;
}

static atype *parse_type(parser *p, unsigned depth) {
    if (depth > ZEVM_MAX_DEPTH) { snprintf(p->err, sizeof p->err, "type nesting too deep"); return NULL; }
    skip_ws(p);
    atype *t = NULL;
    if (p->i < p->len && p->s[p->i] == '(') t = parse_tuple(p, depth);
    else {
        size_t st = p->i;
        while (p->i < p->len && isalpha((unsigned char)p->s[p->i])) p->i++;
        size_t wl = p->i - st;
        const char *w = p->s + st;
        unsigned m = 0; int has = 0;
#define IS(lit) (wl == sizeof(lit) - 1 && memcmp(w, lit, wl) == 0)
        if (IS("tuple") && p->i < p->len && p->s[p->i] == '(') t = parse_tuple(p, depth);
        else if (IS("uint") || IS("int")) {
            if (!parse_uint_suffix(p, &m, &has)) goto bad;
            if (!has) m = 256;
            if (m == 0 || m > 256 || m % 8) goto bad;
            t = mk(IS("uint") ? T_UINT : T_INT);
            if (t) t->m = m;
        } else if (IS("bytes")) {
            if (!parse_uint_suffix(p, &m, &has)) goto bad;
            if (has && (m == 0 || m > 32)) goto bad;
            t = mk(has ? T_BYTESN : T_BYTES);
            if (t) t->m = m;
        } else if (IS("address")) t = mk(T_ADDR);
        else if (IS("bool")) t = mk(T_BOOL);
        else if (IS("string")) t = mk(T_STRING);
        else if (IS("function")) { t = mk(T_FUNC); if (t) t->m = 24; }
        else if (IS("fixed") || IS("ufixed")) { snprintf(p->err, sizeof p->err, "fixed/ufixed types are not supported"); return NULL; }
        else goto bad;
#undef IS
        if (!t && !p->err[0]) snprintf(p->err, sizeof p->err, "out of memory");
    }
    if (!t) return NULL;
    /* array suffixes */
    while (p->i < p->len && p->s[p->i] == '[') {
        p->i++;
        unsigned m = 0; int has = 0;
        size_t st = p->i;
        unsigned long long v = 0;
        while (p->i < p->len && isdigit((unsigned char)p->s[p->i])) {
            v = v * 10 + (unsigned)(p->s[p->i] - '0');
            if (v > ZEVM_MAX_ELEMENTS) { snprintf(p->err, sizeof p->err, "fixed array length too large"); type_free(t); return NULL; }
            p->i++;
        }
        has = p->i > st; (void)m;
        if (p->i >= p->len || p->s[p->i] != ']') { snprintf(p->err, sizeof p->err, "bad array suffix at %zu", p->i); type_free(t); return NULL; }
        p->i++;
        atype *a = mk(has ? T_AFIX : T_ADYN);
        if (!a) { type_free(t); snprintf(p->err, sizeof p->err, "out of memory"); return NULL; }
        a->elem = t; a->n = has ? (size_t)v : 0;
        t = a;
        if (++depth > ZEVM_MAX_DEPTH) { snprintf(p->err, sizeof p->err, "type nesting too deep"); type_free(t); return NULL; }
    }
    return t;
bad:
    snprintf(p->err, sizeof p->err, "unknown or invalid type at offset %zu", p->i);
    return NULL;
}

static void canon(zbuf *b, const atype *t) {
    switch (t->k) {
    case T_UINT: zb_printf(b, "uint%u", t->m); break;
    case T_INT: zb_printf(b, "int%u", t->m); break;
    case T_ADDR: zb_puts(b, "address"); break;
    case T_BOOL: zb_puts(b, "bool"); break;
    case T_BYTESN: zb_printf(b, "bytes%u", t->m); break;
    case T_FUNC: zb_puts(b, "function"); break;
    case T_BYTES: zb_puts(b, "bytes"); break;
    case T_STRING: zb_puts(b, "string"); break;
    case T_ADYN: canon(b, t->elem); zb_puts(b, "[]"); break;
    case T_AFIX: canon(b, t->elem); zb_printf(b, "[%zu]", t->n); break;
    case T_TUPLE:
        zb_putc(b, '(');
        for (size_t i = 0; i < t->n; i++) { if (i) zb_putc(b, ','); canon(b, t->kids[i]); }
        zb_putc(b, ')');
        break;
    }
}

static int is_dynamic(const atype *t) {
    switch (t->k) {
    case T_BYTES: case T_STRING: case T_ADYN: return 1;
    case T_AFIX: return is_dynamic(t->elem);
    case T_TUPLE: for (size_t i = 0; i < t->n; i++) if (is_dynamic(t->kids[i])) return 1; return 0;
    default: return 0;
    }
}

/* encoded head size; saturates at SIZE_MAX */
static size_t head_size(const atype *t) {
    if (is_dynamic(t)) return 32;
    if (t->k == T_AFIX) {
        size_t e = head_size(t->elem);
        if (e && t->n > ((size_t)-1) / e) return (size_t)-1;
        return e * t->n;
    }
    if (t->k == T_TUPLE) {
        size_t s = 0;
        for (size_t i = 0; i < t->n; i++) {
            size_t h = head_size(t->kids[i]);
            if (h > ((size_t)-1) - s) return (size_t)-1;
            s += h;
        }
        return s;
    }
    return 32;
}

/* ---------------- decoding ---------------- */
typedef struct {
    const uint8_t *d; size_t len;
    uint32_t flags;
    size_t elements;
    zbuf *out;
    char err[200];
    zbuf warn; size_t nwarn;
} dctx;

static int fail(dctx *c, const char *msg, size_t at) {
    if (!c->err[0]) snprintf(c->err, sizeof c->err, "%s (at byte %zu)", msg, at);
    return 0;
}

/* strict violation: error unless lenient, where it becomes a warning */
static int violation(dctx *c, const char *msg, size_t at) {
    if (!(c->flags & ZEVM_ABI_LENIENT)) return fail(c, msg, at);
    if (c->nwarn < 64) {
        char tmp[200];
        snprintf(tmp, sizeof tmp, "%s (at byte %zu)", msg, at);
        if (c->nwarn) zb_putc(&c->warn, ',');
        zb_json_str(&c->warn, tmp, strlen(tmp));
    }
    c->nwarn++;
    return 1;
}

static const uint8_t *word(dctx *c, size_t at) {
    if (at > c->len || c->len - at < 32) { fail(c, "insufficient data", at); return NULL; }
    return c->d + at;
}

/* reads a word that must encode a small integer (offset/length) */
static int read_size(dctx *c, size_t at, size_t *v) {
    const uint8_t *w = word(c, at);
    if (!w) return 0;
    for (int i = 0; i < 24; i++) if (w[i]) return fail(c, "offset/length out of range", at);
    uint64_t x = 0;
    for (int i = 24; i < 32; i++) x = x << 8 | w[i];
    if (x > c->len) return fail(c, "offset/length exceeds data size", at);
    *v = (size_t)x;
    return 1;
}

static int decode_at(dctx *c, const atype *t, size_t at, unsigned depth);

static int decode_seq(dctx *c, const atype *elem, atype *const *kids, size_t n, size_t start, unsigned depth) {
    zb_putc(c->out, '[');
    size_t hp = start;
    for (size_t i = 0; i < n; i++) {
        const atype *t = kids ? kids[i] : elem;
        if (++c->elements > ZEVM_MAX_ELEMENTS) return fail(c, "too many values", hp);
        if (i) zb_putc(c->out, ',');
        if (is_dynamic(t)) {
            size_t off;
            if (!read_size(c, hp, &off)) return 0;
            if (off > c->len - start) return fail(c, "offset points outside data", hp);
            if (!decode_at(c, t, start + off, depth + 1)) return 0;
            hp += 32;
        } else {
            if (!decode_at(c, t, hp, depth + 1)) return 0;
            size_t h = head_size(t);
            if (h > c->len - hp) return fail(c, "insufficient data", hp);
            hp += h;
        }
        if (c->out->oom) return fail(c, "out of memory", hp);
    }
    zb_putc(c->out, ']');
    return 1;
}

static int decode_at(dctx *c, const atype *t, size_t at, unsigned depth) {
    if (depth > 2 * ZEVM_MAX_DEPTH + 2) return fail(c, "value nesting too deep", at);
    const uint8_t *w;
    char dec[80];
    switch (t->k) {
    case T_UINT: {
        if (!(w = word(c, at))) return 0;
        unsigned pad = (256 - t->m) / 8;
        for (unsigned i = 0; i < pad; i++) if (w[i]) { if (!violation(c, "uint value has dirty high bits", at)) return 0; break; }
        uint8_t v[32]; memset(v, 0, 32); memcpy(v + pad, w + pad, 32 - pad);
        u256_to_dec(v, dec);
        zb_putc(c->out, '"'); zb_puts(c->out, dec); zb_putc(c->out, '"');
        return 1;
    }
    case T_INT: {
        if (!(w = word(c, at))) return 0;
        unsigned pad = (256 - t->m) / 8;
        int neg = (w[pad] & 0x80) != 0;
        for (unsigned i = 0; i < pad; i++) if (w[i] != (neg ? 0xff : 0x00)) { if (!violation(c, "int value is not sign-extended", at)) return 0; break; }
        uint8_t v[32];
        for (unsigned i = 0; i < 32; i++) v[i] = i < pad ? (neg ? 0xff : 0) : w[i];
        if (neg) { /* two's complement magnitude */
            int carry = 1;
            for (int i = 31; i >= 0; i--) { int x = (uint8_t)~v[i] + carry; v[i] = (uint8_t)x; carry = x >> 8; }
        }
        u256_to_dec(v, dec);
        zb_putc(c->out, '"'); if (neg) zb_putc(c->out, '-'); zb_puts(c->out, dec); zb_putc(c->out, '"');
        return 1;
    }
    case T_ADDR:
        if (!(w = word(c, at))) return 0;
        for (int i = 0; i < 12; i++) if (w[i]) { if (!violation(c, "address has dirty high bits", at)) return 0; break; }
        zb_hex(c->out, w + 12, 20);
        return 1;
    case T_BOOL:
        if (!(w = word(c, at))) return 0;
        for (int i = 0; i < 31; i++) if (w[i]) return fail(c, "invalid bool encoding", at);
        if (w[31] > 1) return fail(c, "invalid bool encoding", at);
        zb_puts(c->out, w[31] ? "true" : "false");
        return 1;
    case T_BYTESN: case T_FUNC:
        if (!(w = word(c, at))) return 0;
        for (unsigned i = t->m; i < 32; i++) if (w[i]) { if (!violation(c, "bytesN has non-zero padding", at)) return 0; break; }
        zb_hex(c->out, w, t->m);
        return 1;
    case T_BYTES: case T_STRING: {
        size_t n;
        if (!read_size(c, at, &n)) return 0;
        size_t st = at + 32;
        if (n > c->len - st) return fail(c, "bytes/string length exceeds data", at);
        size_t padded = (n + 31) / 32 * 32;
        if (padded > c->len - st) { if (!violation(c, "bytes/string padding missing", st + n)) return 0; }
        else for (size_t i = n; i < padded; i++) if (c->d[st + i]) { if (!violation(c, "bytes/string has non-zero padding", st + i)) return 0; break; }
        if (t->k == T_BYTES) zb_hex(c->out, c->d + st, n);
        else {
            if (!utf8_valid(c->d + st, n)) return fail(c, "string is not valid UTF-8", st);
            zb_json_str(c->out, (const char *)c->d + st, n);
        }
        return 1;
    }
    case T_ADYN: {
        size_t n;
        if (!read_size(c, at, &n)) return 0;
        size_t h = head_size(t->elem);
        size_t st = at + 32;
        if (h && n > (c->len - st) / h) return fail(c, "array length exceeds data", at);
        if (!h && n > ZEVM_MAX_ELEMENTS) return fail(c, "array length too large", at);
        return decode_seq(c, t->elem, NULL, n, st, depth);
    }
    case T_AFIX:
        return decode_seq(c, t->elem, NULL, t->n, at, depth);
    case T_TUPLE:
        return decode_seq(c, NULL, t->kids, t->n, at, depth);
    }
    return fail(c, "internal: bad type", at);
}

/* Parses "name(...)" (want_name=1) or "(...)" (want_name=0). On success returns
 * tuple type and fills *name_len. */
static atype *parse_sig(const char *sig, int want_name, size_t *name_len, char *err, size_t errsz) {
    parser p = {sig, 0, strlen(sig), {0}};
    if (p.len > ZEVM_MAX_SIG) { snprintf(err, errsz, "signature too long"); return NULL; }
    skip_ws(&p);
    size_t ns = p.i;
    if (want_name) {
        if (p.i >= p.len || !is_id0((unsigned char)sig[p.i])) { snprintf(err, errsz, "signature must start with a function name"); return NULL; }
        while (p.i < p.len && is_id((unsigned char)sig[p.i])) p.i++;
        *name_len = p.i - ns;
        skip_ws(&p);
    } else *name_len = 0;
    if (p.i >= p.len || sig[p.i] != '(') { snprintf(err, errsz, "expected '('"); return NULL; }
    atype *t = parse_tuple(&p, 0);
    if (!t) { snprintf(err, errsz, "%s", p.err[0] ? p.err : "parse error"); return NULL; }
    skip_ws(&p);
    /* tolerate a trailing return list "(...)" as written by cast: f(a)(b) */
    if (p.i < p.len && sig[p.i] == '(' && want_name) {
        atype *r = parse_tuple(&p, 0);
        if (!r) { type_free(t); snprintf(err, errsz, "%s", p.err[0] ? p.err : "parse error"); return NULL; }
        type_free(r);
        skip_ws(&p);
    }
    if (p.i != p.len) { type_free(t); snprintf(err, errsz, "trailing characters at offset %zu", p.i); return NULL; }
    return t;
}

static void canonical_sig(zbuf *b, const char *sig, size_t nl, const atype *t) {
    const char *s = sig; while (isspace((unsigned char)*s)) s++;
    zb_putn(b, s, nl);
    canon(b, t);
}

char *zevm_signature_info(const char *signature) {
    if (!signature) return zevm_error_json("null signature");
    char err[200]; size_t nl;
    atype *t = parse_sig(signature, 1, &nl, err, sizeof err);
    if (!t) return zevm_error_json("%s", err);
    zbuf cs; zb_init(&cs); canonical_sig(&cs, signature, nl, t);
    type_free(t);
    if (cs.oom) { zb_free(&cs); return NULL; }
    uint8_t h[32]; zevm_keccak256((const uint8_t *)cs.p, cs.len, h);
    zbuf b; zb_init(&b);
    zb_puts(&b, "{\"ok\":true,\"canonical\":"); zb_json_str(&b, cs.p, cs.len);
    zb_puts(&b, ",\"selector\":"); zb_hex(&b, h, 4);
    zb_puts(&b, ",\"topic\":"); zb_hex(&b, h, 32);
    zb_puts(&b, "}");
    zb_free(&cs);
    return zb_finish(&b);
}

static char *decode_common(atype *t, const char *canon_s, size_t canon_n, const uint8_t *sel,
                           const uint8_t *data, size_t len, uint32_t flags) {
    zbuf vals; zb_init(&vals);
    dctx c; memset(&c, 0, sizeof c);
    c.d = data; c.len = len; c.flags = flags; c.out = &vals; zb_init(&c.warn);
    int ok = decode_seq(&c, NULL, t->kids, t->n, 0, 0);
    if (!ok) {
        char *r = zevm_error_json("%s", c.err[0] ? c.err : "decode failed");
        zb_free(&vals); zb_free(&c.warn);
        return r;
    }
    zbuf b; zb_init(&b);
    zb_puts(&b, "{\"ok\":true,\"canonical\":"); zb_json_str(&b, canon_s, canon_n);
    if (sel) { zb_puts(&b, ",\"selector\":"); zb_hex(&b, sel, 4); }
    zb_puts(&b, ",\"types\":[");
    for (size_t i = 0; i < t->n; i++) {
        if (i) zb_putc(&b, ',');
        zbuf tb; zb_init(&tb); canon(&tb, t->kids[i]);
        zb_json_str(&b, tb.p ? tb.p : "", tb.len); zb_free(&tb);
    }
    zb_puts(&b, "],\"values\":");
    zb_putn(&b, vals.p ? vals.p : "[]", vals.p ? vals.len : 2);
    zb_printf(&b, ",\"strict\":%s,\"warnings\":[", (flags & ZEVM_ABI_LENIENT) ? "false" : "true");
    if (c.warn.p) zb_putn(&b, c.warn.p, c.warn.len);
    zb_puts(&b, "]}");
    zb_free(&vals); zb_free(&c.warn);
    return zb_finish(&b);
}

char *zevm_abi_decode_calldata(const char *signature, const uint8_t *data, size_t len, uint32_t flags) {
    if (!signature || (!data && len)) return zevm_error_json("null argument");
    if (len > ZEVM_MAX_INPUT) return zevm_error_json("input too large");
    char err[200]; size_t nl;
    atype *t = parse_sig(signature, 1, &nl, err, sizeof err);
    if (!t) return zevm_error_json("%s", err);
    zbuf cs; zb_init(&cs); canonical_sig(&cs, signature, nl, t);
    if (cs.oom) { type_free(t); zb_free(&cs); return NULL; }
    uint8_t h[32]; zevm_keccak256((const uint8_t *)cs.p, cs.len, h);
    char *r;
    if (len < 4) r = zevm_error_json("calldata shorter than 4-byte selector");
    else if (memcmp(h, data, 4) != 0) {
        char a[9], e[9]; zevm_hex_encode(data, 4, a); zevm_hex_encode(h, 4, e);
        r = zevm_error_json("selector mismatch: calldata 0x%s, signature 0x%s", a, e);
    } else r = decode_common(t, cs.p, cs.len, h, data + 4, len - 4, flags);
    type_free(t); zb_free(&cs);
    return r;
}

char *zevm_abi_decode_params(const char *types, const uint8_t *data, size_t len, uint32_t flags) {
    if (!types || (!data && len)) return zevm_error_json("null argument");
    if (len > ZEVM_MAX_INPUT) return zevm_error_json("input too large");
    char err[200]; size_t nl;
    atype *t = parse_sig(types, 0, &nl, err, sizeof err);
    if (!t) return zevm_error_json("%s", err);
    zbuf cs; zb_init(&cs); canon(&cs, t);
    char *r = cs.oom ? NULL : decode_common(t, cs.p, cs.len, NULL, data, len, flags);
    type_free(t); zb_free(&cs);
    return r;
}
