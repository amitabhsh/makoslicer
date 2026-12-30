#!/bin/sh
# Packs a compiled program with the notices that have to go with it.
#   tools/package.sh PROGRAM PLATFORM OUT_DIR      for example: tools/package.sh ./makoslicer linux-arm64 dist
set -eu
program=$1 platform=$2 out=$3
here=$(cd "$(dirname "$0")/.." && pwd)
blood=${BLOOD_HOME:-$HOME/.blood}/default
version=$("$program" --version | cut -d' ' -f2)
name=makoslicer-$version-$platform
work=$(mktemp -d)
mkdir -p "$out" "$work/$name/licenses/blood"
cp "$program" "$work/$name/makoslicer"
chmod 755 "$work/$name/makoslicer"
cp "$here/LICENSE" "$here/CHANGELOG.md" "$work/$name/"
cp "$here/docs/CREDITS.md" "$work/$name/licenses/"
# Parts of Blood's library are inside the program. docs/CREDITS.md has the details.
for f in LICENSE THIRD-PARTY-NOTICES.md UNICODE-LICENSE.txt; do cp "$blood/$f" "$work/$name/licenses/blood/"; done
tar czf "$out/$name.tar.gz" -C "$work" "$name"
echo "$out/$name.tar.gz"
