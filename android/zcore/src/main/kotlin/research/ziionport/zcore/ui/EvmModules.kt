package research.ziionport.zcore.ui

import android.text.Editable
import android.text.TextWatcher
import android.view.View
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import research.ziionport.zcore.Finding
import research.ziionport.zcore.Hex
import research.ziionport.zcore.Report
import research.ziionport.zcore.SelfTest
import research.ziionport.zcore.Zevm

/** Tracks where the current input came from so reports never present a sample as real data. */
private class Source(field: EditText) {
    var kind = "pasted"; private var programmatic = false
    init {
        field.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) { if (!programmatic) kind = "pasted" }
        })
    }
    fun set(field: EditText, text: String, kind: String) { programmatic = true; field.setText(text); programmatic = false; this.kind = kind }
    val synthetic get() = kind == "sample"
}

/** Common run/progress/cancel/output scaffolding for a module screen. */
private class Runner(val host: ModuleHost, val col: LinearLayout) {
    val c = host.ctx
    val progress = ProgressBar(c).apply { isIndeterminate = true; visibility = View.GONE }
    val status = Ui.label(c, "", 12f, Ui.MUTED)
    val summary = Ui.mono(c).apply { visibility = View.GONE }
    val raw = Ui.mono(c).apply { visibility = View.GONE }
    var cancel: (() -> Unit)? = null
    var lastReport: JSONObject? = null
    var lastFindings: List<Finding> = emptyList()
    private val cancelBtn = Ui.button(c, "Cancel") { cancel?.invoke(); cancel = null; busy(false); status.text = "Cancelled (result discarded)" }.apply { visibility = View.GONE }

    fun attach() {
        val r = Ui.row(c); r.addView(progress); r.addView(cancelBtn); r.addView(status)
        col.addView(r); col.addView(summary)
        col.addView(Ui.button(c, "Show / hide raw JSON") { raw.visibility = if (raw.visibility == View.VISIBLE) View.GONE else View.VISIBLE })
        col.addView(raw)
    }
    fun busy(b: Boolean) { progress.visibility = if (b) View.VISIBLE else View.GONE; cancelBtn.visibility = progress.visibility }

    fun <T> run(label: String, work: () -> T, render: (T, Long) -> Unit) {
        cancel?.invoke(); busy(true); status.text = "$label…"
        val t0 = System.nanoTime()
        cancel = host.background({ _ -> work() }) { r ->
            busy(false); cancel = null
            val ms = (System.nanoTime() - t0) / 1_000_000
            r.onSuccess { render(it, ms) }.onFailure { status.text = "Error: ${it.message}"; status.setTextColor(Ui.ERR) }
        }
    }

    fun show(text: String, json: String, ok: Boolean, ms: Long) {
        summary.text = text; summary.visibility = View.VISIBLE
        raw.text = try { JSONObject(json).toString(2).take(400_000) } catch (e: Exception) { json.take(400_000) }
        status.text = (if (ok) "OK" else "Rejected") + " • ${ms} ms • local native"
        status.setTextColor(if (ok) Ui.OK else Ui.WARN)
    }

    fun exportButtons(row: LinearLayout, base: String, sarif: Boolean) {
        row.addView(Ui.button(c, "Export JSON") {
            val rep = lastReport ?: return@button host.toast("Run an analysis first")
            host.createDocument("$base-report.json", "application/json") { rep.toString(2).toByteArray() }
        })
        if (sarif) row.addView(Ui.button(c, "Export SARIF") {
            val rep = lastReport ?: return@button host.toast("Run an analysis first")
            host.createDocument("$base.sarif", "application/sarif+json") {
                Report.sarif(host.appName, host.appVersion, rep.getJSONObject("input").optString("source"), lastFindings).toString(2).toByteArray()
            }
        })
    }
}

