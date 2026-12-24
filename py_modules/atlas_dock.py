"""Docked mode: a running game follows the screen when a TV or monitor is plugged in or out.

Gamescope has one X screen for Steam and one for games. It gives only Steam's the size of a new screen. Wine then goes on
with the resolution from when the game started, also when its X screen has changed. So: change the game's X screen, and
let atlas-fit.exe (dock/atlas-fit.c) choose the new resolution inside the game's own Wine.
"""
import asyncio
import glob
import os
import pwd
import re
import subprocess
import time

import atlas_system as system

HELPER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "atlas-fit.exe")
DRM, PROC = "/sys/class/drm", "/proc"
MODE = "GAMESCOPE_XWAYLAND_MODE_CONTROL"
SIZES = (1080, 1440, 2160, 0)  # lines; 0: what Steam uses on this screen, which it keeps for each screen
LOOK, SETTLE = 1, 2  # seconds
BUSY = 20  # No Rest for the Wicked drew too small a picture when the next change came after 13 seconds
TRIES = 4
# For a game with a guard. off: leave it alone. screen: only from outside, nothing runs in its Wine. all: as every game
LEVELS = ("off", "screen", "all")
OWN_PANEL = re.compile(r"-(eDP|LVDS|DSI)-")
ANTI_CHEAT = re.compile(r"easyanticheat|battleye|anticheat|^eac_|vanguard|nprotect|gameguard", re.I)
# These belong to the start of the game and would confuse a second program
NOT_AGAIN = ("WINESERVERSOCKET", "WINELOADERNOEXEC", "WINEPRELOADRESERVE", "WINE_LD_PRELOAD", "LD_PRELOAD")


def outputs():
    """-> names of the screens in use. Only reads files, so it can be asked every second."""
    return frozenset(os.path.basename(os.path.dirname(p)) for p in glob.glob(f"{DRM}/card*-*/enabled") if system.read(p) == "enabled")


def external(names):
    return any(not OWN_PANEL.search(name) for name in names)


def fitting(size, lines):
    """The size for a game on this screen, with at most so many lines"""
    if not lines or size[1] <= lines:
        return size
    return round(size[0] * lines / size[1]) // 2 * 2, lines


def guard(folder):
    """-> why a game is left alone unless the user decides otherwise: "anti-cheat", or "unknown" without its folder"""
    if not folder or not os.path.isdir(folder):
        return "unknown"
    for at, folders, files in os.walk(folder):
        if any(ANTI_CHEAT.search(name) for name in folders + files):
            return "anti-cheat"
        if at[len(folder):].count("/") >= 3:
            folders.clear()
    return None


class Game:
    def __init__(self, pid, env, state):
        self.pid, self.env, self.standing = pid, env, state in "Tt"
        self.app = int(env.get("STEAM_COMPAT_APP_ID") or 0) if (env.get("STEAM_COMPAT_APP_ID") or "0").isdigit() else 0
        self.display, self.folder = env.get("DISPLAY", ""), env.get("STEAM_COMPAT_INSTALL_PATH", "")


class Screens:
    """Everything that asks or changes something, as the user."""

    def __init__(self, user, display):
        self.user, self.display = pwd.getpwnam(user), display

    def run(self, *command, display=None, seconds=6):
        env = {"PATH": "/usr/bin:/bin", "HOME": self.user.pw_dir, "LC_ALL": "C", **({"DISPLAY": display} if display else {})}
        try:
            return subprocess.run(command, env=env, cwd="/", capture_output=True, text=True, errors="replace", timeout=seconds,
                                  user=self.user.pw_uid, group=self.user.pw_gid, extra_groups=[]).stdout
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return ""

    def size(self, display):
        found = re.search(r"current (\d+) x (\d+)", self.run("xrandr", display=display))
        return tuple(map(int, found.groups())) if found else None

    def window(self, display):
        """-> size of the game's largest window"""
        text = self.run("xwininfo", "-root", "-tree", display=display)
        sizes = [tuple(map(int, m)) for m in re.findall(r'^ {5}0x\w+ [^\n]*?\("steam_app_[^\n]*?\)\s+(\d+)x(\d+)\+', text, re.M)]
        return max(sizes, key=lambda s: s[0] * s[1], default=None)

    def resize(self, display, size):
        self.run("xprop", "-root", "-f", MODE, "32c", "-set", MODE, f"1, {size[0]}, {size[1]}, 0", display=display)

    def game(self):
        """The largest program that Steam runs with Proton"""
        best = None
        for folder in glob.glob(f"{PROC}/[0-9]*"):
            try:
                if os.stat(folder).st_uid != self.user.pw_uid:
                    continue
                with open(f"{folder}/environ", errors="surrogateescape") as f:
                    env = dict(e.split("=", 1) for e in f.read().split("\0") if "=" in e)
                if "compatdata/" not in env.get("WINEPREFIX", ""):
                    continue
                with open(f"{folder}/stat") as f:
                    fields = f.read().rsplit(")", 1)[1].split()
                if best is None or int(fields[21]) > best[0]:
                    best = int(fields[21]), int(os.path.basename(folder)), env, fields[0]
            except (OSError, ValueError, IndexError):
                pass  # it ended meanwhile
        return Game(*best[1:]) if best else None

    def tell(self, game, size):
        """Choose the resolution in the game's Wine. -> did Wine take it?"""
        wine = next((p for d in game.env.get("PATH", "").split(":") if re.search(r"/(files|dist)/bin/?$", d)
                     for p in (os.path.join(d, "wine"), os.path.join(d, "wine64")) if os.path.exists(p)), None)
        system.need(wine, "the game's Proton was not found")
        env = [f"{k}={v}" for k, v in game.env.items() if k not in NOT_AGAIN]
        return "asked" in self.run("nsenter", "--preserve-credentials", "-U", "-m", "-t", str(game.pid), "/usr/bin/env", "-i", *env,
                                   wine, HELPER, str(size[0]), str(size[1]), seconds=15)


