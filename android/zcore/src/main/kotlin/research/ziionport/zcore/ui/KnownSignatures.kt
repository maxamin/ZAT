package research.ziionport.zcore.ui

import org.json.JSONObject
import research.ziionport.zcore.Zevm

/** Small offline signature table; selectors are computed by libzevm at runtime, not hardcoded. */
object KnownSignatures {
    val SIGS = listOf(
        "transfer(address,uint256)", "approve(address,uint256)", "transferFrom(address,address,uint256)",
        "increaseAllowance(address,uint256)", "decreaseAllowance(address,uint256)",
        "permit(address,address,uint256,uint256,uint8,bytes32,bytes32)", "setApprovalForAll(address,bool)",
        "safeTransferFrom(address,address,uint256)", "safeTransferFrom(address,address,uint256,bytes)",
        "safeTransferFrom(address,address,uint256,uint256,bytes)", "safeBatchTransferFrom(address,address,uint256[],uint256[],bytes)",
        "multicall(bytes[])", "multicall(uint256,bytes[])", "execute(bytes,bytes[],uint256)", "execute((address,uint256,bytes)[])",
        "swapExactTokensForTokens(uint256,uint256,address[],address,uint256)", "swapExactETHForTokens(uint256,address[],address,uint256)",
        "deposit()", "withdraw(uint256)", "balanceOf(address)", "allowance(address,address)", "totalSupply()",
        "name()", "symbol()", "decimals()", "owner()", "transferOwnership(address)", "renounceOwnership()",
        "upgradeTo(address)", "upgradeToAndCall(address,bytes)", "initialize()",
        "supportsInterface(bytes4)", "isApprovedForAll(address,address)", "ownerOf(uint256)", "getApproved(uint256)",
    )
    val bySelector: Map<String, String> by lazy {
        SIGS.associateBy { JSONObject(Zevm.signatureInfo(it)).getString("selector") }
    }
    fun name(selector: String): String? = bySelector[selector.lowercase()]
}
