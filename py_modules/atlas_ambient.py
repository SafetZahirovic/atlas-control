"""Joystick lights that follow the screen. atlas_ambient_reader.py finds the colours; this runs it and passes them on."""
import asyncio
import ctypes
import os
import pwd
import re

import atlas_sleep as sleep
import decky

READER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "atlas_ambient_reader.py")
BUSY = 3
CHECK_SECONDS, RETRY_SECONDS = 10, 5
SETTLE_SECONDS, LOOK_SECONDS, SETTLE_MOST = 3, 1, 20
RTTIME, PATIENT = 15, 5_000_000  # RLIMIT_RTTIME, in microseconds. Normally 200 000
SOUND = ("pipewire", "pipewire-pulse", "wireplumber")  # each has sound threads of its own
FIRST, MOST = 20, 200_000  # what rtkit gives a sound thread, and the longest time limit it accepts for that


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


class PipeWire:
    """The user's PipeWire: how long its sound thread may work without a break before Linux kills it, and how busy it is."""

    def __init__(self, user):
        self.user, self.changed = user, {}

    def find(self, name="pipewire"):
        uid = pwd.getpwnam(self.user).pw_uid
        for number in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{number}/comm") as f:
                    if f.read().strip() == name and os.stat(f"/proc/{number}").st_uid == uid:
                        return int(number)
            except OSError:
                pass  # it ended meanwhile
        return None

    @staticmethod
    def _limit(pid, new=None):
        """-> the limit before"""
        two = ctypes.c_uint64 * 2
        old = two()
        call = ctypes.CDLL(None, use_errno=True).prlimit
        call.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
        if call(pid, RTTIME, two(*new) if new else None, old):
            raise OSError(ctypes.get_errno(), "PipeWire's time limit can't be changed")
        return tuple(old)

    def patient(self):
        pid = self.find()
        if pid and pid not in self.changed:
            old = self._limit(pid)
            if old[0] < PATIENT:
                self._limit(pid, (PATIENT, max(old[1], PATIENT)))
                self.changed[pid] = old

    def usual(self):
        """-> how many sound threads had lost their priority"""
        now = self.find()
        while self.changed:
            pid, old = self.changed.popitem()
            if now == pid:
                self._limit(pid, old)
        return self.first()  # also when Linux restarted it: rtkit refuses it the priority right after waking

    def first(self):
        """Lets the sound threads go before other programs again. rtkit takes that away before sleep, and does not give it
        back on waking while the time limit is ours. -> how many threads it was missing for"""
        return sum(self._first(pid) for pid in map(self.find, SOUND) if pid)

    def _first(self, pid):
        missing = 0
        if self._limit(pid)[1] > MOST:
            return 0  # without a limit a mistake in PipeWire could block the device
        for thread in map(int, os.listdir(f"/proc/{pid}/task")):
            try:
                with open(f"/proc/{pid}/task/{thread}/comm") as f:
                    if not f.read().startswith("data-loop") or os.sched_getscheduler(thread) & ~os.SCHED_RESET_ON_FORK != os.SCHED_OTHER:
                        continue
                os.sched_setscheduler(thread, os.SCHED_RR | os.SCHED_RESET_ON_FORK, os.sched_param(FIRST))
                missing += 1
            except (FileNotFoundError, ProcessLookupError):
                pass  # it ended meanwhile
        return missing

    def worked(self):
        """-> (process, seconds of processor time)"""
        pid = self.find()
        if not pid:
            return None, 0
        with open(f"/proc/{pid}/stat") as f:
            fields = f.read().rsplit(")", 1)[1].split()
        return pid, (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


class Nap(sleep.Watch):
    """Lets go of the screen before sleep, and helps PipeWire over it.

    After a long sleep PipeWire's sound thread is so busy that Linux kills it: it may work 0.2 seconds without a break.
    Gamescope 3.17.2 then stops sharing the screen until it is restarted. If somebody reads the picture at that moment it
    even goes on using a stream that is gone (paint_pipewire), crashes, and takes the game with it. So nobody reads during
    sleep, PipeWire gets more time around it, and reading only starts again when PipeWire has calmed down.
    Always on: without Ambilight a killed PipeWire still means games without sound, and crackling.
    """
    why = "Protect the sound, and stop reading the screen"

    def __init__(self, ambient, go_on, log):
        """go_on: starts Ambilight again if it is still wanted"""
        super().__init__(log)
        self.ambient, self.go_on, self.later = ambient, go_on, None
        self.pipewire = PipeWire(ambient.user)

    async def start(self):
        if not self.task or self.task.done():
            if self._try(self.pipewire.first):  # until 0.35.0 it was not given back after sleep
                self.log("PipeWire's sound thread goes first again")
        await super().start()

    async def before(self):
        self.ambient.asleep = True  # first: nothing may start it again now
        if self.later:
            self.later.cancel()
        self._try(self.pipewire.patient)
        if self.ambient.task:
            await self.ambient.stop()
            await asyncio.sleep(0.5)  # until Gamescope knows that nobody reads

    async def after(self):
        if self.ambient.asleep and (not self.later or self.later.done()):
            self._later()

    def _later(self):
        self.later = asyncio.create_task(self._again())

    def _try(self, job):
        try:
            return job()
        except (OSError, ValueError, KeyError, IndexError) as e:
            self.log(str(e))
            return None

    async def _again(self):
        before = self._try(self.pipewire.worked)
        await asyncio.sleep(SETTLE_SECONDS)
        for _ in range(SETTLE_MOST):
            last = self._try(self.pipewire.worked)
            await asyncio.sleep(LOOK_SECONDS)
            now = self._try(self.pipewire.worked)
            if not last or not now or last[0] == now[0] and now[1] - last[1] < LOOK_SECONDS / 2:
                break  # less than half of the time
        else:
            now = None
        missing = self._try(self.pipewire.usual)
        if missing:
            self.log(f"gave {missing} of PipeWire's sound threads their priority back")
        if before and now:
            self.log("PipeWire %s, it needed %.1f s" % (("got through the sleep", now[1] - before[1]) if now[0] == before[0] else ("was restarted", now[1])))
        elif before:
            self.log("PipeWire is still too busy")
            return self._later()
        self.ambient.asleep = False
        await self.go_on()

    async def stop(self):
        await super().stop()
        if self.later:
            self.later.cancel()
        self._try(self.pipewire.usual)
