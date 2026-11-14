// SPDX-License-Identifier: MIT
// Synthetic fixture with patterns that are easy to over/under-report.
pragma solidity 0.8.28;

contract Tricky {
    mapping(address => uint256) public bal;
    address owner = msg.sender;
    uint256 public last;
    // send() result ignored
    function pay(address payable to) external { to.send(1); }
    // reentrancy through a nested block
    function withdrawNested(uint256 a) external {
        if (a > 0) {
            (bool ok,) = payable(msg.sender).call{value: a}("");
            if (ok) { bal[msg.sender] -= a; }
        }
    }
    // timestamp stored, not compared
    function stamp() external { last = block.timestamp; }
    // tx.origin in a revert condition
    function guarded() external { if (tx.origin != owner) revert(); last = 1; }
    // delegatecall target from storage (owner-set)
    address public plugin;
    function setPlugin(address p) external { require(msg.sender == owner); plugin = p; }
    function runPlugin(bytes calldata d) external { (bool ok,) = plugin.delegatecall(d); require(ok); }
}
