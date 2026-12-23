"""Vibration strength and test for the Atlas 8's gamepad (0502:F901, kernel xpad driver).

The controller has its own strength setting (main.py writes it). Here the kernel's FF_GAIN on the real
gamepad is only used to turn vibration off, or on and off quickly for the softer mode.
"""
import fcntl
import glob
import os
import struct
import threading
import time

EV_FF, FF_RUMBLE, FF_GAIN = 0x15, 0x50, 0x60
EVIOCSFF, EVIOCRMFF = 0x40304580, 0x40044581


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def find_pad(real=True):
    """-> (device path, identity of this connection), or None. real=False: InputPlumber's virtual pad."""
    for node in sorted(glob.glob("/sys/class/input/event*")):
        device = os.path.join(node, "device")
        ident = (_read(f"{device}/id/vendor"), _read(f"{device}/id/product"))
        virtual = "/devices/virtual/" in os.path.realpath(device)
        # 28de is Steam's own virtual pad.
        match = ident == ("0502", "f901") if real else virtual and ident[0] not in ("28de", "0000", "")
        if not match or not any(int(part, 16) for part in _read(f"{device}/capabilities/ff").split() or ["0"]):
            continue
        name = os.path.basename(node)
        for path in (f"/dev/input/{name}", f"/dev/inputplumber/sources/{name}"):
            if os.path.exists(path):
                return path, os.path.realpath(device)
    return None


def _event(kind, code, value):
    return struct.pack("@llHHi", 0, 0, kind, code, value)


def effect(strong, weak, length_ms):
    """struct ff_effect for a new rumble effect."""
    return bytearray(struct.pack("@HhHHHHHxxHH", FF_RUMBLE, -1, 0, 0, 0, length_ms, 0, strong, weak).ljust(48, b"\0"))


def set_gain(percent):
    found = find_pad()
    if not found:
        raise RuntimeError("gamepad not found")
    fd = os.open(found[0], os.O_RDWR | os.O_CLOEXEC)
    try:
        os.write(fd, _event(EV_FF, FF_GAIN, 0xFFFF * percent // 100))
    finally:
        os.close(fd)
    return found[1]


# Short bursts keep the motors from getting up to speed: milliseconds on and off per step. 5 ms was the
# shortest burst that could be felt at all; 10 ms leaves room for the USB transfer.
BURSTS = {0: None, 1: (20, 10), 2: (15, 15), 3: (10, 20), 4: (10, 40)}


class Softener:
    """Switches the strength between the chosen value and zero. The kernel passes that on to the motors
    only while something vibrates."""

    def __init__(self):
        self.percent, self.step = 100, 0
        self.thread, self.quit = None, threading.Event()
        self.lock = threading.Lock()

    def set(self, percent, step):
        """-> identity of the gamepad connection"""
        if step not in BURSTS:
            raise ValueError("unknown step")
        with self.lock:
            self.percent, self.step = percent, step
            if BURSTS[step] and 0 < percent:
                if not find_pad():
                    raise RuntimeError("gamepad not found")
                if not self.thread:
                    self.quit.clear()
                    self.thread = threading.Thread(target=self._run, daemon=True)
                    self.thread.start()
                return None
            self._stop()
            return set_gain(percent)

    def _stop(self):
        if self.thread:
            self.quit.set()
            self.thread.join(3)
            self.thread = None

    def close(self):
        """Leave the plain strength behind."""
        with self.lock:
            if self.thread:
                self._stop()
                try:
                    set_gain(self.percent)
                except (OSError, RuntimeError):
                    pass

    def _run(self):
        fd = None
        try:
            while not self.quit.is_set():
                if fd is None:
                    try:
                        found = find_pad()
                        fd = os.open(found[0], os.O_RDWR | os.O_CLOEXEC) if found else None
                    except OSError:
                        fd = None
                    if fd is None:  # it reconnects after sleep
                        self.quit.wait(2)
                        continue
                on, off = BURSTS[self.step] or (20, 0)
                try:
                    os.write(fd, _event(EV_FF, FF_GAIN, 0xFFFF * self.percent // 100))
                    self.quit.wait(on / 1000)
                    os.write(fd, _event(EV_FF, FF_GAIN, 0))
                    self.quit.wait(off / 1000)
                except OSError:
                    os.close(fd)
                    fd = None
        finally:
            if fd is not None:
                os.close(fd)


def play(real):
    """Left, right, then both."""
    found = find_pad(real)
    if not found:
        raise RuntimeError("gamepad not found" if real else "InputPlumber's gamepad has no vibration support")
    fd = os.open(found[0], os.O_RDWR | os.O_CLOEXEC)
    try:
        for strong, weak in ((0xFFFF, 0), (0, 0xFFFF), (0xFFFF, 0xFFFF)):
            data = effect(strong, weak, 500)
            fcntl.ioctl(fd, EVIOCSFF, data)
            number = struct.unpack_from("@h", data, 2)[0]
            os.write(fd, _event(EV_FF, number, 1))
            time.sleep(0.8)
            fcntl.ioctl(fd, EVIOCRMFF, number)
    finally:
        os.close(fd)
