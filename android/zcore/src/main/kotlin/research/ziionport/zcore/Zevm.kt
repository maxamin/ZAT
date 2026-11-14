package research.ziionport.zcore

/** JNI binding to libzevm (engines/evm/libzevm). Every call executes locally in-process. */
object Zevm {
    init { System.loadLibrary("zevm_jni") }
    const val LENIENT = 1

    @JvmStatic external fun version(): String
    @JvmStatic external fun signatureInfo(signature: String): String
    @JvmStatic external fun decodeCalldata(signature: String, data: ByteArray, flags: Int): String
    @JvmStatic external fun decodeParams(types: String, data: ByteArray, flags: Int): String
    @JvmStatic external fun disassemble(code: ByteArray): String
    @JvmStatic external fun analyze(code: ByteArray): String
    @JvmStatic external fun keccak256(data: ByteArray): ByteArray
}
