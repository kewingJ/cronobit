#!/usr/bin/env sh
# Prints the CHANGELOG.md section of a version (the release notes).
# Usage: ./scripts/release-notes.sh 0.1.0
set -eu
cd "$(dirname "$0")/.."
version="${1:?Uso: $0 X.Y.Z}"
version="${version#v}"
awk -v version="$version" '
  /^## \[/ { if (printing) exit; if (index($0, "## [" version "]") == 1) { printing = 1; next } }
  /^\[[^]]+\]: / { if (printing) exit }
  printing { print }
' CHANGELOG.md | sed -e '/./,$!d'