private fun valueText(v: Any?, indent: String = ""): String = when (v) {
    is JSONArray -> if (v.length() == 0) "[]" else (0 until v.length()).joinToString("\n", "[\n", "\n$indent]") { "$indent  " + valueText(v.get(it), "$indent  ") }
    is String -> if (v.length > 140) v.take(140) + "… (${v.length} chars)" else v
    else -> v.toString()
}

class CalldataModule : ToolModule {
    override val id = "calldata"; override val title = "Calldata"
    override fun createView(host: ModuleHost): View {
        val c = host.ctx; val col = Ui.column(c)
        col.addView(Ui.label(c, "Decode transaction calldata against a function signature (Solidity ABI v2, strict by default).", 13f, Ui.MUTED))
        val sig = Ui.input(c, "signature, e.g. transfer(address,uint256) — blank = try built-in table")
        val data = Ui.input(c, "calldata hex 0x…", multiline = true)
        val src = Source(data)
        val lenient = CheckBox(c).apply { text = "Lenient (report dirty padding as warnings)"; setTextColor(Ui.MUTED) }
        col.addView(sig); col.addView(data); col.addView(lenient)
        val r = Runner(host, col)
        val buttons = Ui.row(c)
        buttons.addView(Ui.button(c, "Decode", primary = true) {
            val bytes = Hex.decode(data.text.toString()) ?: return@button host.toast("Calldata is not valid hex")
            val s = sig.text.toString().trim()
            val flags = if (lenient.isChecked) Zevm.LENIENT else 0
            r.run("Decoding", {
                val chosen = s.ifEmpty { if (bytes.size >= 4) KnownSignatures.name(Hex.encode(bytes.copyOf(4))) ?: "" else "" }
                chosen to (if (chosen.isEmpty()) """{"ok":false,"error":"no signature given and selector not in the built-in table"}"""
                           else Zevm.decodeCalldata(chosen, bytes, flags))
            }) { (chosen, json), ms ->
                val o = JSONObject(json)
                val text = StringBuilder()
                if (s.isEmpty() && chosen.isNotEmpty()) text.append("signature (from offline table): $chosen\n")
                if (o.optBoolean("ok")) {
                    text.append("${o.getString("canonical")}  selector ${o.getString("selector")}\n\n")
                    val types = o.getJSONArray("types"); val vals = o.getJSONArray("values")
                    for (i in 0 until types.length()) text.append("[$i] ${types.getString(i)} = ${valueText(vals.get(i))}\n")
                    val w = o.getJSONArray("warnings"); for (i in 0 until w.length()) text.append("\n⚠ ${w.getString(i)}")
                } else text.append("✗ ${o.optString("error")}")
                r.show(text.toString(), json, o.optBoolean("ok"), ms)
                r.lastReport = Report.build(host.appName, host.appVersion, id, "abi.decode_calldata", bytes, src.kind, src.synthetic,
                    JSONObject().put("signature", chosen).put("lenient", lenient.isChecked), json, ms, emptyList())
            }
        })
        buttons.addView(Ui.button(c, "Import file") {
            host.openDocument { b, name -> val (bytes, how) = Hex.bytesFromFile(b); src.set(data, Hex.encode(bytes), "file:$name ($how)") }
        })
        buttons.addView(Ui.button(c, "Sample") {
            // SYNTHETIC: transfer of 1.5e18 to a placeholder address (0x…dEaD). Not a real transaction.
            sig.setText("transfer(address,uint256)")
            src.set(data, "0xa9059cbb000000000000000000000000000000000000000000000000000000000000dead00000000000000000000000000000000000000000000000014d1120d7b160000", "sample")
        })
        r.exportButtons(buttons, "calldata", sarif = false)
        col.addView(buttons); r.attach()
        return col
    }
}

