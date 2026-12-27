"""Your own fan curve: temperature -> fan speed, through a small kernel driver (atlas_fan.c).

Linux has no driver for the fans of the Atlas 8, so this one is built for the running kernel at every start of the curve.
SteamOS has nothing to build it with, so drivers for its kernels come with the plugin (steamos/build.sh).
Whatever happens to this program, the driver gives the fans back to the firmware after 10 seconds without a new speed.
"""
import asyncio
import glob
import os
import platform
import re
import shutil
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MODULES, HWMON, SELINUX, LOADED = "/lib/modules", "/sys/class/hwmon", "/sys/fs/selinux/enforce", "/sys/module/atlas_fan"
LOCKDOWN, SIGNED = "/sys/kernel/security/lockdown", "/sys/module/module/parameters/sig_enforce"
READY = f"{HERE}/steamos"
RUN = "/run/aw/fan"  # only root can write here, and it is empty after a restart
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}

TEMPS = (10, 20, 30, 40, 50, 60, 70, 80, 90)
LEAST = (15, 15, 15, 15, 15, 15, 25, 30, 80)  # percent; at 10 one fan kept speeding up and down. Above 90 it goes on to full speed at 95, whatever was chosen
DEFAULT = [30, 30, 30, 30, 35, 45, 60, 75, 100]
OLD_TEMPS = {4: (50, 65, 80, 90), 7: (40, 50, 60, 70, 80, 85, 90)}  # until 0.41, and a test version of 0.42
FULL, HOT, COOL = 95, 90, 55
FEED = 3  # seconds; the driver lets go after 10 without a new speed
SETTLED = 60  # seconds without trouble until a start counts as good
RETRY, TRIES = 30, 3
STUCK = 400  # RPM
ALONE = (50, 50, 50, 50, 50, 70, 85, 100, 100)  # percent, the least while only one of the fans turns
TURNING = 12  # readings in a row, one minute, until a fan that stood still counts as well again
RPM = 56  # for each percent, measured at 40, 60 and 80 %


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def clean(points):
    """-> the speeds at TEMPS: whole percent, never below the least, never falling"""
    if isinstance(points, (list, tuple)) and len(points) in OLD_TEMPS:
        points = [round(speed([int(p) for p in points], t, OLD_TEMPS[len(points)])) for t in TEMPS]
    if not isinstance(points, (list, tuple)) or len(points) != len(TEMPS):
        raise ValueError(f"a curve has {len(TEMPS)} points")
    out, before = [], 0
    for value, least in zip(points, LEAST):
        before = min(100, max(int(value), least, before))
        out.append(before)
    return out


def speed(points, temp, temps=TEMPS):
    line = list(zip(temps, points)) + [(FULL, 100)]
    if temp <= line[0][0]:
        return line[0][1]
    for (t0, p0), (t1, p1) in zip(line, line[1:]):
        if temp <= t1:
            return p0 + (p1 - p0) * (temp - t0) / (t1 - t0)
    return 100


class Smooth:
    """Follows heat within seconds, hardly notices short peaks, and slows down gently.

    From HOT on it stops being gentle after three readings in a row, and from FULL on at once.
    Once the processor stays below COOL, it slows down sooner: loud fans on a cool device only annoy.
    """

    def __init__(self):
        self.temp = self.percent = None
        self.hot, self.cool, self.brief, self.slowing = 0, 0, False, False

    def next(self, points, temp, seconds):
        seconds = min(max(seconds, 0), 5)
        self.hot = self.hot + 1 if temp >= HOT else 0
        self.cool = self.cool + 1 if temp <= COOL else 0
        cooled = self.cool >= 3
        lasting = self.hot >= 3
        if self.temp is None:
            self.temp = temp
        elif lasting:
            self.temp = max(self.temp, temp)
        else:
            self.temp += (temp - self.temp) * min(1, seconds / (4 if temp > self.temp else 6 if cooled else 12))
        wanted = speed(points, self.temp)
        if (lasting or temp >= FULL) and speed(points, temp) >= (self.percent or 0):
            self.brief = not lasting and (self.brief or self.percent != 100)
            self.percent = speed(points, temp)
        elif self.percent is None:
            self.percent = wanted
        elif wanted > self.percent + 1:
            self.percent = min(wanted, self.percent + 10 * seconds)
        elif wanted < self.percent - 3:
            # After one short peak there is no heat to carry away, so it need not be loud for long.
            self.percent = max(wanted, self.percent - (10 if self.brief else 5 if cooled else 2) * seconds)
        else:
            self.brief = False
        if lasting:
            self.brief = False
        self.slowing = self.percent > speed(points, temp) + 5
        return round(self.percent)


