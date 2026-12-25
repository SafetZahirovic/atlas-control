"""Sleep first, and after some hours save the memory to the SSD and switch off. Tried on Bazzite 45 with systemd 262.

systemd does the work: "suspend-then-hibernate" instead of "suspend", or "hibernate" for no sleep at all. It needs a swap file as big as the memory, and three
things from here:
- The startup files of Bazzite call the system by another name than the running system (no IMAGE_ID). systemd then refuses
  to load the memory. So it is given their name while it saves.
- SELinux labels, or systemd may not look at the file.
- Only when it is safe: with another version of the system next in line, the memory would be lost.
All settings are in /run, so nothing of this is left after a restart but the file.
"""
import asyncio
import glob
import json
import math
import os
import platform
import shutil
import subprocess

import atlas_sleep as sleep
import atlas_system as system

PLACE = "/var/atlas-swap"
FILE = f"{PLACE}/memory"
RUN = "/run/atlas-hibernate"
UNITS = "/run/systemd/system"
CONFIG = "/run/systemd/sleep.conf.d"
MODULES, SELINUX, DRM = "/usr/lib/modules", "/sys/fs/selinux/enforce", "/sys/class/drm"
LOGIN = ("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager")
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
AT_ONCE = -1  # no sleep first
CHOICES = (0, AT_ONCE, 30, 60, 120, 240, 480)  # minutes
SPARE = 20  # GB that must stay free
PLACE_OF_IMAGE, OFFSET = "/sys/power/resume", "/sys/power/resume_offset"
RESUME = "usr/lib/systemd/systemd-hibernate-resume"


