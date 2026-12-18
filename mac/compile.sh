#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
out="${1:?Provide the path of the native executable}"
shift
mkdir -p "$(dirname "$out")"
swiftc -parse-as-library -target "$(uname -m)-apple-macos14.0" -O \
    mac/App/*.swift "$@" -o "$out"
