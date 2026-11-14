package research.ziionport.zcore

import java.security.MessageDigest

object Hex {
    private val digits = "0123456789abcdef".toCharArray()

    fun encode(b: ByteArray, prefix: Boolean = true): String {
        val sb = StringBuilder(b.size * 2 + 2)
        if (prefix) sb.append("0x")
        for (x in b) { val v = x.toInt() and 0xff; sb.append(digits[v ushr 4]).append(digits[v and 15]) }
        return sb.toString()
    }

    /** Strict hex decode (optional 0x, whitespace ignored). Returns null when malformed. */
    fun decode(s: String): ByteArray? {
        val t = s.trim().removePrefix("0x").removePrefix("0X").filterNot { it.isWhitespace() }
        if (t.length % 2 != 0) return null
        val out = ByteArray(t.length / 2)
        for (i in out.indices) {
            val hi = Character.digit(t[2 * i], 16); val lo = Character.digit(t[2 * i + 1], 16)
            if (hi < 0 || lo < 0) return null
            out[i] = ((hi shl 4) or lo).toByte()
        }
        return out
    }

    /** File content may be hex text (as in solc/forge output) or raw binary. */
    fun bytesFromFile(raw: ByteArray): Pair<ByteArray, String> {
        val text = raw.toString(Charsets.US_ASCII).trim()
        val looksHex = text.isNotEmpty() && text.length <= raw.size &&
            text.removePrefix("0x").all { it.isWhitespace() || Character.digit(it, 16) >= 0 }
        if (looksHex) decode(text)?.let { return it to "hex-text" }
        return raw to "raw-binary"
    }

    fun sha256(b: ByteArray): String = encode(MessageDigest.getInstance("SHA-256").digest(b), prefix = false)
}
