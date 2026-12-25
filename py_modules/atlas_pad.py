"""Turn the built-in controller off, for example to play with another one on a TV.

InputPlumber shows the built-in controller to Steam and games as a gamepad of its own. Only that gamepad is taken away, as if
it was unplugged; the real one stays hidden, and InputPlumber's keyboard and mouse stay. Nobody may get locked out, so it
comes back: when the other controller is gone, after 15 seconds if there is no other one and nobody keeps it off, and always
when the plugin stops or the device restarts.
"""
import asyncio
import json
import re
import time

import atlas_buttons as buttons
import atlas_system as system

TARGET = "org.shadowblip.Input.Target"
OTHER_KINDS = ("keyboard", "mouse", "dbus", "touchpad", "touchscreen", "null", "debug")  # what is not a gamepad
INPUTS = "/proc/bus/input/devices"
BUILT_IN, STEAM = "0502 f901", "28de 11ff"  # Steam shows every controller a second time
TRIAL, GONE = 15, 5  # seconds: to keep it off without another controller, and until another one is really gone
SETTLE = 5  # seconds for InputPlumber to add or remove the gamepad


def clean(kinds):
    """What was saved -> the same, or nothing"""
    good = isinstance(kinds, list) and len(kinds) <= 4 and all(isinstance(k, str) and re.fullmatch(r"[a-z0-9-]{1,20}", k) for k in kinds)
    return [k for k in kinds if k not in OTHER_KINDS] if good else []


def others():
    """-> names of the other controllers"""
    found = []
    for block in (system.read(INPUTS) or "").split("\n\n"):
        number = re.search(r"Vendor=(\w+) Product=(\w+)", block)
        if not number or not re.search(r"^H: .*\bjs\d", block, re.M) or " ".join(number.groups()).lower() in (BUILT_IN, STEAM):
            continue
        if re.search(r"^S: Sysfs=/devices/virtual/input/", block, re.M):
            continue  # made by a program, such as InputPlumber. Bluetooth controllers are under /devices/virtual/misc
        name = re.search(r'^N: Name="(.*)"', block, re.M)
        found.append(name[1] if name else "controller")
    return found


def ask(path, interface, name):
    return json.loads(buttons.run("busctl", "--system", "--json=short", "get-property", buttons.SERVICE, path, interface, name))["data"]


def kinds(path):
    """-> what InputPlumber shows now, such as ["keyboard", "xbox-elite", "mouse"]"""
    return [ask(target, TARGET, "DeviceType") for target in ask(path, buttons.DEVICE, "TargetDevices")]


def pads(shown):
    return [k for k in shown if k not in OTHER_KINDS]


def show(path, wanted):
    """InputPlumber answers before it is done, so look until it is."""
    buttons.call(path, "SetTargetDevices", "as", str(len(wanted)), *wanted)
    end = time.monotonic() + SETTLE
    while True:
        try:
            if sorted(kinds(path)) == sorted(wanted):
                return
        except RuntimeError:
            pass  # one that is just going away
        if time.monotonic() > end:
            raise RuntimeError("InputPlumber did not do it")
        time.sleep(.2)


class Pad:
    """taken: the kinds of gamepad that were taken away. keep(taken) saves them before anything changes, for after a crash."""

    def __init__(self, taken, keep, log):
        self.taken, self.keep, self.log = clean(taken), keep, log
        self.lock, self.task, self.off, self.until, self.seen, self.gone = asyncio.Lock(), None, False, None, False, None
        self.problem, self.again = None, []

    def state(self):
        return {"off": self.off, "left": None if self.until is None else max(0, round(self.until - time.monotonic())), "problem": self.problem}

    def start(self):
        """After a crash or an update it may still be gone."""
        if self.taken:
            self._watch()

    def _watch(self):
        if not self.task or self.task.done():
            self.task = asyncio.create_task(self._run())

    @staticmethod
    def _look():
        path = buttons.device()
        return path, kinds(path)

    async def _take(self):
        path, shown = await asyncio.to_thread(self._look)
        if found := pads(shown):
            self.taken = found
            self.keep(found)
            await asyncio.to_thread(show, path, [k for k in shown if k in OTHER_KINDS])
        elif not self.taken:
            raise RuntimeError("the built-in controller was not found")

    async def _give(self):
        path, shown = await asyncio.to_thread(self._look)
        if not pads(shown):  # else InputPlumber was restarted and has it already
            await asyncio.to_thread(show, path, shown + self.taken)
        self.taken = []
        self.keep([])

    async def set(self, off):
        async with self.lock:
            self.problem, self.again = None, []
            if not off:
                await self._back()
                return
            if self.off:
                return
            there = await asyncio.to_thread(others)
            try:
                await self._take()
            except Exception as e:
                self.problem = str(e)
                self._watch()  # gives back what was taken
                raise
            self.off, self.seen, self.gone = True, bool(there), None
            self.until = None if there else time.monotonic() + TRIAL
            self.log("the built-in controller is off")
            self._watch()

    async def hold(self):
        """Keep it off, without another controller"""
        async with self.lock:
            if not self.off:
                raise RuntimeError("the built-in controller is already on again")
            self.until = None

    async def _back(self, why=None):
        """Raises if it did not work; the watch then tries again."""
        self.off, self.until = False, None
        if self.taken:
            self._watch()
            await self._give()
            self.log("the built-in controller is on again" + (f": {why}" if why else ""))

    async def _step(self):
        now = time.monotonic()
        if not self.off:
            await self._back()
            self.problem = None
            return
        if self.until is not None and now > self.until:
            return await self._back("nobody kept it off")
        if await asyncio.to_thread(others):
            self.seen, self.gone, self.until = True, None, None
        elif self.seen:
            self.gone = self.gone or now
            if now - self.gone > GONE:
                return await self._back("the other controller is gone")
        if pads((await asyncio.to_thread(self._look))[1]):  # InputPlumber was restarted, or another program did it
            self.again = [t for t in self.again if now - t < 60] + [now]
            if len(self.again) > 5:
                await self._back()
                self.problem = "Another program keeps turning it on"
                return
            await self._take()

    async def _run(self):
        while self.off or self.taken:
            await asyncio.sleep(1)
            async with self.lock:
                try:
                    await self._step()
                except Exception as e:
                    if str(e) != self.problem:
                        self.log(str(e))
                    self.problem = str(e)

    async def stop(self):
        if self.task:
            self.task.cancel()
        async with self.lock:
            self.off, self.until = False, None
            if self.taken:
                await self._give()
