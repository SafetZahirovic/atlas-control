"""One text file with everything needed to look into a problem. It only looks, and takes out what could identify somebody."""
import glob
import json
import os
import platform
import re

import atlas_system as system

NAME = "atlas-report.txt"
LOGS, LOG_LINES, DECKY_LINES, KERNEL_LINES, LONGEST = 4, 60, 80, 80, 300
# Decky's log is mostly about other things
OURS = re.compile(r"atlas.control|traceback|exception|\berror\b|critical|sigkill|still alive|starting decky", re.I)
NOISE = re.compile(r"\[(inotify_buffer|wsrouter|selector_events)\]|EMITTED EVENT: xess_games|file (?:created|modified):|requested to not be re-loaded")
KERNEL = re.compile(r"acer|\bwmi|platform_profile|rapl|backlight|0502:F901|1025:174B|0CF2:5130|intel.hid|\bxe\b.*(error|fail|hang|reset|timed? ?out|guc|wedged)|i2c_hid.*(fail|error|not)|gamepad|uinput|PM: suspend|oom-kill|segfault", re.I)
KERNEL_NOISE = re.compile(r"command line|X\.509|fused off|bogus connector", re.I)
HARDWARE = (  # what the features look for; missing or different ones explain most problems on another system
    "/sys/firmware/acpi/platform_profile", "/sys/firmware/acpi/platform_profile_choices", "/sys/class/platform-profile/*/name", "/sys/class/platform-profile/*/profile",
    "/sys/class/powercap/intel-rapl*:0/name", "/sys/class/powercap/intel-rapl*:0/constraint_*_power_limit_uw", "/sys/class/backlight/*/brightness", "/sys/class/backlight/*/bl_power",
    "/sys/class/hwmon/hwmon*/name", "/sys/class/power_supply/*/online", "/sys/class/power_supply/*/status", "/sys/class/power_supply/*/charge_control_end_threshold",
    "/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver", "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor", "/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference",
    "/sys/power/mem_sleep", "/sys/fs/selinux/enforce")
PACKAGES = ("gamescope", "gamescope-session", "steam", "mangohud", "inputplumber", "steamos-manager", "hhd", "tuned-ppd", "power-profiles-daemon", "mesa", "mesa-vulkan-drivers", "vulkan-intel")
# Programs that also change power, fans, lights or buttons
OTHERS = re.compile(r"hhd|handheld|inputplumber|powerstation|steamos-manager|power-profiles|tuned|tlp|auto-cpufreq|thermald|gamemode|ryzen|opengamepad|lact|coolercontrol|openrgb", re.I)
# As a user or device name these tell nothing about anybody, and hiding them would hide the system's name too
COMMON = ("root", "localhost", "deck", "steamdeck", "bazzite", "cachyos", "steamos", "linux")
PRIVATE = (
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)*\.(?!(?:service|socket|timer|scope|slice|target)\b)[A-Za-z]{2,}\b"), "EMAIL"),
    (re.compile(r"\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b", re.I), "MAC"),
    (re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.-])"), "IP"),
    (re.compile(r"(?<![\w:])(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{0,4}(?![\w:])", re.I), "IP"),
    (re.compile(r"\b7656\d{13}\b"), "STEAMID"),
    (re.compile(r"(?<=[?&])[\w.-]+=[^\s&'\"]+"), "HIDDEN"),
    (re.compile(r"((?:token|secret|password|passwd|authorization|api_?key|cookie)[\"']?\s*[:=]\s*).+", re.I), r"\1HIDDEN"),
    (re.compile(r"(serial ?(?:number)?\s*[:=]\s*)\S+", re.I), r"\1HIDDEN"),
    (re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I), "ID"),
)


