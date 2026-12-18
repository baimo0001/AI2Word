#!/bin/bash
# Capture only the test app's own windows on macOS 14.4 or later.
set -eu
cd "$(dirname "$0")/.."
export AI2WORD_HOME="$(mktemp -d)"
export AI2WORD_SCRIPT="$PWD/main.py"
export AI2WORD_PYTHON="${PYTHON:-$(command -v python3)}"
export SHOT_DIR="$PWD/build/screenshots"
mkdir -p "$SHOT_DIR"
"$AI2WORD_PYTHON" - <<'PY'
from ai2word.config import Settings
s = Settings()
s.output = s.root / "docs"
s.save()
PY
swiftc -DUI_TESTING -parse-as-library -target "$(uname -m)-apple-macos14.0" mac/App/*.swift tests/InterfaceTest.swift -o "$AI2WORD_HOME/AI2Word"
"$AI2WORD_HOME/AI2Word"
