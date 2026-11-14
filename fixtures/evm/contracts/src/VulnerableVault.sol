// SPDX-License-Identifier: MIT
// INTENTIONALLY VULNERABLE synthetic fixture for analyzer testing. Never deploy.
pragma solidity >=0.8.19;

contract VulnerableVault {
    mapping(address => uint256) public deposits;
    address public owner;
    constructor() { owner = msg.sender; }

    function deposit() external payable { deposits[msg.sender] += msg.value; }

    // V1: reentrancy — external call before state update
    function withdraw() external {
        uint256 a = deposits[msg.sender];
        (bool ok,) = msg.sender.call{value: a}("");
        require(ok);
        deposits[msg.sender] = 0;
    }
    // V2: tx.origin authentication
    function setOwner(address n) external { require(tx.origin == owner); owner = n; }
    // V3: arbitrary delegatecall
    function exec(address target, bytes calldata data) external { (bool ok,) = target.delegatecall(data); require(ok); }
    // V4: unprotected selfdestruct
    function kill() external { selfdestruct(payable(msg.sender)); }
    // V5: unchecked low-level call return value
    function ping(address t) external { t.call(""); }
    // V6: timestamp dependence
    function lucky() external view returns (bool) { return block.timestamp % 7 == 0; }
}
