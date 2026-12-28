"""Three things that disturb sleep on the Atlas 8, each with its own switch:

light    The power light stays on. See atlas_sleep_signal.py. A systemd unit does it, because it has to be the last thing
         before sleep, and has to be undone also if the plugin is gone by then.
volume   The volume buttons wake the device.
usbc     The driver ucsi_acpi gets endless events for a USB-C port it does not know ("bogus connector number in CCI: 2").
         They kept the device out of deep sleep most of the time: 34 % deep sleep with the driver, 97 % without it.
         Charging and a monitor over USB-C worked without it on the device this was tried on.

Everything is in /run or in the kernel's memory, so nothing of this is left after a restart.
"""
import functools
import os
import shutil
import subprocess

import atlas_sleep_signal as signal
import atlas_system as system

FOLDER, UNITS = "/run/atlas-quiet-sleep", "/run/systemd/system"
UNIT = "atlas-quiet-sleep.service"
WANTS = f"{UNITS}/systemd-suspend.service.wants"
VOLUME = "/sys/devices/platform/i8042/serio0/power/wakeup"
DRIVER, MODULE = "ucsi_acpi", "/sys/module/ucsi_acpi"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
NAMES = ("light", "volume", "usbc")
OFF = dict.fromkeys(NAMES, False)
TEXT = f"""[Unit]
Description=Atlas Control: power light off during sleep
Before=systemd-suspend.service
StopWhenUnneeded=yes

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/python3 -I {FOLDER}/signal.py sleep
ExecStop=/usr/bin/python3 -I {FOLDER}/signal.py wake
TimeoutSec=5
"""


def tool(*command):
    done = subprocess.run(command, env=ENV, capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise RuntimeError(f"{command[0]}: {(done.stderr or done.stdout).strip()[-200:] or 'did not work'}")


def clean(value):
    return {name: bool(value.get(name)) for name in NAMES}


known = functools.cache(signal.supported)  # reads the whole firmware table


def missing(name):
    """-> why it cannot work on this system, or None"""
    if name == "light":
        return None if known() else "this firmware is not known"
    if name == "volume":
        return None if os.path.exists(VOLUME) else "the buttons were not found"
    if any(word.startswith("module_blacklist=") and DRIVER in word.split("=", 1)[1].split(",") for word in (system.read("/proc/cmdline") or "").split()):
        return "the driver is already turned off when the Atlas starts"
    return None if system.has("modprobe") else "modprobe is missing"


def _write(path, content):
    """-> has it changed?"""
    if system.read(path) == content.strip():
        return False
    with open(path, "w") as f:
        f.write(content)
    return True


def _light(on):
    unit, link = f"{UNITS}/{UNIT}", f"{WANTS}/{UNIT}"
    if on:
        os.makedirs(FOLDER, 0o755, exist_ok=True)
        os.makedirs(WANTS, 0o755, exist_ok=True)
        changed = [_write(f"{FOLDER}/signal.py", system.read(signal.__file__) + "\n"), _write(unit, TEXT), not os.path.islink(link)]
        if changed[2]:
            os.symlink(unit, link)
        if any(changed):
            tool("systemctl", "daemon-reload")
        return
    found = [path for path in (link, unit) if os.path.lexists(path)]
    for path in found:
        os.remove(path)
    if found:
        tool("systemctl", "daemon-reload")
    shutil.rmtree(FOLDER, ignore_errors=True)


def _volume(on):
    want = "disabled" if on else "enabled"
    if system.read(VOLUME) != want:
        with open(VOLUME, "w") as f:
            f.write(want)
        system.need(system.read(VOLUME) == want, "Linux did not accept the change")


def _usbc(on):
    if os.path.isdir(MODULE) == on:
        tool("modprobe", *(("-r",) if on else ()), DRIVER)
        system.need(os.path.isdir(MODULE) != on, "Linux did not accept the change")


JOBS = {"light": _light, "volume": _volume, "usbc": _usbc}


def use(name, on):
    if on and (why := missing(name)):
        raise RuntimeError(why)
    JOBS[name](on)
