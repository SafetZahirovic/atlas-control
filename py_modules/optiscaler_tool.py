"""Put OptiScaler into one game's folder and take it out again.

Runs as the desktop user (never root), started by atlas_optiscaler.py. Prints JSON.
"""
import base64
import glob
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import time
import zlib

MANIFEST = "atlas-optiscaler.json"
DLLS = ("dxgi", "winmm", "version", "dbghelp", "d3d12", "wininet", "winhttp")
SKIP_EXE = re.compile(r"crash|redist|setup|unins|launcher|report|prereq|dotnet|cefprocess|subprocess|helper|benchmark_tool|directx|"
                      r"ue4prereq|quicksfv|touchup|cleanup|activation|vcredist|dxwebsetup", re.I)
SKIP_DIR = re.compile(r"^(_?commonredist|redist|redistributables?|directx|dotnet|support|__installer|easyanticheat|battleye|licenses?)$", re.I)
ANTICHEAT = re.compile(r"^(easyanticheat.*|start_protected_game\.exe|battleye|beservice.*|beclient.*|"
                       r"anticheatexpert.*|ace-.*\.sys|.*xigncode.*|gameguard|nprotect.*|vgc\.exe|equ8.*|faceit.*|ricochet.*)$", re.I)
UPSCALERS = (("DLSS", re.compile(r"^(nvngx_dlss|sl\.dlss|sl\.interposer).*\.dll$", re.I)),
             ("XeSS", re.compile(r"^libxess(_dx11)?\.dll$", re.I)),
             ("FSR", re.compile(r"^(amd_fidelityfx|ffx_fsr[23]|ffx_backend).*\.dll$", re.I)))
# Frame generation the game already has gives OptiScaler better data than its own guess from the upscaler.
FRAMEGEN = (("dlssg", re.compile(r"^(nvngx_dlssg|sl\.dlss_g)\.dll$", re.I)),
            ("fsrfg", re.compile(r"^(amd_fidelityfx_framegeneration.*|ffx_frameinterpolation.*|ffx_fsr3_x64.*)\.dll$", re.I)))
FG_SOURCES = ("dlssg", "fsrfg", "upscaler")
NOT_NEEDED = re.compile(r"(\.(bat|sh|txt|md|reg|pdf|url)$)|^licenses?(/|$)|^!", re.I)
NOT_GAMES = re.compile(r"^(proton\b|steam linux runtime|steamworks common|steamvr)", re.I)

# Non-Steam games: programs that start the game themselves, so Steam's launch options may not reach it.
LAUNCHERS = (("Heroic", re.compile(r"heroic", re.I)), ("Lutris", re.compile(r"lutris", re.I)), ("Bottles", re.compile(r"usebottles|bottles-cli", re.I)),
             ("Faugus", re.compile(r"faugus", re.I)), ("the Epic Games Launcher", re.compile(r"epicgames(launcher\.exe|\.launcher:)", re.I)),
             ("GOG Galaxy", re.compile(r"galaxyclient\.exe", re.I)), ("the EA app", re.compile(r"(ealauncher|eadesktop|origin)\.exe|(origin2?|link2ea)://", re.I)),
             ("Ubisoft Connect", re.compile(r"(upc|ubisoftconnect|ubisoftgamelauncher)\.exe|uplay://", re.I)), ("Battle.net", re.compile(r"battle\.net", re.I)))
PROGRAM_DIR = re.compile(r"^(win64|win32|wingdk|x64|x86|x86_64|bin|bin64|binaries)$", re.I)  # the game itself is further up
SHARED_DIR = re.compile(r"^(downloads?|desktop|documents|games?|roms|public|drive_[a-z]|program files( \(x86\))?|programdata|users|common|steamapps|gog games|epic games|heroic)$", re.I)


# FSR 4.1.2 for Intel's XMX cores (nitec's build). ClawDeck puts these files on the machine; they are
# only used from there, never downloaded or shipped by this plugin.
FSR_FILES = {
    "amd_fidelityfx_upscaler_dx12.dll": "a609f609a3ef29ddff59adfbd27dc417bf68fcd865383b2529987a7eff1081ac",
    "fsr-original.dll": "aad4fccccb29084a655f9a4f9f613bd22c8c03fb4a0f8840148cc6543b4ccace",
}
# OptiScaler selects an FSR model by its position in the list of nitec's file, as read from a running game: 0-5 are 4.0.2X,
# 6 is 4.1.2X, 7 and 8 its Skip and QSkip, 9 is 4.1.2X Lite, 10 its Skip, and from 11 on they are DLSS models.
FSR_INDEX = {"v0.9.5": {"fsr": "6", "fsr-lite": "9"}}
UPSCALER_CHOICES = ("xess", "fsr", "fsr-lite")
# The helper that changes settings in a running game (live/atlas-live.c). It only knows this version.
LIVE_VERSION, LIVE_FOLDER, LIVE_FILE = "v0.9.5", "atlas-live", "atlas-live.asi"

