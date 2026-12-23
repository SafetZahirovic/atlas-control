"""Install, update and remove xess-xmx-linux (https://github.com/HHHHanasak1/xess-xmx-linux).

The project's own install.sh / uninstall.sh do the work. They always run as the desktop user,
never as root, although the plugin itself is root.
"""
import hashlib
import json
import os
import pwd
import re
import subprocess
import time
import zipfile

REPO = "HHHHanasak1/xess-xmx-linux"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOADS = f"https://github.com/{REPO}/releases/download/"
MARKER = ".atlas-control-version"
MAX_ZIP = 300 * 1024 * 1024
MAX_UNPACKED = 2 * 1024 * 1024 * 1024
CHECK_EVERY = 24 * 3600


def read(path, limit=4000):
    try:
        with open(path, errors="replace") as f:
            return f.read(limit)
    except OSError:
        return None


def parse_release(text):
    data = json.loads(text)
    tag = data["tag_name"]
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", tag):
        raise RuntimeError("unexpected version name")
    name = f"xess-xmx-linux-{tag}.zip"
    for asset in data["assets"]:
        if asset["name"] != name:
            continue
        digest = asset.get("digest") or ""
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise RuntimeError("the release has no checksum")
        if asset["browser_download_url"] != f"{DOWNLOADS}{tag}/{name}" or not 0 < asset["size"] <= MAX_ZIP:
            raise RuntimeError("unexpected download")
        return {"tag": tag, "url": asset["browser_download_url"], "sha256": digest[7:], "size": asset["size"]}
    raise RuntimeError(f"{name} is not in the latest release")


def check_zip(path):
    """Refuse archives that would write outside their folder."""
    with zipfile.ZipFile(path) as z:
        total = 0
        for item in z.infolist():
            parts = item.filename.replace("\\", "/").split("/")
            if item.filename.startswith(("/", "\\")) or ".." in parts:
                raise RuntimeError("unsafe path in the archive")
            if (item.external_attr >> 16) & 0o170000 == 0o120000:
                target = z.read(item).decode(errors="replace")
                if target.startswith("/") or ".." in target.split("/"):
                    raise RuntimeError("unsafe link in the archive")
            total += item.file_size
        if total > MAX_UNPACKED:
            raise RuntimeError("the archive is too large")


class Runner:
    """Runs programs as the desktop user."""

    def __init__(self, user, home, log_dir):
        self.user, self.home = user, home
        self.log = os.path.join(log_dir, "xess-xmx.log")
        self.step, self.processes = None, set()

    def as_user(self, *command, timeout=60, cwd=None, log=False):
        """Run a program as the desktop user with a clean environment."""
        uid = pwd.getpwnam(self.user).pw_uid
        if uid == 0:
            raise RuntimeError("no desktop user")
        env = {"HOME": self.home, "USER": self.user, "LOGNAME": self.user, "LANG": "C.UTF-8",
               "PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:/home/linuxbrew/.linuxbrew/bin", "XDG_RUNTIME_DIR": f"/run/user/{uid}",
               "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{uid}/bus"}
        out = open(self.log, "a") if log else subprocess.PIPE
        process = None
        try:
            if log:
                out.write(f"\n=== {time.strftime('%F %T')} {' '.join(command)}\n")
                out.flush()
            process = subprocess.Popen(["runuser", "-u", self.user, "--", *command], env=env,
                                            cwd=cwd or self.home, stdin=subprocess.DEVNULL, stdout=out,
                                            stderr=subprocess.STDOUT if log else subprocess.PIPE,
                                            text=True, start_new_session=True)
            self.processes.add(process)
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                self.kill(process)
                raise RuntimeError(f"{os.path.basename(command[0])} took too long") from None
            if process.returncode:
                detail = (stderr or "").strip()[-200:]
                raise RuntimeError(f"{os.path.basename(command[0])} failed ({process.returncode}) {detail}".strip())
            return stdout
        finally:
            self.processes.discard(process)
            if log:
                out.close()

    @staticmethod
    def kill(process):
        try:
            os.killpg(process.pid, 15)
        except OSError:
            pass

    def stop(self):
        for process in list(self.processes):
            self.kill(process)

    def has(self, program):
        try:
            self.as_user("sh", "-c", 'command -v "$1"', "sh", program)
            return True
        except RuntimeError:
            return False

    def curl(self, url, target=None):
        """Fetch text, or save to a file."""
        if target:
            self.as_user("curl", "-fsSL", "--proto", "=https", "--max-time", "900", "--max-filesize", str(MAX_ZIP),
                         "-o", target, url, timeout=920)
            return None
        return self.as_user("curl", "-fsSL", "--proto", "=https", "--max-time", "30", "-A", "atlas-control",
                            "-H", "Accept: application/vnd.github+json", url, timeout=40)


