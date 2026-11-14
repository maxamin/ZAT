package research.ziionport.zcore

import android.content.Context
import java.io.File
import java.util.zip.ZipInputStream

/** JNI binding to zaudit (rustsec 0.34.0 = cargo-audit 0.23.0 engine, offline). */
object Zaudit {
    init { System.loadLibrary("zaudit_jni") }
    @JvmStatic external fun scan(dbDir: String, lock: ByteArray): String

    /**
     * Extracts the bundled advisory-db snapshot (assets/rustsec/advisory-db.zip) once per snapshot id into
     * app-private storage. Rejects zip entries that would escape the target directory (zip-slip).
     */
    fun database(ctx: Context): Pair<File, String> {
        val snapshot = ctx.assets.open("rustsec/SNAPSHOT").bufferedReader().readText().trim()
        val dir = File(ctx.filesDir, "advisory-db-${snapshot.take(12)}")
        val done = File(dir, ".complete")
        if (!done.exists()) {
            dir.deleteRecursively(); dir.mkdirs()
            val root = dir.canonicalPath + File.separator
            ZipInputStream(ctx.assets.open("rustsec/advisory-db.zip").buffered()).use { z ->
                while (true) {
                    val e = z.nextEntry ?: break
                    val out = File(dir, e.name)
                    require(out.canonicalPath.startsWith(root)) { "unsafe zip entry ${e.name}" }
                    if (e.isDirectory) out.mkdirs() else { out.parentFile?.mkdirs(); out.outputStream().use { z.copyTo(it) } }
                }
            }
            done.writeText(snapshot)
        }
        return dir to snapshot
    }
}