class SignatureModule : ToolModule {
    override val id = "signature"; override val title = "Sig / Keccak"
    override fun createView(host: ModuleHost): View {
        val c = host.ctx; val col = Ui.column(c)
        col.addView(Ui.label(c, "Canonical signature, 4-byte selector and event topic; Keccak-256 of text or hex.", 13f, Ui.MUTED))
        val sig = Ui.input(c, "function or event signature, e.g. Transfer(address indexed from, address to, uint256)")
        val txt = Ui.input(c, "data to hash (text, or 0x-prefixed hex)", multiline = true)
        col.addView(sig)
        val r = Runner(host, col)
        val b1 = Ui.row(c)
        b1.addView(Ui.button(c, "Selector / topic", primary = true) {
            val s = sig.text.toString()
            r.run("Hashing", { Zevm.signatureInfo(s) }) { json, ms ->
                val o = JSONObject(json)
                val known = if (o.optBoolean("ok")) KnownSignatures.name(o.getString("selector")) else null
                r.show(if (o.optBoolean("ok")) "canonical: ${o.getString("canonical")}\nselector:  ${o.getString("selector")}\ntopic0:    ${o.getString("topic")}" +
                    (known?.let { "\nin offline table: $it" } ?: "") else "✗ ${o.optString("error")}", json, o.optBoolean("ok"), ms)
            }
        })
        col.addView(b1); col.addView(txt)
        val b2 = Ui.row(c)
        b2.addView(Ui.button(c, "Keccak-256") {
            val s = txt.text.toString()
            val bytes = if (s.trim().startsWith("0x")) Hex.decode(s) ?: return@button host.toast("Invalid hex") else s.toByteArray(Charsets.UTF_8)
            r.run("Hashing", { Hex.encode(Zevm.keccak256(bytes)) }) { h, ms ->
                r.show("keccak256 (${bytes.size} bytes, ${if (s.trim().startsWith("0x")) "hex" else "UTF-8 text"}):\n$h", """{"ok":true,"hash":"$h"}""", true, ms)
            }
        })
        col.addView(b2); r.attach()
        return col
    }
}

