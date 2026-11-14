package research.ziionport.zcore.ui

import android.view.View
import org.json.JSONArray
import org.json.JSONObject
import research.ziionport.zcore.Finding
import research.ziionport.zcore.Report
import research.ziionport.zcore.Zaudit

/**
 * Rust dependency audit (ZIION "Audit" = cargo-audit): import a Cargo.lock, match it offline against the
 * bundled RustSec advisory-db snapshot with the rustsec engine cargo-audit itself uses.
 */
class AuditModule : ToolModule {
    override val id = "rustaudit"; override val title = "Rust audit"
    override fun createView(host: ModuleHost): View {
        val c = host.ctx; val col = Ui.column(c)
        col.addView(Ui.label(c, "Audit a Cargo.lock against the RustSec advisory database — offline, same engine as cargo-audit 0.23.0 (rustsec 0.34.0). Yanked-crate checks need crates.io and are not performed.", 13f, Ui.MUTED))
        val status = Ui.label(c, "", 12f, Ui.MUTED)
        val out = Ui.mono(c).apply { visibility = View.GONE }
        var lock: ByteArray? = null; var name = "Cargo.lock"; var source = "file"
        var report: JSONObject? = null; var findings: List<Finding> = emptyList()
        val chosen = Ui.label(c, "No lockfile selected", 13f)
        fun run() {
            val bytes = lock ?: return host.toast("Import a Cargo.lock first")
            status.text = "Auditing…"; status.setTextColor(Ui.MUTED)
            val t0 = System.nanoTime()
            host.background({ _ ->
                val (dir, snap) = Zaudit.database(c)
                val tDb = (System.nanoTime() - t0) / 1_000_000
                Triple(Zaudit.scan(dir.absolutePath, bytes), snap, tDb)
            }) { r ->
                val ms = (System.nanoTime() - t0) / 1_000_000
                r.onFailure { status.text = "Error: ${it.message}"; status.setTextColor(Ui.ERR) }
                r.onSuccess { (json, snap, tDb) ->
                    val o = JSONObject(json)
                    if (!o.optBoolean("ok")) { status.text = "✗ ${o.optString("error")}"; status.setTextColor(Ui.WARN); out.visibility = View.GONE; return@onSuccess }
                    val rep = o.getJSONObject("report")
                    findings = findingsOf(rep)
                    out.text = summarize(rep, o, snap); out.visibility = View.VISIBLE
                    status.text = "Done • ${ms} ms (db ready ${tDb} ms) • local native (Rust)"; status.setTextColor(Ui.OK)
                    report = Report.build(host.appName, host.appVersion, id, "rustsec.audit_lockfile", bytes, source, source == "sample",
                        JSONObject().put("advisory_db_snapshot", snap), json, ms, findings)
                }
            }
        }
        val b = Ui.row(c)
        b.addView(Ui.button(c, "Import Cargo.lock", primary = true) {
            host.openDocument { bytes, n -> lock = bytes; name = n; source = "file:$n"; chosen.text = "$n (${bytes.size} B)"; run() }
        })
        b.addView(Ui.button(c, "Sample") {
            lock = SAMPLE.toByteArray(); name = "synthetic-vulnerable.lock"; source = "sample"; chosen.text = "SYNTHETIC sample lockfile"; run()
        })
        b.addView(Ui.button(c, "Export JSON") {
            val r = report ?: return@button host.toast("Run an audit first")
            host.createDocument("rust-audit-report.json", "application/json") { r.toString(2).toByteArray() }
        })
        b.addView(Ui.button(c, "Export SARIF") {
            if (report == null) return@button host.toast("Run an audit first")
            host.createDocument("rust-audit.sarif", "application/sarif+json") { Report.sarif(host.appName, host.appVersion, name, findings).toString(2).toByteArray() }
        })
        col.addView(b); col.addView(chosen); col.addView(status); col.addView(out)
        if (c.intent?.getBooleanExtra("audit_autorun", false) == true) col.post {
            lock = SAMPLE.toByteArray(); source = "sample"; chosen.text = "SYNTHETIC sample lockfile"
            run()
            // adb validation hook: poll for the finished report, then persist it in the app-specific dir
            fun persist(left: Int) { col.postDelayed({
                val r = report
                if (r != null) c.getExternalFilesDir(null)?.let { java.io.File(it, "audit-autorun.json").writeText(r.toString(2)) }
                else if (left > 0) persist(left - 1)
            }, 1000) }
            persist(120)
        }
        return col
    }

    private fun findingsOf(rep: JSONObject): List<Finding> {
        val out = mutableListOf<Finding>()
        val list = rep.getJSONObject("vulnerabilities").getJSONArray("list")
        for (i in 0 until list.length()) {
            val v = list.getJSONObject(i); val a = v.getJSONObject("advisory"); val p = v.getJSONObject("package")
            out += Finding(a.getString("id"), "error", "${p.getString("name")} ${p.getString("version")}: ${a.optString("title")}")
        }
        val w = rep.optJSONObject("warnings") ?: JSONObject()
        for (kind in w.keys()) { val arr = w.getJSONArray(kind); for (i in 0 until arr.length()) {
            val x = arr.getJSONObject(i); val p = x.getJSONObject("package")
            val adv = x.optJSONObject("advisory")
            out += Finding(adv?.optString("id") ?: "RUSTSEC-$kind", "warning", "[$kind] ${p.getString("name")} ${p.getString("version")}${adv?.let { ": " + it.optString("title") } ?: ""}")
        } }
        return out
    }

    private fun summarize(rep: JSONObject, o: JSONObject, snap: String): String = buildString {
        val v = rep.getJSONObject("vulnerabilities")
        append("${o.optString("engine")}\nadvisory-db snapshot ${snap.take(12)} (${o.getJSONObject("database").optInt("advisories")} advisories)\n")
        append("lockfile dependencies: ${rep.optJSONObject("lockfile")?.optInt("dependency-count") ?: "?"}\n\n")
        append("VULNERABILITIES: ${v.getInt("count")}\n")
        val list = v.getJSONArray("list")
        for (i in 0 until list.length()) {
            val x = list.getJSONObject(i); val a = x.getJSONObject("advisory"); val p = x.getJSONObject("package")
            val patched = x.optJSONObject("versions")?.optJSONArray("patched") ?: JSONArray()
            append("  ${a.getString("id")}  ${p.getString("name")} ${p.getString("version")}\n    ${a.optString("title")}\n    patched: ${patched}\n")
        }
        val w = rep.optJSONObject("warnings") ?: JSONObject()
        for (k in w.keys()) append("\nwarnings [$k]: ${w.getJSONArray(k).length()}\n")
    }

    companion object {
        // SYNTHETIC lockfile with deliberately old, vulnerable versions (fixtures/rust/lockfiles/synthetic-vulnerable.lock subset).
        val SAMPLE = """
version = 3

[[package]]
name = "smallvec"
version = "0.6.9"
source = "registry+https://github.com/rust-lang/crates.io-index"

[[package]]
name = "time"
version = "0.1.43"
source = "registry+https://github.com/rust-lang/crates.io-index"

[[package]]
name = "hyper"
version = "0.14.9"
source = "registry+https://github.com/rust-lang/crates.io-index"
""".trimIndent()
    }
}
