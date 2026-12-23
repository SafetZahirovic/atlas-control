"""Updates of this plugin, from its own releases on GitHub.

Decky's installer removes the old version before it checks the new one, and lets the plugin clean up as for an uninstall.
Here the new version is checked first and the folders are swapped, and the old version comes back if the new one does not start.
"""
import hashlib
import io
import json
import os
import pwd
import re
import shutil
import subprocess
import zipfile

REPO = "SafetZahirovic/atlas-control"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOADS = f"https://github.com/{REPO}/releases/download/"
PLUGIN = "Atlas Control"
SERVICE, UNIT = "plugin_loader.service", "atlas-control-update"
MAX_ZIP, MAX_UNPACKED, MAX_FILES = 20 * 1024 * 1024, 100 * 1024 * 1024, 500
NEEDED = ("main.py", "plugin.json", "package.json", "dist/index.js")
# $1 plugin, $2 work folder (new/ is ready, old/ is made here), $3 new version, $4 service, $5 seconds to wait
SWAP = """sleep 1
systemctl stop "$4"
rm -f "$2/started"
if mv "$1" "$2/old"; then
  if mv "$2/new" "$1"; then
    systemctl start "$4"
    i=0
    while [ "$i" -lt "$5" ]; do
      if [ "$(cat "$2/started" 2>/dev/null)" = "$3" ]; then rm -rf "$2"; exit 0; fi
      sleep 1; i=$((i+1))
    done
    systemctl stop "$4"
    mv "$1" "$2/broken"
  fi
  mv "$2/old" "$1"
fi
echo "$3" > "$2/failed"
rm -rf "$2/new" "$2/broken"
systemctl start "$4"
"""
START_SECONDS = 90


def number(version):
    """-> (0, 23, 0), or None"""
    match = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})", version or "")
    return tuple(map(int, match.groups())) if match else None


def parse(text):
    """-> {"version", "url", "sha256", "size", "notes"} of the latest release"""
    data = json.loads(text)
    tag = data["tag_name"]
    if not number(tag) or not tag.startswith("v") or data.get("draft") or data.get("prerelease"):
        raise RuntimeError("unexpected release")
    name = f"atlas-control-{tag[1:]}.zip"
    for asset in data["assets"]:
        if asset["name"] != name:
            continue
        digest = asset.get("digest") or ""
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise RuntimeError("the release has no checksum")
        if asset["browser_download_url"] != f"{DOWNLOADS}{tag}/{name}" or not 0 < asset["size"] <= MAX_ZIP:
            raise RuntimeError("unexpected download")
        news = re.search(r"### What's new\s+((?:- .*(?:\n|$))+)", (data.get("body") or "").replace("\r", ""))
        notes = [line[2:].strip()[:300] for line in news.group(1).splitlines()][:12] if news else []
        return {"version": tag[1:], "url": asset["browser_download_url"], "sha256": digest[7:], "size": asset["size"], "notes": notes}
    raise RuntimeError(f"{name} is not in the latest release")


def unpack(data, release, target):
    """Check everything about the download, and only then write it."""
    if len(data) != release["size"] or hashlib.sha256(data).hexdigest() != release["sha256"]:
        raise RuntimeError("the download is damaged")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files, total = {}, 0
        for item in z.infolist():
            parts = item.filename.rstrip("/").split("/")
            if parts[0] != PLUGIN or "\\" in item.filename or any(p in ("", ".", "..") for p in parts):
                raise RuntimeError("unexpected path in the update")
            if (item.external_attr >> 16) & 0o170000 not in (0, 0o100000, 0o040000):
                raise RuntimeError("unexpected kind of file in the update")
            total += item.file_size
            if not item.is_dir():
                files["/".join(parts[1:])] = item
        if total > MAX_UNPACKED or len(files) > MAX_FILES:
            raise RuntimeError("the update is too large")
        if any(name not in files for name in NEEDED):
            raise RuntimeError("the update is not complete")
        if json.loads(z.read(files["plugin.json"]))["name"] != PLUGIN or json.loads(z.read(files["package.json"]))["version"] != release["version"]:
            raise RuntimeError("the update is not the version it should be")
        os.mkdir(target, 0o755)
        for name, item in files.items():
            path = os.path.join(target, name)
            os.makedirs(os.path.dirname(path), 0o755, exist_ok=True)
            with open(path, "wb") as f:
                f.write(z.read(item))
            os.chmod(path, 0o644)


