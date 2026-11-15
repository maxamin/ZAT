package research.ziionport.workbench

import research.ziionport.zcore.ui.AboutModule
import research.ziionport.zcore.ui.AuditModule
import research.ziionport.zcore.ui.BytecodeModule
import research.ziionport.zcore.ui.CalldataModule
import research.ziionport.zcore.ui.HostActivity
import research.ziionport.zcore.ui.SelfTestModule
import research.ziionport.zcore.ui.SignatureModule
import research.ziionport.zcore.ui.SolidityModule
import research.ziionport.zcore.ui.ToolModule

/** Unified workbench: every validated module in one APK, sharing zcore + one report schema. */
class MainActivity : HostActivity() {
    override val appName = "ZPort Workbench"
    override fun modules(): List<ToolModule> = listOf(
        SolidityModule(), AuditModule(), CalldataModule(), BytecodeModule(inferAbi = true), SignatureModule(), SelfTestModule(),
        AboutModule("\nWorkbench extras: offline Solidity compilation (soljson 0.8.28,\nsolc's official WASM build, GPL-3.0) and the zport AST rule subset;\nRust audit = rustsec 0.34.0 (cargo-audit 0.23.0 engine) + RustSec advisory-db\nsnapshot (CC0-1.0), offline."),
    )
}
