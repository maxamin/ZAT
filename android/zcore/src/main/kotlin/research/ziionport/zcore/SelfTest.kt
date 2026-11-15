package research.ziionport.zcore

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/**
 * On-device fixture self-test. Fixtures and expected values were produced on the host by
 * independent oracles (eth_abi 5.2.0, pycryptodome keccak, solc methodIdentifiers) and are
 * shipped as assets; this runner only compares libzevm's output against them.
 */
object SelfTest {
    data class Suite(val name: String, val cases: Int, val pass: Int, val ms: Long, val firstFailures: List<String>)

    private fun lines(ctx: Context, name: String): List<JSONObject> =
        ctx.assets.open(name).bufferedReader().readLines().filter { it.isNotBlank() }.map { JSONObject(it) }

    /** structural equality of org.json values (Android's org.json has no similar()) */
    fun same(a: Any?, b: Any?): Boolean = when {
        a is JSONArray && b is JSONArray -> a.length() == b.length() && (0 until a.length()).all { same(a.get(it), b.get(it)) }
        a is JSONObject && b is JSONObject -> a.length() == b.length() && a.keys().asSequence().all { b.has(it) && same(a.get(it), b.get(it)) }
        else -> a == b
    }

    fun run(ctx: Context, isCancelled: () -> Boolean = { false }): List<Suite> {
        val out = mutableListOf<Suite>()
        argStats[0] = 0; argStats[1] = 0
        fun suite(name: String, file: String, check: (JSONObject) -> String?) {
            val t0 = System.nanoTime(); var pass = 0; val fails = mutableListOf<String>()
            val rows = lines(ctx, file)
            for (r in rows) {
                if (isCancelled()) break
                val err = try { check(r) } catch (e: Exception) { "exception ${e.javaClass.simpleName}: ${e.message}" }
                if (err == null) pass++ else if (fails.size < 5) fails += err
            }
            out += Suite(name, rows.size, pass, (System.nanoTime() - t0) / 1_000_000, fails)
        }
        suite("keccak", "keccak.jsonl") { r ->
            val got = Hex.encode(Zevm.keccak256(Hex.decode(r.getString("hex"))!!))
            if (got == r.getString("keccak")) null else "len ${r.getInt("len")}"
        }
        suite("abi-valid", "abi-valid.jsonl") { r ->
            val o = JSONObject(Zevm.decodeCalldata(r.getString("sig"), Hex.decode(r.getString("calldata"))!!, 0))
            if (o.optBoolean("ok") && same(o.getJSONArray("values"), r.getJSONArray("expected"))) null else r.getString("id")
        }
        suite("abi-malformed", "abi-malformed.jsonl") { r ->
            val o = JSONObject(Zevm.decodeCalldata(r.getString("sig"), Hex.decode(r.getString("calldata"))!!, 0))
            val acc = r.getBoolean("oracle_accepts")
            when {
                o.optBoolean("ok") != acc -> "${r.getString("id")} accept=${o.optBoolean("ok")} oracle=$acc"
                acc && !same(o.getJSONArray("values"), r.getJSONArray("oracle_result")) -> "${r.getString("id")} values"
                else -> null
            }
        }
        suite("selectors", "selectors.jsonl") { r ->
            val o = JSONObject(Zevm.analyze(Hex.decode(r.getString("hex"))!!))
            val got = (0 until o.getJSONArray("selectors").length()).map { o.getJSONArray("selectors").getJSONObject(it).getString("selector") }.toSet()
            val want = (0 until r.getJSONArray("selectors").length()).map { r.getJSONArray("selectors").getString(it) }.toSet()
            if (got == want) null else "${r.getString("id")} missed=${want - got} extra=${got - want}"
        }
        if (Zevmole.available) suite("evmole", "selectors.jsonl") { r ->
            val o = JSONObject(Zevmole.info(Hex.decode(r.getString("hex"))!!))
            val fs = o.getJSONArray("functions")
            val got = (0 until fs.length()).associate { fs.getJSONObject(it).getString("selector") to fs.getJSONObject(it).optString("arguments") }
            val want = (0 until r.getJSONArray("selectors").length()).map { r.getJSONArray("selectors").getString(it) }.toSet()
            val sigs = r.optJSONObject("signatures") ?: JSONObject()
            val argOk = want.count { got[it] != null && got[it] == sigs.optString(it, "?") }
            // pass = exact selector set; argument inference is reported, not required (heuristic by design)
            if (got.keys == want) { argStats[0] += argOk; argStats[1] += want.size; null } else "${r.getString("id")} missed=${want - got.keys} extra=${got.keys - want}"
        }
        return out
    }

    /** evmole argument inference: [exact, total] over the last run (informational). */
    val argStats = intArrayOf(0, 0)

    fun toJson(suites: List<Suite>): JSONObject = JSONObject().apply {
        put("schema", "zport-selftest/v1"); put("engine_version", Zevm.version())
        put("abi", android.os.Build.SUPPORTED_ABIS.firstOrNull()); put("android_api", android.os.Build.VERSION.SDK_INT)
        put("device", "${android.os.Build.MANUFACTURER} ${android.os.Build.MODEL}")
        put("all_pass", suites.all { it.pass == it.cases } && suites.isNotEmpty())
        if (argStats[1] > 0) put("evmole_arguments_exact", "${argStats[0]}/${argStats[1]}")
        put("suites", JSONArray().apply {
            suites.forEach { put(JSONObject().put("name", it.name).put("cases", it.cases).put("pass", it.pass).put("ms", it.ms).put("first_failures", JSONArray(it.firstFailures))) }
        })
    }
}
