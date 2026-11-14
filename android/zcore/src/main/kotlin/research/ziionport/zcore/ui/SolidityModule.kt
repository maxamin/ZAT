package research.ziionport.zcore.ui

import android.annotation.SuppressLint
import android.os.Handler
import android.os.Looper
import android.view.View
import android.util.Log
import android.webkit.ConsoleMessage
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.CheckBox
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import research.ziionport.zcore.Finding
import research.ziionport.zcore.Hex
import research.ziionport.zcore.Report
import research.ziionport.zcore.Zevm

/**
 * Solidity Inspector: offline compilation with soljson (solc's official WASM build) inside a
 * network-blocked WebView, the zport AST rule subset (ZPORT-004), and libzevm analysis of every
 * compiled contract's runtime bytecode. Requires the host APK to ship assets under solc/.
 */
class SolidityModule : ToolModule {
    override val id = "solidity"; override val title = "Solidity"
    private var web: WebView? = null
    private var compilerVersion: String? = null
    private val waiting = HashMap<Int, (Result<String>) -> Unit>()
    private var nextId = 1
    private val main = Handler(Looper.getMainLooper())

    inner class Bridge {
        @JavascriptInterface fun ready(v: String) { main.post { compilerVersion = v; onReady?.invoke(v) } }
        @JavascriptInterface fun result(id: Int, json: String) { main.post { waiting.remove(id)?.invoke(Result.success(json)) } }
        @JavascriptInterface fun error(id: Int, msg: String) { main.post {
            Log.w("ZPortSolc", "error id=$id $msg")
            (waiting.remove(id) ?: if (id == 0) waiting.remove(waiting.keys.firstOrNull() ?: -1) else null)?.invoke(Result.failure(RuntimeException(msg)))
        } }
    }
    private var onReady: ((String) -> Unit)? = null