# The nightly builds (version 10) keep their files in a folder of their own, and have other settings.
NIGHTLY = re.compile(r"nightly-\d{8}")
# They take the FSR files as an extra upscaler of their own. It lists the same models as in v0.9.5, as both ask this very file.
NIGHTLY_FSR = "atlas-xmx"
NIGHTLY_FILES = tuple(f"OptiScaler/{n}.dll" for n in ("libxess", "libxess_dx11", "libxess_fg", "libxell"))
# Every setting this plugin changes. They mean the same in both versions, so they are taken along.
OWN_SETTINGS = (("Sharpness", "OverrideSharpness"), ("Sharpness", "Sharpness"), ("UpscaleRatio", "UpscaleRatioOverrideEnabled"),
                ("UpscaleRatio", "UpscaleRatioOverrideValue"), ("Menu", "ShowFps"), ("Spoofing", "Dxgi"), ("FrameGen", "Enabled"),
                ("FrameGen", "FGInput"), ("FrameGen", "FGOutput"), ("XeFG", "InterpolationCount"), ("OptiFG", "HUDFix"),
                ("Menu", "ShortcutKey"), ("Menu", "FGShortcutKey"), ("Menu", "FpsShortcutKey"), ("Menu", "FpsCycleShortcutKey"))

# The games OptiPatcher v0.42 knows, by program file, from its source (dllmain.cpp). UE: *-win64-shipping.exe or *-wingdk-shipping.exe.
PATCHER_FILE = "OptiPatcher.asi"
PATCHABLE_UE = set("""
    ac2 achilles adinfinitum afe2 aloneinthedark amidevil asc atomicheart automationgame avowed b1 banishers bates bbq
    beastofreincarnation bellwrightgame bgg blacktail bloodlines2 breathedge2 brightmemoryinfinite brimstone brothers carma
    castingfrankstone chernobylgame chernobylite2 china_builder_06 chorus cjsteam codevein2 commandos conansandbox cppfps
    crimsonmoonngsteam cronos crtoiprototype dawnwalker deadlink deadzonesteam deliverusmars detnoir dh directive8020
    dsclient enotria es2 eternalstrandssteam farfarwest fmf2 fnaf9 frostpunk2 frozenheim fsd g1r game ghost ghostrunner
    ghostrunner2 greylock grounded2steam gunsofeschaton halfswordue5 hellblade2 hellisus hellpie hellraiser highmoon
    highonlife2 icarus imjch immortalsofaveum indika industria_2 inzoi keeper kena layersoffear legobatmanlotdk
    likeadragonishin loopmancer lop lotf2 lunaabyss man manorlords metaleden mgsdelta midnight mindseye moonman moria
    mortalshell2 myst necromunda ninjagaiden2black oblivionremastered ofashandsteelgame oregon otherskin paganidol
    pagodasteam palworld pendriverpro persistence polaris postal4 project_plague projectborealis projectlsasteam qzsim
    ranch_simulator remnant2 ride riven robocop robocopunfinishedbusiness roguecore routine rsdragonwilds sackboy saltpeter
    sandfall sandfallgog sb sevgame shf shproto sifu slasher smb sotn2 sprawl stalker2 stvoyagersteam stygian styx3
    subnautica2 supraland supralandsiu supraworld sycamore systemreshock talos1 talos2 tempest thankyouverycool thealters
    theascent thedarken themidnightwalk themound theouterworlds2 thesinkingcityremastered thethaumaturge tokyoxtremeracer tom
    tormentedsouls2 towers townfall tq2 valormortis vikingoyunu vladik_brutal voidbreaker voidtrain voyagesteam
    wayofthehunter windrose witchfire
""".split())
PATCHABLE = {
    "1666amsterdam.exe", "acr.exe", "aplaguetalerequiem_x64.exe", "arkascended.exe", "bloom&rage.exe",
    "builder's journey.exe", "dawnwalker.exe", "doometernalx64vk.exe", "doomsandbox64vk.exe", "f1manager24.exe",
    "ff7rebirth_.exe", "gothamknights.exe", "goweday-steam.exe", "gwt.exe", "halocampaignevolved.exe", "hi-fi-rush.exe",
    "hogwartslegacy.exe", "jedisurvivor.exe", "jwe2.exe", "jwe3.exe", "libertycity.exe", "littlenightmaresiii.exe",
    "mafiatheoldcountry.exe", "mk12.exe", "nms.exe", "project_plague-deck-shipping.exe", "rdr2.exe",
    "readyornot-wingdk-shipping.exe", "readyornotsteam-win64-shipping.exe", "reanimal.exe", "redfall.exe", "resonance.exe",
    "sanandreas.exe", "shta.exe", "soulstice.exe", "southofmidnight.exe", "stillwakesthedeep.exe", "suicidesquad_ktjl.exe",
    "sw3.exe", "thesinkingcity2.exe", "thps34.exe", "vicecity.exe"}


class Problem(Exception):
    pass


def libraries():
    root = os.path.expanduser("~/.local/share/Steam")
    paths = [root]
    try:
        with open(f"{root}/steamapps/libraryfolders.vdf", errors="replace") as f:
            paths += re.findall(r'"path"\s+"([^"]+)"', f.read())
    except OSError:
        pass
    return list(dict.fromkeys(os.path.realpath(p) for p in paths))


def read_vdf(data):
    """Steam's binary format, as in shortcuts.vdf"""
    def text(at):
        end = data.index(b"\0", at)
        return data[at:end].decode(errors="surrogateescape"), end + 1

    def block(at):
        out = {}
        while data[at] != 8:
            kind = data[at]
            key, at = text(at + 1)
            if kind == 0:
                out[key.lower()], at = block(at)
            elif kind == 1:
                out[key.lower()], at = text(at)
            elif kind == 2:
                out[key.lower()], at = struct.unpack_from("<I", data, at)[0], at + 4
            else:
                raise ValueError("unknown kind of value")
        return out, at + 1
    return block(0)[0]


