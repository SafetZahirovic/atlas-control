"""Power limit of the processor, current power use, and removal of the earlier TDP setup for Steam's own slider."""
import glob
import os
import shutil
import subprocess
import time

ZONE = "/sys/class/powercap/intel-rapl-mmio:0"
METERS = ("/sys/class/powercap/intel-rapl:0", ZONE)
LOWEST, HIGHEST, HIGHEST_BOOST = 8, 40, 65  # what Acer's firmware offers; 8 W was tested by WSGM
# mode -> (watts, watts while charging, processor speed)
MODES = {"ultra": (12, 12, "balanced"), "quiet": (15, 15, "balanced"), "balanced": (20, 20, "balanced"),
         "performance": (25, 25, "balanced"), "turbo": (30, 40, "high")}


def fans(mode, override):
    """The firmware mode whose fans to use: quiet everywhere but in Turbo, unless the user chose one for all modes.

    Balance has the fastest fans. The firmware's own Turbo turned them no faster than Quiet: 3550 RPM at 70 C and 40 W,
    against 4450 in Balance, and the same on battery.
    With your own curve this is what the fans go back to if the curve stops.
    """
    return override if override not in ("auto", "curve") else "balance" if mode == "turbo" else "quiet"


def charging():
    """Is a charger connected?"""
    return any(read(f"{s}/type") in ("Mains", "USB") and read(f"{s}/online") == "1" for s in glob.glob("/sys/class/power_supply/*"))


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def _files():
    """-> (long term, short term) limit files"""
    found = {read(name): name.replace("_name", "_power_limit_uw") for name in glob.glob(f"{ZONE}/constraint_*_name")}
    if "long_term" not in found or "short_term" not in found:
        raise RuntimeError("the processor's power limit is not available")
    return found["long_term"], found["short_term"]


def limits():
    """-> (long term, short term) in microwatts"""
    return tuple(int(read(path)) for path in _files())


def limits_now():
    """-> ((file, value) of the long limit, the same of the short one)"""
    return tuple(zip(_files(), limits()))


def set_limits(long_term, short_term):
    wanted, files = (long_term, short_term), _files()
    # Never let the short limit be below the long one on the way.
    order = (1, 0) if short_term >= limits()[1] else (0, 1)
    for i in order:
        with open(files[i], "w") as f:
            f.write(str(wanted[i]))
    if not same(limits(), wanted):
        raise RuntimeError(f"the processor kept {limits()[0] / 1e6:.0f} W")


def same(a, b):
    return all(abs(x - y) <= 500000 for x, y in zip(a, b))  # it stores steps of 1/8 W


class Meter:
    """Average power use since the last reading."""

    def __init__(self):
        self.last = None

    def watts(self):
        for zone in METERS:
            energy = read(f"{zone}/energy_uj")
            if energy:
                break
        else:
            return None
        now, energy, last = time.monotonic(), int(energy), self.last
        if last and last[2] == zone and now - last[0] < 0.8:
            return last[3]
        value = None
        if last and last[2] == zone and now - last[0] < 30:
            used = energy - last[1]
            if used < 0:
                used += int(read(f"{zone}/max_energy_range_uj") or 0)
            if used >= 0:
                value = round(used / 1e6 / (now - last[0]), 1)
        self.last = (now, energy, zone, value)
        return value


# ---- processor speed ------------------------------------------------------
CPU = "/sys/devices/system/cpu"
PLATFORM = "/sys/firmware/acpi/platform_profile"
# level -> (system power profile, processor preference)
SPEEDS = {"low": ("power-saver", "power"), "balanced": ("balanced", "balance_performance"), "high": ("performance", "performance")}
SERVICES = ("org.freedesktop.UPower.PowerProfiles", "net.hadess.PowerProfiles")  # new and old name


def no_turbo():
    return f"{CPU}/intel_pstate/no_turbo"


def _write(path, value):
    try:
        with open(path, "w") as f:
            f.write(value)
    except OSError:
        pass  # speed_ok decides whether it worked


def speed_ok(level, boost=True):
    """The low-power profile turns boost off, which holds the processor at 1.5-1.9 GHz and games with it.
    boost: False if the user wants it off"""
    preferences = {read(p) for p in glob.glob(f"{CPU}/cpu[0-9]*/cpufreq/energy_performance_preference")} - {None}
    turbo_off = boost and read(no_turbo()) == "1"
    if level == "low":
        return preferences <= {"power"}
    if turbo_off or "power" in preferences or read(PLATFORM) == "low-power":
        return False
    # Turbo's setting must not stay behind in the other modes: it keeps the processor hot.
    return preferences <= {"performance"} if level == "high" else "performance" not in preferences


