"""Is somebody in the game, or in Steam's menus? And holding a game still for as long as they are away.

Gamescope says which app it shows and which apps have a window. The side menus on top of a game do not count as leaving.
A game is only held if it was on the screen before and still has its window, so never while it starts or changes windows.
"""
import asyncio
import os
import pwd
import re
import signal
import time

import decky
import atlas_system as system

STEAM = 769  # Steam's own interface
SHOWN, WINDOWS = "GAMESCOPE_FOCUSED_APP_GFX", "GAMESCOPE_FOCUSABLE_APPS"
PROC, RUN = "/proc", "/run/aw"
SETTLE, LOOK, REST, RETRY = 2, 2, 10, 10  # seconds; REST: between looks while a game is on the screen
CLOSING = sum(1 << (s - 1) for s in (signal.SIGHUP, signal.SIGINT, signal.SIGQUIT, signal.SIGTERM))


def _stat(pid):
    """-> (parent, state, start time), which together with the number is one certain process"""
    try:
        with open(f"{PROC}/{pid}/stat") as f:
            parts = f.read().rsplit(")", 1)[1].split()
        return int(parts[1]), parts[0], int(parts[19])
    except (OSError, IndexError, ValueError):
        return None


def _processes():
    return {int(n): s for n in os.listdir(PROC) if n.isdigit() and (s := _stat(n))}


class Games:
    """Steam starts every game below a program called reaper, which also keeps what the game leaves behind."""

    def __init__(self, uid):
        self.uid, self.file = uid, f"{RUN}/frozen"
        self.frozen = {}  # reaper -> {process: start time}

    def running(self):
        """-> {reaper: app}"""
        found = {}
        for name in os.listdir(PROC):
            if name.isdigit():
                try:
                    if os.stat(f"{PROC}/{name}").st_uid != self.uid:
                        continue
                    with open(f"{PROC}/{name}/cmdline", "rb") as f:
                        words = f.read(400).split(b"\0")
                except OSError:
                    continue
                if os.path.basename(words[0]) == b"reaper" and b"SteamLaunch" in words:
                    app = next((w[6:] for w in words if w.startswith(b"AppId=")), b"")
                    if app.isdigit():
                        found[int(name)] = int(app)
        return found

    def _below(self, reaper):
        """-> {process: start time} of what is not standing still yet"""
        all_, found, new = _processes(), {}, {reaper}
        while new:
            new = {pid for pid, (parent, _, _) in all_.items() if parent in new}
            found.update((pid, all_[pid]) for pid in new)
        out = {}
        for pid, (_, state, start) in found.items():
            try:
                if state not in "TtZX" and os.stat(f"{PROC}/{pid}").st_uid == self.uid:
                    out[pid] = start
            except OSError:
                pass
        return out

    def freeze(self, reaper):
        held = self.frozen.setdefault(reaper, {})
        for _ in range(8):  # one that was just being started can slip through
            new = self._below(reaper)
            if not new:
                break
            held.update(new)
            self._note()  # first, so a crash in between does not leave it standing
            for pid, start in new.items():
                self._send(pid, start, signal.SIGSTOP)
            time.sleep(0.02)
        if not held:
            del self.frozen[reaper]

    def thaw(self, reaper):
        for pid, start in self.frozen.pop(reaper, {}).items():
            self._send(pid, start, signal.SIGCONT)
        self._note()

    def thaw_all(self):
        for reaper in list(self.frozen):
            self.thaw(reaper)

    def recover(self):
        """What an earlier run of the plugin left standing"""
        for line in (system.read(self.file) or "").splitlines():
            try:
                pid, start = map(int, line.split())
            except ValueError:
                continue
            self._send(pid, start, signal.SIGCONT)
        self._note()

    def closing(self, reaper):
        """Asked to end? It cannot answer while it stands still."""
        for pid, start in self.frozen[reaper].items():
            now = _stat(pid)
            if now and now[2] == start:
                text = system.read(f"{PROC}/{pid}/status") or ""
                if any(int(m, 16) & CLOSING for m in re.findall(r"^S[ih][gd]Pnd:\s*([0-9a-f]+)", text, re.M)):
                    return True
        return False

    @staticmethod
    def _send(pid, start, what):
        now = _stat(pid)
        if now and now[2] == start:
            try:
                os.kill(pid, what)
            except OSError:
                pass

    def _note(self):
        lines = [f"{pid} {start}\n" for held in self.frozen.values() for pid, start in held.items()]
        if not lines:
            try:
                os.remove(self.file)
            except OSError:
                pass
            return
        os.makedirs(RUN, mode=0o755, exist_ok=True)
        with open(self.file + ".new", "w") as f:
            f.writelines(lines)
        os.replace(self.file + ".new", self.file)


