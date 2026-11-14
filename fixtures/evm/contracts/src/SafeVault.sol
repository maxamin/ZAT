// SPDX-License-Identifier: MIT
// Synthetic NEGATIVE-control fixture: same shapes as VulnerableVault, done safely.
pragma solidity >=0.8.19;

contract SafeVault {
    mapping(address => uint256) public deposits;
    address public owner;
    address public immutable impl;
    modifier onlyOwner() { require(msg.sender == owner, "owner"); _; }
    constructor(address i) { owner = msg.sender; impl = i; }

    function deposit() external payable { deposits[msg.sender] += msg.value; }
    // checks-effects-interactions
    function withdraw() external {
        uint256 a = deposits[msg.sender];
        deposits[msg.sender] = 0;
        (bool ok,) = msg.sender.call{value: a}("");
        require(ok, "send");
    }
    function setOwner(address n) external onlyOwner { require(n != address(0)); owner = n; }
    // delegatecall to a fixed implementation (not caller-controlled)
    function exec(bytes calldata data) external onlyOwner { (bool ok,) = impl.delegatecall(data); require(ok); }
    function kill() external onlyOwner { selfdestruct(payable(owner)); }
    function ping(address t) external { require(t != address(0)); (bool ok,) = t.call(""); require(ok); }
    function originIsSender() external view returns (bool) { return tx.origin == msg.sender; } // not authorization of a state change
}