def clean(text, *names):
    """Without the user's name, the device's name, addresses and keys."""
    for name in sorted({n for n in names if n and len(n) > 1 and n.lower() not in COMMON}, key=len, reverse=True):
        text = re.sub(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", "USER", text)
    for pattern, instead in PRIVATE:
        text = pattern.sub(instead, text)
    return text


def tail(text, count):
    return "\n".join(line[:LONGEST] for line in (text or "").splitlines()[-count:]) or "(nothing)"


def logs(folder):
    """The plugin's own last logs, oldest first."""
    files = sorted((f for f in glob.glob(os.path.join(glob.escape(folder), "*.log"))), key=os.path.getmtime)[-LOGS:]
    return [(os.path.basename(f), tail(system.read(f), LOG_LINES)) for f in files]


def journal(*which):
    text = system.ask("journalctl", *which, "-b", "-o", "short-iso", "--no-pager", "--no-hostname", "-n", "8000")
    if text is None:
        raise RuntimeError("could not be read")
    return text.splitlines()


def shorter(lines):
    """Repeated lines once, with how often."""
    out, last, count = [], None, 0
    for line in [*lines, None]:
        key = None if line is None else re.sub(r"^\S+ |\[\d+\]|ID \d+", "", line)
        if key is not None and key == last:
            count += 1
            continue
        if count > 1:
            out[-1] += f"  (x{count})"
        if line is not None:
            out.append(line)
        last, count = key, 1
    return out


def decky():
    """Lines about this plugin and errors, with what follows a traceback."""
    out, follow = [], 0
    for line in journal("-u", "plugin_loader"):
        if NOISE.search(line):
            continue
        if re.search("traceback", line, re.I):
            follow = 25
        if follow or OURS.search(line):
            out.append(line)
        follow = max(0, follow - 1)
    return tail("\n".join(shorter(out)), DECKY_LINES)


def kernel():
    return tail("\n".join(shorter(line for line in journal("-k") if KERNEL.search(line) and not KERNEL_NOISE.search(line))), KERNEL_LINES)


def hardware():
    lines = []
    for pattern in HARDWARE:
        found = sorted(glob.glob(pattern))[:12]
        lines += [f"{path}: {system.read(path)}" for path in found] or [f"{pattern}: MISSING"]
    for path in sorted(glob.glob("/sys/class/hidraw/*/device/uevent")):
        values = dict(line.split("=", 1) for line in (system.read(path) or "").splitlines() if "=" in line)
        lines.append(f"{path.split('/')[4]}: {values.get('HID_ID')} {values.get('HID_NAME', '').strip()} driver={values.get('DRIVER')}")
    names = {system.read(path) for path in glob.glob("/sys/class/input/event*/device/name")}
    lines.append("inputs: " + ", ".join(sorted(n for n in names if n)))
    modules = [line.split()[0] for line in (system.read("/proc/modules") or "").splitlines()]
    lines.append("modules: " + ", ".join(sorted(m for m in modules if re.search(r"acer|wmi|platform_profile|rapl|^xe$|^i915$|hid|uinput|ec_sys|acpi_call", m))))
    return "\n".join(lines)


def versions(home, decky_version):
    lines = [f"Decky: {decky_version}"]
    steam = [f"{os.path.basename(path)[13:-9]} {m.group(1)}" for path in glob.glob(f"{glob.escape(home)}/.local/share/Steam/package/steam_client_*.manifest")
             if (m := re.search(r'"version"\s+"(\d+)"', system.read(path) or ""))]
    lines.append("Steam: " + (", ".join(sorted(steam)) or "not found"))
    for package in PACKAGES:
        found = system.ask("rpm", "-q", package) if system.has("rpm") else system.ask("pacman", "-Q", package) if system.has("pacman") else None
        if found:
            lines.append(found.splitlines()[0])
    return "\n".join(lines)


def plugins(folder):
    out = []
    for name in sorted(os.listdir(folder)):
        try:
            version = json.loads(system.read(os.path.join(folder, name, "package.json")) or "{}").get("version", "?")
        except (ValueError, AttributeError):
            version = "?"
        if os.path.isdir(os.path.join(folder, name)):
            out.append(f"{name} {version}")
    return ", ".join(out)


def services():
    text = system.ask("systemctl", "list-units", "--type=service", "--state=running,failed", "--plain", "--no-legend", "--no-pager")
    if text is None:
        return "(could not be read)"
    found = [line.split()[0] + (" FAILED" if "failed" in line.split()[1:4] else "") for line in text.splitlines() if line.split() and OTHERS.search(line.split()[0])]
    return ", ".join(found) or "none known"


def build(version, checks, settings, state, log_dir, plugin_dir, user, home="", decky_version="?", panel=()):
    """Every part on its own: one that fails must not take the rest with it."""
    def part(job):
        works, note = system.attempt(job)
        return note if works else f"(failed: {note})"

    shown = {k: v for k, v in settings.items() if k not in ("boot", "stock", "collections")}
    now = {k: v for k, v in state.items() if k not in settings}
    if (state.get("curve") or {}).get("now"):
        now["curve_now"] = state["curve"]["now"]
    parts = [("Versions", lambda: versions(home, decky_version)),
             ("Decky plugins", lambda: plugins(os.path.dirname(plugin_dir))),
             ("Services", services),
             ("Settings", lambda: json.dumps(shown, sort_keys=True)),
             ("Now", lambda: json.dumps(now, sort_keys=True, default=str)),
             ("Hardware", hardware),
             ("Errors in the panel", lambda: tail("\n".join(map(str, panel)), 40)),
             ("Plugin log", lambda: "\n".join(f"-- {name}\n{text}" for name, text in logs(log_dir)) or "(no logs)"),
             ("Decky log", decky),
             ("Kernel log", kernel)]
    text = part(lambda: system.report(version, checks)).rstrip()
    text += "".join(f"\n\n== {title}\n{part(job)}" for title, job in parts) + "\n"
    return clean(text, user, platform.node(), platform.node().split(".")[0])


def write(folder, text, uid, gid):
    """Into the user's own folder, so nothing in it is trusted: a link is replaced, never followed."""
    path, new = os.path.join(folder, NAME), os.path.join(folder, f".{NAME}.new")
    try:
        os.unlink(new)
    except FileNotFoundError:
        pass
    fd = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
        os.fchown(f.fileno(), uid, gid)
    os.replace(new, path)
    return path
