> For the complete documentation index, see [llms.txt](https://docs.ziion.org/llms.txt). Markdown versions of documentation pages are available by appending `.md` to page URLs; this page is available as [Markdown](https://docs.ziion.org/misc/changelog.md).

# ChangeLog

## ZIION 23.2

All tools have been updated to their latest version at the time of making the VMs.\
Version 23.2 sees the addition of 3 metapackages, to allow complete ecosystem auditing of web3 projects:

### ziion-cloud

* Alibaba CLI (aliyun)
* AWS CLI
* Azure CLI
* CloudSploit
* DigitalOcean CLI
* Google Cloud CLI
* Peirates
* Popeye
* Prowler
* ScoutSuite
* SteamPipe

### ziion-web

* Arjun
* Burp Suite Community
* Dalfox
* FeroxBuster
* Ffuf
* Findomain
* FoxyProxy Extension for FireFox
* GAU
* GitLeaks
* GitTools - Dumper, Extractor and Finder
* GoBuster
* httpX
* Hydra
* mitmproxy, mitmdump & mitmweb
* nGrok
* Nikto
* Nmap
* Nuclei
* OWASP ZAP
* REcollapse
* Scan4All

### ziion-IoT

* ADB
* APKTool
* BinWalk
* ExplIoT
* FirmWalker
* Frida & Frida-Tools
* JADX CLI & GUI
* MobSF
* Mosquitto
* MQTT Client Shell
* Objection
* RouterSploit
* WireShark

## ZIION 23.1

We switched from using Ubuntu to using Debian as base

Using the Debian Testing channel to enjoy the latest kernels (currently on 6.1.x) and tools&#x20;

**ziion-RET**: Some useful Reverse Engineering Tools and debuggers are included in this release:

* Ghidra with WASM extension
* Radare2
* WebAssembly Binary Toolkit (WABT)
* WasmDeC
* GDB with GEF&#x20;

All tools have been updated to their latest version&#x20;

More Go tools have been added for Go based auditing:

* StaticCheck
* Nancy
* Go-Geiger
* golangci-lint
* ErrCheck
* Shadow
* Unconvert

Switched from proprietary and paid Parallels hypervisor to free and open-source [**UTM**](https://mac.getutm.app/) for the arm64 version&#x20;

**ziion-ext** Gnome extension, **ziion-GRUB** and **ziion-plymouth** themes have been added&#x20;

New custom tool: **ziion-cli**. It allows for installing and updating most cargo tools without using compilation time or resources. It also provides an arm64 version of solc-select, and can self-update.

More VSCodium security and workflow related extensions have been added:

* Anchor
* Bookmarks
* GitLens
* Partial Diff
* Vyper

Python environments have been added and configured: Conda for amd64 and pyenv for arm64.

HEVM and polygon-cli have been added

## ZIION 22.8

Initial public release!