def possible():
    for program in ("xrandr", "xprop", "xwininfo", "nsenter"):
        system.need(system.has(program), f"{program} is missing")
    system.need(os.path.exists(HELPER), "atlas-fit.exe is missing")


class Dock:
    def __init__(self, screens, options, changed, log):
        """options: -> {"games": bool, "lines": int, "skip": apps, "anticheat": level}. changed: called when docked changes"""
        self.screens, self.options, self.changed, self.log = screens, options, changed, log
        self.guards = {}  # folder -> guard
        self.docked, self.last, self.task = False, None, None  # last: what happened to the last game, for the panel
        self._reset()

    def _reset(self):
        self.names, self.native = None, set()  # screens in use; sizes that a game gets without a choice in Steam
        self.due = self.tries = self.busy = 0
        self.waiting, self.capped, self.seen = False, None, None  # seen: size of the screen

    def start(self):
        if not self.task:
            self._reset()
            self.task = asyncio.create_task(self._run())

    async def stop(self):
        task, self.task = self.task, None
        if task:
            task.cancel()
            await asyncio.wait([task])
        self.docked = False

    async def _run(self):
        problem = None
        while True:
            try:
                names = await asyncio.to_thread(outputs)
                if names and names != self.names:  # none: the screen is off
                    await self._plugged(names)
                if self.options()["games"]:
                    await asyncio.to_thread(self._look)
                problem = None
            except Exception as e:
                if str(e) != problem:
                    self.log(str(e) or type(e).__name__)
                problem = str(e)
            await asyncio.sleep(LOOK)

    async def _plugged(self, names):
        first, self.names = self.names is None, names
        docked, before = external(names), self.docked
        self.docked = docked
        if not first:
            self.waiting, self.tries, self.due = True, 0, time.monotonic() + SETTLE
            self.log("screen: %s" % ", ".join(sorted(names)))
        if docked != before:
            await self.changed()

    def _now(self):
        """-> the size a game should have now"""
        size = self.screens.size(self.screens.display())
        want = size and fitting(size, self.options()["lines"] if self.docked else 0)
        self.native |= {size, want} - {None}
        self.seen = size or self.seen
        return want

    def _guard(self, game):
        if game.folder not in self.guards:
            self.guards[game.folder] = guard(game.folder)
        return self.guards[game.folder]

    def playing(self):
        """-> the running game and its guard, for the panel"""
        game = self.screens.game()
        return {"app": game.app, "guard": self._guard(game)} if game else None

    def _done(self, game, ok, note):
        self.waiting, self.last = False, {"app": game.app, "ok": ok, "note": note}
        self.log("game %d: %s" % (game.app, note))

    def _look(self):
        now = time.monotonic()
        if not self.native:
            self._now()  # a game that runs already was started with this
        if not self.waiting:
            if not self.docked or now < self.due:
                return
            self.due = now + 5
            if self.screens.size(self.screens.display()) not in (self.seen, None):  # changed in Steam's settings
                self.waiting, self.tries = True, 0
                return
            # A game that was started on a TV has all of its lines at first
            if not self.options()["lines"]:
                return
            game = self.screens.game()
            if not game or game.pid == self.capped:
                return
            size = self.screens.size(game.display)
            if size and self.screens.window(game.display):
                self.capped = game.pid
                self.waiting, self.tries = size[1] > self.options()["lines"], 0
            return
        if now < self.due or not self.tries and now < self.busy:
            return
        want, game = self._now(), self.screens.game()
        if not want:
            return
        if not game:
            self.waiting = False  # Steam gives the next game the right size
            return
        if game.standing:
            return  # frozen in the main menu: it could not answer
        if game.app in self.options()["skip"]:
            return self._done(game, None, "off for this game")
        why = self._guard(game)
        level = self.options()["anticheat"] if why else "all"
        if level == "off":
            return self._done(game, None, "left alone, because of anti-cheat" if why == "anti-cheat" else "left alone, because its folder was not found")
        display, have, window = game.display, self.screens.size(game.display), self.screens.window(game.display)
        if not have or not window or window[0] < 640 or window[1] < 480:
            self.due = now + 3  # still starting
            return
        if display == self.screens.display():
            return self._done(game, None, "it has no screen of its own")
        if not self.tries and have not in self.native:
            return self._done(game, None, "it has its own resolution in Steam")
        if level == "screen" and have == want:
            return self._done(game, True, "its screen is %dx%d. Choose that resolution in the game" % want)
        if self.tries and have == want and window == want:
            return self._done(game, True, "%dx%d" % want)
        if self.tries >= TRIES:
            return self._done(game, False, "it did not follow to %dx%d" % want)
        self.tries += 1
        self.busy = now + BUSY
        if have != want:
            self.screens.resize(self.screens.display(), want)
            time.sleep(1)
        if level == "all":
            self.screens.tell(game, want)
        self.due = time.monotonic() + SETTLE
