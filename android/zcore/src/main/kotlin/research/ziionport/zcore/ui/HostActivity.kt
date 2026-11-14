package research.ziionport.zcore.ui

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import research.ziionport.zcore.Zevm
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Base Activity for every ZPort APK: dark shell, module tabs, SAF file import/export,
 * background execution with cancellation. Declares no permissions.
 */
abstract class HostActivity : Activity(), ModuleHost {
    abstract fun modules(): List<ToolModule>
    override val ctx: Activity get() = this
    override val appVersion: String get() =
        packageManager.getPackageInfo(packageName, 0).versionName ?: "?"

    private val exec = Executors.newSingleThreadExecutor()
    private val main = Handler(Looper.getMainLooper())
    private val pending = HashMap<Int, (Uri) -> Unit>()
    private var nextReq = 100
    private lateinit var content: FrameLayout
    private val tabs = ArrayList<TextView>()
    private val views = HashMap<String, View>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = Ui.BG
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(Ui.BG) }
        root.fitsSystemWindows = true
        val header = Ui.column(this, 12)
        header.addView(Ui.label(this, appName, 20f, bold = true))
        val badges = Ui.row(this)
        badges.addView(Ui.badge(this, "LOCAL • native ${Build.SUPPORTED_ABIS.firstOrNull()}", Ui.OK))
        badges.addView(View(this), LinearLayout.LayoutParams(Ui.dp(this, 6), 1))
        badges.addView(Ui.badge(this, "libzevm ${Zevm.version()}", Ui.ACCENT))
        badges.addView(View(this), LinearLayout.LayoutParams(Ui.dp(this, 6), 1))
        badges.addView(Ui.badge(this, "no network", Ui.MUTED))
        header.addView(badges)
        root.addView(header)

        val tabRow = Ui.row(this).apply { setPadding(Ui.dp(this@HostActivity, 8), 0, Ui.dp(this@HostActivity, 8), 0) }
        val mods = modules()
        mods.forEach { m ->
            val t = Ui.label(this, m.title, 14f, Ui.MUTED).apply {
                setPadding(Ui.dp(context, 12), Ui.dp(context, 8), Ui.dp(context, 12), Ui.dp(context, 8))
                setOnClickListener { show(m) }
                tag = m.id
            }
            tabs += t; tabRow.addView(t)
        }
        root.addView(HorizontalScrollView(this).apply { isHorizontalScrollBarEnabled = false; addView(tabRow) })
        content = FrameLayout(this)
        root.addView(content, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        setContentView(root)
        val start = intent?.getStringExtra("module")?.let { id -> mods.firstOrNull { it.id == id } } ?: mods.first()
        show(start)
    }

    private fun show(m: ToolModule) {
        tabs.forEach { it.setTextColor(if (it.tag == m.id) Ui.ACCENT else Ui.MUTED) }
        content.removeAllViews()
        val v = views.getOrPut(m.id) { ScrollView(this).apply { isFillViewport = true; addView(m.createView(this@HostActivity)) } }
        (v.parent as? ViewGroup)?.removeView(v)
        content.addView(v)
    }

    override fun openDocument(onResult: (ByteArray, String) -> Unit) {
        val req = nextReq++
        pending[req] = { uri ->
            val name = displayName(uri)
            background({ _ ->
                contentResolver.openInputStream(uri)!!.use { s ->
                    val buf = s.readNBytesCompat(MAX_FILE + 1)
                    require(buf.size <= MAX_FILE) { "file larger than ${MAX_FILE / (1024 * 1024)} MiB limit" }
                    buf
                }
            }) { r -> r.onSuccess { onResult(it, name) }.onFailure { toast("Import failed: ${it.message}") } }
        }
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"), req)
    }

    override fun createDocument(suggestedName: String, mime: String, content: () -> ByteArray) {
        val req = nextReq++
        pending[req] = { uri ->
            background({ _ -> contentResolver.openOutputStream(uri, "wt")!!.use { it.write(content()) } }) { r ->
                r.onSuccess { toast("Saved ${displayName(uri)}") }.onFailure { toast("Export failed: ${it.message}") }
            }
        }
        startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType(mime).putExtra(Intent.EXTRA_TITLE, suggestedName), req)
    }

    @Deprecated("platform API")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION") super.onActivityResult(requestCode, resultCode, data)
        val cb = pending.remove(requestCode) ?: return
        val uri = data?.data
        if (resultCode == RESULT_OK && uri != null) cb(uri)
    }

    private fun displayName(uri: Uri): String = try {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) c.getString(0) else null
        } ?: uri.lastPathSegment ?: "file"
    } catch (e: Exception) { uri.lastPathSegment ?: "file" }

    override fun <T> background(work: (isCancelled: () -> Boolean) -> T, done: (Result<T>) -> Unit): () -> Unit {
        val cancelled = AtomicBoolean(false)
        exec.execute {
            val r = runCatching { work { cancelled.get() } }
            main.post { if (!cancelled.get() && !isDestroyed) done(r) }
        }
        return { cancelled.set(true) }
    }

    override fun toast(msg: String) { Toast.makeText(this, msg, Toast.LENGTH_SHORT).show() }

    override fun onDestroy() { exec.shutdownNow(); super.onDestroy() }

    companion object { const val MAX_FILE = 16 * 1024 * 1024 }
}

private fun java.io.InputStream.readNBytesCompat(limit: Int): ByteArray {
    val out = java.io.ByteArrayOutputStream()
    val buf = ByteArray(64 * 1024)
    while (out.size() < limit) {
        val n = read(buf, 0, minOf(buf.size, limit - out.size()))
        if (n < 0) break
        out.write(buf, 0, n)
    }
    return out.toByteArray()
}
