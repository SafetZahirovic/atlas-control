"""VRR through a dock with HDMI, with a small kernel driver (atlas_dockvrr.c).

Linux has VRR through such a dock for AMD, not for Intel. The driver changes that for one screen. It relies on how Intel's
driver looks inside, so it is only used on the kernels that were looked at. It may only come or go while no screen is
connected, or the picture could freeze: so the dock has to be unplugged once. A restart takes it away, and this puts it back.
"""
import asyncio
import glob
import os
import platform
import re
import shutil
import time

import atlas_curve as curve

NAME, DRM, LOADED = "atlas_dockvrr", "/sys/class/drm", "/sys/module/atlas_dockvrr"
RUN = "/run/aw/dockvrr"
KERNELS = ("7.3.9-ogc1.1.fc45.x86_64",)
# The converters that AMD's driver trusts with VRR
CHIPS = {"90CC24": "Synaptics", "0060AD": "MegaChips", "00E04C": "Realtek", "001CF8": "Parade", "001FF2": "VIA"}
READY, GONE = 4, 2  # seconds: until a screen has told what it can do, and until it is really unplugged
SETTLED = 60


def raw(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return b""


def missing():
    """-> why it cannot work on this system, or None"""
    if platform.release() not in KERNELS:
        return "not tested with this version of Linux yet"
    return curve.missing()


def docks():
    return [os.path.basename(p) for p in sorted(glob.glob(f"{DRM}/card*-DP-*")) if curve.read(f"{p}/status") == "connected"]


def blocks(edid):
    """Every vendor block of the screen's HDMI part: (maker, contents)"""
    for start in range(128, len(edid), 128):
        block = edid[start:start + 128]
        if len(block) < 128 or block[0] != 2:
            continue
        at = 4
        while at < min(block[2], 127):
            kind, size = block[at] >> 5, block[at] & 31
            if kind == 3 and size >= 3:
                yield block[at + 1:at + 4][::-1].hex().upper(), block[at + 4:at + 1 + size]
            at += 1 + size


def span(edid):
    """-> lowest and highest rate, or None. FreeSync first: that works over HDMI before 2.1 too."""
    found = {}
    for maker, body in blocks(edid):
        if maker == "00001A" and len(body) >= 4 and body[1] & 1:
            found[0] = body[2], body[3]
        if maker == "C45DD8" and len(body) >= 7 and body[5] & 63:
            found[1] = body[5] & 63, (body[5] & 0xC0) << 2 | body[6]
    for low, high in (found[k] for k in sorted(found)):
        high = min(high or 120, 240)  # 0: that of the picture mode
        if low >= 24 and high > low + 10:
            return low, high
    return None


def chip(connector):
    """Asks the converter in the dock. -> why it can't do VRR, or None"""
    aux = [p for p in glob.glob(f"{DRM}/{connector}/drm_dp_aux*") if os.path.isdir(p)]
    try:
        fd = os.open(f"/dev/{os.path.basename(aux[0])}", os.O_RDONLY)
    except (IndexError, OSError):
        return "the dock did not answer"
    try:
        def ask(at, count):
            return os.pread(fd, count, at).ljust(count, b"\0")
        caps = ask(0, 16)
        if caps[14] & 0x80 and any(more := ask(0x2200, 16)):
            caps = more
        if not (caps[5] & 1 and ask(0x80, 1)[0] & 7 == 3):
            return "this screen is not connected through a dock with HDMI"
        if not (caps[7] & 0x40 and ask(0x2214, 1)[0] & 1 and ask(0x500, 3).hex().upper() in CHIPS):
            return "this dock can't pass VRR on"
    except OSError:
        return "the dock did not answer"
    finally:
        os.close(fd)
    return None


def look(connector):
    """-> (connection, lowest, highest, screen). Raises if it is not possible with this dock and screen."""
    edid = raw(f"{DRM}/{connector}/edid")
    if len(edid) < 128:
        raise RuntimeError("the screen did not say what it is")
    if why := chip(connector):
        raise RuntimeError(why)
    if not (rates := span(edid)):
        raise RuntimeError("this screen reports no VRR. On a TV, turn on VRR and game mode first")
    return connector.split("-", 1)[1], *rates, int.from_bytes(edid[8:16], "little")


def clean(target):
    """What was saved -> the same, or None"""
    try:
        name, low, high, screen = target
        good = re.fullmatch(r"DP-\d{1,2}", name) and all(type(n) is int for n in (low, high, screen))
        return (name, low, high, screen) if good and 24 <= low < high - 10 <= 230 and 0 < screen < 1 << 64 else None
    except (TypeError, ValueError):
        return None


def loaded():
    """-> what the driver is set to, or None"""
    if not os.path.exists(LOADED):
        return None
    name, *numbers = (curve.read(f"{LOADED}/parameters/{p}") for p in ("connector", "lowest", "highest", "screen"))
    return name, *(int(n) if n and n.isdigit() else None for n in numbers)


def build():
    shutil.rmtree(RUN, ignore_errors=True)
    os.makedirs(RUN, mode=0o700)
    shutil.copyfile(f"{curve.HERE}/{NAME}.c", f"{RUN}/{NAME}.c")
    with open(f"{RUN}/Makefile", "w") as f:
        f.write(f"obj-m := {NAME}.o\n")
    done = curve.tool("make", "-C", f"{curve.MODULES}/{platform.release()}/build", f"M={RUN}", "modules", seconds=90)
    path = f"{RUN}/{NAME}.ko"
    if done.returncode or not os.path.exists(path):
        lines = [line for line in (done.stderr + done.stdout).splitlines() if re.search("error", line, re.I)]
        raise RuntimeError(f"the driver could not be built: {(lines or ['no reason given'])[0][:160]}")
    if os.path.exists(curve.SELINUX):
        os.setxattr(path, "security.selinux", b"system_u:object_r:modules_object_t:s0\0")
    return path


def unload():
    if docks():
        raise RuntimeError("the dock was plugged in again too soon")
    done = curve.tool("rmmod", NAME)
    if done.returncode:
        raise RuntimeError(f"the driver could not be removed: {done.stderr.strip()[:160]}")


def load(path, target):
    if docks():
        raise RuntimeError("the dock was plugged in again too soon")
    done = curve.tool("insmod", path, *(f"{k}={v}" for k, v in zip(("connector", "lowest", "highest", "screen"), target)))
    if done.returncode:
        raise RuntimeError(f"the driver was not accepted: {done.stderr.strip()[:160]}")


class DockVrr:
    """on() -> is it wanted; target: the last screen it was possible with; keep(target) saves that; give_up() turns it off."""

    def __init__(self, folder, on, target, keep, give_up, log):
        self.mark = os.path.join(folder, "dockvrr-starting")
        self.on, self.target, self.keep, self.give_up, self.log = on, clean(target), keep, give_up, log
        self.task = self.path = None
        self.again()

    def again(self):
        """Forget what was seen."""
        self.stage, self.problem, self.seen, self.since, self.gone, self.began = "off", None, None, None, None, None

    def start(self):
        if curve.read(self.mark) is not None:
            self._unmark()
            self.give_up()
            self.problem = "The Atlas stopped while this was new, so it is off. Turn it on to try once more."
            self.log("the last start did not end well, so it is off")
        self.follow()

    def follow(self):
        if (self.on() or os.path.exists(LOADED)) and (not self.task or self.task.done()):
            self.task = asyncio.create_task(self._run())

    async def stop(self):
        """The driver stays: it can't be taken away while a screen is connected."""
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        self._unmark()

    def settle(self):
        self._unmark()

    def _unmark(self):
        try:
            os.remove(self.mark)
        except FileNotFoundError:
            pass

    def _mark(self):
        """On the disk before the driver is in the kernel. If that stops the device, the next start sees it."""
        with open(self.mark, "w") as f:
            f.write("VRR through a dock was being tried\n")
            f.flush()
            os.fsync(f.fileno())
        fd = os.open(os.path.dirname(self.mark), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    async def _run(self):
        while self.on() or os.path.exists(LOADED):
            try:
                await self._step(time.monotonic())
            except Exception as e:
                if self.problem != str(e):
                    self.log(str(e))
                self.problem = str(e)
                await asyncio.sleep(5)
            await asyncio.sleep(1)
        self.stage = "off"

    async def _step(self, now):
        found = docks()
        if found:
            self.gone = None
        elif self.gone is None:
            self.gone, self.seen, self.since = now, None, None
        gone = self.gone is not None and now - self.gone >= GONE
        have = loaded()
        if not self.on():
            if have and gone:
                await asyncio.to_thread(unload)
                self._unmark()
                self.log("the driver is gone")
            self.stage = "remove" if have else "off"
            return
        if why := missing():
            self.stage, self.problem = "off", why
            return
        if len(found) > 1:
            self.stage, self.problem = "off", "more than one screen is connected"
            return
        if found and self.seen != found[0]:
            self.since = self.since or now
            if now - self.since < READY:
                return
            self.seen = found[0]
            try:
                target = await asyncio.to_thread(look, found[0])
            except RuntimeError as e:
                self.stage, self.problem = "off", str(e)
                return
            self.problem = None
            if target != self.target:
                self.target = target
                self.keep(list(target))
        if found and self.problem:
            return
        if not self.target:
            self.stage = "plug"
            return
        if have != self.target:
            if not self.path or not os.path.exists(self.path):
                self.stage = "build"
                self.path = await asyncio.to_thread(build)
                return
            self.stage = "unplug"
            if gone:
                if have:
                    await asyncio.to_thread(unload)
                self._mark()
                await asyncio.to_thread(load, self.path, self.target)
                self.began, self.problem, self.stage = None, None, "plug"
                self.log("the driver is ready for %s, %d-%d Hz" % self.target[:3])
            return
        self.stage = "on" if found else "plug"
        if found:
            self.began = self.began or now
            if now - self.began > SETTLED:
                self._unmark()
