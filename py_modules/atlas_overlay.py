"""Watts of the processor and the graphics in Steam's performance overlay (MangoHud).

MangoHud knows no power reading for graphics built into an Intel processor, and may not read the processor's
meter. The plugin reads both meters as root and shares rounded numbers; MangoHud shows them through its own
presets.conf, which describes the overlay's levels. The meters stay closed to everybody else.
"""
import glob
import os
import pwd
import signal
import subprocess
import threading
import time

from atlas_power import Graphics
from atlas_system import has

METER = "/sys/class/powercap/intel-rapl:0"
RUN = "/run/aw"  # short on purpose: MangoHud 0.6.9 cuts longer commands off
PROC = "/proc"
WAIT = 12  # seconds for the session to start the overlay again
MARK = "# Written by Atlas Control. Turn off \"Watts in the overlay\" in the plugin to remove it."
PARTS = {"core": "CPU", "uncore": "GPU", "package-0": "Chip"}


def _show(name):
    return f"exec=cat {RUN}/{name}"


# Levels as Steam numbers them, in MangoHud's own order. Level 1 only shows the frame rate.
# Levels 3 and 4 have three columns. "exec" goes into the next free one, right-aligned in a space of four characters,
# so it only fits a number. The row of the graphics has to be full before it: name, load, clock. No temperature, as
# there is no sensor for it and MangoHud says 0. Then an empty first column, and the watts. The processor's clock is in
# the second column of its second row, so its watts land in the third. "custom_text" starts a row of its own.
DETAILS = ["gpu_stats", "gpu_core_clock", "gpu_mem_clock", "gpu_power=0", _show("n"), _show("g"),
           "cpu_stats", "cpu_temp", "cpu_mhz", "cpu_power=0", _show("c"), "custom_text=Chip", _show("p")]
# font_size_secondary is the size of added text only; MangoHud's numbers are 24. MangoHud puts a divider after
# every item, so on level 2 the load and the watts are one item of ours: the only way to have none in between.
LEVELS = {
    2: ["legacy_layout=0", "font_size_secondary=24", "horizontal", "hud_no_margin", "table_columns=20",
        "fps", "frametime=0", "frame_timing", _show("C"), _show("G"), "ram", "vram", "battery", "battery_watt", "battery_time"],
    3: ["legacy_layout=0", "font_size_secondary=24", *DETAILS, "vram", "ram", "battery", "hdr", "fps", "frame_timing"],
    4: ["legacy_layout=0", "font_size_secondary=24", *DETAILS, "core_load", "vram", "ram", "swap", "network", "battery", "hdr", "refresh_rate", "fps", "frame_timing"],
}


def presets():
    return "\n".join([MARK] + [line for n, options in LEVELS.items() for line in (f"[preset {n}]", *options, "")])


def _read(path):
    try:
        with open(path, errors="replace") as f:
            return f.read()
    except OSError:
        return None


def line(label, load, watts):
    """One item of the bar. Always equally wide, so the bar does not move about."""
    return f"{label} {'' if load is None else f'{load}%':>5} {watts:>5.1f}W"


class Load:
    """How busy the processor is, in percent since the last reading."""

    def __init__(self):
        self.last = None

    def read(self):
        try:
            times = [int(v) for v in _read(f"{PROC}/stat").split("\n", 1)[0].split()[1:9]]
        except (AttributeError, ValueError):
            return None
        total, idle, last = sum(times), times[3] + times[4], self.last
        self.last = total, idle
        if not last or total <= last[0]:
            return None
        return min(100, max(0, round(100 - 100 * (idle - last[1]) / (total - last[0]))))


class Overlay:
    def __init__(self, user, home):
        self.user, self.path = user, f"{home}/.config/MangoHud/presets.conf"
        self.thread, self.quit = None, threading.Event()

    def _as_user(self, script, text=""):
        """The folder belongs to the user, so root stays out of it."""
        user = pwd.getpwnam(self.user)
        done = subprocess.run(["/bin/sh", "-c", script, "sh", self.path], input=text, capture_output=True, text=True, timeout=10,
                              user=user.pw_uid, group=user.pw_gid, extra_groups=[], cwd="/", env={"PATH": "/usr/bin:/bin"})
        if done.returncode:
            raise RuntimeError(done.stderr.strip() or "could not change MangoHud's settings")

    def _running(self):
        user, found = pwd.getpwnam(self.user).pw_uid, set()
        for folder in glob.glob(f"{PROC}/[0-9]*"):
            try:
                if (_read(f"{folder}/comm") or "").strip() == "mangoapp" and os.stat(folder).st_uid == user:
                    found.add(int(os.path.basename(folder)))
            except (OSError, ValueError):
                pass
        return found

    def _restart(self):
        """The session starts it again by itself. -> a note if it did not"""
        before = self._running()
        for pid in before:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        until = time.monotonic() + WAIT
        while before and time.monotonic() < until:
            if self._running() - before:
                return None
            time.sleep(0.3)
        return "Restart the device to see the change in the overlay." if before else None

    def start(self):
        if not has("mangoapp"):
            raise RuntimeError("this system has no MangoHud overlay (mangoapp)")
        if not self.meters():
            raise RuntimeError("the power meters were not found")
        now, wanted = _read(self.path), presets()
        if now is not None and not now.startswith(MARK):
            raise RuntimeError("MangoHud already has your own presets.conf, so it was left alone")
        if not self.thread:
            self.quit.clear()
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        if now != wanted:
            self._as_user('mkdir -p "${1%/*}" && cat > "$1.new" && mv -f "$1.new" "$1"', wanted)
            return self._restart()
        return None

    def stop(self):
        """Only the numbers; for when the plugin restarts."""
        if self.thread:
            self.quit.set()
            self.thread.join(5)
            self.thread = None

    def remove(self):
        self.stop()
        if (_read(self.path) or "").startswith(MARK):
            self._as_user('rm -f "$1"')
            return self._restart()
        return None

    @staticmethod
    def meters():
        """-> name of the part: its energy file. Core and graphics are both needed."""
        found = {(_read(f"{zone}/name") or "").strip(): f"{zone}/energy_uj" for zone in [METER, *glob.glob(f"{METER}:*")]}
        return {k: v for k, v in found.items() if k in PARTS} if {"core", "uncore"} <= set(found) else {}

    def _run(self):
        os.makedirs(RUN, mode=0o755, exist_ok=True)
        os.chmod(RUN, 0o755)
        meters, last = self.meters(), {}
        processor, graphics = Load(), Graphics()
        self._write("n", "")
        try:
            while True:
                loads = {"core": processor.read(), "uncore": (graphics.read() or {}).get("busy")}
                for part, meter in meters.items():
                    try:
                        now, energy = time.monotonic(), int(_read(meter) or "")
                    except ValueError:
                        continue
                    if part in last and energy >= last[part][1]:  # it starts over now and then
                        watts = (energy - last[part][1]) / 1e6 / (now - last[part][0])
                        label = PARTS[part]
                        self._write(label[0].lower() if part != "package-0" else "p", f"{watts:.1f}W")
                        if part != "package-0":
                            self._write(label[0], line(label, loads[part], watts))
                    last[part] = (now, energy)
                if self.quit.wait(1):
                    return
        finally:
            for name in "cgpCG":
                self._write(name, "")  # no old numbers left standing

    @staticmethod
    def _write(name, text):
        try:
            with open(f"{RUN}/.new", "w") as f:
                f.write(text + "\n")
            os.chmod(f"{RUN}/.new", 0o644)
            os.replace(f"{RUN}/.new", f"{RUN}/{name}")
        except OSError:
            pass
