#!/bin/sh
# Fetches pinned third-party sources (reviewed before first build; see docs/BUILD-AND-TEST.md).
set -eu
cd "$(dirname "$0")/../third_party"
fetch() { # name url tag commit
  [ -d "$1" ] || git clone -q --depth 1 --branch "$3" "$2" "$1"
  got=$(git -C "$1" rev-parse HEAD); [ "$got" = "$4" ] || { echo "$1: commit $got != pinned $4"; exit 1; }
  echo "$1 @ $4 OK"
}
fetch evmole-0.9.4 https://github.com/cdump/evmole 0.9.4 bc8a56c0a5928c7846f46e9a6f224bd98df08d90
fetch rustsec-0.34.0 https://github.com/rustsec/rustsec cargo-audit/v0.23.0 e3cf3703ed640854af152d019c976ae78211aa22
# advisory-db is a moving repo: full clone, then pin the snapshot commit
[ -d advisory-db ] || git clone -q https://github.com/rustsec/advisory-db advisory-db
git -C advisory-db checkout -q 4ef2df8e806a65e2f1ecc14f56f51249062b23d6 && echo "advisory-db @ 4ef2df8e OK"
