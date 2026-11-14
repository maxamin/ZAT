/* libzevm — small, dependency-free EVM analysis engine (C11).
 *
 * Part of ziion-android-toolkit (research build, not an official ZIION release).
 * Every entry point that returns char* returns a NUL-terminated, heap-allocated
 * JSON document which the caller releases with zevm_free(). On error the JSON
 * is {"ok":false,"error":"..."}; NULL is returned only on allocation failure.
 *
 * Inputs are untrusted: all parsers are bounds-checked, recursion-limited and
 * size-limited (see ZEVM_MAX_* below).
 */
#ifndef ZEVM_H
#define ZEVM_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ZEVM_VERSION "0.1.0"

#define ZEVM_MAX_INPUT      (16u * 1024u * 1024u) /* bytes accepted by any entry point */
#define ZEVM_MAX_DEPTH      32u                   /* ABI type / value nesting */
#define ZEVM_MAX_ELEMENTS   (1u << 20)            /* total decoded ABI values */
#define ZEVM_MAX_SIG        4096u                 /* signature string length */

void zevm_free(void *p);
const char *zevm_version(void);

/* Keccak-256 (original Keccak padding 0x01, as used by Ethereum). */
void zevm_keccak256(const uint8_t *data, size_t len, uint8_t out[32]);

/* Hex helpers. zevm_hex_decode accepts optional 0x prefix and ASCII
 * whitespace; returns decoded length or -1 on malformed input / overflow. */
long zevm_hex_decode(const char *hex, uint8_t *out, size_t out_cap);
void zevm_hex_encode(const uint8_t *in, size_t len, char *out /* 2*len+1 */);

/* {"ok":true,"canonical":"transfer(address,uint256)","selector":"0xa9059cbb",
 *  "topic":"0x<keccak of canonical>"} */
char *zevm_signature_info(const char *signature);

/* Decode calldata = selector(4) || abi(args) against a function signature.
 * flags: ZEVM_ABI_LENIENT relaxes padding / dirty-high-bit checks (they are
 * then reported as warnings instead of errors). */
#define ZEVM_ABI_LENIENT 1u
char *zevm_abi_decode_calldata(const char *signature, const uint8_t *data, size_t len, uint32_t flags);

/* Decode a bare ABI payload against a type list such as "(address,uint256[])". */
char *zevm_abi_decode_params(const char *types, const uint8_t *data, size_t len, uint32_t flags);

/* Linear-sweep disassembly: {"ok":true,"instructions":[{"pc":0,"op":"PUSH1",
 * "byte":"0x60","imm":"0x80"},...],"truncated_push":bool} */
char *zevm_disassemble(const uint8_t *code, size_t len);

/* Static analysis summary: dispatcher selectors, jumpdests, basic blocks,
 * static jump target validity, CBOR metadata trailer, opcode/fork features. */
char *zevm_analyze(const uint8_t *code, size_t len);

#ifdef __cplusplus
}
#endif
#endif
