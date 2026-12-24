#!/usr/bin/env bash
# Builds py_modules/atlas-fit.exe. Needs clang and Python, no Windows tools.
set -euo pipefail
cd "$(dirname "$0")/.."
object=$(mktemp)
trap 'rm -f "$object"' EXIT
clang -target x86_64-pc-windows-msvc -Os -Wall -Werror -ffreestanding -fno-stack-protector \
  -fno-asynchronous-unwind-tables -mno-stack-arg-probe -c dock/atlas-fit.c -o "$object"
python3 dock/link.py "$object" py_modules/atlas-fit.exe
