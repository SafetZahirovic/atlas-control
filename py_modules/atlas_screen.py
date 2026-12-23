"""Screen off while Steam downloads, chosen with the power button.

Steam puts the device to sleep when the power button is pressed. During a download this takes the button for itself
(EVIOCGRAB) and passes every other key on. Linux gives it back as soon as the files are closed, also when the program
crashes. Without a download, Steam gets the button as always.

Steam has this built in, but only for devices it knows (its log: "Current device doesn't support low power mode").
"""
import fcntl
import glob
import os
import select
import struct
import subprocess
import time

INPUT = "/sys/class/input"
DEV = "/dev/input"
BACKLIGHT = "/sys/class/backlight"
OFF = "4"  # FB_BLANK_POWERDOWN, for bl_power
KEY_POWER = 116
EV_KEY = 1
EVIOCGRAB = 0x40044590
KEY_BYTES = 96
EVIOCGKEY = 0x80004518 | KEY_BYTES << 16  # which keys are down
UI_SET_EVBIT, UI_SET_KEYBIT, UI_DEV_SETUP = 0x40045564, 0x40045565, 0x405C5503
UI_DEV_CREATE, UI_DEV_DESTROY = 0x5501, 0x5502
SPLASH_SECONDS = 5  # shown before the screen goes dark
PROGRESS_SECONDS = 10  # shown after the power button turned the screen on again
LONG_PRESS = 1  # seconds; Steam opens its power menu
EVENT = struct.Struct("llHHi")

SUPPLY = "/sys/class/power_supply"
LOWEST_BATTERY = 20  # percent; the same as on the Steam Deck
QUIET_SECONDS = 60  # without a download, so the next one in the queue can start
ARMED_SECONDS = 15  # the same with the screen on; after this the button is Steam's again
SILENT_SECONDS = 45  # without a word from the panel
FLAG = "/run/atlas-control-screen-off"
UNIT = "atlas-screen-off.service"
# Runs outside the plugin and keeps the device awake. If the plugin dies, it brings back the light and the power limit.
GUARD = """while [ -e "$1" ] && [ -d "/proc/$2" ]; do sleep 1; done
[ -e "$1" ] || exit 0
[ "$(cat "$3")" = 0 ] && echo "$4" > "$3"
[ -e "$9" ] && echo 0 > "$9"
echo "$8" > "$7"
echo "$6" > "$5"
rm -f "$1"
"""


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def write(path, value):
    with open(path, "w") as f:
        f.write(str(value))


def has_key(capabilities, key):
    """The kernel lists the keys as 64-bit words, highest first."""
    words = capabilities.split()[::-1]
    return key // 64 < len(words) and bool(int(words[key // 64], 16) >> key % 64 & 1)


def keys(capabilities):
    """Without mouse and gamepad buttons: with those the system would take the virtual keyboard for one."""
    return [key for key in range(1, KEY_BYTES * 8) if has_key(capabilities, key) and not 0x100 <= key < 0x160]


def buttons():
    """-> {device file: name} of everything that can report the power button"""
    found = {}
    for path in glob.glob(f"{INPUT}/event*/device/capabilities/key"):
        name = read(path.replace("capabilities/key", "name")) or "?"
        if has_key(read(path) or "0", KEY_POWER) and not name.startswith("Atlas Control"):
            found[f"{DEV}/{path.split('/')[-4]}"] = name
    return found


class Others:
    """A virtual keyboard that passes on the other keys, such as the volume buttons."""

    def __init__(self, codes):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
            for code in codes:
                fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
            fcntl.ioctl(self.fd, UI_DEV_SETUP, struct.pack("@HHHH80sI", 0x06, 0, 0, 1, b"Atlas Control other keys", 0))
            fcntl.ioctl(self.fd, UI_DEV_CREATE)
        except OSError:
            os.close(self.fd)
            raise
        time.sleep(1.5)  # Game Mode has to notice the new keyboard

    def send(self, code, value):
        os.write(self.fd, EVENT.pack(0, 0, EV_KEY, code, value) + EVENT.pack(0, 0, 0, 0, 0))

    def close(self):
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)  # also lets go of keys that are still down
        except OSError:
            pass
        os.close(self.fd)


