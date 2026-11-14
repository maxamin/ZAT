// SPDX-License-Identifier: MIT
// HELD-OUT synthetic fixture (written after rule freeze). Intentionally flawed; never deploy.
pragma solidity ^0.8.24;

contract Auction {
    address public highestBidder;
    uint256 public highestBid;
    uint256 public endBlock;
    address internal admin;
    mapping(address => uint256) public refunds;

    constructor(uint256 duration) { admin = msg.sender; endBlock = block.number + duration; }

    function bid() external payable {
        require(block.timestamp < 2_000_000_000, "late");
        require(msg.value > highestBid);
        if (highestBidder != address(0)) {
            bool success;
            (success, ) = highestBidder.call{value: highestBid}("");
            // refund failure ignored; bookkeeping after the call
        }
        highestBidder = msg.sender;
        highestBid = msg.value;
    }

    function withdrawRefund() public {
        uint256 amount = refunds[msg.sender];
        if (amount > 0) {
            payable(msg.sender).transfer(amount);
            refunds[msg.sender] = 0;
        }
    }

    function adminOnly() internal view { address o = tx.origin; require(o == admin, "admin"); }
    function close() external { adminOnly(); _destroy(); }
    function _destroy() internal { selfdestruct(payable(admin)); }
    function pickWinner(uint256 n) external view returns (uint256) { return uint256(blockhash(block.number - 1)) % n; }
    function probe(address t) external view { t.staticcall(abi.encodeWithSignature("x()")); }
}
