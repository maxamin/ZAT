package research.ziionport.zcore

/** JNI binding to evmole 0.9.4 (Rust, in libzrust_jni.so): selectors, argument types, state mutability. */
object Zevmole {
    /** True when the hosting APK ships libzrust_jni.so (Workbench yes, EVM Toolkit no). */
    val available: Boolean by lazy { runCatching { System.loadLibrary("zrust_jni") }.isSuccess }
    @JvmStatic external fun info(code: ByteArray): String
}