class Away:
    def __init__(self, user, display, freeze, changed):
        """display: finds Gamescope's. freeze: hold games still? changed: called when home changes"""
        self.user, self.display, self.freeze, self.changed = pwd.getpwnam(user), display, freeze, changed
        self.games = Games(self.user.pw_uid)
        self.home, self.problem = False, None  # home: in Steam's menus, and no game is starting
        self.task = self.process = None
        self._reset()

    def _reset(self):
        self.shown, self.windows, self.since = None, set(), 0
        self.seen, self.ready = set(), set()  # reapers of games that were on the screen; of those that may be held

    def start(self):
        if not self.task:
            self.news = asyncio.Event()
            self.task = asyncio.create_task(self._run())

    async def stop(self):
        """The game goes on first, whatever else happens."""
        self.games.thaw_all()
        task, self.task = self.task, None
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            self.games.thaw_all()
        self.home, self.problem = False, None
        self._reset()

    async def _run(self):
        while True:
            problem = None
            try:
                await self._follow()
                problem = "Gamescope stopped"
            except Exception as e:
                problem = str(e) or type(e).__name__
            self.games.thaw_all()
            self._reset()
            if problem != self.problem:
                decky.logger.info("main menu or game: %s", problem)
            self.problem = problem
            await self._tell(False)
            await asyncio.sleep(RETRY)

    async def _follow(self):
        system.need(system.has("xprop"), "xprop is missing")
        display = await asyncio.to_thread(self.display)
        env = {"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": self.user.pw_dir, "DISPLAY": display, "LC_ALL": "C"}
        self.process = await asyncio.create_subprocess_exec(
            "xprop", "-root", "-spy", SHOWN, WINDOWS, env=env, cwd="/", user=self.user.pw_uid, group=self.user.pw_gid, extra_groups=[],
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        reader = asyncio.create_task(self._read(self.process.stdout))
        try:
            while not reader.done():
                self.news.clear()
                await self._look()
                if self.shown is not None:
                    self.problem = None
                try:
                    await asyncio.wait_for(self.news.wait(), LOOK if self.shown == STEAM else REST)
                except asyncio.TimeoutError:
                    pass
            reader.result()
        finally:
            reader.cancel()
            if self.process.returncode is None:
                self.process.terminate()
            await self.process.wait()

    async def _read(self, out):
        try:
            while line := await out.readline():
                self.hear(line.decode(errors="replace"))
        finally:
            self.news.set()

    def hear(self, line):
        name = line.split("(")[0].split(":")[0].strip()
        numbers = [int(n) for n in re.findall(r"\d+", line.split("=", 1)[1])] if "=" in line else []
        if name == SHOWN:
            shown = numbers[0] if numbers else 0
            if shown != self.shown:
                self.shown, self.since = shown, time.monotonic()
                if shown != STEAM:
                    self.games.thaw_all()  # at once: somebody is waiting for it
        elif name == WINDOWS:
            self.windows = set(numbers)
        self.news.set()

    async def _look(self):
        running = await asyncio.to_thread(self.games.running)
        self.seen &= running.keys()
        self.ready &= running.keys()
        if self.shown != STEAM:
            here = {reaper for reaper, app in running.items() if app == self.shown}
            self.seen |= here
            self.ready |= here
        for reaper in list(self.games.frozen):
            # Closing, closed, or its window is gone: leave it alone until it is on the screen again.
            if reaper not in running or running[reaper] not in self.windows or self.games.closing(reaper):
                self.games.thaw(reaper)
                self.ready.discard(reaper)
        if not self.freeze():
            self.games.thaw_all()
        settled = self.shown == STEAM and time.monotonic() - self.since >= SETTLE
        if settled and self.freeze():
            for reaper in self.ready - self.games.frozen.keys():
                if self.shown == STEAM and running[reaper] in self.windows:
                    self.games.freeze(reaper)  # not in a thread: nothing may wake it halfway
                    decky.logger.info("game %d is standing still (%d processes)", running[reaper], len(self.games.frozen.get(reaper, ())))
        # Coming back counts at once, leaving only after a moment.
        await self._tell(settled and running.keys() <= self.seen)

    async def _tell(self, home):
        if home != self.home:
            self.home = home
            try:
                await self.changed()
            except Exception as e:
                decky.logger.warning("mode in the main menu: %s", e)