def set_speed(level, boost=True):
    if speed_ok(level, boost):
        return
    profile, preference = SPEEDS[level]
    for service in SERVICES:  # ask the system's own power service first, so it agrees
        done = subprocess.run(["busctl", "--system", "set-property", service, "/" + service.replace(".", "/"), service,
                               "ActiveProfile", "s", profile], env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=30)
        if done.returncode == 0:
            break
    for _ in range(10):
        if speed_ok(level, boost):
            return
        time.sleep(0.2)
    if level != "low" and boost:
        _write(no_turbo(), "0")
    platform = {"low": "low-power", "balanced": "balanced", "high": "performance"}[level]
    if platform in (read(PLATFORM + "_choices") or "").split() and read(PLATFORM) != platform:
        _write(PLATFORM, platform)
    if level != "high":  # the "performance" governor refuses any other preference
        for path in glob.glob(f"{CPU}/cpu[0-9]*/cpufreq/scaling_governor"):
            if read(path) == "performance":
                _write(path, "powersave")
        if read(f"{CPU}/intel_pstate/min_perf_pct") == "100":
            _write(f"{CPU}/intel_pstate/min_perf_pct", "0")  # Linux raises it to the lowest possible
    for path in glob.glob(f"{CPU}/cpu[0-9]*/cpufreq/energy_performance_preference"):
        _write(path, preference)
    if not speed_ok(level, boost):
        raise RuntimeError("the processor speed could not be changed")


# ---- boost ------------------------------------------------------------------
BOOSTS = ("on", "capped", "off")
CAP = 3_100_000  # kHz. Measured at 12 W with two busy cores: peak 70 C, against 87 C at 3.4 GHz, for 8 % less work
STEP = 50_000  # Linux stores steps


def _soon(done):
    """Linux changes the speeds a moment after the writing."""
    for _ in range(20):
        if done():
            return True
        time.sleep(0.05)
    return False


def _tops():
    """-> [(file with the highest speed allowed, highest speed possible)] of the cores that can go above CAP"""
    found = []
    for path in glob.glob(f"{CPU}/cpufreq/policy[0-9]*/scaling_max_freq"):
        most = int(read(os.path.join(os.path.dirname(path), "cpuinfo_max_freq")) or 0)
        if most > CAP:
            found.append((path, most))
    return found


def _set_top(path, speed):
    with open(path, "w") as f:
        f.write(str(speed))


def _cap():
    def high(path):
        return int(read(path) or 0) > CAP + STEP

    changed = [(path, most) for path, most in _tops() if high(path)]
    try:
        for path, _ in changed:
            _set_top(path, CAP)
        if not _soon(lambda: not any(high(path) for path, _ in changed)):
            raise RuntimeError("the processor kept its top speed")
    except (OSError, RuntimeError):
        for path, most in changed:
            _set_top(path, most)
        raise


def _uncap():
    """A lower limit from somebody else stays."""
    for path, most in _tops():
        if abs(int(read(path) or 0) - CAP) <= STEP:
            _set_top(path, most)


def _no_turbo(value):
    if read(no_turbo()) != value:
        with open(no_turbo(), "w") as f:
            f.write(value)
        if not _soon(lambda: read(no_turbo()) == value):
            raise RuntimeError("the processor kept its boost setting")


def set_boost(choice):
    """on: up to 4.7 GHz. capped: up to CAP. off: only the base speed, 1.5-1.9 GHz."""
    if choice == "off":
        _uncap()  # first: without boost Linux does not tell the highest speeds
        return _no_turbo("1")
    if read(no_turbo()) == "1":
        if speed_ok("low") or read(PLATFORM) == "low-power":
            return  # the low speed itself keeps boost off
        _no_turbo("0")
    _soon(_tops)  # right after boost was off, the highest speeds are not there yet
    _cap() if choice == "capped" else _uncap()


def boost_problem():
    if read(no_turbo()) is None:
        return "this Linux can't change the processor's boost"
    return None if read(no_turbo()) == "1" or _tops() else "this processor's top speed can't be changed"


