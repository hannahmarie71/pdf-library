#!/bin/bash
# Puts the built app into ~/Applications. If PDF Library is open, waits until it has been quit.
cd "$(dirname "$0")/.." || exit 1
NEW="build/PDF Library.app"
OLD="$HOME/Applications/PDF Library.app"
codesign --verify --strict "$NEW" || exit 1
while pgrep -f "PDF Library.app/Contents/MacOS/PDFLibrary" > /dev/null; do sleep 1; done
sleep 1
rsync -a --delete "$NEW/" "$OLD/" && codesign --verify --strict "$OLD" && echo "Installed"
