#!/bin/bash
# Local, ad-hoc signed developer container. No Apple account or Xcode GUI required.
set -euo pipefail
cd "$(dirname "$0")/.."
test -f dist/AI2Word/manifest.json || { echo "先运行 npm run build"; exit 1; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
app="$work/AI2Word for Safari.app"
plugin="$app/Contents/PlugIns/AI2Word.appex"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources" "$plugin/Contents/MacOS"
ditto --norsrc dist/AI2Word "$plugin/Contents/Resources"
cp dist/AI2Word/LICENSES.txt "$app/Contents/Resources/"
mkdir -p "$work/Icon.iconset"
for n in 16 32 128; do
    cp "static/icons/$n.png" "$work/Icon.iconset/icon_${n}x${n}.png"
done
cp static/icons/64.png "$work/Icon.iconset/icon_32x32@2x.png"
iconutil -c icns "$work/Icon.iconset" -o "$app/Contents/Resources/Icon.icns"
python3 - "$app" "$plugin" "$work" <<'PY'
import json, plistlib, sys
from pathlib import Path
app, plugin, work = map(Path, sys.argv[1:])
version = json.loads(Path("dist/AI2Word/manifest.json").read_text())["version"]
for dest in [app, plugin]:
    ext = dest == plugin
    plist = dict(CFBundleIdentifier="com.github.baimo0001.ai2word.safari" + (".extension" if ext else ""),
        CFBundleExecutable="AI2WordSafariExtension" if ext else "AI2WordSafari",
        CFBundleName=dest.stem, CFBundleDisplayName=dest.stem, CFBundleInfoDictionaryVersion="6.0",
        CFBundlePackageType="XPC!" if ext else "APPL", CFBundleDevelopmentRegion="zh_CN",
        CFBundleShortVersionString=version, CFBundleVersion=version, LSMinimumSystemVersion="14.0")
    if ext:
        plist["NSExtension"] = dict(NSExtensionPointIdentifier="com.apple.Safari.web-extension",
                                    NSExtensionPrincipalClass="AI2WordSafariHandler")
    else:
        plist["CFBundleIconFile"] = "Icon"
        plist["NSPrincipalClass"] = "NSApplication"
    (dest / "Contents/Info.plist").write_bytes(plistlib.dumps(plist))
(work / "sandbox.plist").write_bytes(plistlib.dumps({"com.apple.security.app-sandbox": True}))
PY
args=(-target "$(uname -m)-apple-macos14.0" -parse-as-library -O)
swiftc "${args[@]}" safari/Host.swift -o "$app/Contents/MacOS/AI2WordSafari"
swiftc "${args[@]}" -application-extension -Xlinker -e -Xlinker _NSExtensionMain safari/Handler.swift \
    -o "$plugin/Contents/MacOS/AI2WordSafariExtension"
for item in "$plugin" "$app"; do
    codesign --force --sign - --entitlements "$work/sandbox.plist" "$item"
done
codesign --verify --deep --strict "$app"
zip="dist/AI2Word-Safari-macOS-$(uname -m).zip"
ditto --norsrc -ck --keepParent "$app" "$zip"
echo "$zip"