# ---- the driver -------------------------------------------------------------
def ready():
    """-> the driver that came with the plugin for exactly this kernel, or None"""
    path = f"{READY}/{platform.release()}.ko"
    return path if os.path.isfile(path) else None


def missing():
    """-> why the driver cannot work on this system, or None"""
    kernel = f"{MODULES}/{platform.release()}/build"
    if "[none]" not in (read(LOCKDOWN) or "[none]") or read(SIGNED) in ("Y", "1"):
        return "Secure Boot is on, so Linux only accepts signed drivers"
    if ready():
        return next((f"This system has no {p}" for p in ("insmod", "rmmod") if not shutil.which(p, path=ENV["PATH"])), None)
    if "-neptune-" in platform.release():
        return f"Atlas Control has no fan driver for this SteamOS kernel yet ({platform.release()})"
    if not os.path.exists(f"{kernel}/Makefile"):
        return "This system has no files to build a driver for its kernel"
    if "CONFIG_CC_IS_GCC=y" not in (read(f"{kernel}/include/config/auto.conf") or ""):
        return "This kernel was built with another compiler than gcc"
    for program in ("gcc", "make", "insmod", "rmmod"):
        if not shutil.which(program, path=ENV["PATH"]):
            return f"This system has no {program}"
    return None


def tool(*command, seconds=20):
    return subprocess.run(command, env=ENV, capture_output=True, text=True, timeout=seconds, stdin=subprocess.DEVNULL)


def build():
    """-> the driver for the running kernel, built here unless it came with the plugin"""
    shutil.rmtree(RUN, ignore_errors=True)
    os.makedirs(RUN, mode=0o700)
    if ready():
        shutil.copyfile(ready(), f"{RUN}/atlas_fan.ko")
        return f"{RUN}/atlas_fan.ko"
    shutil.copyfile(f"{HERE}/atlas_fan.c", f"{RUN}/atlas_fan.c")
    with open(f"{RUN}/Makefile", "w") as f:
        f.write("obj-m := atlas_fan.o\n")
    done = tool("make", "-C", f"{MODULES}/{platform.release()}/build", f"M={RUN}", "modules", seconds=90)
    path = f"{RUN}/atlas_fan.ko"
    if done.returncode or not os.path.exists(path):
        lines = [line for line in (done.stderr + done.stdout).splitlines() if re.search("error", line, re.I)]
        raise RuntimeError(f"the driver could not be built: {(lines or ['no reason given'])[0][:160]}")
    if os.path.exists(SELINUX):
        # The label every installed driver has; SELinux lets a service load nothing else.
        os.setxattr(path, "security.selinux", b"system_u:object_r:modules_object_t:s0\0")
    return path


def find():
    for folder in glob.glob(f"{HWMON}/*"):
        if read(f"{folder}/name") == "atlas_fan":
            return folder
    return None


def unload():
    """Also gives the fans back to the firmware."""
    if os.path.exists(LOADED):
        done = tool("rmmod", "atlas_fan")
        if done.returncode:
            raise RuntimeError(f"the driver could not be removed: {done.stderr.strip()[:160]}")


def load():
    """-> the folder with the fan files"""
    unload()  # left by a crash, or from an older version
    done = tool("insmod", build())
    if done.returncode:
        raise RuntimeError(f"the driver was not accepted: {done.stderr.strip()[:160]}")
    for _ in range(20):
        if folder := find():
            return folder
        time.sleep(0.1)
    unload()
    raise RuntimeError("the fans did not answer the driver")


def _put(path, value):
    with open(path, "w") as f:
        f.write(str(value))


def steer(folder, percent):
    """Both fans at this speed. Takes them first if they are automatic: at the start, and after sleep."""
    for fan in (1, 2):
        _put(f"{folder}/pwm{fan}", round(percent * 2.55))
        if read(f"{folder}/pwm{fan}_enable") != "1":
            _put(f"{folder}/pwm{fan}_enable", 1)
    if any(read(f"{folder}/pwm{fan}_enable") != "1" for fan in (1, 2)):
        raise RuntimeError("the fans did not follow")


