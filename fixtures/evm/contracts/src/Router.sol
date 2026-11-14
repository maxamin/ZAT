// SPDX-License-Identifier: MIT
// Synthetic fixture with many external functions (exercises binary-search dispatch).
pragma solidity >=0.8.19;

contract Router {
    struct Call { address target; uint256 value; bytes data; }
    uint256 public n;
    function multicall(bytes[] calldata d) external returns (bytes[] memory r) { r = d; n++; }
    function execute(Call[] calldata c) external payable { n += c.length; }
    function swapExactTokensForTokens(uint256 a, uint256 b, address[] calldata p, address to, uint256 dl) external returns (uint256[] memory r) { r = new uint256[](p.length); r[0] = a + b + dl; to; }
    function permit(address o, address s, uint256 v, uint256 d, uint8 vv, bytes32 r, bytes32 ss) external { n += v + d + vv + uint256(r) + uint256(ss); o; s; }
    function setApprovalForAll(address op, bool ok) external { op; ok; n++; }
    function f1() external { n = 1; } function f2() external { n = 2; } function f3() external { n = 3; }
    function f4() external { n = 4; } function f5() external { n = 5; } function f6() external { n = 6; }
    function f7() external { n = 7; } function f8() external { n = 8; } function f9() external { n = 9; }
    function f10() external { n = 10; } function f11() external { n = 11; } function f12() external { n = 12; }
    function name() external pure returns (string memory) { return "Router"; }
    function tload_demo(uint256 x) external returns (uint256 y) { assembly { tstore(0, x) y := tload(0) } }
}