/** @param inferAbi offer evmole argument/mutability inference (needs libzrust_jni.so in the APK). */
class BytecodeModule(private val inferAbi: Boolean = false) : ToolModule {
    override val id = "bytecode"; override val title = "Bytecode"
    override fun createView(host: ModuleHost): View {
        val c = host.ctx; val col = Ui.column(c)
        col.addView(Ui.label(c, "EVM bytecode inspection: disassembly, dispatcher selectors, jump targets, CBOR metadata, proxy / EIP-7702 shapes, fork requirements.", 13f, Ui.MUTED))
        val code = Ui.input(c, "runtime bytecode hex 0x… (or import a .bin / .hex / raw file)", multiline = true)
        val src = Source(code)
        col.addView(code)
        val r = Runner(host, col)
        var lastBytes = ByteArray(0)
        val b = Ui.row(c)
        b.addView(Ui.button(c, "Analyze", primary = true) {
            val bytes = Hex.decode(code.text.toString()) ?: return@button host.toast("Bytecode is not valid hex")
            lastBytes = bytes
            r.run("Analyzing ${bytes.size} bytes", { Zevm.analyze(bytes) }) { json, ms ->
                val o = JSONObject(json)
                val f = Report.bytecodeFindings(o)
                r.lastFindings = f
                r.lastReport = Report.build(host.appName, host.appVersion, id, "evm.analyze", bytes, src.kind, src.synthetic, JSONObject(), json, ms, f)
                r.show(if (o.optBoolean("ok")) summarize(o, f) else "✗ ${o.optString("error")}", json, o.optBoolean("ok"), ms)
            }
        })
        b.addView(Ui.button(c, "Disassemble") {
            val bytes = Hex.decode(code.text.toString()) ?: return@button host.toast("Bytecode is not valid hex")
            r.run("Disassembling", { Zevm.disassemble(bytes) }) { json, ms ->
                val o = JSONObject(json)
                val ins = o.optJSONArray("instructions") ?: JSONArray()
                val sb = StringBuilder("${ins.length()} instructions${if (o.optBoolean("truncated_push")) " (final PUSH truncated)" else ""}\n\n")
                val shown = minOf(ins.length(), 4000)
                for (i in 0 until shown) {
                    val x = ins.getJSONObject(i)
                    sb.append(String.format("%06x  %-14s %s\n", x.getLong("pc"), x.getString("op"), x.optString("imm", "")))
                }
                if (shown < ins.length()) sb.append("… ${ins.length() - shown} more (export JSON for the full listing)\n")
                r.lastFindings = emptyList()
                r.lastReport = Report.build(host.appName, host.appVersion, id, "evm.disassemble", bytes, src.kind, src.synthetic, JSONObject(), json, ms, emptyList())
                r.show(sb.toString(), json, o.optBoolean("ok"), ms)
            }
        })
        if (inferAbi && research.ziionport.zcore.Zevmole.available) b.addView(Ui.button(c, "Infer ABI (evmole)") {
            val bytes = Hex.decode(code.text.toString()) ?: return@button host.toast("Bytecode is not valid hex")
            r.run("Inferring ABI", { research.ziionport.zcore.Zevmole.info(bytes) }) { json, ms ->
                val o = JSONObject(json)
                val sb = StringBuilder()
                if (o.optBoolean("ok")) {
                    val fs = o.getJSONArray("functions")
                    sb.append("${fs.length()} functions (evmole 0.9.4 heuristics; types are inferred, not read from source)\n\n")
                    for (i in 0 until fs.length()) {
                        val f = fs.getJSONObject(i); val sel = f.getString("selector")
                        sb.append("$sel  ${f.optString("mutability", "?").padEnd(10)} ${if (f.isNull("arguments")) "(?)" else f.getString("arguments")}")
                        KnownSignatures.name(sel)?.let { sb.append("   ≈ $it") }
                        sb.append("\n")
                    }
                } else sb.append("✗ ${o.optString("error")}")
                r.lastFindings = emptyList()
                r.lastReport = Report.build(host.appName, host.appVersion, id, "evm.infer_abi", bytes, src.kind, src.synthetic, JSONObject().put("engine", "evmole 0.9.4"), json, ms, emptyList())
                r.show(sb.toString(), json, o.optBoolean("ok"), ms)
            }
        })
        b.addView(Ui.button(c, "Import file") {
            host.openDocument { raw, name -> val (bytes, how) = Hex.bytesFromFile(raw); src.set(code, Hex.encode(bytes), "file:$name ($how)") }
        })
        b.addView(Ui.button(c, "Sample") {
            // SYNTHETIC: EIP-1167 minimal proxy pointing at placeholder 0xbebe…be.
            src.set(code, "0x363d3d373d3d3d363d73bebebebebebebebebebebebebebebebebebebebe5af43d82803e903d91602b57fd5bf3", "sample")
        })
        r.exportButtons(b, "bytecode", sarif = true)
        col.addView(b); r.attach()
        return col
    }

