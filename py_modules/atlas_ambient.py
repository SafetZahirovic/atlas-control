"""Joystick lights that follow the screen. atlas_ambient_reader.py finds the colours; this runs it and passes them on."""
import asyncio
import os
import pwd
import re

import atlas_sleep as sleep
import decky

READER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "atlas_ambient_reader.py")
BUSY = 3
CHECK_SECONDS, RETRY_SECONDS = 10, 5
SETTLE_SECONDS = 3


def possible():
    for program in ("/usr/bin/python3", "/usr/bin/pw-link", "/usr/bin/pw-cli", "/usr/bin/gdbus", "/usr/bin/systemd-inhibit"):
        if not os.access(program, os.X_OK):
            raise RuntimeError(f"{os.path.basename(program)} is missing")


class Ambient:
    def __init__(self, user, lock, pad):
        """pad: opens the joystick lights, with aim(), paint(place, colours) and painted(place, colours)"""
        self.user, self.lock, self.pad = user, lock, pad
        self.task = self.process = self.problem = None
        self.stopping = self.closed = self.asleep = False

    def start(self):
        if (not self.task or self.task.done()) and not self.closed and not self.asleep:
            self.stopping, self.problem = False, None
            self.task = asyncio.create_task(self._run())

    async def stop(self):
        """Waits for the last colour, so nothing is written afterwards."""
        if not self.task:
            return
        self.stopping = True
        self._close()
        await asyncio.wait([self.task])  # a caller that gives up must not take it down half way
        self.task = self.problem = None

    def _close(self):
        if self.process and self.process.stdin:
            self.process.stdin.close()  # the reader ends by itself then

    async def _run(self):
        while not self.stopping:
            try:
                problem = await self._follow()
            except Exception as e:
                problem = str(e) or type(e).__name__
            if self.stopping:
                return
            if problem != self.problem:
                decky.logger.warning("ambilight: %s", problem)
            self.problem = problem
            for _ in range(RETRY_SECONDS * 5):
                if self.stopping:
                    return
                await asyncio.sleep(0.2)

    async def _follow(self):
        """-> why it ended"""
        possible()
        user = pwd.getpwnam(self.user)
        env = {"PATH": "/usr/bin:/bin", "HOME": user.pw_dir, "XDG_RUNTIME_DIR": f"/run/user/{user.pw_uid}"}
        self.process = process = await asyncio.create_subprocess_exec(
            "runuser", "-u", self.user, "--", "/usr/bin/python3", "-I", "-u", READER, env=env, cwd="/",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            if self.stopping:
                return None
            await self._pass_on(process.stdout)
        finally:
            self._close()
            try:
                _, words = await asyncio.wait_for(process.communicate(), 3)
            except asyncio.TimeoutError:
                process.kill()
                _, words = await process.communicate()
            self.process = None
        if process.returncode == BUSY:
            return "paused, because another program is recording the screen"
        return (words.decode(errors="replace").strip().splitlines() or ["the screen can't be read"])[-1][:200]

    async def _pass_on(self, lines):
        clock, shown, place, checked = asyncio.get_running_loop().time, None, None, 0
        pad = None
        try:
            while line := await lines.readline():
                text = line.decode(errors="replace").strip()
                if self.stopping or not re.fullmatch("[0-9a-f]{48}", text):
                    continue
                colours = bytes.fromhex(text)
                if shown and max(abs(a - b) for a, b in zip(colours, shown)) < 2:
                    continue
                async with self.lock:  # one at a time on this connection
                    if pad is None or clock() - checked > CHECK_SECONDS:
                        if pad:
                            pad.__exit__()
                            pad = None
                        fresh = self.pad()
                        await asyncio.to_thread(fresh.__enter__)
                        pad = fresh
                        if shown and not await asyncio.to_thread(pad.painted, place, shown):
                            raise RuntimeError("the controller did not keep the colours")
                        place, checked = await asyncio.to_thread(pad.aim), clock()
                    await asyncio.to_thread(pad.paint, place, colours)
                shown, self.problem = colours, None
        finally:
            if pad:
                pad.__exit__()


class Nap(sleep.Watch):
    """Lets go of the screen before sleep.

    PipeWire can die when the device wakes up after a long sleep. Gamescope 3.17.2 survives that only while nobody reads its
    picture. Otherwise it goes on using a stream that is gone (paint_pipewire), crashes, and takes the game with it.
    """
    why = "Stop reading the screen"

    def __init__(self, ambient, go_on, log):
        """go_on: starts Ambilight again if it is still wanted"""
        super().__init__(log)
        self.ambient, self.go_on, self.later = ambient, go_on, None

    async def before(self):
        self.ambient.asleep = True  # first: nothing may start it again now
        if self.later:
            self.later.cancel()
        if self.ambient.task:
            await self.ambient.stop()
            await asyncio.sleep(0.5)  # until Gamescope knows that nobody reads

    async def after(self):
        if self.ambient.asleep and (not self.later or self.later.done()):
            self.later = asyncio.create_task(self._again())

    async def _again(self):
        await asyncio.sleep(SETTLE_SECONDS)  # PipeWire dies within the first second
        self.ambient.asleep = False
        await self.go_on()

    async def stop(self):
        await super().stop()
        if self.later:
            self.later.cancel()