class PowerButton:
    """Holds the power button from "with" until its end."""

    def __init__(self):
        self.files, self.others, self.down = [], None, None

    def __enter__(self):
        try:
            found = buttons()
            codes = {k for path in found for k in keys(read(f"{INPUT}/{path.split('/')[-1]}/device/capabilities/key") or "0")}
            self.others = Others(sorted(codes - {KEY_POWER}))
            for path in found:
                fd = None
                try:
                    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
                    if any(fcntl.ioctl(fd, EVIOCGKEY, bytes(KEY_BYTES))):
                        raise RuntimeError("a key is held down")  # whoever saw it go down has to see it go up
                    fcntl.ioctl(fd, EVIOCGRAB, 1)
                except OSError:
                    if fd is not None:
                        os.close(fd)
                    continue
                except RuntimeError:
                    os.close(fd)
                    raise
                self.files.append(fd)
            if not self.files:
                raise RuntimeError("the power button is not available")
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        while self.files:
            os.close(self.files.pop())
        if self.others:
            self.others.close()
            self.others = None

    def wait(self, seconds):
        """-> "short" when it was pressed and let go, "long" once it was held for a second, or None after this time"""
        end = time.monotonic() + seconds
        while True:
            now = time.monotonic()
            if self.down and not self.down[2] and now - self.down[1] >= LONG_PRESS:
                self.down = (*self.down[:2], True)
                return "long"
            if now >= end and (not self.down or self.down[2]):  # a press that started is seen through
                return None
            until = self.down[1] + LONG_PRESS if self.down and not self.down[2] else end
            for fd in select.select(self.files, [], [], max(0, until - now))[0]:
                try:
                    data = os.read(fd, EVENT.size)  # one at a time, so nothing is lost when this returns
                except BlockingIOError:
                    continue
                except OSError:  # unplugged
                    self.files.remove(fd)
                    os.close(fd)
                    if self.down and self.down[0] == fd:
                        self.down = None
                    if not self.files:
                        raise RuntimeError("the power button is gone")
                    continue
                if len(data) < EVENT.size:
                    continue
                _, _, kind, code, value = EVENT.unpack(data)
                if kind != EV_KEY:
                    continue
                if code != KEY_POWER:
                    self.others.send(code, value)
                elif value == 1 and not self.down:
                    self.down = (fd, time.monotonic(), False)
                elif value == 0 and self.down and self.down[0] == fd:
                    was_long, self.down = self.down[2], None
                    if not was_long:
                        return "short"


class Dark:
    """Turns the screen's light off and on. It is always on again at the end of "with".

    Brightness 0 is not enough: Steam dims the screen when nobody touches the device, which would turn the light on again.
    Everybody may write the brightness, but only root bl_power, and with that off the light stays off at any brightness."""

    def __init__(self):
        found = sorted(glob.glob(f"{BACKLIGHT}/*/brightness"))
        if not found:
            raise RuntimeError("no backlight found")
        self.file, self.dark, self.touched = found[0], False, 0
        self.power = self.file.removesuffix("brightness") + "bl_power"
        self.before = read(self.file)
        if not self.before or int(self.before) == 0:
            raise RuntimeError("the screen is already off")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.light()

    def darken(self):
        """Also when something else turned the light on meanwhile."""
        now = read(self.file)
        if not self.dark and now and int(now):
            self.before = now  # the user can change the brightness while the screen is on
        elif self.dark and now != self.last:
            self.touched += 1
        if not self.dark or (now != "0" and not self._off()):
            self.dark = True  # first, so a failure halfway is put right too
            write(self.file, 0)
            now = "0"
        if not self._off() and os.path.exists(self.power):
            write(self.power, OFF)
        self.last = now

    def _off(self):
        return read(self.power) == OFF

    def light(self):
        if self.dark:
            try:
                write(self.file, self.before)  # still dark, so the change can't be seen
            finally:
                if self._off():
                    write(self.power, 0)
            self.dark = False


