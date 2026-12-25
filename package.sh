#!/usr/bin/env bash
# Builds the panel and makes atlas-control-VERSION.zip, the file people install. Run "npm ci" first.
set -euo pipefail
cd "$(dirname "$0")"

version=$(node -p 'require("./package.json").version')
zip="$PWD/atlas-control-$version.zip"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

npm run build

# Decky uses this folder name for the plugin. Only what the plugin needs goes in.
plugin="$work/Atlas Control"
mkdir -p "$plugin/dist" "$plugin/py_modules"
cp LICENSE LICENSE-LibHandheld.txt README.md main.py package.json plugin.json xess-games.json "$plugin/"
cp dist/index.js "$plugin/dist/"
cp py_modules/*.py py_modules/atlas-live.asi py_modules/atlas-fit.exe py_modules/atlas_fan.c py_modules/atlas_dockvrr.c "$plugin/py_modules/"
cp -r py_modules/steamos "$plugin/py_modules/"

(cd "$work" && zip -X -q -r new.zip "Atlas Control")
mv "$work/new.zip" "$zip"
echo "Made $(basename "$zip")"
