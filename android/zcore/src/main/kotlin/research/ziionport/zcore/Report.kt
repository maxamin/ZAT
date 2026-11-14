package research.ziionport.zcore

import android.os.Build
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone

/** A single observation derived from engine output. Levels follow SARIF (error|warning|note). */
data class Finding(val ruleId: String, val level: String, val message: String, val pc: Long? = null,
                   val file: String? = null, val line: Int? = null)

/**
 * zport-report/v1 — the common report schema shared by every ZPort APK and the workbench.
 * Only real engine output goes in here; samples are flagged `synthetic_input=true`.
 */
object Report {
    const val SCHEMA = "zport-report/v1"

    private fun now(): String = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US)
        .apply { timeZone = TimeZone.getTimeZone("UTC") }.format(Date())

    fun build(
        app: String, appVersion: String, module: String, operation: String,
        input: ByteArray, inputSource: String, synthetic: Boolean, params: JSONObject,
        engineJson: String, durationMs: Long, findings: List<Finding>,
    ): JSONObject = JSONObject().apply {
        put("schema", SCHEMA)
        put("generated_at", now())
        put("tool", JSONObject().put("app", app).put("app_version", appVersion).put("module", module)
            .put("engine", "libzevm").put("engine_version", Zevm.version()))
        put("execution", JSONObject().put("mode", "local-native").put("abi", Build.SUPPORTED_ABIS.firstOrNull())
            .put("android_api", Build.VERSION.SDK_INT).put("device", "${Build.MANUFACTURER} ${Build.MODEL}")
            .put("duration_ms", durationMs))
        put("input", JSONObject().put("operation", operation).put("source", inputSource)
            .put("size", input.size).put("sha256", Hex.sha256(input)).put("params", params))
        put("synthetic_input", synthetic)
        put("result", JSONObject(engineJson))
        put("findings", JSONArray().apply {
            findings.forEach { f ->
                put(JSONObject().put("rule", f.ruleId).put("level", f.level).put("message", f.message).apply {
                    f.pc?.let { put("pc", it) }; f.file?.let { put("file", it) }; f.line?.let { put("line", it) } })
            }
        })
        put("disclaimer", "Research build; not an official ZIION release. Findings are static observations, not proof of exploitability.")
    }

    /** Observations derived from zevm_analyze output. Deliberately conservative wording. */
    fun bytecodeFindings(analysis: JSONObject): List<Finding> {
        if (!analysis.optBoolean("ok")) return emptyList()
        val out = mutableListOf<Finding>()
        analysis.optJSONObject("pattern")?.let { p ->
            when (p.optString("kind")) {
                "eip1167-minimal-proxy" -> out += Finding("ZEVM-PROXY-EIP1167", "note", "EIP-1167 minimal proxy delegating every call to ${p.optString("implementation")}")
                "eip7702-delegation" -> out += Finding("ZEVM-EIP7702-DELEGATION", "warning", "EIP-7702 delegation designator: this account's code is ${p.optString("target")}; review that contract before signing for this account")
                "eof-container" -> out += Finding("ZEVM-EOF", "note", "EOF container: not analysed")
            }
        }
        val jumps = analysis.optJSONArray("invalid_static_jumps") ?: JSONArray()
        for (i in 0 until jumps.length()) {
            val j = jumps.getJSONObject(i)
            out += Finding("ZEVM-STATIC-JUMP-INVALID", "warning", "PUSH-constant jump to ${j.optLong("target")}, which is not a JUMPDEST (would revert if reached; may also be data mis-decoded as code)", j.optLong("pc"))
        }
        val notable = mapOf(
            "SELFDESTRUCT" to ("ZEVM-OP-SELFDESTRUCT" to "warning"), "DELEGATECALL" to ("ZEVM-OP-DELEGATECALL" to "note"),
            "CALLCODE" to ("ZEVM-OP-CALLCODE" to "warning"), "ORIGIN" to ("ZEVM-OP-ORIGIN" to "note"),
            "CREATE2" to ("ZEVM-OP-CREATE2" to "note"),
        )
        val ops = analysis.optJSONArray("notable_opcodes") ?: JSONArray()
        for (i in 0 until ops.length()) {
            val o = ops.getJSONObject(i)
            val (rule, level) = notable[o.optString("op")] ?: continue
            val pcs = o.optJSONArray("pcs")
            out += Finding(rule, level, "${o.optString("op")} appears ${o.optInt("count")}x (first pcs: ${pcs})", pcs?.optLong(0))
        }
        if (analysis.optInt("unknown_opcodes") > 0)
            out += Finding("ZEVM-UNKNOWN-OPCODE", "note", "${analysis.optInt("unknown_opcodes")} byte(s) decode to opcodes undefined through Osaka (often data sections)")
        if (analysis.optBoolean("truncated_push"))
            out += Finding("ZEVM-TRUNCATED-PUSH", "note", "Final PUSH immediate runs past the end of the code region")
        return out
    }

    /** SARIF 2.1.0 log; locations are byte offsets into the analysed bytecode. */
    fun sarif(app: String, appVersion: String, artifactName: String, findings: List<Finding>): JSONObject {
        val rules = JSONArray(); val seen = HashSet<String>()
        findings.forEach { if (seen.add(it.ruleId)) rules.put(JSONObject().put("id", it.ruleId)) }
        val results = JSONArray()
        findings.forEach { f ->
            val loc = JSONObject().put("physicalLocation", JSONObject()
                .put("artifactLocation", JSONObject().put("uri", f.file ?: artifactName))
                .apply {
                    when {
                        f.line != null -> put("region", JSONObject().put("startLine", f.line))
                        f.pc != null -> put("region", JSONObject().put("byteOffset", f.pc).put("byteLength", 1))
                    }
                })
            results.put(JSONObject().put("ruleId", f.ruleId).put("level", f.level)
                .put("message", JSONObject().put("text", f.message)).put("locations", JSONArray().put(loc)))
        }
        return JSONObject()
            .put("\$schema", "https://json.schemastore.org/sarif-2.1.0.json")
            .put("version", "2.1.0")
            .put("runs", JSONArray().put(JSONObject()
                .put("tool", JSONObject().put("driver", JSONObject().put("name", app).put("version", appVersion)
                    .put("informationUri", "https://github.com/ziion-os").put("rules", rules)))
                .put("results", results)))
    }
}
