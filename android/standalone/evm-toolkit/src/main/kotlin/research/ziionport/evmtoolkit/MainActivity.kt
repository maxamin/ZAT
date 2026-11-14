package research.ziionport.evmtoolkit

import research.ziionport.zcore.ui.AboutModule
import research.ziionport.zcore.ui.BytecodeModule
import research.ziionport.zcore.ui.CalldataModule
import research.ziionport.zcore.ui.HostActivity
import research.ziionport.zcore.ui.SelfTestModule
import research.ziionport.zcore.ui.SignatureModule
import research.ziionport.zcore.ui.ToolModule

/** Standalone APK for ZPORT-001 (ABI/calldata) + ZPORT-002 (bytecode). */
class MainActivity : HostActivity() {
    override val appName = "ZPort EVM Toolkit"
    override fun modules(): List<ToolModule> =
        listOf(CalldataModule(), SignatureModule(), BytecodeModule(), SelfTestModule(), AboutModule())
}