def tool(*command, seconds=60):
    done = subprocess.run(command, env=ENV, capture_output=True, text=True, timeout=seconds, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise RuntimeError(f"{command[0]}: {(done.stderr or done.stdout).strip()[-200:] or 'did not work'}")
    return done.stdout.strip()


def put(path, content):
    """-> has it changed?"""
    if system.read(path) == content.strip():
        return False
    with open(path, "w") as f:
        f.write(content)
    return True


def label(path, kind):
    if os.path.exists(SELINUX):
        os.setxattr(path, "security.selinux", f"system_u:object_r:{kind}:s0\0".encode())


def size():
    """-> GB: all of the memory fits"""
    line = next(line for line in (system.read("/proc/meminfo") or "").splitlines() if line.startswith("MemTotal:"))
    return math.ceil(int(line.split()[1]) / 2**20)


def missing():
    """-> why it cannot work on this system, or None"""
    if system.name()[0] != "bazzite":
        return "only on Bazzite for now"
    if "disk" not in (system.read("/sys/power/state") or "").split():
        return "this kernel can't do it"
    if "[none]" not in (system.read("/sys/kernel/security/lockdown") or "[none]"):
        return "Secure Boot is on, and then Linux doesn't allow it"
    kinds = {line.split()[1]: line.split()[2] for line in (system.read("/proc/mounts") or "").splitlines() if line.count(" ") > 2}
    if kinds.get("/var") != "btrfs":
        return "only for a system on btrfs"
    for program in ("btrfs", "ostree", "lsinitrd", "swapon", "systemctl", "busctl"):
        if not system.has(program):
            return f"{program} is missing"
    if not os.path.exists(FILE) and shutil.disk_usage("/var").free < (size() + SPARE) * 2**30:
        return f"it needs {size() + SPARE} GB of free space"
    return None


def in_use():
    return any(line.split()[0] == FILE for line in (system.read("/proc/swaps") or "").splitlines()[1:])


def fields(content):
    return {k: v.strip("\"'") for k, _, v in (line.partition("=") for line in content.splitlines()) if k in ("ID", "IMAGE_ID")}


def start_name():
    """-> how the startup files call the system. Reading them takes seconds, so it is done once for each start."""
    known = f"{RUN}/names-{platform.release()}"
    try:
        return json.loads(system.read(known) or "")
    except ValueError:
        pass
    image = f"{MODULES}/{platform.release()}/initramfs.img"
    if RESUME not in tool("lsinitrd", image):
        raise RuntimeError("the startup files of this system can't load the memory again")
    for inside in ("usr/lib/initrd-release", "etc/initrd-release", "usr/lib/os-release", "etc/os-release"):
        try:
            names = fields(tool("lsinitrd", "-f", inside, image))
        except RuntimeError:
            continue
        if names.get("ID"):
            put(known, json.dumps(names))
            return names
    raise RuntimeError("the name in the startup files could not be read")


def disk():
    """-> the number of the disk partition that holds /var, as in /sys/power/resume"""
    source = [line.split()[0] for line in (system.read("/proc/mounts") or "").splitlines() if line.split()[1:2] == ["/var"]][-1]
    number = os.stat(source).st_rdev
    return f"{os.major(number)}:{os.minor(number)}"


def point():
    """After one hibernation, Linux keeps the place of the file until the next restart. A file that was made again since then
    is somewhere else, and systemd refuses. The startup gets the right place from systemd each time, so only this is corrected."""
    if system.read(PLACE_OF_IMAGE) in (None, "", "0:0"):
        return
    offset = tool("btrfs", "inspect-internal", "map-swapfile", "-r", FILE)
    if not offset.isdigit() or int(offset) == 0:
        raise RuntimeError("the place of the file could not be read")
    same = system.read(PLACE_OF_IMAGE) == disk()
    if same and system.read(OFFSET) == offset:
        return
    if not same or any(word.startswith("resume") for word in (system.read("/proc/cmdline") or "").split()):
        raise RuntimeError("this system already has another place for hibernation")
    with open(OFFSET, "w") as f:
        f.write(offset)
    if system.read(OFFSET) != offset:
        raise RuntimeError("Linux did not take the new place of the file. Restart first")


def make():
    """The file, and all that systemd needs to know. Also after every start of the device."""
    os.makedirs(RUN, exist_ok=True)
    names = start_name()  # first: without it the file would be of no use
    if names["ID"] != fields(system.read("/etc/os-release") or "").get("ID"):
        raise RuntimeError("the startup files belong to another system")
    if not os.path.exists(FILE):
        if os.path.exists(PLACE):
            if os.listdir(PLACE):
                raise RuntimeError(f"{PLACE} already holds something else")
        else:
            tool("btrfs", "subvolume", "create", PLACE)  # apart, so it does not get into snapshots
        os.chmod(PLACE, 0o700)
        try:
            tool("btrfs", "filesystem", "mkswapfile", "--size", f"{size()}g", FILE, seconds=300)
        except Exception:
            if os.path.exists(FILE):
                os.remove(FILE)
            raise
    label(PLACE, "var_t")
    label(FILE, "swapfile_t")
    if not in_use():
        tool("swapon", "--priority", "1", FILE)  # after the compressed swap in memory
    point()
    put(f"{RUN}/os-release", "".join(f'{k}="{v}"\n' for k, v in names.items()))
    label(f"{RUN}/os-release", "etc_t")


def remove():
    disarm()
    if in_use():
        tool("swapoff", FILE, seconds=120)
    if os.path.exists(FILE):
        os.remove(FILE)
    if os.path.isdir(PLACE) and not os.listdir(PLACE):
        tool("btrfs", "subvolume", "delete", PLACE)
    shutil.rmtree(RUN, ignore_errors=True)


def unsafe(minutes):
    """-> why the memory should not be saved now, or None"""
    if not in_use():
        return "the file for the memory is not in use"
    lines = [line for line in tool("ostree", "admin", "status", seconds=3).splitlines() if not line.strip().startswith("origin") and "(staged)" not in line]
    if not lines or not lines[0].startswith("*"):
        return "another version of Bazzite starts next. Restart first"
    if any(system.read(p) == "connected" for p in glob.glob(f"{DRM}/card*-DP-*/status")):
        return "a TV or monitor is connected"
    for _ in range(2):
        said = tool("busctl", "call", *LOGIN, "CanHibernate" if minutes == AT_ONCE else "CanSuspendThenHibernate", seconds=3)
        if '"yes"' in said:
            return None
    return "the system does not allow it"


def _dropins():
    return f"{UNITS}/systemd-suspend.service.d/atlas-hibernate.conf", f"{UNITS}/systemd-hibernate.service.d/atlas-hibernate.conf"


def arm(minutes):
    """Normal sleep now goes on to hibernation after so many minutes, except with the charger connected. AT_ONCE: it is
    hibernation from the start, also with the charger."""
    for path in _dropins():
        os.makedirs(os.path.dirname(path), exist_ok=True)
    os.makedirs(CONFIG, exist_ok=True)
    label(CONFIG, "etc_t")
    after = "" if minutes == AT_ONCE else f"HibernateDelaySec={minutes}min\nSuspendEstimationSec={minutes}min\n"
    put(f"{CONFIG}/atlas-hibernate.conf", f"[Sleep]\n{after}HibernateOnACPower=no\n")
    label(f"{CONFIG}/atlas-hibernate.conf", "etc_t")
    name = f"Environment=SYSTEMD_OS_RELEASE={RUN}/os-release\n"
    suspend, hibernate = _dropins()
    way = "hibernate" if minutes == AT_ONCE else "suspend-then-hibernate"
    # A list, so that both are written
    if any([put(suspend, f"[Service]\n{name}ExecStart=\nExecStart=/usr/lib/systemd/systemd-sleep {way}\n"), put(hibernate, f"[Service]\n{name}")]):
        tool("systemctl", "daemon-reload", seconds=4)


def disarm():
    """Sleep is only sleep again."""
    found = [p for p in (*_dropins(), f"{CONFIG}/atlas-hibernate.conf") if os.path.exists(p)]
    for path in found:
        os.remove(path)
    for folder in {os.path.dirname(p) for p in found}:
        if not os.listdir(folder):
            os.rmdir(folder)
    if found:
        tool("systemctl", "daemon-reload", seconds=4)


class Hibernate(sleep.Watch):
    """minutes() -> the choice, 0 for off; settle(): called before sleep, for marks that would look like a crash"""
    why, patience = "Decide if this sleep may go on to hibernation", 4.5

    def __init__(self, minutes, settle, log):
        super().__init__(log)
        self.minutes, self.settle = minutes, settle
        self.lock, self.busy, self.problem, self.unfit, self.ready = asyncio.Lock(), False, None, None, False
        self.direct = self.plain = False  # this sleep is hibernation from the start; the next one is only sleep
        self.failed = None

    def _decide(self):
        """Unsure means: only sleep."""
        minutes, why = self.minutes(), None
        if self.plain:
            why = "hibernation did not work just now"
        elif minutes and self.ready:
            try:
                why = unsafe(minutes)
            except Exception as e:
                why = str(e)
            if not why:
                arm(minutes)
        if not minutes or not self.ready or why:
            disarm()
        if why != self.unfit and why:
            self.log(f"only sleep: {why}")
        self.unfit = why

    def _rescue(self):
        """The memory could not be saved, and the device would stay awake in a bag. So it goes to sleep the normal way, once."""
        self.direct = False
        if tool("systemctl", "show", "-P", "Result", "systemd-suspend.service", seconds=4) == "success":
            self.failed = None
            return
        self.failed = "The last time it did not work, so the Atlas went to sleep instead."
        self.log("hibernation did not work, so it sleeps instead")
        self.plain = True
        try:
            self._decide()
            tool("systemctl", "suspend", "--no-block", seconds=4)
        except Exception:
            self.plain = False
            raise

    async def before(self):
        self.settle()
        if self.lock.locked():
            return  # the file is being made
        await asyncio.to_thread(self._decide)
        self.direct = self.minutes() == AT_ONCE and self.ready and not self.unfit

    async def after(self):
        if self.direct:
            await asyncio.to_thread(self._rescue)
            if self.plain:
                return  # about to sleep
        self.plain = False
        if self.minutes() and self.ready and not self.lock.locked():
            await asyncio.to_thread(self._decide)

    async def follow(self):
        """Makes everything ready, or takes it away. Making the file can take a minute."""
        async with self.lock:
            self.busy, self.problem = True, None
            try:
                if self.minutes():
                    system.need(not missing(), missing())
                    await asyncio.to_thread(make)
                    self.ready = True
                    await self.start()
                else:
                    self.ready = False
                    await self.stop()
                    await asyncio.to_thread(remove)
                await asyncio.to_thread(self._decide)
            except Exception as e:
                self.ready, self.problem = False, str(e) or type(e).__name__
                self.log(self.problem)
                try:
                    await asyncio.to_thread(disarm)
                except Exception as e2:
                    self.log(str(e2))
            finally:
                self.busy = False

    async def now(self):
        """Hibernate at once"""
        system.need(self.ready and not self.lock.locked(), self.problem or "it is not ready yet")
        await asyncio.to_thread(self._decide)
        system.need(not self.unfit, self.unfit)
        await asyncio.to_thread(tool, "systemctl", "hibernate", "--no-block")

    async def leave(self):
        """Without the plugin nobody checks if it is safe. The file stays."""
        await self.stop()
        await asyncio.to_thread(disarm)
