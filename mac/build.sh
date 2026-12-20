#!/bin/bash
# Use a venv with requirements-desktop.txt and PyInstaller. No downloads here.
set -eu
cd "$(dirname "$0")/.."
SRC="$PWD"
WORK="${1:-$SRC/build}"
mkdir -p "$WORK"
WORK=$(cd "$WORK" && pwd)
PYTHON="${PYTHON:-python3}"
PANDOC=$("$PYTHON" -c 'from ai2word.markdown import binary; print(binary())')
if [[ "$(uname -m)" == "arm64" ]] && ! lipo -archs "$PANDOC" | grep -qw arm64; then
    echo "请选择原生 arm64 版 Pandoc，设置 AI2WORD_PANDOC 后重试。" >&2
    exit 1
fi
export PYTHONDONTWRITEBYTECODE=1
QT_QPA_PLATFORM=offscreen PYTHONPATH="$SRC" "$PYTHON" mac/icon.py "$WORK/AI2Word.iconset"
iconutil -c icns "$WORK/AI2Word.iconset" -o "$WORK/AI2Word.icns"
"$PYTHON" -m PyInstaller --noconfirm --windowed --name AI2Word --exclude-module PySide6 --exclude-module shiboken6 \
    --icon "$WORK/AI2Word.icns" --osx-bundle-identifier com.ai2word.local.mac \
    --collect-all docx --add-binary "$PANDOC:." --add-data "$SRC/mac/notices:Notices" \
    --add-data "$SRC/LICENSE:Notices" \
    --distpath "$WORK/dist" --workpath "$WORK/build" --specpath "$WORK" "$SRC/main.py"
APP="$WORK/dist/AI2Word.app"
mv "$APP/Contents/MacOS/AI2Word" "$APP/Contents/MacOS/AI2WordEngine"
bash mac/compile.sh "$APP/Contents/MacOS/AI2Word"
PLIST="$APP/Contents/Info.plist"
"$PYTHON" - "$PLIST" <<'PY'
from pathlib import Path
import os, plistlib, sys, subprocess, tempfile
from ai2word import __version__
p = Path(sys.argv[1])
# Optional private build hint for Finder, whose PATH may differ from the shell.
if hint := os.environ.get("AI2WORD_LOCAL_SOFFICE"):
    exe = Path(hint).expanduser().absolute()
    if not exe.is_file() or not os.access(exe, os.X_OK):
        raise SystemExit("AI2WORD_LOCAL_SOFFICE 需要指向本机可执行的 soffice。")
    location = "~/" + str(exe.relative_to(Path.home())) if exe.is_relative_to(Path.home()) else str(exe)
    (p.parent / "Resources" / "soffice-path.txt").write_text(location, encoding="utf-8")
info = plistlib.loads(p.read_bytes())
info.update(CFBundleShortVersionString=__version__, CFBundleVersion=__version__,
            NSHighResolutionCapable=True, CFBundleDevelopmentRegion="zh_CN", LSMinimumSystemVersion="14.0",
            NSDownloadsFolderUsageDescription="AI2Word 将在你指定的文件夹保存 Word 文档。")
p.write_bytes(plistlib.dumps(info))
# Finder may attach metadata to bundles under cloud-synced Documents.
# Sign an exact copy in a temporary local folder, then copy only the files back.
app = p.parents[1]
with tempfile.TemporaryDirectory(prefix="AI2Word-sign-") as tmp:
    staged = Path(tmp) / app.name
    for command in (["ditto", "--norsrc", app, staged],
                    ["codesign", "--force", "--deep", "--sign", "-", staged],
                    ["codesign", "--verify", "--deep", "--strict", staged],
                    ["ditto", "--norsrc", staged, app]):
        subprocess.run(command, check=True)
PY
codesign --verify --deep "$APP"
AI2WORD_HOME="$WORK/smoke" "$APP/Contents/MacOS/AI2Word" export -m paper \
    "$SRC/examples/一元线性回归.md" -o "$WORK/smoke/test-$$.docx"
ARCHIVE="$WORK/dist/AI2Word-macOS-$(uname -m).zip"
ditto --norsrc -ck --keepParent "$APP" "$ARCHIVE"
echo "$APP"
echo "$ARCHIVE"