def user_folders():
    """The Steam account that is signed in, or all of them if that is not clear"""
    root = os.path.expanduser("~/.local/share/Steam")
    try:
        with open(f"{root}/config/loginusers.vdf", errors="replace") as f:
            recent = re.findall(r'"(\d{17})"\s*\{[^}]*"MostRecent"\s*"1"', f.read(), re.I)
    except OSError:
        recent = []
    mine = [f"{root}/userdata/{int(i) - 76561197960265728}" for i in recent]
    return [p for p in mine if os.path.isdir(p)] or glob.glob(f"{glob.escape(root)}/userdata/*")


def shared(folder):
    """Is this a place with more in it than one game?"""
    home = os.path.realpath(os.path.expanduser("~"))
    return os.path.commonpath([folder, home]) == folder or os.path.ismount(folder) or bool(SHARED_DIR.match(os.path.basename(folder)))


def game_folder(program, start):
    """-> the top folder of the game, so that anti-cheat next to it is seen too"""
    folder = os.path.dirname(os.path.realpath(program))
    top = folder
    if PROGRAM_DIR.match(os.path.basename(top)):
        while PROGRAM_DIR.match(os.path.basename(top)):
            top = os.path.dirname(top)
        if os.path.basename(os.path.dirname(folder)).lower() == "binaries":  # Unreal: Game/Project/Binaries/Win64
            top = os.path.dirname(top)
        if shared(top):
            top = folder
    if start and os.path.isabs(start) and os.path.isdir(start):
        start = os.path.realpath(start)
        if os.path.commonpath([start, top]) == start and not shared(start):
            top = start
    return top


def shortcuts():
    """Windows games that were added to Steam by hand. "problem" says why one can't be changed."""
    out = {}
    for user in user_folders():
        try:
            with open(f"{user}/config/shortcuts.vdf", "rb") as f:
                entries = read_vdf(f.read()).get("shortcuts", {}).values()
        except (OSError, ValueError, IndexError, struct.error, RecursionError):
            continue
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("appid"), int) or not entry.get("appname"):
                continue
            exe, start = str(entry.get("exe", "")).strip(), str(entry.get("startdir", "")).strip().strip('"')
            program = exe[1:].partition('"')[0] if exe.startswith('"') else exe
            # Heroic also installs into a folder with its name, so the folder of an .exe says nothing
            started = os.path.basename(program) if program.lower().endswith(".exe") else exe
            found = {"appid": entry["appid"], "name": entry["appname"], "dir": "", "shortcut": True, "problem": None}
            launcher = next((name for name, pattern in LAUNCHERS if pattern.search(f"{started} {entry.get('launchoptions', '')}")), None)
            if launcher:
                found["problem"] = f"{found['name']} is started by {launcher}. For now this only works if you add the game's own .exe file to Steam"
            elif not program.lower().endswith(".exe"):
                continue  # a Linux program
            elif not os.path.isfile(program):
                found["problem"] = f"{program} was not found"
            else:
                found["dir"] = game_folder(program, start)
                if shared(found["dir"]):
                    found["problem"] = f"the game is not in a folder of its own, but in {found['dir']}"
            out[found["appid"]] = found
    return list(out.values())


def games():
    """The games from Steam"""
    out = {}
    for library in libraries():
        for manifest in glob.glob(f"{glob.escape(library)}/steamapps/appmanifest_*.acf"):
            try:
                with open(manifest, errors="replace") as f:
                    values = dict(re.findall(r'"(appid|name|installdir)"\s+"([^"]*)"', f.read()))
                folder = f"{library}/steamapps/common/{values['installdir']}"
            except (OSError, KeyError):
                continue
            if os.path.isdir(folder) and values.get("name") and not NOT_GAMES.match(values["name"]):
                out[values["appid"]] = {"appid": int(values["appid"]), "name": values["name"], "dir": os.path.realpath(folder)}
    return sorted(out.values(), key=lambda g: g["name"].lower())


def all_games():
    """For the panel. Everything about XeSS badges uses only the games from Steam."""
    return sorted(games() + shortcuts(), key=lambda g: g["name"].lower())


def game(appid):
    for item in games() + shortcuts():
        if item["appid"] == int(appid):
            if item.get("problem"):
                raise Problem(item["problem"])
            return item
    raise Problem("the game is not installed")


def has_driver():
    return os.path.exists(os.path.expanduser("~/.config/environment.d/50-xess-xmx.conf"))


def fsr_sources():
    """-> {file name in the game: source path}; explains what is missing otherwise."""
    if not has_driver():
        raise Problem("install the XeSS XMX driver first")
    out = {}
    for name, expected in FSR_FILES.items():
        path = os.path.expanduser(f"~/fsr4-xmx/{name}")
        if not os.path.isfile(path):
            raise Problem("the FSR 4.1.2 files are missing from ~/fsr4-xmx (ClawDeck puts them there)")
        if sha(path) != expected:
            raise Problem(f"{name} in ~/fsr4-xmx is a different version than the one this plugin knows")
        out[name] = path
    # Wine's cabinet.dll cannot unpack the FSR model; ClawDeck's can, and passes the rest on to Wine's.
    helper = next(iter(sorted(glob.glob(os.path.expanduser("~/homebrew/plugins/*/bin/cabinet.dll")))), None)
    if not helper:
        raise Problem("ClawDeck's cabinet.dll was not found; is ClawDeck still installed?")
    wine = [f for lib in libraries() for f in glob.glob(
        f"{glob.escape(lib)}/steamapps/common/Proton*/files/lib/wine/x86_64-windows/cabinet.dll")]
    if not wine:
        raise Problem("no Proton version was found")
    return {**out, "cabinet.dll": helper, "cabinet_wine.dll": sorted(wine)[-1]}


