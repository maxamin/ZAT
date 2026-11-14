/* JNI bridge: research.ziionport.zcore.Zevm <-> libzevm. All results are JSON strings. */
#include <jni.h>
#include <stdlib.h>
#include "zevm.h"

static jstring wrap(JNIEnv *env, char *json) {
    if (!json) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"out of memory\"}");
    jstring s = (*env)->NewStringUTF(env, json);
    zevm_free(json);
    return s;
}

/* copies a Java byte[] (NULL-safe) into a malloc buffer */
static uint8_t *bytes(JNIEnv *env, jbyteArray a, size_t *n) {
    *n = 0;
    if (!a) return NULL;
    jsize len = (*env)->GetArrayLength(env, a);
    if (len < 0 || (size_t)len > ZEVM_MAX_INPUT) return NULL;
    uint8_t *b = malloc(len ? (size_t)len : 1);
    if (!b) return NULL;
    (*env)->GetByteArrayRegion(env, a, 0, len, (jbyte *)b);
    *n = (size_t)len;
    return b;
}

#define FN(name) Java_research_ziionport_zcore_Zevm_##name

JNIEXPORT jstring JNICALL FN(version)(JNIEnv *env, jclass c) { return (*env)->NewStringUTF(env, zevm_version()); }

JNIEXPORT jstring JNICALL FN(signatureInfo)(JNIEnv *env, jclass c, jstring sig) {
    if (!sig) return wrap(env, NULL);
    const char *s = (*env)->GetStringUTFChars(env, sig, NULL);
    if (!s) return wrap(env, NULL);
    char *r = zevm_signature_info(s);
    (*env)->ReleaseStringUTFChars(env, sig, s);
    return wrap(env, r);
}

static jstring decode2(JNIEnv *env, jstring sig, jbyteArray data, jint flags, int calldata) {
    if (!sig) return wrap(env, NULL);
    size_t n; uint8_t *d = bytes(env, data, &n);
    if (!d && data) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"input too large\"}");
    const char *s = (*env)->GetStringUTFChars(env, sig, NULL);
    char *r = s ? (calldata ? zevm_abi_decode_calldata(s, d ? d : (const uint8_t *)"", n, (uint32_t)flags)
                            : zevm_abi_decode_params(s, d ? d : (const uint8_t *)"", n, (uint32_t)flags)) : NULL;
    if (s) (*env)->ReleaseStringUTFChars(env, sig, s);
    free(d);
    return wrap(env, r);
}
JNIEXPORT jstring JNICALL FN(decodeCalldata)(JNIEnv *env, jclass c, jstring sig, jbyteArray d, jint f) { return decode2(env, sig, d, f, 1); }
JNIEXPORT jstring JNICALL FN(decodeParams)(JNIEnv *env, jclass c, jstring t, jbyteArray d, jint f) { return decode2(env, t, d, f, 0); }

static jstring code_op(JNIEnv *env, jbyteArray code, int which) {
    size_t n; uint8_t *d = bytes(env, code, &n);
    if (!d && code) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"input too large\"}");
    const uint8_t *p = d ? d : (const uint8_t *)"";
    char *r = which ? zevm_analyze(p, n) : zevm_disassemble(p, n);
    free(d);
    return wrap(env, r);
}
JNIEXPORT jstring JNICALL FN(disassemble)(JNIEnv *env, jclass c, jbyteArray code) { return code_op(env, code, 0); }
JNIEXPORT jstring JNICALL FN(analyze)(JNIEnv *env, jclass c, jbyteArray code) { return code_op(env, code, 1); }

JNIEXPORT jbyteArray JNICALL FN(keccak256)(JNIEnv *env, jclass c, jbyteArray data) {
    size_t n; uint8_t *d = bytes(env, data, &n);
    uint8_t h[32];
    zevm_keccak256(d ? d : (const uint8_t *)"", n, h);
    free(d);
    jbyteArray out = (*env)->NewByteArray(env, 32);
    if (out) (*env)->SetByteArrayRegion(env, out, 0, 32, (const jbyte *)h);
    return out;
}