class Curve:
    """wanted() -> the points, or None; temp() -> degrees; rpm() -> speeds of both fans (async); give_up() is called when
    the curve should not be tried again until it is chosen again."""

    def __init__(self, folder, wanted, temp, rpm, give_up, log):
        self.mark = os.path.join(folder, "curve-starting")
        self.wanted, self.temp, self.rpm, self.give_up, self.log = wanted, temp, rpm, give_up, log
        self.lock, self.task, self.closed = asyncio.Lock(), None, False
        self.again()

    def again(self):
        """Forget earlier trouble."""
        self.folder, self.problem, self.failed, self.retry = getattr(self, "folder", None), None, 0, 0
        self.now, self.still = getattr(self, "now", None), getattr(self, "still", None)

    def start(self):
        if read(self.mark) is not None:
            os.remove(self.mark)
            self.give_up()
            self.problem = "The Atlas stopped while the fan driver was new, so the curve is off. Choose it again to try once more."
            self.log("the last start of the fan driver did not end well, so it is not loaded again")
        self.task = asyncio.create_task(self._run())

    async def stop(self):
        self.closed = True
        async with self.lock:  # lets a change that is under way finish
            if self.task:
                self.task.cancel()
            await self._leave()

    async def follow(self):
        """Give the fans back at once if the curve is not wanted any more."""
        async with self.lock:
            if self.folder and not self.wanted():
                await self._leave()

    async def _leave(self):
        self.now = self.still = None
        try:
            if self.folder or os.path.exists(LOADED):
                await asyncio.to_thread(unload)
                self.log("fans are automatic again")
            self.folder = None
        except Exception as e:
            self.log(str(e))
            self.folder = None  # the driver lets go by itself after 10 seconds
        self._unmark()

    def settle(self):
        """The device goes to sleep or switches off on purpose, so the next start must not take it for a crash."""
        self._unmark()

    def _unmark(self):
        try:
            os.remove(self.mark)
        except FileNotFoundError:
            pass

    def _load(self):
        """The mark is on the disk before the driver is in the kernel. If that stops the device, the next start sees it."""
        if why := missing():
            raise RuntimeError(why)
        with open(self.mark, "w") as f:
            f.write("The fan driver was being tried\n")
            f.flush()
            os.fsync(f.fileno())
        fd = os.open(os.path.dirname(self.mark), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return load()

    async def _run(self):
        while not self.closed:
            async with self.lock:
                if self.closed:
                    return
                try:
                    await self._step()
                except Exception as e:
                    self.failed += 1
                    self.problem, self.retry = str(e), time.monotonic() + RETRY
                    self.log(f"curve: {e}")
                    await self._leave()
                    if self.failed >= TRIES:
                        self.give_up()
            await asyncio.sleep(1)

    async def _step(self):
        points, now = self.wanted(), time.monotonic()
        if not points:
            if self.folder:
                await self._leave()
            return
        if not self.folder:
            if now < self.retry:
                return
            self.folder = await asyncio.to_thread(self._load)
            self.smooth, self.began, self.last, self.sent, self.slow, self.blind = Smooth(), now, now, (None, 0), [0, 0], 0
            self.well = self.fast = 0
            self.look = now + 10
            self.log("the fan driver is loaded")
        temp = self.temp()
        if temp is None:
            self.blind += 1
            if self.blind >= 3:
                raise RuntimeError("the temperature cannot be read")
            return
        self.blind = 0
        if self.still:  # the other fan has to carry the heat of both
            points = [max(pair) for pair in zip(points, ALONE)]
        percent = self.smooth.next(points, temp, now - self.last)
        self.last = now
        if percent != self.sent[0] or now - self.sent[1] >= FEED:
            await asyncio.to_thread(steer, self.folder, percent)
            self.sent = percent, now
        self.now = {"temp": temp, "percent": percent, "slowing": self.smooth.slowing}
        if now >= self.look:
            self.look = now + 5
            self._watch(await self.rpm())
        if now - self.began > SETTLED:
            self._unmark()
            self.failed, self.problem = 0, None

    def _compare(self, speeds):
        """Fans much faster than asked for do not listen to the driver. Only for the report, once each time."""
        percent = self.now["percent"]
        wrong = any(s is not None and s > percent * RPM * 1.4 + 400 for s in speeds)
        self.fast = self.fast + 1 if wrong and not self.now["slowing"] else 0
        if self.fast == 3:
            self.log(f"curve: asked for {percent} % at {self.now['temp']} degrees, but the fans turn at {speeds}")

    def _watch(self, speeds):
        """One fan that stands still: go on with the other one. Automatic would only slow that one down."""
        self._compare(speeds)
        self.slow = [n + 1 if s is not None and s < STUCK else 0 for n, s in zip(self.slow, speeds)]
        stopped = [i for i, n in enumerate(self.slow) if n >= 3]
        if stopped and not any(s is not None and s >= STUCK for s in speeds):
            self.failed = TRIES
            raise RuntimeError("the fans stood still although they should turn. The curve is off")
        if stopped:
            self.well = 0
            if self.still != stopped[0] + 1:
                self.still = stopped[0] + 1
                self.log(f"curve: fan {self.still} stands still although it should turn ({speeds}). The other one runs faster")
        elif self.still:
            speed_now = speeds[self.still - 1]
            self.well = self.well + 1 if speed_now is not None and speed_now >= STUCK else 0
            if self.well >= TURNING:
                self.log(f"curve: fan {self.still} turns again")
                self.still = None
