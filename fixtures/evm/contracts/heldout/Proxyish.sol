// SPDX-License-Identifier: MIT
// HELD-OUT synthetic fixture (written after rule freeze).
pragma solidity ^0.8.24;

contract Proxyish {
    address public implementation;
    address public owner;
    uint256 public counter;
    constructor(address i) { implementation = i; owner = msg.sender; }

    function upgrade(address i) external { require(msg.sender == owner); implementation = i; }
    function forward(address to, bytes memory payload) public returns (bytes memory) {
        (bool ok, bytes memory ret) = to.delegatecall(payload);
        require(ok, "fwd");
        return ret;
    }
    fallback() external payable {
        (bool ok, ) = implementation.delegatecall(msg.data);
        require(ok);
    }
    function sweep(address payable to) external { require(tx.origin == msg.sender); counter++; to.send(address(this).balance); }
    function claim(uint256 amt) external {
        require(counter >= amt);
        (bool ok, ) = msg.sender.call{value: amt}("");
        require(ok);
        counter -= amt;
    }
}