def fsr_problem():
    try:
        fsr_sources()
        return None
    except (Problem, OSError) as e:
        return str(e)


def patchable(names):
    """Whether OptiPatcher knows one of these programs. It does nothing in other games."""
    ue = (re.fullmatch(r"(.+)-(?:win64|wingdk)-shipping\.exe", n.lower()) for n in names)
    return any(n.lower() in PATCHABLE for n in names) or any(m and m[1] in PATCHABLE_UE for m in ue)


def has_xess(appid):
    """Whether an installed game brings XeSS files of its own."""
    return any(g["appid"] == int(appid) for g in games()) and inspect(appid, False)["has_xess"]


def with_xess():
    """-> every installed game that brings XeSS files of its own"""
    out = []
    for item in games():
        try:
            if inspect(item["appid"], False)["has_xess"]:
                out.append(item["appid"])
        except (Problem, OSError, ValueError, KeyError, TypeError):  # one odd game must not hide the others
            pass
    return out


def inspect(appid, details=True):
    found = game(appid)
    base = found["dir"]
    folders, upscalers, protected, installed, other, foreign = {}, set(), False, None, False, False
    framegen, owned = set(), set()
    for path, dirs, files in os.walk(base):
        depth = os.path.relpath(path, base).count(os.sep)
        protected = protected or any(ANTICHEAT.match(n) for n in dirs + files)
        other = other or ".clawdeck-optiscaler" in dirs
        if MANIFEST in files:
            with open(f"{path}/{MANIFEST}") as f:
                data = json.load(f)
            installed = {"folder": os.path.relpath(path, base), "version": data["version"], "dll": data["dll"],
                         "upscaler": data.get("upscaler", "xess"), "live": data.get("live"), "fsr": has_fsr(data), "nightly": is_nightly(data["version"]),
                         "patcher": {"on": bool(data.get("patcher")), "known": patchable(files), "can": bool(data.get("live")) and patchable(files)}}
            owned.update(os.path.normpath(f"{path}/{f['path']}") for f in data["files"] if not f["backup"])
        else:
            # OptiScaler from elsewhere: its XeSS files look like the game's own.
            foreign = foreign or any(n.lower() in ("optiscaler.ini", "optiscaler.dll") for n in files)
        for name in files:
            if os.path.normpath(f"{path}/{name}") in owned:
                continue
            for label, pattern in UPSCALERS:
                if pattern.match(name):
                    upscalers.add(label)
            framegen.update(source for source, pattern in FRAMEGEN if pattern.match(name))
            if name.lower().endswith(".exe") and not SKIP_EXE.search(name):
                size = os.path.getsize(f"{path}/{name}")
                score = size
                if re.search(r"-(win64|wingdk)-shipping\.exe$", name, re.I):
                    score += 10 ** 12
                folders[os.path.relpath(path, base)] = max(score, folders.get(os.path.relpath(path, base), 0))
        dirs[:] = [d for d in dirs if not SKIP_DIR.match(d) and depth < 7 and not os.path.islink(f"{path}/{d}")]
    ranked = sorted(folders, key=folders.get, reverse=True)[:6]
    free = [d for d in DLLS if ranked and not os.path.exists(f"{base}/{ranked[0]}/{d}.dll")]
    return {**found, "folders": ranked, "upscalers": sorted(upscalers), "anticheat": protected, "installed": installed,
            "clawdeck": other, "has_xess": "XeSS" in upscalers and not (other or foreign), "framegen": [f for f in FG_SOURCES if f in framegen], "driver": has_driver(), "fsr_problem": fsr_problem() if details else None,
            "dll": installed["dll"] if installed else (free or ["dxgi"])[0], "dlls": list(DLLS)}


def sha(path):
    with open(path, "rb") as f:
        digest = hashlib.sha256()
        while block := f.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def set_ini(text, values):
    """Set 'key=value' where the key already exists, keeping every other line and the line endings."""
    for key, value in values.items():
        text, count = re.subn(rf"(?mi)^({key}[ \t]*=)[^\r\n]*", lambda m, v=value: m.group(1) + v, text)
        if not count:
            raise Problem(f"OptiScaler.ini has no {key} setting; this version is not supported")
    return text


def fsr_index(version):
    """-> the position of each FSR model, or None if this version is not known to work with the files"""
    return FSR_INDEX.get("v0.9.5" if is_nightly(version) else version)


def is_nightly(version):
    return bool(NIGHTLY.fullmatch(version))


def all_values(text):
    """-> [(section, key, value)] of an OptiScaler.ini"""
    out, section = [], None
    for line in text.splitlines():
        if match := re.match(r"\[([^\]]+)\][ \t]*$", line):
            section = match[1]
        elif section and (match := re.match(r"(\w+)[ \t]*=[ \t]*([^;]*)", line)):
            out.append((section, match[1], match[2].strip()))
    return out


