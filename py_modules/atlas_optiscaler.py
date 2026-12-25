"""Download OptiScaler (https://github.com/optiscaler/OptiScaler) and hand it to optiscaler_tool.py."""
import base64
import hashlib
import json
import os
import re
import zlib

from atlas_xess import MAX_ZIP, Runner

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "optiscaler_tool.py")
HELPER = os.path.join(HERE, "atlas-live.asi")
# One fixed version: the FSR model positions (FSR_INDEX in optiscaler_tool.py) and the helper for running
# games (live/) only fit this one.
RELEASE = {"tag": "v0.9.5", "sha256": "77e3ed76bed04e1fb32bacb5a72799ff172f3da22ed5231c0cf3e84fe6761662",
           "url": "https://github.com/optiscaler/OptiScaler/releases/download/v0.9.5/Optiscaler_0.9.5-final.20261116.7z"}
# Only when somebody asks for it: the newest build of the next version, which changes almost every day.
NIGHTLY = "optiscaler/OptiScaler-nightly"
NIGHTLY_API = f"https://api.github.com/repos/{NIGHTLY}/releases?per_page=10"
NIGHTLY_TAG = re.compile(r"nightly-\d{8}")
PATCHER = {"tag": "v0.42", "sha256": "2a6e033aeda72d63281889480b2380da830530cf6e1e448e2056d451ade75f1b",
           "url": "https://github.com/optiscaler/OptiPatcher/releases/download/v0.42/OptiPatcher_v0.42.asi"}
UNPACKERS = (("7z", "x", "-y"), ("7zz", "x", "-y"), ("7za", "x", "-y"), ("bsdtar", "-x", "-f"))


def newest_nightly(text):
    """-> the release to download. optiscaler_tool.py only knows how version 10 is laid out."""
    for item in sorted(json.loads(text), key=lambda r: str(r.get("tag_name")), reverse=True):
        tag = str(item.get("tag_name"))
        files = [a for a in item.get("assets", []) if re.fullmatch(r"OptiScaler_v[\w.-]+\.7z", str(a.get("name")))]
        if not NIGHTLY_TAG.fullmatch(tag) or item.get("draft") or not files:
            continue  # still being uploaded, or something else
        asset = files[0]
        if len(files) > 1 or not asset["name"].startswith("OptiScaler_v10."):
            raise RuntimeError(f"Atlas Control does not know this nightly yet ({tag})")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or ""):
            raise RuntimeError("the nightly has no checksum")
        url = f"https://github.com/{NIGHTLY}/releases/download/{tag}/{asset['name']}"
        if asset.get("browser_download_url") != url or not 0 < asset.get("size", 0) <= MAX_ZIP:
            raise RuntimeError("unexpected download")
        return {"tag": tag, "url": url, "sha256": asset["digest"][7:]}
    raise RuntimeError("no nightly was found")


