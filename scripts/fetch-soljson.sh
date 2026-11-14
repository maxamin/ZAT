#!/bin/sh
# Fetches the pinned soljson build from binaries.soliditylang.org and verifies its sha256
# (hash taken from the official wasm/list.json on 2026-11-14).
set -eu
DIR="$(dirname "$0")/../.tools/soljson"; mkdir -p "$DIR"; cd "$DIR"
F=soljson-v0.8.28+commit.7893614a.js
H=72ef580a6ec5943130028e5294313f24e9435520acc89f8c9dbfd0139d9ae146
[ -f "$F" ] || curl -sSfL -o "$F" "https://binaries.soliditylang.org/wasm/$F"
echo "$H  $F" | sha256sum -c -
