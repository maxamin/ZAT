> For the complete documentation index, see [llms.txt](https://docs.ziion.org/llms.txt). Markdown versions of documentation pages are available by appending `.md` to page URLs; this page is available as [Markdown](https://docs.ziion.org/discover-the-tools/evm-tools.md).

# EVM Tools

## Brownie

Brownie is a Python-based development and testing framework for smart contracts targeting the [Ethereum Virtual Machine](https://solidity.readthedocs.io/en/v0.6.0/introduction-to-smart-contracts.html#the-ethereum-virtual-machine).

**Website**: <https://github.com/eth-brownie/brownie>

**Author**: Eth-Brownie

**License**: Free, MIT

**Commands**: `brownie -h`

**Platforms**: **amd64**, **arm64**.

## Certora-cli

Command-line interface for Certora Prover.

**Website**: <https://docs.certora.com>

**Author**: Certora

**License**: Free

**Commands**: `certora-cli --help`

**Platforms**: **amd64**, **arm64**.

## Foundry

Foundry is a blazing fast, portable and modular toolkit for Ethereum application development written in Rust.

**Website**: <https://github.com/foundry-rs/foundry>

**Author**: Foundry

**License**: Free, MIT, Apache 2.0

**Commands**: `cast -h` or `forge -h`

**Platforms**: **amd64**, **arm64**.

## Ganache-cli

A tool for creating a local blockchain for fast Ethereum development.

**Website**: <https://github.com/trufflesuite/ganache>

**Author**: Truffle Suite

**License**: Free, MIT

**Commands**: `ganache --help`

**Platforms**: **amd64**, **arm64**.

## Ganache UI

Personal blockchain for Ethereum development.

**Website**: <https://github.com/trufflesuite/ganache-ui>

**Author**: Truffle Suite

**License**: Free

**Commands**: `ganache-2.6.0.AppImage`

**Platforms**: **amd64**.

## Geth (Go-Ethereum)

Official Go implementation of the Ethereum protocol.

**Website**: <https://github.com/ethereum/go-ethereum>

**Author**: Ethereum

**License**: Free, GPL 3.0

**Commands**: `geth -h`

**Platforms**: **amd64**, **arm64**.

## HEVM

Debug, fuzz, or symbolically execute local code or mainnet state with a testing-oriented EVM.

**Website**: <https://github.com/ethereum/hevm>

**Author**: Ethereum

**License**: Free, AGPL 3.0

**Commands**: `hevm -h`

**Platforms**: **amd64**.

## Remix IDE (Local)

Remix is a browser-based compiler and IDE that enables users to build Ethereum contracts with Solidity language and to debug transactions.

**Website**: <https://github.com/ethereum/remix-project>

**Author**: Ethereum

**License**: Free, MIT

**Commands**:

amd64: `docker pull remixproject/remix-ide:latest && docker run -p 8080:80 remixproject/remix-ide:latest & firefox http://127.0.0.1:8080`

arm64: `cd ~/.remix && nx serve & firefox http://localhost:8080`

**Platforms**: **amd64**, **arm64**.

## Scribble

A Solidity runtime verification tool for property-based testing.

**Website**: <https://github.com/ConsenSys/scribble>

**Author**: ConsenSys

**License**: Free, Apache 2.0

**Commands**: `scribble -h`

**Platforms**: **amd64**, **arm64**.

## Scribble-Generator

Scribble generator is an add-on utility for the Scribble specification language.

**Website**: <https://github.com/ConsenSys/scribble>

**Author**: ConsenSys

**License**: Free, Apache 2.0

**Commands**: `scribble-generate --help`

**Platforms**: **amd64**, **arm64**.

## Solc-Select

Manage and switch between Solidity compiler versions.

**Website**: <https://github.com/crytic/solc-select>

**Author**: Crytic by Trail Of Bits

**License**: Free, AGPL 3.0

**Commands**: `solc-select --help`

**Platforms**: **amd64**.

**Notes:** For the **arm64** version of **ZIION**, we use our own ziion-cli, as solc-select still isn't compatible with arm64 versions of solc. For more info on arm64, please type `ziion solc-select --help`.

## Truffle

Truffle is a development environment, testing framework and asset pipeline for Ethereum, aiming to make life as an Ethereum developer easier.

**Website**: <https://github.com/trufflesuite/truffle>

**Author**: Truffle Suite

**License**: Free, MIT

**Commands**: `truffle -h`

**Platforms**: **amd64**, **arm64**.