    private fun summarize(o: JSONObject, findings: List<Finding>): String = buildString {
        append("size ${o.getInt("size")} B  (code ${o.getInt("code_size")} B, ${o.getInt("instruction_count")} instr)\n")
        append("codehash ${o.getString("codehash")}\n")
        o.optJSONObject("pattern")?.let { append("pattern  ${it.optString("kind")} ${it.optString("implementation", it.optString("target", ""))}\n") }
        o.optJSONObject("metadata")?.getJSONObject("fields")?.let { m ->
            append("metadata solc ${m.optString("solc", "?")}")
            m.optJSONObject("ipfs")?.let { append("  ipfs ${it.optString("cidv0")}") }
            append("\n")
        }
        append("min fork ${o.getString("min_fork")}   jumpdests ${o.getInt("jumpdest_count")}   blocks ${o.getInt("basic_blocks")}\n")
        append("static jumps ${o.getInt("static_jumps")} (invalid ${o.getInt("invalid_static_jump_count")})\n")
        val sels = o.getJSONArray("selectors")
        append("\nselectors (${sels.length()}, solc dispatcher heuristic):\n")
        for (i in 0 until sels.length()) {
            val s = sels.getJSONObject(i); val sel = s.getString("selector")
            append("  $sel  → ${s.getLong("target")}${if (!s.getBoolean("target_valid")) " (!)" else ""}  ${KnownSignatures.name(sel) ?: ""}\n")
        }
        append("\nobservations (${findings.size}):\n")
        if (findings.isEmpty()) append("  none\n")
        findings.forEach { append("  [${it.level}] ${it.ruleId}: ${it.message}\n") }
    }
}

class SelfTestModule : ToolModule {
    override val id = "selftest"; override val title = "Self-test"
    override fun createView(host: ModuleHost): View {
        val c = host.ctx; val col = Ui.column(c)
        col.addView(Ui.label(c, "Runs the engine on this device against fixtures whose expected results came from independent host oracles (eth_abi 5.2.0, pycryptodome Keccak, solc methodIdentifiers).", 13f, Ui.MUTED))
        val r = Runner(host, col)
        val b = Ui.row(c)
        val start = {
            r.run("Running self-test", { SelfTest.toJson(SelfTest.run(c)) }) { j, ms ->
                val sb = StringBuilder()
                val arr = j.getJSONArray("suites")
                for (i in 0 until arr.length()) {
                    val s = arr.getJSONObject(i)
                    sb.append(String.format("%-14s %4d/%-4d %s  %d ms\n", s.getString("name"), s.getInt("pass"), s.getInt("cases"),
                        if (s.getInt("pass") == s.getInt("cases")) "PASS" else "FAIL", s.getLong("ms")))
                    val ff = s.getJSONArray("first_failures"); for (k in 0 until ff.length()) sb.append("   ✗ ${ff.getString(k)}\n")
                }
                r.lastReport = j
                r.show(sb.toString(), j.toString(), j.getBoolean("all_pass"), ms)
                // Machine-readable copy for adb-driven validation (app-specific dir, no permission needed).
                c.getExternalFilesDir(null)?.let { java.io.File(it, "selftest.json").writeText(j.toString(2)) }
            }
        }
        b.addView(Ui.button(c, "Run self-test", primary = true) { start() })
        r.exportButtons(b, "selftest", sarif = false)
        col.addView(b); r.attach()
        if (c.intent?.getBooleanExtra("selftest", false) == true) col.post { start() }
        return col
    }
}

class AboutModule(private val extra: String = "") : ToolModule {
    override val id = "about"; override val title = "About"
    override fun createView(host: ModuleHost): View {
        val c = host.ctx; val col = Ui.column(c)
        val t = Ui.mono(c)
        t.text = """
${host.appName} ${host.appVersion}
engine     libzevm ${Zevm.version()} (C11, NDK r27d, in-process via JNI)
execution  100% on-device; no network permission; no companion
permissions none (files only via the system file picker)

Research build from ziion-android-toolkit. NOT an official ZIION
release and not endorsed by the ZIION project. ZIION is a BSD-3
licensed blockchain-security VM (https://www.ziion.org); this app
re-implements a validated subset of functionality that ZIION ships
through Foundry's `cast` (calldata-decode, sig, keccak, disassemble).

Validation (host + device): fixtures generated by eth_abi 5.2.0,
Foundry cast 1.9.0 and solc 0.8.19/0.8.28 artifacts. See
reports/zport/ in the source tree.

Not implemented: RPC / chain access, transaction signing, EOF
analysis, Vyper dispatchers, fixed/ufixed ABI types.
$extra""".trimIndent()
        col.addView(t)
        return col
    }
}
