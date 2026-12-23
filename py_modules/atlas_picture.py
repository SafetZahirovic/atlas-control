"""Brightness, contrast, vibrancy and warmth of the whole picture, through Gamescope's own colour table (a "look").

Gamescope reads the table once, when a property on its first X screen names the file. It is gone after a restart of
Gamescope. It only counts while Gamescope draws the final picture itself. Normally it hands a game straight to the screen,
which has no table on this device, so that has to be turned off as long as a picture setting is used.

Steam's colour filters for colour blindness use the same table, so this never runs while one of them is on.
"""
import os
import pwd
import re
import subprocess

import atlas_system as system

PROPERTY = "GAMESCOPE_COLOR_LOOK_G22"  # for normal games; HDR has a table of its own
COMPOSITE = "GAMESCOPE_COMPOSITE_FORCE"
RUN = "/run/atlas-picture"
SIZE = 33
PIVOT = .2  # contrast turns around this. Games are mostly dark: around the middle, more contrast made the whole picture dimmer
NEUTRAL = {"brightness": 0, "contrast": 0, "vibrancy": 0, "warmth": 0}
LIMITS = {"brightness": 50, "contrast": 50, "vibrancy": 100, "warmth": 50}  # both ways; the picture stays readable at all of them


def clean(values):
    if not isinstance(values, dict):
        raise ValueError("unexpected picture settings")
    return {k: min(top, max(-top, int(values.get(k, 0)))) for k, top in LIMITS.items()}


def bend(v, contrast):
    """Brighter above the pivot and darker below it, but only half as much, so dark detail stays"""
    if v < PIVOT:
        return PIVOT * (v / PIVOT) ** 2 ** (contrast / 50 * .35)
    return 1 - (1 - PIVOT) * ((1 - v) / (1 - PIVOT)) ** 2 ** (contrast / 50 * .7)


def colour(rgb, values):
    """One colour, 0 to 1. Black stays black, and more never gets darker."""
    gamma = 2 ** (-values["brightness"] / 100)
    out = [bend(v ** gamma, values["contrast"]) for v in rgb]
    grey = .2126 * out[0] + .7152 * out[1] + .0722 * out[2]
    amount = values["vibrancy"] / 100
    if amount > 0:  # strong colours get less of it, so they keep their detail
        amount *= 1 - .5 * (max(out) - min(out))
    warm, cool = max(0, values["warmth"]) / 50, max(0, -values["warmth"]) / 50
    gains = 1 - .22 * cool, 1 - .1 * warm - .06 * cool, 1 - .35 * warm
    return [min(1.0, max(0.0, grey + (v - grey) * (1 + amount))) * gain for v, gain in zip(out, gains)]


def table(values):
    """In the .cube format, red changing fastest"""
    steps = [i / (SIZE - 1) for i in range(SIZE)]
    lines = [f"LUT_3D_SIZE {SIZE}"]
    lines += ["%.5f %.5f %.5f" % tuple(colour((r, g, b), values)) for b in steps for g in steps for r in steps]
    return "\n".join(lines) + "\n"


class Picture:
    def __init__(self, user):
        self.user = pwd.getpwnam(user)
        self.runtime = f"/run/user/{self.user.pw_uid}"
        self.shown = None  # (which Gamescope, values) that were set last
        self.at = None  # its display

    def command(self, *command, display=None):
        env = {"HOME": self.user.pw_dir, "USER": self.user.pw_name, "PATH": "/usr/bin:/bin:/usr/local/bin:/usr/sbin:/sbin", "LANG": "C.UTF-8",
               "XDG_RUNTIME_DIR": self.runtime, **({"DISPLAY": display} if display else {})}
        try:
            done = subprocess.run(["runuser", "-u", self.user.pw_name, "--", *command], env=env, cwd="/", capture_output=True, text=True, timeout=4)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return done.stdout if done.returncode == 0 else None

    def session(self):
        """Tells one run of Gamescope from the next. None: not running, for example on the desktop."""
        try:
            info = os.stat(f"{self.runtime}/gamescope-0")
            return info.st_ino, info.st_ctime_ns
        except OSError:
            return None

    def possible(self):
        """Raises with the reason if it is not. Only looks."""
        for program in ("runuser", "xprop", "gamescopectl"):
            system.need(system.has(program), f"{program} is missing")
        system.need(self.session(), "Gamescope is not running")
        system.need(re.search(r"\bLook \(\d+\)", self.command("gamescopectl") or ""), "this Gamescope has no colour tables")
        return self.display()

    def display(self):
        for display in (":0", ":1", ":2"):
            if "= " in (self.command("xprop", "-root", "GAMESCOPE_FOCUSED_APP", display=display) or ""):
                return display
        raise RuntimeError("Gamescope's screen was not found")

    def now(self, display):
        found = re.search(r'= "(.*)"', self.command("xprop", "-root", PROPERTY, display=display) or "")
        return found.group(1) if found else None

    def composite(self, display):
        found = re.search(r"= (\d+)", self.command("xprop", "-root", COMPOSITE, display=display) or "")
        return bool(found and int(found.group(1)))

    def force(self, display, on):
        """The marker tells our choice from one made in Steam's developer settings, also after a crash."""
        marker = f"{RUN}/composite"
        if on and not self.composite(display):
            with open(marker, "w"):
                pass
            self.command("xprop", "-root", "-f", COMPOSITE, "32c", "-set", COMPOSITE, "1", display=display)
            system.need(self.composite(display), "Gamescope did not start drawing the picture itself")
        elif not on and os.path.exists(marker):
            self.command("xprop", "-root", "-f", COMPOSITE, "32c", "-set", COMPOSITE, "0", display=display)
            system.need(not self.composite(display), "Gamescope did not go back to normal. Restart the Atlas")
            os.remove(marker)

    def release(self):
        """Steam's own filter took over: its table stays, only our part goes."""
        if self.session() and os.path.exists(f"{RUN}/composite"):
            self.force(self.possible(), False)
        self.shown = None

    def show(self, values, again=False):
        """again: also if this was already set, because something else may have changed it"""
        session = self.session()
        file = f"{RUN}/picture.cube"
        if not session:
            return
        if self.shown == (session, values) and not again and (values == NEUTRAL or self.now(self.at) == file and self.composite(self.at)):
            return
        display = self.at = self.possible()
        if values == NEUTRAL:
            if self.now(display) == file:  # never somebody else's
                self.command("xprop", "-root", "-remove", PROPERTY, display=display)
                system.need(self.now(display) is None, "the normal picture did not come back. Restart the Atlas")
            self.force(display, False)
        else:
            other = self.now(display)
            system.need(other in (None, "", file), "another program is changing the colours")
            os.makedirs(RUN, mode=0o755, exist_ok=True)
            os.chmod(RUN, 0o755)
            with open(f"{file}.new", "w") as f:
                f.write(table(values))
            os.chmod(f"{file}.new", 0o644)
            os.replace(f"{file}.new", file)
            self.command("xprop", "-root", "-f", PROPERTY, "8u", "-set", PROPERTY, file, display=display)
            system.need(self.now(display) == file, "Gamescope did not take it")
            self.force(display, True)
        self.shown = (session, dict(values))