def take_along(new, old, everything):
    """The settings somebody chose, put into the OptiScaler.ini of another version. Without everything: only those of this plugin."""
    known = {(s.lower(), k.lower()) for s, k, _ in all_values(new)}
    own = {(s.lower(), k.lower()) for s, k in OWN_SETTINGS}
    for section, key, value in all_values(old):
        at = section.lower(), key.lower()
        if value and value.lower() != "auto" and at in known and (everything or at in own):
            new = set_value(new, section, key, value)
    return new


def check_nightly(sources, ini):
    """These builds change almost daily. One this plugin does not know must not get into a game."""
    known = {(s.lower(), k.lower()) for s, k, _ in all_values(ini)}
    needed = [*OWN_SETTINGS, ("Upscalers", "Dx12Upscaler"), ("Upscalers", "Dx11Upscaler"), ("Upscalers", "VulkanUpscaler"), ("FSR", "UpscalerIndex")]
    gone = [k for s, k in needed if (s.lower(), k.lower()) not in known] + [f for f in NIGHTLY_FILES if f not in sources]
    if gone:
        raise Problem(f"Atlas Control does not know this nightly yet ({gone[0]} is missing). Nothing was changed")


SHORTCUTS = {"menu": ("ShortcutKey", 0x2D), "framegen": ("FGShortcutKey", 0x23),
             "fps": ("FpsShortcutKey", 0x21), "fps_style": ("FpsCycleShortcutKey", 0x22)}


def section_span(text, section):
    match = re.search(rf"(?mi)^\[{re.escape(section)}\][ \t]*\r?$", text)
    if not match:
        raise Problem(f"OptiScaler.ini has no [{section}] section")
    following = re.search(r"(?m)^\[", text[match.end():])
    return match.end(), match.end() + following.start() if following else len(text)


def get_value(text, section, key):
    start, end = section_span(text, section)
    match = re.search(rf"(?mi)^{key}[ \t]*=[ \t]*([^\r\n;]*)", text[start:end])
    return match.group(1).strip() if match else "auto"


def set_value(text, section, key, value):
    start, end = section_span(text, section)
    return text[:start] + set_ini(text[start:end], {key: value}) + text[end:]


def number(value, default):
    try:
        return float(value)
    except ValueError:
        return default


def ini_path(appid):
    info = inspect(appid)
    if not info["installed"]:
        raise Problem("OptiScaler was not added to this game by Atlas Control")
    return os.path.realpath(f"{info['dir']}/{info['installed']['folder']}/OptiScaler.ini"), info


def read_ini(path):
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        return f.read()


