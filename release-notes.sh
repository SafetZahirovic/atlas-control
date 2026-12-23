#!/usr/bin/env bash
# Prints the GitHub release notes for a version, from its section in CHANGELOG.md.
set -euo pipefail
cd "$(dirname "$0")"
version="$1"
news=$(awk -v v="$version" '/^## /{on = ($2 == v); next} on' CHANGELOG.md)
if ! grep -q '^- ' <<<"$news"; then
  echo "CHANGELOG.md has nothing about $version" >&2
  exit 1
fi
printf "### What's new\n%s\n\n" "$news"
if [[ "$version" == 0.* ]]; then
  printf '**This is a beta.** Things can still change or break. '
fi
echo "Install instructions are in the README."
