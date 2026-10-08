#!/usr/bin/env sh
# Checks that every part of Cronobit declares the same version and that CHANGELOG.md has its
# section. Usage: ./scripts/check-version.sh 0.1.0   (the release workflow passes the tag)
set -eu
cd "$(dirname "$0")/.."

expected="${1:?Uso: $0 X.Y.Z}"
expected="${expected#v}"
status=0

check() {
  # check "file" "version found"
  if [ "$2" != "$expected" ]; then
    echo "✖ $1 dice «$2», se esperaba «$expected»" >&2
    status=1
  else
    echo "✔ $1 $2"
  fi
}

json_version() {
  sed -n 's/^  "version": "\(.*\)",$/\1/p' "$1" | head -n 1
}

for file in package.json extension/package.json web/package.json; do
  check "$file" "$(json_version "$file")"
done
check backend/pyproject.toml "$(sed -n 's/^version = "\(.*\)"$/\1/p' backend/pyproject.toml | head -n 1)"
check backend/app/__init__.py "$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' backend/app/__init__.py)"

if grep -q "^## \[$expected\]" CHANGELOG.md; then
  echo "✔ CHANGELOG.md tiene la sección [$expected]"
else
  echo "✖ CHANGELOG.md no tiene la sección «## [$expected]»" >&2
  status=1
fi
exit "$status"
