#!/bin/bash
# Builds "PDF Library.app" next to this project's files.
set -e
cd "$(dirname "$0")/.."
APP="build/PDF Library.app"; TMP="$(mktemp -d)"
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/app" "$TMP/AppIcon.iconset"
swiftc -O -swift-version 5 -target "$(uname -m)-apple-macos13.3" mac/main.swift -o "$APP/Contents/MacOS/PDFLibrary" & MAIN=$!
swiftc -O -swift-version 5 -target "$(uname -m)-apple-macos13.3" mac/readscan.swift -o "$APP/Contents/Resources/app/readscan" & READER=$!
swiftc -swift-version 5 mac/icon.swift -o "$TMP/icon"
wait $MAIN
wait $READER
"$TMP/icon" "$TMP/AppIcon.iconset"
iconutil -c icns "$TMP/AppIcon.iconset" -o "$APP/Contents/Resources/AppIcon.icns"
cp mac/Info.plist "$APP/Contents/"
cp -R server.py system.py groups.py indexer.py learn.py verses.py names.py topics.py roots.py words passages.py scans.py refs.py notes.py online.py covers.py sorter.py static "$APP/Contents/Resources/app/"
xattr -cr "$APP"
codesign --force --sign - "$APP"
codesign --verify --strict "$APP" && echo "Built $APP"