    @SuppressLint("SetJavaScriptEnabled", "JavascriptInterface")
    private fun ensureWeb(host: ModuleHost, ready: (String) -> Unit) {
        compilerVersion?.let { return ready(it) }
        onReady = ready
        if (web != null) return
        val assets = host.ctx.assets
        web = WebView(host.ctx).apply {
            settings.javaScriptEnabled = true
            // Assets are served by the app itself from a fixed https origin (needed for the Web Worker that
            // runs soljson) via shouldInterceptRequest; every other URL gets 404. Network loads stay blocked:
            // without INTERNET permission WebView throws SecurityException on setBlockNetworkLoads(false)
            // (crash seen on the API 36 emulator, 2026-11-14).
            settings.blockNetworkLoads = true
            settings.allowContentAccess = false
            settings.allowFileAccess = false
            @Suppress("DEPRECATION") settings.allowFileAccessFromFileURLs = false
            @Suppress("DEPRECATION") settings.allowUniversalAccessFromFileURLs = false
            webViewClient = object : WebViewClient() {
                override fun shouldInterceptRequest(view: WebView, req: WebResourceRequest): WebResourceResponse {
                    val u = req.url
                    val path = u.path.orEmpty()
                    val allowed = u.scheme == "https" && u.host == ORIGIN_HOST && path.startsWith("/solc/") &&
                        !path.contains("..") && path.count { it == '/' } == 2
                    if (!allowed) return WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), null)
                    val mime = if (path.endsWith(".html")) "text/html" else "application/javascript"
                    return try { WebResourceResponse(mime, "utf-8", assets.open(path.removePrefix("/"))) }
                    catch (e: java.io.IOException) { WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), null) }
                }
                override fun shouldOverrideUrlLoading(view: WebView, req: WebResourceRequest) = true // no navigation
            }
            webChromeClient = object : WebChromeClient() {
                override fun onConsoleMessage(m: ConsoleMessage): Boolean {
                    Log.i("ZPortSolc", "${m.messageLevel()} ${m.message()} @${m.sourceId()}:${m.lineNumber()}"); return true
                }
            }
            addJavascriptInterface(Bridge(), "ZBridge")
            loadUrl("https://$ORIGIN_HOST/solc/runner.html")
        }
        main.postDelayed({ if (compilerVersion == null) onLoadTimeout?.invoke() }, 180_000)
    }
    private var onLoadTimeout: (() -> Unit)? = null

    override fun createView(host: ModuleHost): View {
        val c = host.ctx; val col = Ui.column(c)
        val autorun = c.intent?.getBooleanExtra("solidity_autorun", false) == true
        col.addView(Ui.label(c, "Compile Solidity offline (soljson WASM in a network-blocked WebView), run 10 AST rules (subset, validated against Slither), and inspect compiled bytecode with libzevm.", 13f, Ui.MUTED))
        val src = Ui.input(c, "Solidity source (single file; imports are not resolved)", multiline = true).apply { maxLines = 14 }
        val evm = Ui.input(c, "evmVersion (default cancun)")
        val opt = CheckBox(c).apply { text = "Optimizer (200 runs)"; setTextColor(Ui.MUTED); isChecked = true }
        val source = arrayOf("pasted"); var fileName = "Contract.sol"
        col.addView(src); col.addView(evm); col.addView(opt)
        val status = Ui.label(c, "Compiler not loaded (first compile loads ~9 MB WASM)", 12f, Ui.MUTED)
        val out = Ui.mono(c).apply { visibility = View.GONE }
        var report: JSONObject? = null; var findings: List<Finding> = emptyList()
        val b = Ui.row(c)
        lateinit var compileNow: () -> Unit
        b.addView(Ui.button(c, "Compile & analyze", primary = true) { compileNow() })
        compileNow = compile@{
            val text = src.text.toString()
            if (text.isBlank()) { host.toast("Paste or import a .sol file first"); return@compile }
            status.text = "Loading compiler…"; status.setTextColor(Ui.MUTED)
            onLoadTimeout = { status.text = "Compiler did not start within 180 s (see logcat tag ZPortSolc)"; status.setTextColor(Ui.ERR) }
            val tLoad = System.nanoTime()
            ensureWeb(host) { ver ->
                val loadMs = (System.nanoTime() - tLoad) / 1_000_000
                status.text = "Compiling with soljson $ver…"
                val input = JSONObject().put("language", "Solidity")
                    .put("sources", JSONObject().put(fileName, JSONObject().put("content", text)))
                    .put("settings", JSONObject()
                        .put("evmVersion", evm.text.toString().trim().ifEmpty { "cancun" })
                        .put("optimizer", JSONObject().put("enabled", opt.isChecked).put("runs", 200))
                        .put("outputSelection", JSONObject().put("*", JSONObject()
                            .put("*", JSONArray(listOf("abi", "evm.bytecode.object", "evm.deployedBytecode.object", "evm.methodIdentifiers")))
                            .put("", JSONArray(listOf("ast"))))))
                val id = nextId++
                val t0 = System.nanoTime()
                waiting[id] = { r ->
                    val ms = (System.nanoTime() - t0) / 1_000_000
                    r.onFailure { status.text = "Compiler error: ${it.message?.take(300)}"; status.setTextColor(Ui.ERR) }
                    r.onSuccess { json ->
                        host.background({ _ -> render(JSONObject(json), fileName) }) { rr ->
                            rr.onSuccess { (txt, fs, combined) ->
                                findings = fs
                                out.text = txt; out.visibility = View.VISIBLE
                                status.text = "Done • compile+rules ${ms} ms (WebView) • compiler load ${loadMs} ms • local"
                                status.setTextColor(Ui.OK)
                                report = Report.build(host.appName, host.appVersion, id(), "solidity.compile_analyze", text.toByteArray(),
                                    source[0], source[0] == "sample", JSONObject().put("compiler", "soljson $ver").put("evmVersion", input.getJSONObject("settings").getString("evmVersion"))
                                        .put("optimizer", opt.isChecked).put("compiler_load_ms", loadMs), combined.toString(), ms, fs)
                                // adb-driven validation hook: machine-readable copy in the app-specific dir
                                if (autorun) c.getExternalFilesDir(null)?.let { java.io.File(it, "solidity-autorun.json").writeText(report!!.toString(2)) }
                            }.onFailure { status.text = "Render failed: ${it.message}"; status.setTextColor(Ui.ERR) }
                        }
                    }
                }
                web!!.evaluateJavascript("zRun($id, ${JSONObject.quote(input.toString())}, ${JSONObject.quote(JSONObject().put(fileName, text).toString())})", null)
            }
        }
        b.addView(Ui.button(c, "Import .sol") {
            host.openDocument { bytes, name -> src.setText(bytes.toString(Charsets.UTF_8)); fileName = name.ifBlank { "Contract.sol" }; source[0] = "file:$name" }
        })
        b.addView(Ui.button(c, "Sample") {
            src.setText(SAMPLE); fileName = "VulnerableVault.sol"; source[0] = "sample"
        })
        b.addView(Ui.button(c, "Export JSON") {
            val r = report ?: return@button host.toast("Compile first")
            host.createDocument("solidity-report.json", "application/json") { r.toString(2).toByteArray() }
        })
        b.addView(Ui.button(c, "Export SARIF") {
            if (report == null) return@button host.toast("Compile first")
            host.createDocument("solidity.sarif", "application/sarif+json") { Report.sarif(host.appName, host.appVersion, fileName, findings).toString(2).toByteArray() }
        })
        col.addView(b); col.addView(status); col.addView(out)
        if (autorun) col.post { src.setText(SAMPLE); fileName = "VulnerableVault.sol"; source[0] = "sample"; compileNow() }
        return col
    }

    private fun id() = id

    /** Builds the summary text, merged findings, and a compact combined result object. Runs off the UI thread. */
    private fun render(res: JSONObject, file: String): Triple<String, List<Finding>, JSONObject> {
        val out = res.getJSONObject("output"); val sb = StringBuilder(); val fs = mutableListOf<Finding>()
        val errs = out.optJSONArray("errors") ?: JSONArray()
        var nErr = 0
        for (i in 0 until errs.length()) {
            val e = errs.getJSONObject(i)
            if (e.optString("severity") == "error") nErr++
            sb.append("[${e.optString("severity")}] ${e.optString("formattedMessage", e.optString("message")).trim().lines().take(3).joinToString(" / ")}\n")
        }
        val combined = JSONObject().put("compile_ms", res.optLong("compile_ms")).put("rules_ms", res.optLong("rules_ms"))
            .put("errors", errs).put("ast_rules", res.getJSONObject("ast_rules"))
        val contracts = JSONObject()
        out.optJSONObject("contracts")?.let { files ->
            for (f in files.keys()) { val cs = files.getJSONObject(f); for (name in cs.keys()) {
                val cobj = cs.getJSONObject(name)
                val rt = cobj.optJSONObject("evm")?.optJSONObject("deployedBytecode")?.optString("object").orEmpty()
                val mids = cobj.optJSONObject("evm")?.optJSONObject("methodIdentifiers") ?: JSONObject()
                sb.append("\n■ $name  runtime ${rt.length / 2} B, ${mids.length()} functions\n")
                for (sig in mids.keys()) sb.append("   0x${mids.getString(sig)}  $sig\n")
                val bytes = Hex.decode(rt)
                if (bytes != null && bytes.isNotEmpty()) {
                    val a = JSONObject(Zevm.analyze(bytes))
                    val bf = Report.bytecodeFindings(a).map { it.copy(message = "[$name bytecode] ${it.message}") }
                    fs += bf
                    val zsel = a.optJSONArray("selectors")?.length() ?: 0
                    sb.append("   libzevm: ${a.optString("min_fork")} min fork, $zsel dispatcher selectors" +
                        (if (zsel != mids.length()) " (≠ ${mids.length()} ABI functions)" else " (matches ABI)") + "\n")
                    contracts.put(name, JSONObject().put("runtime_size", bytes.size).put("methodIdentifiers", mids).put("libzevm_analysis", a))
                }
            } }
        }
        combined.put("contracts", contracts)
        val rules = res.getJSONObject("ast_rules").getJSONArray("findings")
        val astFs = (0 until rules.length()).map { val f = rules.getJSONObject(it)
            Finding("ZAST-" + f.getString("rule"), levelOf(f.getString("rule")), "${f.getString("contract")}.${f.getString("function")}: ${f.getString("message")}",
                file = f.optString("file", file), line = if (f.isNull("line")) null else f.getInt("line")) }
        sb.append("\nAST rule findings (${astFs.size}; subset of Slither detectors, not a full audit):\n")
        if (astFs.isEmpty()) sb.append("  none\n")
        astFs.forEach { sb.append("  [${it.level}] L${it.line ?: "?"} ${it.ruleId}: ${it.message}\n") }
        if (nErr > 0) sb.insert(0, "✗ $nErr compiler error(s)\n")
        return Triple(sb.toString(), astFs + fs, combined)
    }

    private fun levelOf(rule: String) = when (rule) {
        "reentrancy-eth", "suicidal", "controlled-delegatecall", "tx-origin", "unchecked-lowlevel", "unchecked-send" -> "warning"
        else -> "note"
    }

    companion object {
        /** Reserved for app-local content by the AndroidX WebViewAssetLoader convention; never resolved on the network here. */
        const val ORIGIN_HOST = "appassets.androidplatform.net"
        // SYNTHETIC intentionally vulnerable sample (fixtures/evm/contracts/src/VulnerableVault.sol).
        val SAMPLE = """
// SPDX-License-Identifier: MIT
pragma solidity >=0.8.19;
contract VulnerableVault {
    mapping(address => uint256) public deposits;
    address public owner;
    constructor() { owner = msg.sender; }
    function deposit() external payable { deposits[msg.sender] += msg.value; }
    function withdraw() external {
        uint256 a = deposits[msg.sender];
        (bool ok,) = msg.sender.call{value: a}("");
        require(ok);
        deposits[msg.sender] = 0;
    }
    function setOwner(address n) external { require(tx.origin == owner); owner = n; }
    function exec(address target, bytes calldata data) external { (bool ok,) = target.delegatecall(data); require(ok); }
    function kill() external { selfdestruct(payable(msg.sender)); }
    function ping(address t) external { t.call(""); }
    function lucky() external view returns (bool) { return block.timestamp % 7 == 0; }
}
""".trimIndent()
    }
}