# ---- lowest graphics clock ------------------------------------------------
CLOCKS = (0, 1200, 1400, 1600, 1800, 2000, 2200)  # MHz, 0: as the driver has it
CLOCK_STEP = 25  # the hardware rounds to steps of 16.7 MHz


def _clock_folder():
    found = sorted(glob.glob("/sys/class/drm/card*/device/tile0/gt0/freq0"))
    if not found:
        raise RuntimeError("the graphics clock is not available")
    return found[0]


def lowest_clock():
    value = read(f"{_clock_folder()}/min_freq") or ""
    if not value.isdigit():
        raise RuntimeError("the lowest graphics clock can't be read")
    return int(value)


def set_lowest_clock(mhz):
    """The driver never asks for less than this while the graphics work. Power and heat limits still go before it.
    With the driver's own choice the clock can fall to about 1200 MHz for seconds, with power to spare."""
    folder = _clock_folder()
    wanted = min(mhz, int(read(f"{folder}/max_freq") or 0) or mhz)
    if abs(lowest_clock() - wanted) <= CLOCK_STEP:
        return
    with open(f"{folder}/min_freq", "w") as f:
        f.write(str(wanted))
    if abs(lowest_clock() - wanted) > CLOCK_STEP:
        raise RuntimeError(f"the graphics kept {lowest_clock()} MHz as the lowest clock")


class Graphics:
    """Clock, load and what holds the graphics back, from Intel's xe driver."""

    def __init__(self):
        self.last = None

    def read(self):
        # The first graphics part (gt0) draws; gt1 is for video.
        found = sorted(glob.glob("/sys/class/drm/card*/device/tile0/gt0"))
        if not found:
            return None
        gt, now = found[0], time.monotonic()
        number = lambda name: int(value) if (value := read(f"{gt}/{name}") or "").isdigit() else None
        idle, busy = number("gtidle/idle_residency_ms"), None
        if idle is not None:
            if self.last and 0.5 < now - self.last[0] < 30:
                busy = min(100, max(0, round(100 - (idle - self.last[1]) / (now - self.last[0]) / 10)))
            elif self.last and now - self.last[0] <= 0.5:
                busy, idle, now = self.last[2], self.last[1], self.last[0]
            self.last = (now, idle, busy)
        reasons = read(f"{gt}/freq0/throttle/reasons")
        if reasons is None:  # older kernels only have one file per reason
            files = glob.glob(f"{gt}/freq0/throttle/reason_*")
            reasons = " ".join(f.rsplit("reason_", 1)[1] for f in sorted(files) if read(f) == "1") if files else None
        return {"clock": number("freq0/act_freq"), "top": number("freq0/max_freq"), "busy": busy, "held": reasons or ("none" if reasons is not None else None)}


# ---- the earlier setup (atlas-tdp.sh) ------------------------------------
ETC = "/etc"
POWERSTATION_COPY = "/usr/local/share/powerstation"
SERVICE = "powerstation.service"
MARK = "atlas"


def _systemctl(*args):
    return subprocess.run(["systemctl", *args], env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=30)


def leftovers():
    """Files of the earlier setup. Only ones that mention the Atlas, so nothing of Bazzite's own is touched."""
    found = [path for path in glob.glob(f"{ETC}/steamos-manager/devices/*.toml") if "Predator PA08-I51" in (read(path) or "")]
    for scope in ("system", "user"):
        found += [path for path in glob.glob(f"{ETC}/systemd/{scope}/steamos-manager.service.d/*.conf") if MARK in (read(path) or "").lower()]
    if "Predator PA08-I51" in (read(f"{POWERSTATION_COPY}/platform/dmi_overrides_apu_database.toml") or ""):
        found.append(POWERSTATION_COPY)
    return found


def steam_tdp():
    """Is the earlier setup still there?"""
    return bool(leftovers()) or _systemctl("is-active", SERVICE).stdout.strip() == "active"


def remove_steam_tdp(backup, follow_service):
    """Move the files to a backup folder and stop PowerStation, which set the limit for Steam."""
    folder = f"{backup}/{time.strftime('%Y%m%d-%H%M%S')}"
    for path in leftovers():
        target = folder + path
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.move(path, target)
    _systemctl("disable", "--now", follow_service)
    _systemctl("disable", "--now", SERVICE)
    _systemctl("mask", SERVICE)
    _systemctl("daemon-reload")
    if steam_tdp():
        raise RuntimeError("PowerStation is still running")