def write_ini(path, text):
    with open(path + ".new", "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(text)
    os.replace(path + ".new", path)


def read_record(folder):
    with open(f"{folder}/{MANIFEST}") as f:
        return json.load(f)


def write_record(folder, record):
    with open(f"{folder}/{MANIFEST}.new", "w") as f:
        json.dump(record, f, indent=1)
    os.replace(f"{folder}/{MANIFEST}.new", f"{folder}/{MANIFEST}")


def settings(appid):
    path, info = ini_path(appid)
    text = read_ini(path)
    keys = {}
    for name, (key, default) in SHORTCUTS.items():
        value = get_value(text, "Menu", key)
        try:
            keys[name] = default if value.lower() == "auto" else int(value, 0)
        except ValueError:
            keys[name] = default
    sharp = get_value(text, "Sharpness", "OverrideSharpness").lower() == "true"
    ratio = get_value(text, "UpscaleRatio", "UpscaleRatioOverrideEnabled").lower() == "true"
    fg_in, fg_out = (get_value(text, "FrameGen", k).lower() for k in ("FGInput", "FGOutput"))
    on = get_value(text, "FrameGen", "Enabled").lower() == "true"
    if fg_out == "xefg" and fg_in in FG_SOURCES and on:
        fg = min(4, max(2, int(number(get_value(text, "XeFG", "InterpolationCount"), 1)) + 1))
    else:
        fg = 0 if not on and {fg_in, fg_out} <= {"auto", "nofg"} else -1  # -1: set up in OptiScaler's own menu
    source = fg_in if fg_in in FG_SOURCES else (info["framegen"] or ["upscaler"])[0]
    return {"patcher": info["installed"]["patcher"], "spoof": pretends(text), "fg": fg, "fg_source": source, "fg_found": info["framegen"], "driver": info["driver"],
            "hud": get_value(text, "OptiFG", "HUDFix").lower() == "true",
            "appid": info["appid"], "name": info["name"], "upscaler": info["installed"]["upscaler"], "keys": keys,
            "sharpness": round(number(get_value(text, "Sharpness", "Sharpness"), 0.3) * 100) if sharp else -1,
            "ratio": number(get_value(text, "UpscaleRatio", "UpscaleRatioOverrideValue"), 1.3) if ratio else 0,
            "fps": get_value(text, "Menu", "ShowFps").lower() == "true"}


def pretends(ini):
    """OptiScaler shows games an NVIDIA GPU unless told otherwise. XeSS then can not use the XMX cores."""
    return get_value(ini, "Spoofing", "Dxgi").lower() != "false"


def save_settings(appid, sharpness, ratio, fps, fg, fg_source, hud, spoof):
    path, info = ini_path(appid)
    if not -1 <= int(sharpness) <= 100 or not (ratio == 0 or 1 <= float(ratio) <= 3):
        raise Problem("setting out of range")
    if fg not in (-1, 0, 2, 3, 4) or fg_source not in FG_SOURCES:
        raise Problem("setting out of range")
    if fg > 2 and not has_driver():
        raise Problem("3x and 4x need the XeSS XMX driver")
    text = read_ini(path)
    text = set_value(text, "Sharpness", "OverrideSharpness", "true" if sharpness >= 0 else "auto")
    text = set_value(text, "Sharpness", "Sharpness", f"{int(sharpness) / 100:.2f}" if sharpness >= 0 else "auto")
    text = set_value(text, "UpscaleRatio", "UpscaleRatioOverrideEnabled", "true" if ratio else "auto")
    text = set_value(text, "UpscaleRatio", "UpscaleRatioOverrideValue", f"{float(ratio):.2f}" if ratio else "auto")
    text = set_value(text, "Menu", "ShowFps", "true" if fps else "auto")
    if bool(spoof) != pretends(text) and not info["installed"]["patcher"]["on"]:  # OptiPatcher is there to do without
        text = set_value(text, "Spoofing", "Dxgi", "true" if spoof else "false")
    if fg != -1:
        text = set_value(text, "FrameGen", "Enabled", "true" if fg else "auto")
        text = set_value(text, "FrameGen", "FGInput", fg_source if fg else "auto")
        text = set_value(text, "FrameGen", "FGOutput", "xefg" if fg else "auto")
        text = set_value(text, "XeFG", "InterpolationCount", str(fg - 1) if fg else "auto")
        text = set_value(text, "OptiFG", "HUDFix", "true" if fg and hud and fg_source == "upscaler" else "auto")
    write_ini(path, text)
    return settings(appid)


def remove_files(folder):
    path = f"{folder}/{MANIFEST}"
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        raise Problem("OptiScaler was not installed by Atlas Control here") from None
    for name in ("command", "command.part", "reply", "reply.part"):
        if data.get("live") and os.path.isfile(f"{folder}/{data['live']}/{name}"):
            os.remove(f"{folder}/{data['live']}/{name}")
    for item in reversed(data["files"]):
        target = os.path.join(folder, item["path"])
        if os.path.relpath(os.path.realpath(target), folder).startswith(".."):
            raise Problem("unexpected path in the install record")
        backup = target + ".atlas-backup"
        if os.path.isfile(target):
            if item["path"] != "OptiScaler.ini" and sha(target) != item["sha256"]:
                # A game update put its own file here: keep that one.
                if item["backup"] and os.path.exists(backup):
                    os.remove(backup)
                continue
            os.remove(target)
        if item["backup"] and os.path.exists(backup):
            os.rename(backup, target)
        parent = os.path.dirname(item["path"])
        while parent:
            try:
                os.rmdir(os.path.join(folder, parent))
            except OSError:
                break
            parent = os.path.dirname(parent)
    for log in ("OptiScaler.log", "fakenvapi.log"):
        if os.path.isfile(f"{folder}/{log}"):
            os.remove(f"{folder}/{log}")
    os.remove(path)
    return data


def remove(appid):
    info = inspect(appid)
    if not info["installed"]:
        raise Problem("OptiScaler is not installed in this game")
    fg = multiplier(appid)["fg"]
    return {"old": loads(remove_files(os.path.realpath(f"{info['dir']}/{info['installed']['folder']}"))), "fg": fg}


def multiplier(appid):
    """What the launch options need to know. A game with 3x or 4x needs more than OptiScaler's settings."""
    try:
        return {"fg": settings(appid)["fg"]}
    except (Problem, OSError):
        return {"fg": 0}


def has_fsr(record):
    return any(f["path"] == "cabinet.dll" for f in record["files"])


def loads(record):
    """The DLL names that need an override in the launch options."""
    return [record["dll"]] + (["cabinet"] if has_fsr(record) else [])


def upscaler_settings(ini, upscaler, version):
    driver = has_driver()
    if upscaler == "xess":
        return {"Dx12Upscaler": "xess", "Dx11Upscaler": "xess" if driver else "xess_12",
                "VulkanUpscaler": "xess" if driver else "auto", "UpscalerIndex": "auto"}
    # The FSR 3.1/4 backend is called fsr31 or ffx, depending on the version.
    above = re.split(r"(?mi)^Dx12Upscaler[ \t]*=", ini)[0]
    comment = re.split(r"(?m)^\w+[ \t]*=.*$", above)[-1]
    return {"Dx12Upscaler": "ffx" if re.search(r"\bffx\b", comment) and "fsr31" not in comment else "fsr31", "UpscalerIndex": fsr_index(version)[upscaler]}


def choose_upscaler(ini, upscaler, version):
    """-> the changed OptiScaler.ini"""
    if upscaler == "xess" or not is_nightly(version):
        return set_ini(ini, upscaler_settings(ini, upscaler, version))
    ini = set_ini(ini, {"Dx12Upscaler": NIGHTLY_FSR, "UpscalerIndex": "auto"})
    if NIGHTLY_FSR not in {section for section, _, _ in all_values(ini)}:
        end = "\r\n" if "\r\n" in ini else "\n"
        ini = f"{ini.rstrip()}{end}{end}[{NIGHTLY_FSR}]{end}UpscalerIndex=auto{end}"
    return set_value(ini, NIGHTLY_FSR, "UpscalerIndex", fsr_index(version)[upscaler])


def plan_live(ini, folder):
    """-> (folder for the helper or None, changed ini). Leaves add-ons the user set up themselves alone."""
    path = get_value(ini, "Plugins", "Path")
    ours = path.replace("\\", "/").rstrip("/").endswith(f"/{LIVE_FOLDER}")
    if path.lower() != "auto" and not ours:
        return None, ini
    if not ours and get_value(ini, "Plugins", "LoadAsiPlugins").lower() == "true":
        return "plugins", ini
    # Wine shows the whole Linux file system as drive Z.
    ini = set_value(ini, "Plugins", "Path", "Z:" + f"{folder}/{LIVE_FOLDER}".replace("/", "\\"))
    return LIVE_FOLDER, set_value(ini, "Plugins", "LoadAsiPlugins", "true")


def install(appid, relative, dll, package, version, upscaler, helper=None):
    info = inspect(appid)
    if info["anticheat"]:
        raise Problem("this game has anti-cheat software, so OptiScaler could get you banned")
    if info["clawdeck"]:
        raise Problem("ClawDeck already added OptiScaler to this game; remove it there first")
    if relative not in info["folders"] or dll not in DLLS or upscaler not in UPSCALER_CHOICES:
        raise Problem("unknown folder or file name")
    extra = {}
    # FSR files stay when XeSS is chosen later, so both can be used without another installation.
    if upscaler != "xess" or (info["installed"] and info["installed"]["fsr"] and not info["fsr_problem"] and fsr_index(version)):
        if not fsr_index(version):
            raise Problem(f"FSR 4.1.2 is not known to work with OptiScaler {version}")
        extra = fsr_sources()
        if is_nightly(version):  # Wine looks for both cabinet files next to the game
            extra = {f"OptiScaler/custom/{NIGHTLY_FSR}/ffx/{n}" if n in FSR_FILES else n: path for n, path in extra.items()}
    folder = os.path.realpath(f"{info['dir']}/{relative}")
    if os.path.commonpath([folder, info["dir"]]) != info["dir"]:
        raise Problem("the folder is outside the game")
    sources = {}
    for path, _, names in os.walk(package):
        for name in names:
            rel = os.path.relpath(f"{path}/{name}", package)
            if not NOT_NEEDED.search(rel) and rel != ".complete":
                sources[f"{dll}.dll" if rel == "OptiScaler.dll" else rel] = f"{package}/{rel}"
    if f"{dll}.dll" not in sources or "OptiScaler.ini" not in sources:
        raise Problem("the OptiScaler package is incomplete")
    with open(f"{package}/OptiScaler.ini", encoding="utf-8", errors="surrogateescape", newline="") as f:
        fresh_ini = f.read()
    if is_nightly(version):
        check_nightly(sources, fresh_ini)
    sources.update(extra)

    kept_ini, old, patch, patch_file = None, [], None, None
    if info["installed"]:
        before = os.path.realpath(f"{info['dir']}/{info['installed']['folder']}")
        if os.path.isfile(f"{before}/OptiScaler.ini"):
            with open(f"{before}/OptiScaler.ini", encoding="utf-8", errors="surrogateescape", newline="") as f:
                kept_ini = f.read()
        record = read_record(before)
        if kept_ini and record["version"] != version and (is_nightly(version) or is_nightly(record["version"])):
            kept_ini = take_along(fresh_ini, kept_ini, is_nightly(version) and is_nightly(record["version"]))
        patch, entry = record.get("patcher"), patcher_entry(record)
        if patch and entry and os.path.isfile(f"{before}/{entry['path']}") and sha(f"{before}/{entry['path']}") == entry["sha256"]:
            with open(f"{before}/{entry['path']}", "rb") as f:
                patch_file = f.read()
        old = loads(remove_files(before))
    if os.path.exists(f"{folder}/{dll}.dll"):
        raise Problem(f"the game already has a {dll}.dll; choose another file name")

    ini = kept_ini or fresh_ini
    ini = choose_upscaler(ini, upscaler, version)
    record = {"version": version, "dll": dll, "upscaler": upscaler, "files": []}
    if helper and version == LIVE_VERSION:
        record["live"], ini = plan_live(ini, folder)
        if record["live"]:
            sources[f"{record['live']}/{LIVE_FILE}"] = zlib.decompress(base64.b64decode(helper))
    if patch and patch_file and record.get("live") and patchable(os.listdir(folder)):  # OptiPatcher stays
        sources[f"{record['live']}/{PATCHER_FILE}"], record["patcher"] = patch_file, patch
    elif patch:
        ini = spoof_again(ini, patch)
    if has_driver() and get_value(ini, "Spoofing", "Dxgi").lower() == "auto":
        ini = set_value(ini, "Spoofing", "Dxgi", "false")

    def save():
        with open(f"{folder}/{MANIFEST}", "w") as f:
            json.dump(record, f, indent=1)

    save()
    try:
        for target_rel, source in sorted(sources.items()):
            target = f"{folder}/{target_rel}"
            os.makedirs(os.path.dirname(target), exist_ok=True)
            entry = {"path": target_rel, "backup": False, "sha256": ""}
            if os.path.lexists(target):
                if os.path.exists(target + ".atlas-backup"):
                    raise Problem(f"an old backup of {target_rel} is in the way")
                os.rename(target, target + ".atlas-backup")
                entry["backup"] = True
            entry["sha256"] = hashlib.sha256(source).hexdigest() if isinstance(source, bytes) else sha(source)
            record["files"].append(entry)
            save()
            # Complete the file under another name, so a failed copy can never pass for a game update.
            partial = f"{folder}/.atlas-partial"
            if target_rel == "OptiScaler.ini":
                with open(partial, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
                    f.write(ini)
            elif isinstance(source, bytes):
                with open(partial, "wb") as f:
                    f.write(source)
            else:
                shutil.copyfile(source, partial)
            os.replace(partial, target)
    except BaseException:
        if os.path.exists(f"{folder}/.atlas-partial"):
            os.remove(f"{folder}/.atlas-partial")
        remove_files(folder)
        raise
    return {"new": loads(record), "old": old, **multiplier(appid)}


def tell_game(folder, words):
    """Send words to the helper in the running game -> what it says about the current settings."""
    with open(f"{folder}/{MANIFEST}") as f:
        live = json.load(f).get("live")
    if live not in (LIVE_FOLDER, "plugins"):
        raise Problem("the live helper is not installed in this game")
    path, number_ = f"{folder}/{live}", str(time.time_ns())
    with open(f"{path}/command.part", "w") as f:
        f.write(f"{number_} {words}\n")
    os.replace(f"{path}/command.part", f"{path}/command")
    until = time.monotonic() + 4
    while time.monotonic() < until:
        time.sleep(0.05)
        try:
            with open(f"{path}/reply") as f:
                first, _, rest = f.read().partition("\n")
        except OSError:
            continue
        found, _, result = first.partition(" ")
        if found != number_:
            continue
        verdict, _, problem = result.partition(" ")
        values = {k: float(v) if re.fullmatch(r"-?[\d.]+", v) else v for k, _, v in (w.partition("=") for w in rest.split())}
        return {"problem": problem.strip() if verdict == "error" else None, "values": values or None}
    try:
        os.remove(f"{path}/command")  # must not surprise the next start
    except OSError:
        pass
    raise Problem("no answer from the game")


def switch(appid, upscaler, running):
    """Choose another upscaler when everything it needs is already in the game."""
    path, info = ini_path(appid)
    now, folder = info["installed"], os.path.dirname(path)
    if upscaler not in UPSCALER_CHOICES:
        raise Problem("unknown upscaler")
    if upscaler != "xess" and (not now["fsr"] or not fsr_index(now["version"])):
        raise Problem("the FSR files are not in this game yet")
    values = None
    if running:
        words = "upscaler=xess" if upscaler == "xess" else f"upscaler=fsr31 index={fsr_index(now['version'])[upscaler]}"
        answer = tell_game(folder, words)
        if answer["problem"]:
            raise Problem(answer["problem"])
        values = answer["values"]
    text = read_ini(path)
    text = choose_upscaler(text, upscaler, now["version"])
    write_ini(path, text)
    record = read_record(folder)
    record["upscaler"] = upscaler
    write_record(folder, record)
    return values


def patcher(appid, on, source=None, expected=None):
    """Add OptiPatcher to a game that has OptiScaler, or take it out. It makes the game offer DLSS without an NVIDIA GPU."""
    path, info = ini_path(appid)
    folder = os.path.dirname(path)
    now, record = info["installed"]["patcher"], read_record(folder)
    if bool(on) == now["on"]:
        return settings(appid)
    if on:
        if not now["can"]:
            raise Problem("OptiPatcher does not know this game" if record.get("live") else "OptiScaler in this game does not load the plugin's add-ons")
        place = f"{folder}/{record['live']}"
        if any(n.lower().startswith("optipatcher") for n in os.listdir(place)):
            raise Problem("OptiPatcher is already in this game, but not from Atlas Control")
        if sha(source) != expected:
            raise Problem("the download is damaged (wrong checksum)")
        text, target = read_ini(path), f"{record['live']}/{PATCHER_FILE}"
        new = set_value(text, "Spoofing", "Dxgi", "false")
        entry = {"path": target, "backup": False, "sha256": expected}
        try:
            write_record(folder, {**record, "files": record["files"] + [entry], "patcher": {"spoof": get_value(text, "Spoofing", "Dxgi")}})
            shutil.copyfile(source, f"{folder}/.atlas-partial")
            os.replace(f"{folder}/.atlas-partial", f"{folder}/{target}")
            write_ini(path, new)
        except BaseException:
            for name in (".atlas-partial", target):
                if os.path.exists(f"{folder}/{name}"):
                    os.remove(f"{folder}/{name}")
            write_record(folder, record)
            raise
        return settings(appid)
    write_ini(path, spoof_again(read_ini(path), record.pop("patcher")))
    entry = patcher_entry(record)
    if entry:
        target = f"{folder}/{entry['path']}"
        if os.path.isfile(target) and sha(target) == entry["sha256"]:
            os.remove(target)
        record["files"].remove(entry)
    write_record(folder, record)
    return settings(appid)


def patcher_entry(record):
    return next((f for f in record["files"] if f["path"].endswith(f"/{PATCHER_FILE}")), None)


def spoof_again(ini, before):
    """What was set before OptiPatcher, unless somebody changed it in OptiScaler's menu since."""
    return set_value(ini, "Spoofing", "Dxgi", before["spoof"]) if get_value(ini, "Spoofing", "Dxgi").lower() == "false" else ini


if __name__ == "__main__":
    request = json.loads(sys.argv[1])
    try:
        action = {"games": all_games, "inspect": inspect, "has_xess": has_xess, "with_xess": with_xess, "install": install, "remove": remove,
                  "settings": settings, "save": save_settings, "live": tell_game, "switch": switch, "patcher": patcher}[request["action"]]
        print(json.dumps({"ok": True, "result": action(*request["args"])}))
    except (Problem, OSError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
