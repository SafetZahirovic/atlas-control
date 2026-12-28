"""Set the clock right after sleep, and tell how the last sleep went.

With the hardware clock on local time (usual next to Windows), Linux can wake up with a clock that is an hour ahead.
chrony notices, but sets the time at once only right after it started. Later it slows the whole system clock down by up
to 8.3 %, for hours. PipeWire measures with that clock and the speaker does not, so the sound runs empty about 8 times a
second: crackling. "chronyc makestep" ends it at once. The time itself always comes from chrony, never from here.

How long the device slept can't be read from the clock that jumps. It is counted from one correct time to the next, less
the time since waking. The raw clock is no help for the sleep itself: it goes on for part of it.
"""
import asyncio
import ctypes
import glob
import time

import atlas_sleep as sleep
import atlas_system as system

NORMAL, UNUSUAL = 10000, 100  # length of a clock tick in microseconds. 1 % off: chrony is catching up
WRONG = 1.0  # seconds
EVERY, PAUSE = 10, 60
ASK = (8, 12, 20, 40) + (60,) * 12  # seconds between looking for the right time after waking
STATS = "/sys/power/suspend_stats/"
IDLE = "/sys/devices/system/cpu/cpuidle/low_power_idle_system_residency_us"


def tick():
    timex = (ctypes.c_long * 64)()
    if ctypes.CDLL(None, use_errno=True).adjtimex(timex) < 0:
        raise OSError(ctypes.get_errno(), "the system clock can't be read")
    return timex[11]


def possible():
    system.need(system.has("chronyc"), "only for systems that use chrony")
    system.need(offset(any_state=True) is not None, "chrony does not answer")


def offset(any_state=False):
    """-> how many seconds the clock is off, or None if chrony doesn't know"""
    parts = (system.ask("chronyc", "-n", "-c", "tracking") or "").split(",")
    if len(parts) < 14:
        return None
    if parts[13] == "Not synchronised":
        return 0.0 if any_state else None
    return abs(float(parts[4]))


def fresh(seconds):
    """Has a time server answered in the last seconds?"""
    for line in (system.ask("chronyc", "-n", "-c", "sources") or "").splitlines():
        parts = line.split(",")
        if len(parts) > 6 and parts[1] == "*" and 0 <= int(parts[6]) < seconds:
            return True
    return False


def number(path):
    text = system.read(path)
    return int(text) if text and text.lstrip("-").isdigit() else None


def deep_minutes(start, now):
    """Before Linux 7.4, total_hw_sleep loses 71.6 minutes (2^32 microseconds) each time a sleep passes that length. The
    processor's own counter doesn't, but it starts again at 0 when the device was off."""
    for name in ("idle", "deep"):
        if None not in (start[name], now[name]) and (now[name] >= start[name] or name == "deep"):
            return max(0, now[name] - start[name]) / 6e7
    return None


def restored():
    """How often this session was loaded from the SSD after hibernation"""
    said = system.ask("journalctl", "-k", "-b", "-o", "cat", "--no-pager", "-g", "Restoring platform NVS memory")
    return said.count("NVS memory") if said else 0


def look():
    """Everything that is compared before and after sleep"""
    battery = next((b for b in sorted(glob.glob("/sys/class/power_supply/BAT*")) if number(f"{b}/capacity") is not None), "")
    kind = "charge" if number(f"{battery}/charge_full") else "energy"
    now, full = number(f"{battery}/{kind}_now"), number(f"{battery}/{kind}_full")
    raw = time.clock_gettime(time.CLOCK_MONOTONIC_RAW)  # even, also while chrony changes the speed
    return {"clock": time.time(), "raw": raw, "idle": number(IDLE), "deep": number(STATS + "total_hw_sleep"),
            "count": number(STATS + "success"), "restored": restored(), "battery": now / full * 100 if now is not None and full else None,
            "plugged": any(system.read(f) == "1" for f in glob.glob("/sys/class/power_supply/A*/online"))}


class Clock(sleep.Watch):
    why, patience = "Note how the sleep starts", 3

    def __init__(self, log, on):
        super().__init__(log)
        self.on, self.start_point, self.last, self.fixed, self.problem = on, None, None, None, None
        self.keeper = self.reporter = None

    def fix(self):
        """-> True if the clock was wrong and is right now"""
        off = offset()
        if off is None or off < WRONG:
            return False
        system.ask("chronyc", "makestep")
        time.sleep(.5)
        rest = offset()
        system.need(rest is not None and rest < WRONG, "chrony did not set the clock")
        self.fixed = round(off)
        self.log("the clock was %.0f s off, now it is right" % off)
        return True

    async def _fix(self):
        """-> False if it did not work"""
        try:
            await asyncio.to_thread(self.fix)
            self.problem = None
        except Exception as e:
            text = str(e) or type(e).__name__
            if text != self.problem:  # once, not every minute
                self.log(text)
            self.problem = text
        return not self.problem

    async def keep(self):
        """Also finds a clock that turns out to be wrong later, for example once there is internet again"""
        while True:
            wait = EVERY
            try:
                if self.on and abs(tick() - NORMAL) > UNUSUAL and not await self._fix():
                    wait = PAUSE
            except Exception as e:
                self.problem, wait = str(e), PAUSE
            await asyncio.sleep(wait)

    async def before(self):
        self._drop()
        self.start_point = None
        point = await asyncio.to_thread(look)
        off = await asyncio.to_thread(offset)
        self.start_point = {**point, "right": off is not None and off < WRONG}

    async def after(self):
        if self.start_point:
            self._drop()
            start, self.start_point = self.start_point, None
            self.reporter = asyncio.create_task(self.report(start, time.clock_gettime(time.CLOCK_MONOTONIC_RAW)))

    async def report(self, start, woke):
        try:
            await asyncio.sleep(3)  # the battery needs a moment
            now = await asyncio.to_thread(look)
            slept = None if None in (start["count"], now["count"]) else now["count"] > start["count"]
            hibernated = now["restored"] > start["restored"]
            self.last = {
                "slept": slept or hibernated, "hibernated": hibernated, "direct": hibernated and slept is False, "minutes": None, "plugged": start["plugged"] or now["plugged"],
                "deep": deep_minutes({**start, "idle": None} if hibernated else start, now),
                "used": None if None in (start["battery"], now["battery"]) else round(start["battery"] - now["battery"], 1),
                "blame": None if hibernated or slept is not False else system.read(STATS + "last_failed_dev") or None}
            for wait in ASK:
                if self.on:
                    await asyncio.to_thread(system.ask, "chronyc", "burst", "4/8")
                await asyncio.sleep(wait)
                if not await asyncio.to_thread(fresh, time.clock_gettime(time.CLOCK_MONOTONIC_RAW) - woke):
                    continue
                if self.on:
                    await self._fix()
                off = await asyncio.to_thread(offset)
                if off is not None and off < WRONG:
                    now = await asyncio.to_thread(look)
                    if start["right"]:
                        self.last["minutes"] = max(0, now["clock"] - (now["raw"] - woke) - start["clock"]) / 60
                    break
            self.log("last sleep: %s" % self.last)
        except Exception as e:
            self.log(f"no report about the last sleep: {str(e) or type(e).__name__}")

    def _drop(self):
        if self.reporter:
            self.reporter.cancel()
            self.reporter = None

    async def start(self):
        await super().start()
        if not self.keeper or self.keeper.done():
            self.keeper = asyncio.create_task(self.keep())

    async def stop(self):
        self._drop()
        if self.keeper:
            self.keeper.cancel()
            self.keeper = None
        await super().stop()