class Updater:
    def __init__(self, user, plugin_dir):
        self.user, self.plugin = user, plugin_dir
        # Next to Decky's folder of plugins: moving a folder is only safe within one disk, and Decky must not load it
        self.work = os.path.join(os.path.dirname(os.path.dirname(plugin_dir)), ".atlas-control-update")
        with open(os.path.join(plugin_dir, "package.json")) as f:
            self.version = json.load(f)["version"]
        self.latest, self.error, self.failed = None, None, None

    def started(self):
        """After a start that went well: tells a waiting swap, and finds out about one that went wrong."""
        try:
            with open(os.path.join(self.work, "failed")) as f:
                self.failed = f.read(40).strip()
            shutil.rmtree(self.work)
            return
        except FileNotFoundError:
            pass
        if os.path.isdir(self.work):
            with open(os.path.join(self.work, "started"), "w") as f:
                f.write(self.version)

    def curl(self, url, limit):
        """As the desktop user; nothing is written to the disk."""
        home = pwd.getpwnam(self.user).pw_dir
        done = subprocess.run(["runuser", "-u", self.user, "--", "curl", "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--max-time", "120",
                               "--max-filesize", str(limit), "-A", "atlas-control", url], capture_output=True, timeout=140, stdin=subprocess.DEVNULL, cwd="/",
                              env={"HOME": home, "USER": self.user, "LANG": "C.UTF-8", "PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"})
        if done.returncode:
            raise RuntimeError("could not reach GitHub" if done.returncode in (5, 6, 7, 28, 35) else done.stderr.decode(errors="replace").strip()[-200:] or "the download failed")
        if len(done.stdout) > limit:
            raise RuntimeError("the download is too large")
        return done.stdout

    def check(self):
        try:
            self.latest, self.error = parse(self.curl(API, 2 * 1024 * 1024).decode()), None
        except Exception as e:
            self.error = str(e) or type(e).__name__
            raise

    def status(self):
        new = self.latest if self.latest and (number(self.latest["version"]) or ()) > (number(self.version) or (9999,)) else None
        return {"version": self.version, "new": new and new["version"], "notes": new["notes"] if new else [], "error": self.error,
                "checked": self.latest is not None, "failed": self.failed}

    @staticmethod
    def run(*command):
        return subprocess.run(command, env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}, capture_output=True, text=True, timeout=20)

    def install(self):
        """Gets everything ready, then hands over to a unit of its own, because this program ends with Decky."""
        self.check()
        if not self.status()["new"]:
            raise RuntimeError("this is already the latest version")
        if os.path.islink(self.plugin) or not os.path.isdir(self.plugin):
            raise RuntimeError("the plugin is not in a normal folder")
        if self.run("systemctl", "is-active", SERVICE).stdout.strip() != "active":
            raise RuntimeError("Decky does not run as a service here. Update by hand")
        if self.run("systemctl", "is-active", UNIT).stdout.strip() in ("active", "activating"):
            raise RuntimeError("an update is already running")
        data = self.curl(self.latest["url"], MAX_ZIP)
        if os.path.islink(self.work):
            raise RuntimeError("unexpected link: " + self.work)
        if os.path.exists(os.path.join(self.work, "old")):
            raise RuntimeError("an earlier update did not finish: " + self.work)
        shutil.rmtree(self.work, ignore_errors=True)
        os.mkdir(self.work, 0o700)
        try:
            if os.stat(self.work).st_dev != os.stat(self.plugin).st_dev:
                raise RuntimeError("the plugin is on another disk. Update by hand")
            unpack(data, self.latest, os.path.join(self.work, "new"))
            done = self.run("systemd-run", "--quiet", "--collect", f"--unit={UNIT}", "sh", "-c", SWAP, "update", self.plugin, self.work,
                            self.latest["version"], SERVICE, str(START_SECONDS))
            if done.returncode:
                raise RuntimeError("could not start the update: " + done.stderr.strip()[-200:])
        except BaseException:
            shutil.rmtree(self.work, ignore_errors=True)
            raise