class Xess(Runner):
    def __init__(self, user, home, settings_dir, log_dir):
        super().__init__(user, home, log_dir)
        self.default = f"{home}/.local/share/xess-xmx-linux"
        self.env_file = f"{home}/.config/environment.d/50-xess-xmx.conf"
        self.state_file = os.path.join(settings_dir, "xess.json")
        self.error = None
        self.state = {"latest": None, "checked": 0, "boot": None, "announced": None}
        try:
            self.state.update(json.loads(read(self.state_file) or "{}"))
        except ValueError:
            pass

    def save(self):
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        with open(self.state_file + ".tmp", "w") as f:
            json.dump(self.state, f)
        os.replace(self.state_file + ".tmp", self.state_file)

    @staticmethod
    def boot_id():
        return (read("/proc/sys/kernel/random/boot_id") or "").strip()

    def folder(self):
        """The folder of an existing installation, wherever it is, or the default one."""
        for path in re.findall(r"(/[^:\"'\n]*?)/run/intel_icd\.json", read(self.env_file, 20000) or ""):
            if os.path.isfile(f"{path}/install.sh"):
                return path
        return self.default

    def status(self):
        installed = os.path.exists(self.env_file)
        version = (read(f"{self.folder()}/{MARKER}") or "").strip() if installed else ""
        latest = (self.state["latest"] or {}).get("tag")
        driver = read(f"{self.home}/.cache/xess-xmx/driver-status", 300)
        return {"installed": installed, "version": version or None, "latest": latest,
                "update": bool(installed and latest and latest != version), "checked": self.state["checked"],
                "step": self.step, "error": self.error, "driver": driver.strip() if driver and installed else None,
                "reboot": bool(self.state["boot"]) and self.state["boot"] == self.boot_id()}

    def check(self):
        text = self.curl(API)
        self.state.update(latest=parse_release(text), checked=int(time.time()))
        self.save()

    def due(self):
        return time.time() - self.state["checked"] > CHECK_EVERY

    def install(self):
        self.step = "Checking the latest version"
        self.check()
        release, target = self.state["latest"], self.folder()
        work = self.as_user("mktemp", "-d", f"{self.home}/.cache/atlas-control.XXXXXX").strip()
        if not work.startswith(f"{self.home}/.cache/atlas-control."):
            raise RuntimeError("no temporary folder")
        try:
            self.step = f"Downloading {release['tag']}"
            self.curl(release["url"], f"{work}/p.zip")
            with open(f"{work}/p.zip", "rb") as f:
                actual = hashlib.file_digest(f, "sha256").hexdigest()
            if actual != release["sha256"]:
                raise RuntimeError("the download is damaged (wrong checksum)")
            check_zip(f"{work}/p.zip")
            self.step = "Unpacking"
            self.as_user("mkdir", f"{work}/x")
            if self.has("unzip"):
                self.as_user("unzip", "-q", f"{work}/p.zip", "-d", f"{work}/x", timeout=120)
            else:  # part of every Arch system
                self.as_user("bsdtar", "-xf", f"{work}/p.zip", "-C", f"{work}/x", timeout=120)
            found = [d for d, _, files in os.walk(f"{work}/x") if "install.sh" in files and "uninstall.sh" in files]
            if not found:
                raise RuntimeError("install.sh is not in the archive")
            source = min(found, key=len)
            self.as_user("mkdir", "-p", target)
            # New files, not overwritten ones: the running session may have the old driver loaded.
            self.as_user("cp", "-a", "--remove-destination", f"{source}/.", f"{target}/", timeout=120)
            self.step = "Installing (first time downloads about 260 MB)"
            self.as_user("bash", f"{target}/install.sh", timeout=2400, cwd=target, log=True)
            if not os.path.exists(self.env_file):
                raise RuntimeError("install.sh finished without setting up the driver")
            self.as_user("sh", "-c", 'printf %s "$1" > "$2"', "sh", release["tag"], f"{target}/{MARKER}")
            self.state["boot"] = self.boot_id()
            self.save()
        finally:
            self.as_user("rm", "-rf", work)

    def uninstall(self):
        self.step = "Removing"
        folder = self.folder()
        if not os.path.isfile(f"{folder}/uninstall.sh"):
            raise RuntimeError("uninstall.sh not found")
        # The folder stays: this session still uses the driver until the restart.
        self.as_user("bash", f"{folder}/uninstall.sh", timeout=600, cwd=folder, log=True)
        if os.path.exists(self.env_file):
            raise RuntimeError("uninstall.sh did not finish")
        self.state["boot"] = self.boot_id()
        self.save()

    def run(self, action):
        """Run check, install or uninstall and keep the outcome for the panel."""
        self.error = None
        try:
            {"check": self.check, "install": self.install, "uninstall": self.uninstall}[action]()
        except Exception as e:
            self.error = str(e)
        finally:
            self.step = None
