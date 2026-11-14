#ifndef ZEVM_INTERNAL_H
#define ZEVM_INTERNAL_H
#include "zevm.h"
#include <stdarg.h>
#include <stdio.h>

/* Growable string buffer used for JSON output. Sticky out-of-memory flag. */
typedef struct {
    char *p;
    size_t len, cap;
    int oom;
} zbuf;

void zb_init(zbuf *b);
void zb_putc(zbuf *b, char c);
void zb_puts(zbuf *b, const char *s);
void zb_putn(zbuf *b, const char *s, size_t n);
void zb_printf(zbuf *b, const char *fmt, ...);
void zb_json_str(zbuf *b, const char *s, size_t n); /* quoted + escaped */
void zb_hex(zbuf *b, const uint8_t *d, size_t n);   /* quoted "0x..." */
char *zb_finish(zbuf *b);                           /* NULL on OOM */
void zb_free(zbuf *b);

char *zevm_error_json(const char *fmt, ...);

/* 256-bit big-endian word -> decimal string (out must hold 80 chars). */
void u256_to_dec(const uint8_t w[32], char *out);
int utf8_valid(const uint8_t *s, size_t n);
#endif
