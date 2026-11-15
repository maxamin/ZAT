/* JNI bridge for the Workbench: research.ziionport.zcore.{Zaudit,Zevmole} <-> zrust (Rust staticlib, C ABI). */
#include <jni.h>
#include <stdlib.h>
#include <string.h>

char *zaudit_scan(const char *db_dir, const char *lock_text);
void zaudit_free(char *p);

#define MAX_LOCK (16 * 1024 * 1024)

JNIEXPORT jstring JNICALL Java_research_ziionport_zcore_Zaudit_scan(JNIEnv *env, jclass c, jstring dbDir, jbyteArray lock) {
    if (!dbDir || !lock) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"null argument\"}");
    jsize n = (*env)->GetArrayLength(env, lock);
    if (n < 0 || n > MAX_LOCK) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"lockfile larger than 16 MiB\"}");
    char *buf = malloc((size_t)n + 1);
    if (!buf) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"out of memory\"}");
    (*env)->GetByteArrayRegion(env, lock, 0, n, (jbyte *)buf);
    buf[n] = 0;
    if (memchr(buf, 0, (size_t)n)) { free(buf); return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"lockfile contains NUL bytes\"}"); }
    const char *db = (*env)->GetStringUTFChars(env, dbDir, NULL);
    char *r = db ? zaudit_scan(db, buf) : NULL;
    if (db) (*env)->ReleaseStringUTFChars(env, dbDir, db);
    free(buf);
    /* NewStringUTF needs modified UTF-8; serde_json output is valid UTF-8 and lockfiles are ASCII in practice.
       Non-BMP characters would differ, so pass bytes through a Java String constructor instead. */
    if (!r) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"internal error\"}");
    size_t len = strlen(r);
    jbyteArray arr = (*env)->NewByteArray(env, (jsize)len);
    jstring out = NULL;
    if (arr) {
        (*env)->SetByteArrayRegion(env, arr, 0, (jsize)len, (const jbyte *)r);
        jclass sc = (*env)->FindClass(env, "java/lang/String");
        jmethodID ctor = (*env)->GetMethodID(env, sc, "<init>", "([BLjava/lang/String;)V");
        out = (jstring)(*env)->NewObject(env, sc, ctor, arr, (*env)->NewStringUTF(env, "UTF-8"));
    }
    zaudit_free(r);
    return out;
}

char *zevmole_info(const unsigned char *code, size_t len);

JNIEXPORT jstring JNICALL Java_research_ziionport_zcore_Zevmole_info(JNIEnv *env, jclass c, jbyteArray code) {
    if (!code) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"null argument\"}");
    jsize n = (*env)->GetArrayLength(env, code);
    if (n < 0 || n > 1024 * 1024) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"bytecode larger than 1 MiB\"}");
    unsigned char *buf = malloc(n ? (size_t)n : 1);
    if (!buf) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"out of memory\"}");
    (*env)->GetByteArrayRegion(env, code, 0, n, (jbyte *)buf);
    char *r = zevmole_info(buf, (size_t)n);
    free(buf);
    if (!r) return (*env)->NewStringUTF(env, "{\"ok\":false,\"error\":\"internal error\"}");
    jstring s = (*env)->NewStringUTF(env, r); /* evmole JSON is pure ASCII */
    zaudit_free(r);
    return s;
}
