"""Variable refresh rate from 28 Hz instead of 48 Hz on the Atlas 8's own screen.

The panel's description (EDID) says 48-120 Hz. 28 Hz was tested by Atlas8Tweaks / WSGM on this exact panel; below that it
flickers. Linux reads the description once, when the graphics driver starts, so an edited copy is given to it with kernel
options. Bazzite starts that driver from the startup image, where /etc is not there yet, so it is held back until the
normal system runs. That avoids changing the image, which would get in the way of Bazzite's updates.
"""
import glob
import hashlib
import os
import re
import subprocess

PANEL = "f05b01b33b82b9597ae7bb15f5ef43caedb9194bf4a81b3008d34e8dbac6ecce"
FLOORS = (95, 142, 154, 174, 180)  # every place where the lowest refresh rate is written
STOCK, WIDE = 48, 28
ROOT = ""
FILE = "/etc/firmware/edid/atlas-28hz.bin"
SERVICE = "/etc/systemd/system/atlas-graphics.service"
OPTIONS = ("rd.driver.blacklist=xe", "firmware_class.path=/etc/firmware", "drm.edid_firmware=eDP-1:edid/atlas-28hz.bin")
# Loading a driver by its name works even if the early block should still apply.
UNIT = f"""# Written by Atlas Control for the wider VRR range.
[Unit]
Description=Start the graphics driver after the startup image
DefaultDependencies=no
ConditionKernelCommandLine={OPTIONS[0]}
After=systemd-modules-load.service
Before=sysinit.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=modprobe xe

[Install]
WantedBy=sysinit.target
"""


def with_floor(edid, hertz):
    out = bytearray(edid)
    for at in FLOORS:
        out[at] = hertz
    out[254] = -sum(out[129:254]) & 0xFF  # DisplayID section
    for block in (0, 128):
        out[block + 127] = -sum(out[block:block + 127]) & 0xFF
    return bytes(out)


def _read(path, mode="r"):
    try:
        with open(ROOT + path, mode) as f:
            return f.read()
    except OSError:
        return None


def _run(*args, limit=600):
    # A clean environment: Decky's bundled libraries break system programs otherwise.
    done = subprocess.run(args, env={"PATH": "/usr/bin:/bin:/usr/sbin", "LC_ALL": "C.UTF-8"}, capture_output=True, text=True, timeout=limit)
    if done.returncode:
        raise RuntimeError((done.stderr.strip() or f"{args[0]} failed").splitlines()[-1][:200])
    return done.stdout


def _write(path, data):
    os.makedirs(os.path.dirname(ROOT + path), exist_ok=True)
    with open(ROOT + path + ".new", "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(ROOT + path + ".new", 0o644)
    os.replace(ROOT + path + ".new", ROOT + path)


def panel():
    """The factory description if this is the tested panel, also while the edited copy is in use; otherwise None."""
    for path in glob.glob(f"{ROOT}/sys/class/drm/card*-eDP-1/edid"):
        edid = _read(path[len(ROOT):], "rb") or b""
        if len(edid) == 256 and hashlib.sha256(stock := with_floor(edid, STOCK)).hexdigest() == PANEL:
            return stock
    return None


def possible():
    """Only on systems that keep startup options the way Bazzite does. Others need their own, tested way."""
    return os.path.exists(f"{ROOT}/run/ostree-booted") and any(os.access(f"{ROOT}{p}/rpm-ostree", os.X_OK) for p in ("/usr/bin", "/bin"))


def running():
    """Did the system start with our options?"""
    return OPTIONS[2] in (_read("/proc/cmdline") or "").split()


def current():
    """-> (lowest, highest) rate the graphics driver uses now, or None"""
    for path in sorted(glob.glob(f"{ROOT}/sys/kernel/debug/dri/*/eDP-1/vrr_range")):
        found = re.findall(r"(?:Min|Max):\s*(\d+)", _read(path[len(ROOT):]) or "")
        if len(found) == 2:
            return int(found[0]), int(found[1])
    return None


def _next_options():
    """Kernel options of the next start."""
    return _run("rpm-ostree", "kargs", limit=60).split()


def chosen():
    return set(OPTIONS) <= set(_next_options())


def turn_on():
    if not possible():
        raise RuntimeError("this only works on Bazzite for now")
    stock = panel()
    if not stock:
        raise RuntimeError("this is not the screen it was tested on")
    options = _next_options()
    for ours in OPTIONS:
        name = ours.split("=", 1)[0] + "="
        if any(o.startswith(name) and o not in OPTIONS for o in options):
            raise RuntimeError(f"your system already uses {name[:-1]}, so nothing was changed")
    _write(FILE, with_floor(stock, WIDE))
    _write(SERVICE, UNIT.encode())
    _run("systemctl", "daemon-reload", limit=60)
    _run("systemctl", "enable", os.path.basename(SERVICE), limit=60)
    if with_floor(_read(FILE, "rb"), STOCK) != stock:
        raise RuntimeError("the edited screen description was not saved")
    _run("rpm-ostree", "kargs", *(f"--append-if-missing={o}" for o in OPTIONS))
    if not chosen():
        raise RuntimeError("the system did not keep the startup options")


def turn_off():
    """The files stay until the system has started without the options, because the running one may be started again."""
    if possible() and set(OPTIONS) & set(_next_options()):
        _run("rpm-ostree", "kargs", *(f"--delete-if-present={o}" for o in OPTIONS))


def tidy():
    if running() or not (os.path.exists(ROOT + SERVICE) or os.path.exists(ROOT + FILE)) or set(OPTIONS) & set(_next_options()):
        return
    if os.path.exists(ROOT + SERVICE):
        _run("systemctl", "disable", os.path.basename(SERVICE), limit=60)
    for path in (SERVICE, FILE):
        if os.path.exists(ROOT + path):
            os.remove(ROOT + path)