class Optiscaler(Runner):
    def __init__(self, *args):
        super().__init__(*args)
        self.live_folders = {}
        self.cache = f"{self.home}/.local/share/atlas-control/optiscaler"

    def tool(self, action, *args):
        with open(TOOL) as f:
            code = f.read()
        out = self.as_user("python3", "-c", code, json.dumps({"action": action, "args": args}), timeout=300)
        reply = json.loads(out)
        if not reply["ok"]:
            raise RuntimeError(reply["error"])
        return reply["result"]

    def package(self, nightly=False):
        """-> (folder, version) of OptiScaler, downloaded once."""
        release = RELEASE
        if nightly:
            self.step = "Looking for the newest nightly"
            release = newest_nightly(self.curl(NIGHTLY_API))
        folder = f"{self.cache}/{release['tag']}"
        if os.path.exists(f"{folder}/.complete"):
            return folder, release["tag"]
        self.as_user("mkdir", "-p", self.cache)
        work = self.as_user("mktemp", "-d", f"{self.cache}/new.XXXXXX").strip()
        if not work.startswith(f"{self.cache}/new."):
            raise RuntimeError("no temporary folder")
        try:
            self.step = f"Downloading OptiScaler {release['tag']} (about 70 MB)"
            self.curl(release["url"], f"{work}/p.7z")
            with open(f"{work}/p.7z", "rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != release["sha256"]:
                    raise RuntimeError("the download is damaged (wrong checksum)")
            self.step = "Unpacking"
            self.as_user("mkdir", f"{work}/x")
            for unpacker in UNPACKERS:
                if self.has(unpacker[0]):
                    self.as_user(*unpacker, f"{work}/p.7z", cwd=f"{work}/x", timeout=300)
                    break
            else:
                raise RuntimeError("no 7z program found. Bazzite: brew install sevenzip. CachyOS: sudo pacman -S 7zip")
            source = next((d for d, _, files in os.walk(f"{work}/x") if "OptiScaler.dll" in files), None)
            if not source:
                raise RuntimeError("OptiScaler.dll is not in the package")
            self.as_user("touch", f"{source}/.complete")
            self.as_user("rm", "-rf", folder)
            self.as_user("mv", source, folder)
        finally:
            self.as_user("rm", "-rf", work)
        return folder, release["tag"]

    def tidy(self, keep):
        """Each nightly takes about 300 MB, and only the newest is used again."""
        try:
            for name in os.listdir(self.cache):
                if NIGHTLY_TAG.fullmatch(name) and name != keep:
                    self.as_user("rm", "-rf", f"{self.cache}/{name}")
        except (OSError, RuntimeError):
            pass  # the game is done; this is only about space

    def install(self, appid, folder, dll, upscaler, nightly=False):
        if upscaler != "xess":
            problem = self.tool("inspect", int(appid))["fsr_problem"]
            if problem:
                raise RuntimeError(problem)
        self.live_folders.pop(int(appid), None)
        package, version = self.package(nightly)
        with open(HELPER, "rb") as f:
            helper = base64.b64encode(zlib.compress(f.read(), 9)).decode()
        self.step = "Adding it to the game"
        done = self.tool("install", int(appid), folder, dll, package, version, upscaler, helper)
        if nightly:
            self.tidy(version)
        return done

    def patcher(self, appid, on):
        """OptiPatcher (https://github.com/optiscaler/OptiPatcher), downloaded once. The tool compares its checksum."""
        if not on:
            return self.tool("patcher", int(appid), False)
        now = self.tool("settings", int(appid))["patcher"]
        if not now["known"]:
            raise RuntimeError("OptiPatcher does not know this game")
        file = f"{self.cache}/OptiPatcher-{PATCHER['tag']}.asi"
        if not self._is(file, PATCHER["sha256"]):
            self.as_user("mkdir", "-p", self.cache)
            try:
                self.curl(PATCHER["url"], f"{file}.part")
                if not self._is(f"{file}.part", PATCHER["sha256"]):
                    raise RuntimeError("the download is damaged (wrong checksum)")
                self.as_user("mv", "-f", f"{file}.part", file)
            finally:
                self.as_user("rm", "-f", f"{file}.part")
        return self.tool("patcher", int(appid), True, file, PATCHER["sha256"])

    @staticmethod
    def _is(path, expected):
        try:
            with open(path, "rb") as f:
                return hashlib.file_digest(f, "sha256").hexdigest() == expected
        except OSError:
            return False

    def live(self, appid, changes):
        """Read, or with changes set, the settings of the running game."""
        folder = self.live_folders.get(int(appid))
        if not folder:
            info = self.tool("inspect", int(appid))
            if not info["installed"]:
                raise RuntimeError("OptiScaler is not installed in this game")
            folder = self.live_folders[int(appid)] = os.path.realpath(f"{info['dir']}/{info['installed']['folder']}")
        limits = {"sharp": (-1, 100), "ratio": (0, 3), "fps": (0, 1), "fg": (0, 4)}
        words = []
        for key in limits:  # frame generation last: it is the one that can be refused
            if key in changes:
                value = float(changes[key])
                if not limits[key][0] <= value <= limits[key][1]:
                    raise RuntimeError("setting out of range")
                words.append(f"{key}={value:g}")
        return self.tool("live", folder, " ".join(words))