def battery():
    """-> percent, or None without a battery"""
    for path in glob.glob(f"{SUPPLY}/*/type"):
        if read(path) == "Battery":
            level = read(path.replace("/type", "/capacity"))
            if level:
                return int(level)
    return None


def _run(*command):
    # A clean environment: Decky's bundled libraries break system programs otherwise.
    return subprocess.run(command, env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=15)


class Guard:
    """The unit that keeps the device awake, from "with" until its end."""

    def __init__(self, light, limits, power):
        """light: (file, value); power: its bl_power file; limits: ((file, value) of the long limit, the same of the short one)"""
        self.values = [str(v) for pair in (light, *limits) for v in pair] + [power]

    def __enter__(self):
        write(FLAG, "")
        try:
            done = _run("systemd-run", "--quiet", "--collect", f"--unit={UNIT}", "systemd-inhibit", "--what=sleep:idle", "--mode=block",
                        "--who=Atlas Control", "--why=Downloading with the screen off", "sh", "-c", GUARD, "guard", FLAG, str(os.getpid()), *self.values)
            time.sleep(0.3)  # a guard that can't work stops right away
            if done.returncode or not self.running():
                raise RuntimeError("could not keep the device awake: " + (done.stderr.strip() or "the guard stopped"))
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        try:
            os.remove(FLAG)  # everything is back, so the guard has nothing to do
        except FileNotFoundError:
            pass
        _run("systemctl", "stop", UNIT)

    @staticmethod
    def running():
        return _run("systemctl", "is-active", UNIT).stdout.strip() == "active"


class ScreenOff:
    """Decides what the power button does, from what the panel tells about Steam's downloads."""

    def __init__(self, charging):
        self.charging, self.stop, self.parts = charging, False, []
        self.heard = self.loading = self.lit_until = float("-inf")

    def news(self, downloading):
        """The panel tells every few seconds whether Steam is downloading."""
        self.heard = time.monotonic()
        if downloading:
            self.loading = self.heard

    def low(self):
        level = battery()
        return level is not None and level < LOWEST_BATTERY and not self.charging()

    def armed(self):
        """Should the power button turn the screen off instead of sleeping?"""
        now = time.monotonic()
        return not self.stop and now - self.loading < ARMED_SECONDS and now - self.heard < SILENT_SECONDS

    def start(self, limits):
        """Keeps the device awake from here on. The screen stays on until watch()."""
        dark = Dark()
        try:
            for part in (Guard((dark.file, dark.before), limits, dark.power), dark):
                part.__enter__()
                self.parts.append(part)
        except BaseException:
            self.end()
            raise

    def stay(self):
        """Somebody is pressing buttons on the splash screen."""
        self.lit_until = max(self.lit_until, time.monotonic() + SPLASH_SECONDS)

    def watch(self, button, wanted, tell):
        """Splash screen, then dark. The power button switches between the two.

        -> why it ended: button (held down), stopped (from the splash screen), done, battery or lost"""
        dark = self.parts[-1]
        self.lit_until = time.monotonic() + SPLASH_SECONDS
        while True:
            press = button.wait(1 if dark.dark else min(1, max(0.05, self.lit_until - time.monotonic())))
            now = time.monotonic()
            if press == "long":
                return "button"
            if self.stop or not wanted():
                return "stopped"
            if now - self.heard > SILENT_SECONDS:
                return "lost"
            if now - self.loading > QUIET_SECONDS:
                return "done"
            if self.low():
                return "battery"
            if dark.dark and press:
                self.lit_until = now + PROGRESS_SECONDS
                dark.light()
                tell("screen_lit")
            elif dark.dark or press or now >= self.lit_until:
                if not dark.dark:
                    tell("screen_dark")
                dark.darken()

    def end(self):
        """Light first, the guard last."""
        problem = None
        while self.parts:
            try:
                self.parts.pop().__exit__()
            except Exception as e:
                problem = problem or e
        if problem:
            raise problem
