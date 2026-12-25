[Back to the README](../README.md) · Previous: [Compatibility](compatibility.md)

# Development

The panel is in `src/` (TypeScript and React). The part that changes the system is in `main.py` and `py_modules/` (Python).

## Build

`npm install && npm run build`

The helper that changes OptiScaler's settings in a running game (`py_modules/atlas-live.asi`) is built from `live/`:

```
python3 live/layout.py Config.h > live/layout.h   # Config.h from OptiScaler v0.9.5
x86_64-w64-mingw32-gcc -Os -shared -s -static-libgcc -o py_modules/atlas-live.asi live/atlas-live.c
```

It sets the same values as OptiScaler's own menu, and does nothing unless every known default value is where it should be.

The helper that tells a running game about a new resolution (`py_modules/atlas-fit.exe`) is built with `./dock/build.sh`, which needs clang and Python. It runs in the game's own Wine and does not touch the game's files or memory.

The fan drivers for SteamOS are built with `steamos/build.sh`.

## Release

`./package.sh` makes the zip on your own computer (run `npm ci` first). Releases are made by GitHub when a version tag is pushed:

1. Raise the version: `npm version 0.18.0 --no-git-tag-version`
2. Commit and push that change
3. Tag it: `git tag v0.18.0 && git push origin v0.18.0`

The tag has to match the version, and `CHANGELOG.md` needs a section for it, or the release stops. The notes of every 0.x release say that it is a beta.
