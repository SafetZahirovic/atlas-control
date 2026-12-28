"""Atlas Control: Decky backend for the Acer Predator Atlas 8 (PA08-I51).

Three HID devices are used, all through hidraw:
  1025:174B  power controller: modes, fan speeds, charge limit (feature report A0)
  0502:F901  gamepad: joystick ring lighting, RAM only (reports 0F/10)
  0CF2:5130  rear logo light (feature reports A1-A4)

Protocols follow LibHandheld's Acer family, Copyright (c) 2026 Killer Pixel Crew, MIT licence.
Nothing here writes the controller's permanent (ROM) profile.
"""
import asyncio
import fcntl
import json
import os
import platform
import pwd
import re
import select
import struct
import subprocess
import threading
import time

import decky
import atlas_ambient as ambient
import atlas_away as away
import atlas_buttons as buttons
import atlas_clock as clock
import atlas_curve as curve
import atlas_dock as dock
import atlas_feedback as feedback
import atlas_lights as light
import atlas_pad as pad
import atlas_picture as picture
import atlas_power as power
import atlas_profile as profile
import atlas_quiet_sleep as quiet_sleep
import atlas_report as report
import atlas_rumble as rumble
import atlas_screen as screen
from atlas_overlay import Overlay
import atlas_system as system
import atlas_dockvrr as dockvrr
import atlas_hibernate as hibernate
import atlas_vrr as vrr
import atlas_wake as wake
from atlas_keys import Keyboard
from atlas_optiscaler import Optiscaler
from atlas_feedback import Feedback, compose
from atlas_games import XessGames
from atlas_update import Updater
from atlas_xess import Xess

REPORT_ID = 0xA0
HID_ID = "00001025:0000174B"
VENDOR, PRODUCT = "Acer", "Predator PA08-I51"
# Measured by WSGM on this model: 35, 40 and 30 W. The numbers in Acer's own app are in another order.
MODE_NUMBERS = {"balance": 0, "turbo": 1, "quiet": 2}
FAN_CHOICES = ("auto", "quiet", "balance", "curve")
MODES = tuple(power.MODES) + ("custom",)
NAMES = {0: "balance", 1: "turbo", 2: "quiet", 3: "manual"}
FANS = (4, 8)
FOLLOW_SERVICE = "atlas-ec-follow.service"
RECHECK_SECONDS = 10
LIMIT_SECONDS = 1
GAME_SECONDS = 3  # between looking which game is running
UNLOAD_SECONDS = 4
BUTTON_SECONDS = 3
TRIAL_SECONDS = 15  # new buttons go back by themselves after this
LIGHT_OFFSET, LIGHT_LENGTH, CHUNK = 586, 883, 55
MOTOR_OFFSET, MOTOR_LENGTH = 34, 2  # strength of each motor, 0-100; 50 from the factory
RIGHT_LEDS, LEFT_LEDS = (0, 1, 2, 3), (4, 5, 6, 7)
DEFAULT_DOCK = {"games": False, "lines": 1440, "mode": None, "skip": [], "anticheat": "off"}
DEFAULT_LIGHTS = {"enabled": False, "effect": "solid", "left": "#00aaff", "right": "#00aaff",
                  "logo": "#00aaff", "second": "#ff00aa", "brightness": 60, "logo_brightness": 60, "speed": 10}


KINDS = {8: "input", 9: "output", 11: "feature"}


def _ioc(direction, nr, size):
    return (direction << 30) | (size << 16) | (ord("H") << 8) | nr


def read_text(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def parse_reports(desc):
    """HID report descriptor -> (usage pages, {(kind, report id): payload bytes})."""
    pages, bits, stack = set(), {}, []
    page = size = count = rid = i = 0
    while i < len(desc):
        prefix = desc[i]
        if prefix == 0xFE:
            i += 3 + desc[i + 1]
            continue
        n = (0, 1, 2, 4)[prefix & 3]
        kind, tag = (prefix >> 2) & 3, prefix >> 4
        data = int.from_bytes(desc[i + 1:i + 1 + n], "little")
        i += 1 + n
        if kind == 1:
            if tag == 0:
                page = data
                pages.add(data)
            elif tag == 7:
                size = data
            elif tag == 8:
                rid = data
            elif tag == 9:
                count = data
            elif tag == 10:
                stack.append((page, size, count, rid))
            elif tag == 11 and stack:
                page, size, count, rid = stack.pop()
        elif kind == 0 and tag in KINDS:
            key = (KINDS[tag], rid)
            bits[key] = bits.get(key, 0) + size * count
    return pages, {k: (v + 7) // 8 for k, v in bits.items()}


def find_hid(vendor_product, page, report, minimum):
    """-> (device path, payload bytes of the report), or None."""
    base = "/sys/class/hidraw"
    for node in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        if vendor_product not in (read_text(f"{base}/{node}/device/uevent") or "").upper():
            continue
        with open(f"{base}/{node}/device/report_descriptor", "rb") as f:
            pages, reports = parse_reports(f.read())
        if page not in pages or reports.get(report, 0) < minimum:
            continue
        # InputPlumber can move the nodes it manages.
        for path in (f"/dev/{node}", f"/dev/inputplumber/sources/{node}"):
            if os.path.exists(path):
                return path, reports[report]
    return None


def rgb(value):
    return bytes.fromhex(value[1:])


def light_offset(section):
    """Offset of the selected animation, or an error if the layout is not the known one."""
    if len(section) != LIGHT_LENGTH or section[0] > 3:
        raise RuntimeError("unknown lighting layout")
    o = 1 + section[0] * 220
    if not 1 <= section[o] <= 8 or section[o + 1] != 9 or section[o + 2] > 20 or section[o + 3] > 100:
        raise RuntimeError("unknown lighting layout")
    return o


def edit_lighting(section, lights):
    """Change only the effect's steps, speed, brightness and the eight visible LEDs."""
    o = light_offset(section)
    out = bytearray(section)
    steps = light.frames(lights["effect"], *(rgb(lights[key]) for key in ("left", "right", "second")))
    out[o] = len(steps)
    out[o + 2] = 20 - lights["speed"]
    out[o + 3] = 0 if lights["effect"] == "off" else lights["brightness"]
    for i, step in enumerate(steps):
        for leds, colours in zip((LEFT_LEDS, RIGHT_LEDS), step):
            for led, colour in zip(leds, colours):
                at = o + 4 + i * 27 + led * 3
                out[at:at + 3] = colour
    return bytes(out)


class RingLights:
    """The gamepad's lighting section. Opened per operation, so its input queue starts empty."""

    def __enter__(self):
        found = find_hid("00000502:0000F901", 0xFFA0, ("output", 0x0F), 63)
        if not found:
            raise RuntimeError("controller settings not found")
        self.fd = os.open(found[0], os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        return self

    def __exit__(self, *_):
        os.close(self.fd)

    def _send(self, command, profile, address, count, data=b""):
        lights = LIGHT_OFFSET <= address and address + count <= LIGHT_OFFSET + LIGHT_LENGTH and 1 <= count <= CHUNK
        if not lights and (address, count) != (MOTOR_OFFSET, MOTOR_LENGTH):
            raise ValueError("address outside the lighting and vibration sections")
        packet = struct.pack(">BBBBBBHB", 0x0F, 0, 0, 0x3C, command, profile, address, count) + data
        packet = packet.ljust(64, b"\0")
        if os.write(self.fd, packet) != len(packet):
            raise OSError("short write")

    def _read_chunk(self, address, count):
        self._send(0x04, 0, address, count)
        deadline = time.monotonic() + 1
        while (left := deadline - time.monotonic()) > 0:
            if not select.select([self.fd], [], [], left)[0]:
                break
            r = os.read(self.fd, 64)
            if (len(r) == 64 and r[0] == 0x10 and r[3:6] == b"\x3c\x05\x01"
                    and struct.unpack_from(">H", r, 6)[0] == address and r[8] == count):
                return r[9:9 + count]
        raise TimeoutError("the controller did not answer")

    def read(self):
        out = b""
        while len(out) < LIGHT_LENGTH:
            count = min(CHUNK, LIGHT_LENGTH - len(out))
            out += self._read_chunk(LIGHT_OFFSET + len(out), count)
        light_offset(out)
        return out

    def write(self, new, old):
        changed = [i for i in range(LIGHT_LENGTH) if new[i] != old[i]]
        if not changed:
            return
        start, end = changed[0], changed[-1] + 1
        for i in range(start, end, CHUNK):
            data = new[i:min(i + CHUNK, end)]
            self._send(0x21, 1, LIGHT_OFFSET + i, len(data), data)
            time.sleep(0.02)

    def aim(self):
        """Where the colours of a steady light are, for `paint`."""
        section = self.read()
        o = light_offset(section)
        if section[o] != 1:
            raise RuntimeError("another light effect is active")
        return LIGHT_OFFSET + o + 4

    def paint(self, place, colours):
        """Only the colours, many times a second: three bytes for each of the eight lights."""
        self._send(0x21, 1, place, 24, colours)

    def painted(self, place, colours):
        return self._read_chunk(place, 24) == colours

    def motors(self):
        self.read()  # fails if this firmware stores its settings in another layout
        values = self._read_chunk(MOTOR_OFFSET, MOTOR_LENGTH)
        if max(values) > 100:
            raise RuntimeError("unknown vibration layout")
        return values

    def set_motors(self, percent):
        """Lasts until the controller loses power; the stored value is left alone."""
        wanted = bytes([percent]) * MOTOR_LENGTH
        if self.motors() == wanted:
            return
        self._send(0x21, 1, MOTOR_OFFSET, MOTOR_LENGTH, wanted)
        time.sleep(0.02)
        if self._read_chunk(MOTOR_OFFSET, MOTOR_LENGTH) != wanted:
            raise RuntimeError("the controller did not keep the new strength")


def set_logo(lights):
    found = find_hid("00000CF2:00005130", 0xFF5A, ("feature", 0xA4), 10)
    if not found:
        raise RuntimeError("logo light not found")
    fd = os.open(found[0], os.O_RDWR | os.O_CLOEXEC)
    try:
        listing = bytearray([0xA1]) + bytearray(10)
        fcntl.ioctl(fd, _ioc(3, 0x07, 11), listing)
        if not 1 <= listing[1] <= 9 or 0x80 not in listing[2:2 + listing[1]]:
            raise RuntimeError("logo light not listed")

        def can(mode):
            """Ask the chip which effects this light has. Reading that changes nothing you can see."""
            try:
                fcntl.ioctl(fd, _ioc(3, 0x06, 2), bytes([0xA2, 0x80]))
                answer = bytearray([0xA3]) + bytearray(8)
                fcntl.ioctl(fd, _ioc(3, 0x07, 9), answer)
            except OSError as e:
                decky.logger.warning("logo effects unknown: %s", e)
                return False
            effects = int.from_bytes(answer[5:9], "little")
            decky.logger.info("logo effects: %s", answer.hex())
            return answer[0] == 0xA3 and answer[1] == 0x80 and bool(effects >> (mode - 1) & 1)

        mode = light.logo_mode(lights["effect"], can)
        level = 0 if mode == 1 else lights["logo_brightness"]
        packet = bytes([0xA4, 0x80, mode, level, min(9, max(1, lights["speed"] // 2)) if mode in light.ASK_FIRST else lights["speed"] // 2,
                        1 if mode in light.ASK_FIRST else 0]) + rgb(lights["logo"]) + b"\x01\x00"
        fcntl.ioctl(fd, _ioc(3, 0x06, 11), packet)
    finally:
        os.close(fd)


class PowerController:
    def __init__(self):
        self.fd = None
        self.length = 0

    def close(self):
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None

    def open(self):
        if self.fd is not None:
            return
        found = find_hid(HID_ID, 0xFF05, ("feature", REPORT_ID), 28)
        if found:
            self.fd = os.open(found[0], os.O_RDWR | os.O_CLOEXEC)
            self.length = found[1]
            return
        raise RuntimeError("power controller not found")

    def transact(self, command, fields):
        """Asks again if the answer was meant for another program. Nothing asked here does harm twice."""
        for left in (2, 1, 0):
            try:
                return self._transact(command, fields)
            except RuntimeError as e:
                if not left or not str(e).startswith("unexpected reply"):
                    raise
                time.sleep(0.05)

    def _transact(self, command, fields):
        self.open()
        payload = bytearray(self.length)
        payload[0:4] = b"\x00\xA0" + struct.pack("<H", command)
        for offset, value in fields.items():
            payload[offset] = value
        size = self.length + 1
        try:
            fcntl.ioctl(self.fd, _ioc(3, 0x06, size), bytes([REPORT_ID]) + bytes(payload))
            time.sleep(0.02)
            reply = bytearray([REPORT_ID]) + bytearray(self.length)
            fcntl.ioctl(self.fd, _ioc(3, 0x07, size), reply)
        except OSError:
            self.close()  # e.g. re-enumerated after sleep; reopen next time
            raise
        reply = bytes(reply[1:])
        if reply[0:4] != b"\x00\xE0" + struct.pack("<H", command):
            raise RuntimeError("unexpected reply: " + reply[:8].hex(" "))
        return reply

    def mode(self):
        return NAMES.get(self.transact(1, {4: 0x02})[4])

    def set_mode(self, name):
        self.transact(1, {4: 0x01, 5: MODE_NUMBERS[name]})
        time.sleep(0.2)
        actual = self.mode()
        if actual != name:
            raise RuntimeError(f"asked for {name}, but the device reports {actual}")

    def fan(self, index):
        rpm = struct.unpack_from("<H", self.transact(8, {4: 0x02, 5: index}), 7)[0]
        return rpm if rpm <= 15000 else None


    def charge_limit(self):
        """Percent, with 100 meaning no limit."""
        reply = self.transact(0x0B03, {4: 2, 5: 3})
        if reply[5:9] == b"\xff" * 4:
            return 100  # never set
        if reply[4] != 0 or reply[5] != 3 or reply[6] > 1:
            raise RuntimeError("unexpected charge reply: " + reply[:9].hex(" "))
        return reply[7] if reply[6] else 100

    def set_charge_limit(self, percent):
        if not 60 <= percent <= 100:
            raise ValueError("charge limit must be 60-100")
        on = percent < 100
        self.transact(0x0B03, {4: 1, 5: 3, 6: int(on), 7: percent, 8: percent - 5 if on else 50})
        actual = self.charge_limit()
        if actual != percent:
            raise RuntimeError(f"asked for {percent} %, but the device reports {actual} %")


def cpu_temp():
    base = "/sys/class/hwmon"
    if not os.path.isdir(base):
        return None
    for node in os.listdir(base):
        if read_text(f"{base}/{node}/name") == "coretemp":
            value = read_text(f"{base}/{node}/temp1_input")
            return round(int(value) / 1000) if value else None
    return None


def systemctl(*args):
    # A clean environment: Decky's bundled libraries break system programs otherwise.
    return subprocess.run(["/usr/bin/systemctl", *args], env={"PATH": "/usr/bin:/bin"},
                          capture_output=True, text=True, timeout=15)


class Plugin:
    game = game_watch = None  # the running game, as far as profiles are concerned

    async def _main(self):
        self.ec = PowerController()
        self.lock = asyncio.Lock()
        self.path = os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "settings.json")
        self.light_lock, self.light_change = asyncio.Lock(), asyncio.Lock()
        self.ambient = ambient.Ambient(decky.DECKY_USER, self.light_lock, RingLights)
        self.nap = ambient.Nap(self.ambient, self._ambient_again, lambda text: decky.logger.info("sleep: %s", text))
        self.xess = Xess(decky.DECKY_USER, decky.DECKY_USER_HOME, decky.DECKY_PLUGIN_SETTINGS_DIR,
                         decky.DECKY_PLUGIN_LOG_DIR)
        self.xess_task = None
        self.opti = Optiscaler(decky.DECKY_USER, decky.DECKY_USER_HOME, decky.DECKY_PLUGIN_LOG_DIR)
        self.opti_lock, self.live_lock = asyncio.Lock(), asyncio.Lock()
        self.keyboard, self.key_lock = Keyboard(), asyncio.Lock()
        self.button_lock, self.button_trial, self.button_error = asyncio.Lock(), None, None
        self.takeovers = []
        next_check = next_games = time.monotonic() + 60  # let the network come up first
        self.games = XessGames(decky.DECKY_PLUGIN_SETTINGS_DIR)
        self.games_task, looked = None, False
        self.feedback, self.draft = Feedback(decky.DECKY_USER), None
        self.updater = Updater(decky.DECKY_USER, os.path.dirname(os.path.abspath(__file__)))
        self.update_lock, self.update_task, next_update = asyncio.Lock(), None, next_check
        self.original = os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "original-lighting.bin")
        self.settings = {"keep": False, "mode": None, "lights": dict(DEFAULT_LIGHTS), "strength": None, "soft": 0, "overlay": False, "vrr": False, "vrr_auto": True, "vrr_held": [], "dock_vrr": False, "pad_off": [], "dock_vrr_screen": None, "screen_off": False, "home_quiet": False, "cpu_boost": "on", "gpu_min": 0, "gpu_before": None, "dock": dict(DEFAULT_DOCK), "home_freeze": False, "badge": True, "collections": [], "auto_update": False, "bad_update": None, "picture": dict(picture.NEUTRAL), "picture_own": None, "picture_is_own": False, "wake": False, "quiet_sleep": dict(quiet_sleep.OFF), "clock": True, "hibernate": 0, "buttons": None, "profiles": {}, "before": None, "boost_left": False,
                         "custom": {"watts": 15, "boost": 15, "speed": "balanced"}, "fan": "auto", "curve": list(curve.DEFAULT), "boot": None, "stock": None}
        self.meter, self.gpu, self.boost_error = power.Meter(), power.Graphics(), None
        self.clock_error = None
        self.rumble_pad, self.softener, self.pad_strength = None, rumble.Softener(), 50
        self.supported = (read_text("/sys/class/dmi/id/sys_vendor") == VENDOR
                          and read_text("/sys/class/dmi/id/product_name") == PRODUCT)
        try:
            with open(self.path) as f:
                stored = json.load(f)
            lights = self._clean_lights(stored.pop("lights", {}))
            if stored.pop("cool", False):
                stored.setdefault("cpu_boost", "capped")  # a switch in the test version 0.32
            self.settings.update(stored, lights=lights)
            self.settings.pop("rumble", None)  # before 0.14 this only scaled what Linux sends, which could not be felt
            if self.settings["strength"] is not None:
                self.settings["strength"] = min(100, max(0, int(self.settings["strength"])))
            self.settings["custom"] = self._clean_custom(self.settings["custom"])
            self.settings.pop("fans", None)  # one choice per mode, only in 0.13.1
            if self.settings["fan"] == "turbo":
                self.settings["fan"] = "balance"  # until 0.29.0; whoever chose it wanted the fastest
            if self.settings["fan"] not in FAN_CHOICES:
                self.settings["fan"] = "auto"
            try:
                self.settings["curve"] = curve.clean(self.settings["curve"])
            except (ValueError, TypeError):
                self.settings["curve"] = list(curve.DEFAULT)
            if self.settings["mode"] == "balance":
                self.settings["mode"] = "balanced"  # its name before 0.13
            self.settings["picture"] = picture.clean(self.settings["picture"])
            if self.settings["picture_own"] is not None:
                self.settings["picture_own"] = picture.clean(self.settings["picture_own"])
            try:
                self.settings["dock"] = self._clean_dock(self.settings["dock"])
            except (ValueError, TypeError, AttributeError):
                self.settings["dock"] = dict(DEFAULT_DOCK)
            if self.settings["hibernate"] not in hibernate.CHOICES:
                self.settings["hibernate"] = 0
            try:
                self.settings["quiet_sleep"] = quiet_sleep.clean(self.settings["quiet_sleep"])
            except AttributeError:
                self.settings["quiet_sleep"] = dict(quiet_sleep.OFF)
            if self.settings["cpu_boost"] not in power.BOOSTS:
                self.settings["cpu_boost"] = "on"
            if self.settings["gpu_min"] not in power.CLOCKS:
                self.settings["gpu_min"] = 0
            if self.settings["soft"] not in rumble.BURSTS:
                self.settings["soft"] = 0
            self.settings["profiles"] = profile.clean(self.settings["profiles"], MODES, FAN_CHOICES, self._clean_custom)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        self.screen, self.screen_task, self.screen_retry, self.screen_error, self.dark, self.lowest, self.unlit = (
            screen.ScreenOff(power.charging), None, 0, None, False, False, False)
        self.profile_lock, self.buttons_due = asyncio.Lock(), False
        self.button_watch = asyncio.create_task(self._watch_buttons())
        self.limit_watch = asyncio.create_task(self._watch_limits())
        self.curve = curve.Curve(decky.DECKY_PLUGIN_SETTINGS_DIR, self._curve_points, cpu_temp, self._fan_speeds,
                                 self._no_curve, decky.logger.info)
        self.vrr_lock, self.vrr_ready = asyncio.Lock(), False
        self.away_lock = asyncio.Lock()
        self.picture, self.picture_lock, self.picture_error = picture.Picture(decky.DECKY_USER), asyncio.Lock(), None
        self.away = away.Away(decky.DECKY_USER, self.picture.display, lambda: self.settings["home_freeze"], self._enforce)
        self.dock = dock.Dock(dock.Screens(decky.DECKY_USER, self.picture.display), lambda: self.settings["dock"], self._enforce,
                              lambda text: decky.logger.info("docked mode: %s", text))
        self.dock_vrr = dockvrr.DockVrr(decky.DECKY_PLUGIN_SETTINGS_DIR, lambda: self.settings["dock_vrr"], self.settings["dock_vrr_screen"],
                                        lambda target: self._keep("dock_vrr_screen", target), lambda: self._keep("dock_vrr", False),
                                        lambda text: decky.logger.info("vrr through a dock: %s", text))
        self.colour_filter = None  # Steam's own, "" for none. The panel tells; until then the picture is left alone
        if self.supported:
            try:
                self.vrr_ready = vrr.possible() and bool(await asyncio.to_thread(vrr.panel))
                if self.vrr_ready and self.settings["vrr"] and not await asyncio.to_thread(vrr.chosen):
                    self.settings["vrr"] = False  # undone by hand
                    self._save()
                if self.vrr_ready and not self.settings["vrr"]:
                    await asyncio.to_thread(vrr.tidy)
            except Exception as e:
                decky.logger.warning("vrr: %s", e)
        self.wake, self.wake_lock = wake.Wake(lambda text: decky.logger.info("wake: %s", text)), asyncio.Lock()
        if self.supported and self.settings["wake"]:
            await self.wake.start()
        self.quiet_lock, self.quiet_errors = asyncio.Lock(), {}
        if self.supported:
            await asyncio.to_thread(self._quiet_again)
        self.pad = pad.Pad(self.settings["pad_off"], lambda taken: self._keep("pad_off", taken), lambda text: decky.logger.info("controller: %s", text))
        if self.supported:
            self.pad.start()
        self.clock = clock.Clock(lambda text: decky.logger.info("clock: %s", text), self.settings["clock"])
        if self.supported:
            await self.clock.start()
            await self.nap.start()  # for the sound, also without Ambilight
        self.hibernate = hibernate.Hibernate(lambda: self.settings["hibernate"], self._sleeps_on_purpose, lambda text: decky.logger.info("hibernate: %s", text))
        if self.supported and self.settings["hibernate"]:
            self.hibernate_task = asyncio.create_task(self.hibernate.follow())
        self.overlay = Overlay(decky.DECKY_USER, decky.DECKY_USER_HOME)
        if self.supported and self.settings["overlay"]:
            try:
                await asyncio.to_thread(self.overlay.start)
            except Exception as e:
                decky.logger.warning("overlay: %s", e)
        if self.supported:
            try:
                await asyncio.to_thread(self.away.games.recover)
            except Exception as e:
                decky.logger.warning("game standing still: %s", e)
            try:
                self.dock_vrr.start()
            except Exception as e:
                decky.logger.warning("vrr through a dock: %s", e)
            self._follow_away()
            if self._dock_wanted():
                self.dock.start()
            try:
                await self._look_for_game()  # before anything is applied: the plugin may have been restarted during a game
            except Exception as e:
                decky.logger.warning("settings of a game: %s", e)
            self.curve.start()  # only now: it needs to know whether the main menu is shown
            self.game_watch = asyncio.create_task(self._watch_game())
        shake = 5
        relight, asleep = 5, self._time_asleep()  # attempts left; the gamepad can appear late
        last_error = None
        try:
            await asyncio.to_thread(self.updater.started)
            if self.updater.failed:
                decky.logger.error("update to %s did not start, went back to %s", self.updater.failed, self.updater.version)
                self.settings["bad_update"] = self.updater.failed  # not again by itself
                self._save()
        except Exception as e:
            decky.logger.warning("update: %s", e)
        while True:
            try:
                await self._enforce()
                last_error = None
            except Exception as e:
                if str(e) != last_error:
                    decky.logger.warning("could not keep mode: %s", e)
                last_error = str(e)
            if self._time_asleep() - asleep > 1:
                relight, shake, asleep = 5, 5, self._time_asleep()
            await self._show_picture()  # Gamescope forgets it when it restarts
            if relight and self.supported and self.settings["lights"]["enabled"]:
                errors = await self._apply_lights()
                relight = relight - 1 if errors else 0
            if self.supported:
                try:
                    found = await asyncio.to_thread(rumble.find_pad)
                    if found and found[1] != self.rumble_pad:  # it reconnected, for example after sleep
                        self.rumble_pad, shake = found[1], 5
                    if found and shake:
                        shake -= 1
                        await self._apply_rumble()
                        shake = 0
                except Exception as e:
                    decky.logger.warning("vibration: %s", e)
            if self.supported and time.monotonic() > next_check and self.xess_task is None:
                next_check = time.monotonic() + 3600
                if self.xess.status()["installed"] and self.xess.due():
                    self._start_xess("check", quiet=True)
            if (self.supported and (self.settings["badge"] or self.settings["collections"]) and time.monotonic() > next_games
                    and (not self.games_task or self.games_task.done())):
                next_games = time.monotonic() + 3600
                self.games_task = asyncio.create_task(self._refresh_games(not looked))
                looked = True
            if self.supported and time.monotonic() > next_update and (not self.update_task or self.update_task.done()):
                next_update = time.monotonic() + 24 * 3600
                self.update_task = asyncio.create_task(self._look_for_update())
            await asyncio.sleep(RECHECK_SECONDS)

    async def _look_for_update(self):
        try:
            async with self.update_lock:
                await asyncio.to_thread(self.updater.check)
        except Exception as e:
            decky.logger.info("looking for an update: %s", e)
            return
        new = self.updater.status()["new"]
        if new and not self.settings["auto_update"]:
            await decky.emit("plugin_update", new)

    async def get_update(self, look=False):
        """look: ask GitHub now, instead of the daily check"""
        if look and self.supported and not self.update_lock.locked():
            try:
                async with self.update_lock:
                    await asyncio.to_thread(self.updater.check)
            except Exception:
                pass  # in the status
        return {**self.updater.status(), "auto": self.settings["auto_update"], "bad": self.settings["bad_update"], "busy": self.update_lock.locked()}

    async def set_auto_update(self, on):
        self.settings["auto_update"] = bool(on)
        self._save()
        return {"ok": True, "error": None}

    async def install_update(self, by_itself=False):
        """Restarts Decky. The old version comes back if the new one does not start."""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        if self.update_lock.locked():
            return {"ok": False, "error": "already busy"}
        # Only watching the power button during a download is no reason to wait: unloading gives it back.
        busy = ("a download with the screen off" if self.dark or self.lowest or self.unlit
                else "the XeSS XMX driver" if self.xess_task is not None else "OptiScaler" if self.opti_lock.locked()
                else "new buttons being tried" if self.button_trial else None)
        if busy:
            return {"ok": False, "error": f"busy with {busy}. Try again later"}
        if by_itself and (not self.settings["auto_update"] or self.updater.status()["new"] in (None, self.settings["bad_update"])):
            return {"ok": False, "error": "nothing to do"}
        async with self.update_lock:
            try:
                await asyncio.to_thread(self.updater.install)
            except Exception as e:
                decky.logger.error("update: %s", e)
                return {"ok": False, "error": str(e) or type(e).__name__}
        decky.logger.info("updating to %s", self.updater.latest["version"])
        return {"ok": True, "error": None}

    async def _refresh_games(self, look):
        """The XeSS list: once a week from GitHub, and once per start from the installed games."""
        changed = False
        if look:
            found = (await self._opti(self.opti.tool, "with_xess"))["result"]
            changed = bool(found) and await asyncio.to_thread(self.games.remember, found)
        if self.games.due():
            try:
                changed = await asyncio.to_thread(self.games.update, self.xess.curl) or changed
            except Exception as e:  # tried again in an hour
                decky.logger.info("list of XeSS games: %s", e)
        if changed:
            await decky.emit("xess_games")

    @staticmethod
    def _time_asleep():
        return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()

    @staticmethod
    def _clean_lights(values):
        # Before 0.13.3 there was one brightness for both.
        values = {"logo_brightness": values.get("brightness", DEFAULT_LIGHTS["logo_brightness"]), **values}
        lights = {**DEFAULT_LIGHTS, **{k: v for k, v in values.items() if k in DEFAULT_LIGHTS}}
        lights["enabled"] = bool(lights["enabled"])
        for key in ("brightness", "logo_brightness"):
            lights[key] = min(100, max(0, int(lights[key])))
        lights["speed"] = min(20, max(0, int(lights["speed"])))
        if lights["effect"] not in light.EFFECTS:
            raise ValueError("unknown effect")
        for key in ("left", "right", "logo", "second"):
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", lights[key]):
                raise ValueError("bad colour")
        return lights

    def _write_rings(self, lights):
        with RingLights() as rings:
            before = rings.read()
            if lights["enabled"]:
                if not os.path.exists(self.original):
                    os.makedirs(os.path.dirname(self.original), exist_ok=True)
                    with open(self.original, "wb") as f:
                        f.write(before)
                after = edit_lighting(before, lights)
            elif os.path.exists(self.original):
                with open(self.original, "rb") as f:
                    after = f.read()
                light_offset(after)
            else:
                return
            rings.write(after, before)
            if rings.read() != after:
                raise RuntimeError("the controller did not keep the new colours")

    async def _apply_lights(self):
        async with self.light_change:
            await self.ambient.stop()
            errors = await self._write_lights()
            if not errors:
                await self._follow_screen()
            return errors

    async def _follow_screen(self):
        lights = self.settings["lights"]
        if lights["enabled"] and lights["effect"] == "screen":
            await self.nap.start()  # before Ambilight: it must let go of the screen when the device goes to sleep
            if not self.unlit:
                self.ambient.start()

    async def _ambient_again(self):
        async with self.light_change:
            await self._follow_screen()

    async def _write_lights(self):
        errors = []
        async with self.light_lock:
            lights = dict(self.settings["lights"])
            # The logo can't be read, so without colours of our own there would be no way back for it.
            jobs = [("Joysticks", self._write_rings)] + ([("Logo", set_logo)] if lights["enabled"] else [])
            if self.unlit:
                lights.update(enabled=True, effect="off")
            for name, job in jobs:
                try:
                    await asyncio.to_thread(job, lights)
                except Exception as e:
                    decky.logger.error("%s lighting: %s", name, e)
                    errors.append(f"{name}: {e}")
        return errors

    async def set_lights(self, lights):
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        try:
            self.settings["lights"] = self._clean_lights(lights)
        except (ValueError, TypeError) as e:
            return {"ok": False, "error": str(e)}
        self._save()
        errors = await self._apply_lights()
        return {"ok": not errors, "error": "; ".join(errors) or None}

    async def _apply_rumble(self):
        strength, soft = self.settings["strength"], self.settings["soft"]
        # Linux passes everything on at full strength, or nothing at all; the controller does the rest.
        await asyncio.to_thread(self.softener.set, 0 if strength == 0 else 100, soft)

        def job():
            with RingLights() as pad:
                if strength:
                    pad.set_motors(strength)
                return max(pad.motors())

        async with self.light_lock:  # the same connection as the lights
            self.pad_strength = await asyncio.to_thread(job)

    async def set_rumble(self, percent, soft):
        percent, soft = int(percent), int(soft)
        if not self.supported or not 0 <= percent <= 100 or soft not in rumble.BURSTS:
            return {"ok": False, "error": "not supported"}
        self.settings["strength"], self.settings["soft"] = percent, soft
        self._save()
        try:
            await self._apply_rumble()
        except Exception as e:
            decky.logger.error("vibration: %s", e)
            return {"ok": False, "error": str(e)}
        return {"ok": True, "error": None}

    async def _watch_buttons(self):
        """Bazzite's overlay (OpenGamepadUI) loads its own buttons when it starts and whenever a game opens or closes."""
        path, full = None, 0
        if self.supported and not self._now("buttons"):
            await self._fit_buttons()  # left by a game's own settings, if the plugin was stopped during the game
        while True:
            if self.supported and self._now("buttons") and not self.button_trial:
                try:
                    path = path or await asyncio.to_thread(buttons.device)
                    same = await asyncio.to_thread(buttons.loaded_name, path) == buttons.NAME
                except Exception:
                    path, same = None, False  # InputPlumber restarted
                if not same or time.monotonic() > full:
                    await self._keep_buttons()
                    full = time.monotonic() + 30
            await asyncio.sleep(BUTTON_SECONDS)

    async def _keep_buttons(self):
        """Put the chosen buttons back when something else replaced them."""
        async with self.button_lock:
            wanted = self._now("buttons")
            if self.button_trial or not wanted:
                return
            try:
                name, loaded = await asyncio.to_thread(buttons.read)
                if name == buttons.NAME and loaded == wanted:
                    await asyncio.to_thread(buttons.resume, loaded)
                elif re.search("mouse", name, re.I):
                    pass  # mouse mode, chosen by the user; the buttons come back when it ends
                else:
                    now = time.monotonic()
                    self.takeovers = [t for t in self.takeovers if now - t < 60]
                    if len(self.takeovers) >= 6:
                        raise RuntimeError(f'another program keeps changing the buttons ("{name}")')
                    self.takeovers.append(now)
                    if name not in ("Default", buttons.NAME) and await asyncio.to_thread(buttons.old_service):
                        await asyncio.to_thread(systemctl, "disable", "--now", buttons.OLD_SERVICE)
                    await asyncio.to_thread(buttons.apply, wanted)
                    decky.logger.info('buttons restored (was "%s")', name)
                self.button_error = None
            except Exception as e:
                if str(e) != self.button_error:
                    decky.logger.warning("buttons: %s", e)
                self.button_error = str(e)

    async def _fit_buttons(self):
        """The wanted buttons may have changed with the game."""
        self.buttons_due = bool(self.button_trial)  # then once the trial is over
        if self.buttons_due:
            return
        if self._now("buttons"):
            self.takeovers = []
            return await self._keep_buttons()
        async with self.button_lock:
            try:
                if await asyncio.to_thread(lambda: buttons.loaded_name(buttons.device())) == buttons.NAME:
                    await asyncio.to_thread(buttons.apply, {})
            except Exception as e:
                decky.logger.info("buttons: %s", e)

    async def get_buttons(self):
        trial = self.button_trial
        result = {"map": {}, "left": None, "error": self.button_error}
        if not self.supported:
            return {**result, "error": "not supported"}
        if trial:
            return {**result, "map": trial["map"], "left": max(0, round(trial["until"] - time.monotonic()))}
        if self._now("buttons") is not None:
            return {**result, "map": self._now("buttons")}
        try:
            result["map"] = (await asyncio.to_thread(buttons.read))[1]
        except Exception as e:
            result["error"] = str(e)
        return result

    async def try_buttons(self, mapping):
        """Use new buttons, and go back by itself unless keep_buttons follows: a mistake could make the menu unusable."""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        async with self.button_lock:
            trial = self.button_trial
            fresh = trial is None
            try:
                mapping = buttons.clean(mapping)
                if fresh:
                    trial = {"game": self.game if self._own() is not None else None, "before": await asyncio.to_thread(buttons.snapshot), "old": await asyncio.to_thread(buttons.old_service)}
                    if trial["old"]:
                        await asyncio.to_thread(systemctl, "stop", buttons.OLD_SERVICE)
                self.button_trial = trial
                await asyncio.to_thread(buttons.apply, mapping)
            except Exception as e:
                decky.logger.error("buttons: %s", e)
                if trial:
                    await self._undo_buttons()
                return {"ok": False, "error": str(e)}
            if not fresh:
                trial["task"].cancel()
            trial.update(map=mapping, until=time.monotonic() + TRIAL_SECONDS, task=asyncio.create_task(self._button_timer()))
        return {"ok": True, "error": None}

    async def _button_timer(self):
        await asyncio.sleep(TRIAL_SECONDS)
        async with self.button_lock:
            await self._undo_buttons()

    async def _undo_buttons(self):
        trial, self.button_trial = self.button_trial, None
        if not trial:
            return
        if trial.get("task") and trial["task"] is not asyncio.current_task():
            trial["task"].cancel()
        try:
            await asyncio.to_thread(buttons.load, trial["before"])
        except Exception as e:
            decky.logger.error("buttons: could not go back: %s", e)
            self.button_error = str(e)
        if trial["old"]:
            await asyncio.to_thread(systemctl, "start", buttons.OLD_SERVICE)
        if self.buttons_due:
            self.button_task = asyncio.create_task(self._fit_buttons())  # it needs the lock that is held here

    async def finish_buttons(self, keep):
        async with self.button_lock:
            trial = self.button_trial
            if not trial:
                return {"ok": False, "error": "The buttons already went back to how they were"}
            if not keep:
                await self._undo_buttons()
                return {"ok": True, "error": None}
            trial["task"].cancel()
            self.button_trial = None
            theirs = self.settings["profiles"].get(str(trial["game"])) if trial["game"] else None
            (theirs["own"] if theirs else self.settings)["buttons"], self.button_error = trial["map"], None
            self._save()
            if self.buttons_due:  # another game by now
                self.button_task = asyncio.create_task(self._fit_buttons())
            if trial["old"]:  # from now on the plugin does this
                try:
                    await asyncio.to_thread(systemctl, "disable", buttons.OLD_SERVICE)
                except Exception as e:
                    decky.logger.warning("could not turn off the old button script: %s", e)
        return {"ok": True, "error": None}

    async def test_rumble(self, real):
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        try:
            await asyncio.wait_for(asyncio.to_thread(rumble.play, bool(real)), 40)
        except Exception as e:
            decky.logger.error("vibration test (real=%s): %r", real, e)
            return {"ok": False, "error": str(e) or type(e).__name__}
        return {"ok": True, "error": None}

    async def set_charge(self, percent):
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        async with self.lock:
            try:
                await asyncio.to_thread(self.ec.set_charge_limit, int(percent))
            except Exception as e:
                decky.logger.error("charge limit: %s", e)
                return {"ok": False, "error": str(e)}
        return {"ok": True, "error": None}

    def _start_xess(self, action, quiet=False):
        self.xess.step = "Starting"

        async def job():
            try:
                await asyncio.to_thread(self.xess.run, action)
                if self.xess.error:
                    decky.logger.error("xess %s: %s", action, self.xess.error)
                    if quiet:
                        self.xess.error = None  # a failed background check is not worth showing
                status = self.xess.status()
                if quiet and status["update"] and self.xess.state["announced"] != status["latest"]:
                    self.xess.state["announced"] = status["latest"]
                    self.xess.save()
                    await decky.emit("xess_update", status["latest"])
            finally:
                self.xess_task = None

        self.xess_task = asyncio.create_task(job())

    async def get_xess(self):
        return await asyncio.to_thread(self.xess.status) if self.supported else None

    async def xess_action(self, action):
        if not self.supported or action not in ("check", "install", "uninstall"):
            return False
        if self.xess_task is not None:
            return False
        self._start_xess(action)
        return True

    async def _opti(self, function, *args):
        """Looking things up never waits for, or blocks, an installation."""
        if not self.supported:
            return {"ok": False, "error": "not supported", "result": None}
        try:
            return {"ok": True, "error": None, "result": await asyncio.to_thread(function, *args)}
        except Exception as e:
            decky.logger.error("optiscaler: %s", e)
            return {"ok": False, "error": str(e), "result": None}

    async def _opti_change(self, function, *args):
        """Only one change to a game at a time."""
        # Saving settings takes a moment and can wait or be waited for; an install can not.
        saving = args[:1] in (("save",), ("switch",)) or function == self.opti.patcher
        if self.opti_lock.locked() and not saving and self.opti.step != "Saving":
            return {"ok": False, "error": f"Please wait, still busy: {self.opti.step}", "result": None}
        async with self.opti_lock:
            self.opti.step = "Saving" if saving else "Starting"
            try:
                return await self._opti(function, *args)
            finally:
                self.opti.step = None

    async def opti_games(self):
        return await self._opti(self.opti.tool, "games")

    async def opti_inspect(self, appid):
        return await self._opti(self.opti.tool, "inspect", int(appid))

    async def set_badge(self, on):
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        self.settings["badge"] = bool(on)
        self._save()
        return {"ok": True, "error": None}

    async def xess_badge(self, appid):
        """For the badge on a game's page in Steam."""
        if not self.supported or not self.settings["badge"]:
            return False
        if int(appid) in self.games.known():
            return True
        if (await self._opti(self.opti.tool, "has_xess", int(appid)))["result"] is not True:
            return False
        await asyncio.to_thread(self.games.remember, [appid])
        return True

    async def xess_collection(self):
        """The Steam collections the panel made, one per Steam account, and the games that belong in them."""
        return {"ours": self.settings["collections"], "games": self.games.known() if self.supported else []}

    async def save_xess_collection(self, collection, games):
        """Remember a collection as ours, or forget it (games = None). Only these are ever changed or deleted."""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        if not isinstance(collection, str) or not 0 < len(collection) <= 100:
            return {"ok": False, "error": "unexpected collection"}
        others = [c for c in self.settings["collections"] if c["id"] != collection]
        self.settings["collections"] = others + ([{"id": collection, "games": [int(a) for a in games]}] if games is not None else [])
        self._save()
        return {"ok": True, "error": None}

    async def xess_games(self):
        """For the badges on the covers in the library."""
        return self.games.known() if self.supported and self.settings["badge"] else []

    async def opti_install(self, appid, folder, dll, upscaler, nightly=False):
        return await self._opti_change(self.opti.install, appid, folder, dll, upscaler, nightly is True)

    async def opti_remove(self, appid):
        return await self._opti_change(self.opti.tool, "remove", int(appid))

    async def opti_settings(self, appid):
        return await self._opti(self.opti.tool, "settings", int(appid))

    async def opti_save(self, appid, sharpness, ratio, fps, fg, fg_source, hud, spoof):
        return await self._opti_change(self.opti.tool, "save", int(appid), sharpness, ratio, bool(fps), int(fg),
                                       fg_source, bool(hud), bool(spoof))

    async def opti_patcher(self, appid, on):
        return await self._opti_change(self.opti.patcher, int(appid), bool(on))

    async def opti_live(self, appid, changes):
        """The settings of the running game; changes (may be empty) are applied right away."""
        async with self.live_lock:
            return await self._opti(self.opti.live, int(appid), changes)

    async def opti_switch(self, appid, upscaler, running):
        async with self.live_lock:
            return await self._opti_change(self.opti.tool, "switch", int(appid), upscaler, bool(running))

    async def press_key(self, virtual_key):
        async with self.key_lock:
            return await self._opti(self.keyboard.press, int(virtual_key))

    async def opti_step(self):
        return None if self.opti.step == "Saving" else self.opti.step  # the panel reloads after a step

    async def _uninstall(self):
        try:
            await asyncio.to_thread(self._unlimit)
        except Exception as e:
            decky.logger.warning("power limit: %s", e)
        try:
            await self._show_picture(dict(picture.NEUTRAL))
            await asyncio.to_thread(self.overlay.remove)
            if self.settings["vrr"]:
                await asyncio.to_thread(vrr.turn_off)
            if self.settings["hibernate"]:
                await asyncio.to_thread(hibernate.remove)
            for name in (n for n, on in self.settings["quiet_sleep"].items() if on):
                await asyncio.to_thread(quiet_sleep.use, name, False)
            if dockvrr.loaded() and not dockvrr.docks():
                await asyncio.to_thread(dockvrr.unload)  # with a screen connected it stays until the next restart
        except Exception as e:
            decky.logger.warning("overlay or vrr: %s", e)
        if self.supported and (self.settings["buttons"] or self.settings["profiles"]):
            await asyncio.to_thread(buttons.apply, {})

    @staticmethod
    def _hang_up():
        """Decky 4.0.0 closes its connection to a plugin that stops, but its loop in here (_listen_for_method_call) does not
        notice: it goes round forever, nothing else gets a turn, and nothing would be put back. So end that loop."""
        for task in asyncio.all_tasks():
            if getattr(task.get_coro(), "__qualname__", "").endswith("._listen_for_method_call"):
                task.cancel()

    async def _unload(self):
        """Decky kills the plugin after 5 seconds. So the important steps come first, and none can hold up the others."""
        self._hang_up()  # before the first await
        seconds = asyncio.get_running_loop().time
        end = seconds() + UNLOAD_SECONDS

        async def step(name, job, most=1.0):
            began, task = seconds(), asyncio.ensure_future(job)
            done, _ = await asyncio.wait([task], timeout=max(0.05, min(most, end - began)))
            if not done:  # it may go on meanwhile
                decky.logger.warning("stopping: %s takes longer than %.1f s", name, seconds() - began)
            elif not task.cancelled() and task.exception():
                decky.logger.warning("stopping: %s: %s", name, task.exception())

        async def lights():
            if self.screen_task and not self.screen_task.done():
                self.screen.stop = True
                await self.screen_task

        async def back():
            async with self.button_lock:
                await self._undo_buttons()
                if self.supported and mapping:
                    await asyncio.to_thread(buttons.pause, mapping)

        mapping, boosting, own = self._now("buttons"), self._now("cpu_boost"), self._own()
        if self.game_watch:
            self.game_watch.cancel()
        self.ambient.closed = True
        await step("the game", self.away.stop())  # before anything else: a game must not stay frozen
        await step("Ambilight", self.ambient.stop(), 2)
        await step("the screen", lights())
        self.button_watch.cancel()
        self.limit_watch.cancel()
        for task in (self.games_task, self.update_task):
            if task:
                task.cancel()
        # Without the plugin there is no way to change these back
        await step("the picture", self._show_picture(dict(picture.NEUTRAL)))
        if own:
            self.game = None
            await step("the normal power mode", self._enforce())
        await step("the graphics clock", asyncio.to_thread(self._keep_clock, True))
        if self.supported and boosting != "on":
            await step("CPU boost", asyncio.to_thread(power.set_boost, "on"), 1.5)
        await step("the built-in controller", self.pad.stop(), 2)
        await step("the buttons", back())
        await step("the sleep watch", self.nap.stop())
        await step("wake", self.wake.stop())  # nobody would turn the controllers off before sleep
        await step("the clock", self.clock.stop())
        await step("hibernation", self.hibernate.leave())
        await step("docked mode", self.dock.stop())
        await step("VRR through a dock", self.dock_vrr.stop())
        await step("the fans", self.curve.stop())  # the driver lets go by itself after 10 seconds
        await step("the overlay", asyncio.to_thread(self.overlay.stop))
        await step("rumble", asyncio.to_thread(self.softener.close))
        self.feedback.cancel()
        self.keyboard.close()
        self.opti.stop()
        self.xess.stop()
        self.ec.close()
        decky.logger.info("stopped in %.1f s", seconds() - end + UNLOAD_SECONDS)

    def _own(self):
        """-> what is different for the running game, or None if it has no settings of its own"""
        found = self.settings["profiles"].get(str(self.game)) if self.game else None
        return found["own"] if found and found["on"] else None

    def _now(self, name):
        """A setting as it is used now: the game's own, or the normal one"""
        own = self._own()
        return own[name] if own is not None and name in own else self.settings[name]

    def _put(self, **values):
        """What is changed while a game has its own settings is only for that game."""
        own = self._own()
        (self.settings if own is None else own).update(values)

    async def _change(self, change):
        """change() makes other settings count: another game, or its own settings turned on or off. -> what went wrong, or None"""
        wrong = None
        async with self.lock:
            fan = self._now("fan")
            change()
            self._save()
            if self._now("fan") != fan:
                self.curve.again()
            try:
                await asyncio.to_thread(self._keep_clock)
                await asyncio.to_thread(self._keep_boost)  # first: the processor speed depends on it
                if mode := self._active():
                    await asyncio.to_thread(self._use, mode)
                else:
                    await asyncio.to_thread(self._go_back)
            except Exception as e:
                decky.logger.warning("settings of a game: %s", e)
                wrong = str(e) or type(e).__name__
        await self.curve.follow()
        await self._show_picture()
        await self._fit_buttons()
        return wrong

    async def _look_for_game(self):
        if not self.settings["profiles"] and not self.game:
            return
        async with self.profile_lock:
            game = profile.newest(await asyncio.to_thread(self.away.games.running))
            if game == self.game:
                return
            before, new = self._own() is not None, self.settings["profiles"].get(str(game), {"on": False})["on"]
            if before or new:
                decky.logger.info("settings: %s", f"those of game {game}" if new else "the normal ones")
                await self._change(lambda: setattr(self, "game", game))
            else:
                self.game = game

    async def _watch_game(self):
        said = None
        while True:
            try:
                await self._look_for_game()
                said = None
            except Exception as e:
                if str(e) != said:
                    decky.logger.warning("settings of a game: %s", e)
                said = str(e)
            await asyncio.sleep(GAME_SECONDS)

    async def set_profile(self, app, on, reset=False):
        """Own settings for the running game. They are kept when turned off; reset forgets them."""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        async with self.profile_lock:
            if int(app) not in (await asyncio.to_thread(self.away.games.running)).values():
                return {"ok": False, "error": "the plugin does not see this game running"}

            def change():
                self.game = int(app)
                old = self.settings["profiles"].get(str(app), {"own": {}})
                self.settings["profiles"][str(app)] = {"on": bool(on), "own": {} if reset else old["own"]}
                if not on and (reset or not old["own"]):
                    del self.settings["profiles"][str(app)]

            wrong = await self._change(change)
        return {"ok": not wrong, "error": wrong}

    def _wanted(self):
        """The mode in use: the game's own, or the normal one."""
        own = self._own()
        return own["mode"] if self.supported and own and "mode" in own else self._normal()

    def _normal(self):
        """The mode for everything else: chosen since the last start, or kept over it."""
        mode = self.settings["mode"]
        if self.supported and mode in MODES and (self.settings["keep"] or self.settings["boot"] == self._boot()):
            return mode
        return None

    def _here(self):
        """The mode for this place: the chosen one, or the one for a TV or monitor."""
        mode = self._wanted()
        return self.settings["dock"]["mode"] if mode and self.dock.docked and self.settings["dock"]["mode"] else mode

    def _active(self):
        """The mode to use now: the one for this place, or Ultra quiet in the main menu if that is less."""
        mode = self._here()
        if mode and self.settings["home_quiet"] and self.away.home and self._plan(mode)[0] > power.MODES["ultra"][0]:
            return "ultra"
        return mode

    def _curve_points(self):
        return self.settings["curve"] if self.supported and self._now("fan") == "curve" and self._active() else None

    def _no_curve(self):
        for values in (self.settings, *(p["own"] for p in self.settings["profiles"].values())):
            if values.get("fan") == "curve":
                values["fan"] = "auto"
        self._save()

    async def _fan_speeds(self):
        def job():
            out = []
            for index in FANS:
                try:
                    out.append(self.ec.fan(index))
                except Exception:
                    out.append(None)
            return out
        async with self.lock:
            return await asyncio.to_thread(job)

    @staticmethod
    def _clean_dock(value):
        value = {**DEFAULT_DOCK, **value}
        if value["lines"] not in dock.SIZES or value["mode"] not in (None, *power.MODES) or value["anticheat"] not in dock.LEVELS:
            raise ValueError("docked setting out of range")
        return {"games": bool(value["games"]), "lines": value["lines"], "mode": value["mode"], "skip": sorted({int(a) for a in value["skip"]}),
                "anticheat": value["anticheat"]}

    def _dock_wanted(self):
        return self.supported and (self.settings["dock"]["games"] or self.settings["dock"]["mode"])

    @staticmethod
    def _dock_problem():
        return system.attempt(dock.possible)[1] or None

    async def set_dock(self, changes):
        """changes: any of games, lines, mode, skip (apps that are left alone) and anticheat"""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        async with self.away_lock:
            try:
                value = self._clean_dock({**self.settings["dock"], **{k: v for k, v in changes.items() if k in DEFAULT_DOCK}})
                if value["games"]:
                    dock.possible()
            except (ValueError, TypeError, AttributeError, RuntimeError) as e:
                return {"ok": False, "error": str(e)}
            self.settings["dock"] = value
            self._save()
            if self._dock_wanted():
                self.dock.start()
            else:
                await self.dock.stop()
        try:
            await self._enforce()
        except Exception as e:
            decky.logger.error("docked mode: %s", e)
            return {"ok": False, "error": str(e)}
        return {"ok": True, "error": None}

    def _follow_away(self):
        if self.settings["home_quiet"] or self.settings["home_freeze"]:
            self.away.start()

    async def _set_away(self, name, on):
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        async with self.away_lock:
            self.settings[name] = bool(on)
            self._save()
            if self.settings["home_quiet"] or self.settings["home_freeze"]:
                self.away.start()
            else:
                await self.away.stop()
            if name == "home_freeze" and not on:
                self.away.games.thaw_all()
        try:
            await self._enforce()
        except Exception as e:
            decky.logger.error("%s: %s", name, e)
            return {"ok": False, "error": str(e)}
        return {"ok": True, "error": None}

    async def set_home_quiet(self, on):
        return await self._set_away("home_quiet", on)

    async def set_home_freeze(self, on):
        return await self._set_away("home_freeze", on)

    async def _enforce(self):
        """Put the chosen mode back if a restart, sleep or another program reset it."""
        async with self.lock:
            await asyncio.to_thread(self._keep_clock)
            if mode := self._active():
                await asyncio.to_thread(self._use, mode)
            else:
                await asyncio.to_thread(self._keep_boost)
                await asyncio.to_thread(self._go_back)

    def _go_back(self):
        """A game had its own power mode, and normally none is chosen: as it was before the game."""
        before = self.settings["before"]
        if not before:
            return
        if before["boot"] == self._boot():
            power.set_speed(before["speed"], self._now("cpu_boost") != "off")
            if self.ec.mode() != before["fans"]:
                self.ec.set_mode(before["fans"])
            power.set_limits(*before["limits"])
        self.settings["before"] = None
        self._save()

    def _keep_boost(self):
        choice = self._now("cpu_boost")
        if not self.supported or choice == "on" and not self.settings["boost_left"]:
            return
        try:
            power.set_boost(choice)
            self.boost_error = None
            self._note_boost()
        except (OSError, ValueError, RuntimeError) as e:  # not a reason to refuse the power mode
            if str(e) != self.boost_error:
                decky.logger.warning("CPU boost: %s", e)
            self.boost_error = str(e)

    def _note_boost(self):
        """Normally boost is left alone when it is on. So remember that a game changed it, also if the plugin is stopped."""
        left = self.settings["cpu_boost"] == "on" and self._now("cpu_boost") != "on"
        if left != self.settings["boost_left"]:
            self.settings["boost_left"] = left
            self._save()

    async def set_cpu_boost(self, choice):
        if not self.supported or choice not in power.BOOSTS:
            return {"ok": False, "error": "not supported"}
        async with self.lock:
            try:
                await asyncio.to_thread(power.set_boost, choice)
            except Exception as e:
                decky.logger.error("set_cpu_boost: %s", e)
                await asyncio.to_thread(self._keep_boost)  # back to the one before
                return {"ok": False, "error": str(e)}
            self._put(cpu_boost=choice)
            self.boost_error = None
            self._note_boost()
            self._save()
        return {"ok": True, "error": None}

    def _keep_clock(self, driver=False):
        """The lowest graphics clock. What the driver had is remembered before the first change. driver: go back to that"""
        saving = self.lowest or self._active() != self._here()  # the screen is off, or Ultra quiet in the main menu
        wanted, before = 0 if driver or saving else self._now("gpu_min"), self.settings["gpu_before"]
        if before and before["boot"] != self._boot():
            before = None  # a restart already took it back
        if not self.supported or not wanted and not before:
            return
        try:
            if wanted and not before:
                self._keep("gpu_before", {"boot": self._boot(), "mhz": power.lowest_clock()})
            power.set_lowest_clock(wanted or before["mhz"])
            if not wanted:
                self._keep("gpu_before", None)
            self.clock_error = None
        except (OSError, ValueError, RuntimeError) as e:  # not a reason to refuse the power mode
            if str(e) != self.clock_error:
                decky.logger.warning("lowest graphics clock: %s", e)
            self.clock_error = str(e)

    async def set_gpu_min(self, mhz):
        if not self.supported or mhz not in power.CLOCKS:
            return {"ok": False, "error": "not supported"}
        async with self.lock:
            self._put(gpu_min=mhz)
            self._save()
            await asyncio.to_thread(self._keep_clock)
        return {"ok": not self.clock_error, "error": self.clock_error}

    async def _watch_limits(self):
        """The firmware writes its own power limits a moment after a mode, charger or fan change."""
        while True:
            await asyncio.sleep(LIMIT_SECONDS)
            async with self.lock:
                try:
                    if (mode := self._active()) or self.lowest:
                        await asyncio.to_thread(self._set_limits, mode)
                except Exception:
                    pass  # _enforce reports it

    @staticmethod
    def _boot():
        return read_text("/proc/sys/kernel/random/boot_id")

    @staticmethod
    def _clean_custom(custom):
        watts, speed = int(custom["watts"]), custom.get("speed", "balanced")
        boost = int(custom.get("boost", watts))
        if (speed not in power.SPEEDS or not power.LOWEST <= watts <= power.HIGHEST
                or not watts <= boost <= power.HIGHEST_BOOST):
            raise ValueError("custom setting out of range")
        return {"watts": watts, "boost": boost, "speed": speed}

    def _plan(self, mode):
        """-> (P1, P2, fans, processor speed)"""
        fans = power.fans(mode, self._now("fan"))
        if mode == "custom":
            c = self._now("custom")
            return c["watts"], c["boost"], fans, c["speed"]
        battery, charger, speed = power.MODES[mode]
        watts = charger if power.charging() else battery
        return watts, watts, fans, speed

    def _set_limits(self, mode):
        watts = (power.LOWEST, power.LOWEST) if self.lowest else self._plan(mode)[:2]
        wanted = tuple(w * 1000000 for w in watts)
        if not power.same(power.limits(), wanted):
            power.set_limits(*wanted)

    def _use(self, mode):
        _, _, fans, speed = self._plan(mode)
        stock = self.settings["stock"]
        if not stock or stock["boot"] != self._boot():
            # The firmware sets its own limits again at every start; this is what an uninstall goes back to.
            self.settings["stock"] = {"boot": self._boot(), "limits": list(power.limits())}
            self._save()
        before = self.settings["before"]
        if self._own() is not None and not self._normal() and not (before and before["boot"] == self._boot()):
            now = next((level for level in ("low", "high") if power.speed_ok(level, False)), "balanced")
            self.settings["before"] = {"boot": self._boot(), "fans": self.ec.mode(), "limits": list(power.limits()), "speed": now}
            self._save()
        power.set_speed(speed, self._now("cpu_boost") != "off")
        self._keep_boost()
        if self.ec.mode() != fans:
            self.ec.set_mode(fans)
        self._set_limits(mode)  # last, because the steps before can change them

    def _unlimit(self):
        stock = self.settings["stock"]
        if stock and stock["boot"] == self._boot():
            power.set_limits(*stock["limits"])
            self.settings["stock"] = None

    def _keep(self, name, value):
        self.settings[name] = value
        self._save()

    def _save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + ".tmp", "w") as f:
            json.dump(self.settings, f)
        os.replace(self.path + ".tmp", self.path)

    def _read(self):
        state = {"mode": None, "fans": [None, None], "error": None, "charge": None}
        try:
            state["mode"] = self.ec.mode()
        except Exception as e:
            state["error"] = str(e)
            return state
        for i, index in enumerate(FANS):
            try:
                state["fans"][i] = self.ec.fan(index)
            except Exception:
                pass
        try:
            state["charge"] = self.ec.charge_limit()
        except Exception:
            pass  # older firmware: the slider stays hidden
        return state

    async def get_state(self):
        if not self.supported:
            return {"supported": False}
        async with self.lock:
            state = await asyncio.to_thread(self._read)
        try:
            limit, boost = (round(v / 1e6) for v in power.limits())
        except (RuntimeError, TypeError, ValueError, OSError):
            limit = boost = None
        state["mode"] = None if state["error"] else self._wanted()
        follow = await asyncio.to_thread(systemctl, "is-active", FOLLOW_SERVICE)
        state.update(pad=self.pad.state(), hibernate={"minutes": self.settings["hibernate"], "missing": await asyncio.to_thread(hibernate.missing), "busy": self.hibernate.busy, "ready": self.hibernate.ready, "problem": self.hibernate.problem, "failed": self.hibernate.failed, "size": hibernate.size()}, dock_vrr={"on": self.settings["dock_vrr"], "stage": self.dock_vrr.stage, "problem": self.dock_vrr.problem, "missing": await asyncio.to_thread(dockvrr.missing), "range": self.dock_vrr.target and self.dock_vrr.target[1:3]}, dock={**self.settings["dock"], "docked": self.dock.docked, "last": self.dock.last, "error": self._dock_problem(), "game": await asyncio.to_thread(self.dock.playing) if self.settings["dock"]["games"] else None}, supported=True, temp=cpu_temp(), keep=self.settings["keep"],
                     lights=self.settings["lights"], lights_problem=self.ambient.problem, rumble=self.pad_strength if self.settings["strength"] is None else self.settings["strength"], soft=self.settings["soft"], overlay=self.settings["overlay"], screen_off=self.settings["screen_off"], profile={"game": self.game, "on": self._own() is not None, "own": profile.groups(self._own() or {})}, cpu_boost={"choice": self._now("cpu_boost"), "error": power.boost_problem() or self.boost_error}, gpu_min={"choice": self._now("gpu_min"), "error": self.clock_error}, away={"quiet": self.settings["home_quiet"], "freeze": self.settings["home_freeze"], "now": self._active() != self._here(), "problem": self.away.problem}, badge=self.settings["badge"], picture={"values": self._now("picture"), "own": self._now("picture_own"), "is_own": self._now("picture_is_own"), "filter": self.colour_filter, "error": self.picture_error}, vrr=await asyncio.to_thread(self._vrr), wake=await asyncio.to_thread(self._wake), quiet_sleep=await asyncio.to_thread(self._quiet_sleep), clock=self._clock(),
                     limit=limit, boost=boost, charging=power.charging(), watts=await asyncio.to_thread(self.meter.watts), gpu=await asyncio.to_thread(self.gpu.read), custom=self._now("custom"), fan=self._now("fan"), curve={"points": self.settings["curve"], "temps": curve.TEMPS, "least": curve.LEAST, "start": curve.DEFAULT, "missing": curve.missing(), "now": self.curve.now, "problem": self.curve.problem, "still": self.curve.still},
                     steam_tdp=await asyncio.to_thread(power.steam_tdp),
                     follow=follow.stdout.strip() == "active")
        return state

    async def set_mode(self, mode):
        if not self.supported or mode not in MODES:
            return {"ok": False, "error": "not supported"}
        async with self.lock:
            target = self.settings if self._own() is None else self._own()
            before = dict(target)
            target.update({"mode": mode} if target is not self.settings else {"mode": mode, "boot": self._boot()})
            try:
                await asyncio.to_thread(self._use, self._active())
            except Exception as e:
                for name in ("mode", "boot"):
                    target.pop(name, None)
                    if name in before:
                        target[name] = before[name]
                decky.logger.error("set_mode %s: %s", mode, e)
                return {"ok": False, "error": str(e)}
            self._save()
        return {"ok": True, "error": None}

    async def set_screen_off(self, on):
        """During a download the power button turns the screen off, instead of putting the device to sleep."""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        self.settings["screen_off"] = bool(on)
        self._save()
        return {"ok": True, "error": None}

    async def screen_off_news(self, downloading):
        """From the panel, every few seconds during a download and when that changes."""
        self.screen.news(bool(downloading))
        if (self.supported and self.settings["screen_off"] and self.screen.armed() and time.monotonic() > self.screen_retry
                and (not self.screen_task or self.screen_task.done())):
            self.screen_task = asyncio.create_task(self._hold_button())

    async def screen_off_stay(self):
        self.screen.stay()

    async def screen_off_stop(self):
        self.dark = False

    async def _hold_button(self):
        """Has the power button for as long as Steam downloads."""
        button = screen.PowerButton()
        try:
            await asyncio.to_thread(button.__enter__)
            while self.settings["screen_off"] and self.screen.armed():
                press = await asyncio.to_thread(button.wait, 1)
                if press == "long":
                    await decky.emit("screen_power", "long")
                elif press and self.screen.low():
                    await decky.emit("screen_power", "short")  # sleep, as always
                elif press and not await self._screen_off(button):
                    break
        except Exception as e:
            self.screen_retry = time.monotonic() + 5
            if str(e) != self.screen_error:
                decky.logger.warning("power button: %s", e)
            self.screen_error = str(e)
        finally:
            await asyncio.to_thread(button.__exit__)

    async def _screen_off(self, button):
        """Splash screen, then screen off, with the lowest power until somebody leaves, the end of the downloads or a low battery. -> keep the button?"""
        off, started, reason = self.screen, time.monotonic(), "lost"
        loop = asyncio.get_running_loop()
        self.dark = True
        await decky.emit("screen_off_begin")
        try:
            before = await asyncio.to_thread(power.limits_now)
            await asyncio.to_thread(off.start, before)
        except Exception as e:
            self.dark = False
            decky.logger.error("screen off: %s", e)
            await decky.emit("screen_off_end", "failed")
            await decky.emit("screen_power", "short")
            return True
        self.unlit = True
        lights = asyncio.create_task(self._apply_lights())
        try:
            async with self.lock:
                self.lowest = True
                try:
                    await asyncio.to_thread(self._set_limits, None)
                except Exception as e:
                    decky.logger.warning("screen off, power limit: %s", e)
            reason = await asyncio.to_thread(off.watch, button, lambda: self.dark and self.settings["screen_off"],
                                             lambda event: asyncio.run_coroutine_threadsafe(decky.emit(event), loop))
        except Exception as e:
            decky.logger.error("screen off: %s", e)
        finally:
            async with self.lock:
                self.lowest = False
                try:
                    if mode := self._active():
                        await asyncio.to_thread(self._set_limits, mode)
                    else:
                        await asyncio.to_thread(power.set_limits, *(value for _, value in before))
                except Exception as e:
                    decky.logger.warning("screen on, power limit: %s", e)
            touched = off.parts[-1].touched
            try:
                await asyncio.to_thread(off.end)
            except Exception as e:
                decky.logger.error("screen on: %s", e)
            self.dark = False
        decky.logger.info("download mode for %d s, ended by: %s; brightness changed %d times by others in the dark",
                          time.monotonic() - started, reason, touched)
        if reason in ("done", "battery"):  # the panel answers with sleep, so the lights have to be ready
            await self._relight(lights)
            await decky.emit("screen_off_end", reason)
        else:
            await decky.emit("screen_off_end", reason)
            await self._relight(lights)
        return reason in ("button", "stopped")

    async def _relight(self, off):
        """Joystick and back lights as they were, once they are done going off."""
        self.unlit = False
        await off
        if await self._apply_lights():
            await asyncio.sleep(1)
            await self._apply_lights()

    async def _show_picture(self, values=None, again=False):
        """values: something else than what was chosen"""
        if not self.supported or self.colour_filter != "":
            return
        async with self.picture_lock:
            values, before = values or self._now("picture"), self.picture_error
            if values == picture.NEUTRAL and self.picture.shown is None and not again:
                self.picture_error = None
                return
            try:
                await asyncio.to_thread(self.picture.show, values, again)
                self.picture_error = None
            except Exception as e:
                self.picture_error = str(e) or type(e).__name__
                if self.picture_error != before:
                    decky.logger.warning("picture: %s", self.picture_error)

    async def set_picture(self, values, own=False):
        """own: set by hand, and kept for when a preset was tried in between"""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        if self.colour_filter != "":
            return {"ok": False, "error": "Steam's Color Filter is on" if self.colour_filter else "could not read Steam's Color Filter setting"}
        try:
            values = picture.clean(values)
            self._put(picture=values, picture_is_own=bool(own), **({"picture_own": dict(values)} if own else {}))
        except (ValueError, TypeError) as e:
            return {"ok": False, "error": str(e)}
        self._save()
        await self._show_picture()
        return {"ok": not self.picture_error, "error": self.picture_error}

    async def set_colour_filter(self, name):
        """What Steam's own Color Filter is set to, from the panel. None: could not be read"""
        before, self.colour_filter = self.colour_filter, name if isinstance(name, str) else None
        if self.colour_filter == "" and before != "":
            await self._show_picture(again=True)  # also takes away one left by a plugin that was stopped
        elif self.colour_filter and self.supported:
            async with self.picture_lock:
                try:
                    await asyncio.to_thread(self.picture.release)
                except Exception as e:
                    decky.logger.warning("picture: %s", e)

    async def vrr_screen(self):
        """-> can the screen in use do VRR (None: Gamescope doesn't say), which one is it, and what the panel has to know"""
        if not self.supported:
            return None
        def capable():
            display = self.picture.display()
            said = re.search(r"= (\d+)", self.picture.command("xprop", "-root", "GAMESCOPE_VRR_CAPABLE", display=display) or "") if display else None
            return bool(int(said[1])) if said else None
        return {"capable": await asyncio.to_thread(capable), "screen": " ".join(sorted(dock.outputs())),
                "auto": self.settings["vrr_auto"], "held": self.settings["vrr_held"]}

    async def set_vrr_auto(self, on):
        self._keep("vrr_auto", bool(on))
        return {"ok": True, "error": None}

    async def set_vrr_held(self, profiles):
        """profiles: Steam's settings (one per game, or the shared ones) where the panel turned VRR off and will turn it on again"""
        self._keep("vrr_held", sorted({str(p)[:20] for p in profiles if str(p).isdigit()})[:500])
        return {"ok": True, "error": None}

    async def set_dock_vrr(self, on):
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        if on and (why := await asyncio.to_thread(dockvrr.missing)):
            return {"ok": False, "error": why}
        self._keep("dock_vrr", bool(on))
        self.dock_vrr.again()
        self.dock_vrr.follow()
        return {"ok": True, "error": None}

    async def set_vrr(self, on):
        if not self.supported or self.vrr_lock.locked():
            return {"ok": False, "error": "already working on it" if self.supported else "not supported"}
        async with self.vrr_lock:
            try:
                await asyncio.to_thread(vrr.turn_on if on else vrr.turn_off)
            except Exception as e:
                decky.logger.error("vrr: %s", e)
                if on:  # nothing half done
                    try:
                        await asyncio.to_thread(vrr.turn_off)
                    except Exception as e2:
                        decky.logger.error("vrr: %s", e2)
                return {"ok": False, "error": str(e)}
            self.settings["vrr"] = bool(on)
            self._save()
        return {"ok": True, "error": None}

    async def set_pad(self, on):
        """The built-in controller. Off never lasts longer than the plugin or the device runs."""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        try:
            await self.pad.set(not on)
        except Exception as e:
            decky.logger.error("controller: %s", e)
            return {"ok": False, "error": str(e)}
        return {"ok": True, "error": None}

    async def keep_pad_off(self):
        try:
            await self.pad.hold()
        except Exception as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "error": None}

    async def set_wake(self, on):
        """Let Bluetooth controllers wake the device, and turn them off before it sleeps"""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        async with self.wake_lock:
            try:
                if on:
                    await asyncio.to_thread(self.wake.allow, True)
                    await self.wake.start()
                else:
                    await self.wake.stop()
            except Exception as e:
                decky.logger.error("wake: %s", e)
                return {"ok": False, "error": str(e)}
            self.settings["wake"] = bool(on)
            self._save()
        return {"ok": True, "error": None}

    def _light_off(self):
        """Not with hibernation: how the firmware takes the signal when the device then switches off has not been tried"""
        return self.settings["quiet_sleep"]["light"] and not self.settings["hibernate"]

    def _quiet_again(self):
        """A restart of the device undoes all of it"""
        for name in (n for n, on in self.settings["quiet_sleep"].items() if on):
            try:
                quiet_sleep.use(name, self._light_off() if name == "light" else True)
                self.quiet_errors.pop(name, None)
            except Exception as e:
                decky.logger.warning("quiet sleep, %s: %s", name, e)
                self.quiet_errors[name] = str(e)

    async def set_quiet_sleep(self, name, on):
        """name: light (power light off), volume (its buttons don't wake the device) or usbc (without the driver that disturbs sleep)"""
        if not self.supported or name not in quiet_sleep.NAMES:
            return {"ok": False, "error": "not supported"}
        if on and name == "light" and self.settings["hibernate"]:
            return {"ok": False, "error": "not together with hibernation"}
        async with self.quiet_lock:
            try:
                await asyncio.to_thread(quiet_sleep.use, name, bool(on))
            except Exception as e:
                decky.logger.error("quiet sleep, %s: %s", name, e)
                return {"ok": False, "error": str(e)}
            self.quiet_errors.pop(name, None)
            self._keep("quiet_sleep", {**self.settings["quiet_sleep"], name: bool(on)})
        return {"ok": True, "error": None}

    def _quiet_sleep(self):
        def why(name):
            if name == "light" and self.settings["hibernate"]:
                return "not together with hibernation"
            works, note = system.attempt(lambda: quiet_sleep.missing(name))
            return (note or None) if works else note
        return {name: {"on": on, "missing": why(name), "problem": self.quiet_errors.get(name)} for name, on in self.settings["quiet_sleep"].items()}

    def _wake(self):
        works, why = system.attempt(lambda: self.wake.possible() and None)
        return {"on": self.settings["wake"], "error": None if works else why}

    def _sleeps_on_purpose(self):
        self.curve.settle()
        self.dock_vrr.settle()

    async def set_hibernate(self, minutes):
        """Go on from sleep to hibernation after so many minutes. -1: hibernate instead of sleep. 0: never, and the file is deleted"""
        if not self.supported or minutes not in hibernate.CHOICES:
            return {"ok": False, "error": "not supported"}
        if self.hibernate.busy:
            return {"ok": False, "error": "still busy with the last change"}
        if minutes and (why := await asyncio.to_thread(hibernate.missing)):
            return {"ok": False, "error": why}
        self._keep("hibernate", minutes)
        async with self.quiet_lock:
            await asyncio.to_thread(self._quiet_again)
        self.hibernate.busy = True  # the panel may ask before the task has begun
        self.hibernate_task = asyncio.create_task(self.hibernate.follow())
        return {"ok": True, "error": None}

    async def hibernate_now(self):
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        try:
            await self.hibernate.now()
        except Exception as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "error": None}

    async def set_clock(self, on):
        """Set the clock right at once after sleep, instead of chrony's slow way"""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        self.settings["clock"] = self.clock.on = bool(on)
        self.clock.problem = None
        self._save()
        return {"ok": True, "error": None}

    def _clock(self):
        missing = None if system.has("chronyc") else "this system does not use chrony"
        return {"on": self.settings["clock"], "error": missing, "problem": self.clock.problem, "fixed": self.clock.fixed, "sleep": self.clock.last}

    def _vrr(self):
        if not self.vrr_ready:
            return None
        now = vrr.current()
        return {"on": self.settings["vrr"], "running": vrr.running(), "low": now and now[0], "high": now and now[1],
                "busy": self.vrr_lock.locked()}

    async def set_overlay(self, on):
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        async with self.lock:
            try:
                note = await asyncio.to_thread(self.overlay.start if on else self.overlay.remove)
            except Exception as e:
                decky.logger.error("overlay: %s", e)
                return {"ok": False, "error": str(e)}
            self.settings["overlay"] = bool(on)
            self._save()
        return {"ok": True, "error": None, "note": note}

    def _check(self):
        """Try to read every part once. Nothing is changed."""
        def rings():
            with RingLights() as pad:
                pad.read()

        def fans():
            speeds = [self.ec.fan(i) for i in FANS]
            system.need(None not in speeds, "no speed reported")
            return " and ".join(f"{s} RPM" for s in speeds)

        def limits():
            return " / ".join(f"{round(v / 1e6)} W" for v in system.need(power.limits(), "no power limit found"))

        def motors():
            with RingLights() as pad:
                return " and ".join(f"{v} %" for v in pad.motors())

        def logo():
            system.need(find_hid("00000CF2:00005130", 0xFF5A, ("feature", 0xA4), 10), "logo light not found")

        def refresh():
            system.need(vrr.possible(), "only on Bazzite for now")
            system.need(vrr.panel(), "not the screen it was tested on")
            return "%d-%d Hz now" % (vrr.current() or (0, 0))

        def overlay():
            system.need(system.has("mangoapp"), "no MangoHud overlay (mangoapp)")
            system.need(self.overlay.meters(), "power meters not found")

        def own_curve():
            why = curve.missing()
            system.need(not why, why)

        jobs = (("Power modes", self.ec.mode), ("Fan speeds", fans), ("Own fan curve", own_curve), ("Power limit", limits), ("CPU boost", lambda: system.need(not power.boost_problem(), power.boost_problem()) and None), ("Lowest graphics clock", lambda: f"{power.lowest_clock()} MHz now"), ("Charge limit", lambda: f"{self.ec.charge_limit()} %"),
                ("Joystick lights", rings), ("Logo light", logo), ("Ambilight", lambda: ambient.possible() and None), ("Vibration strength", motors),
                ("Vibration device", lambda: system.need(rumble.find_pad(), "gamepad not found") and None),
                ("Button remapping", lambda: buttons.device() and None), ("Turn off the built-in controller", lambda: system.need(pad.pads(pad.kinds(buttons.device())) or self.pad.off, "no gamepad found") and None), ("Watts in the overlay", overlay),
                ("Downloads with the screen off", lambda: system.need(screen.buttons(), "power button not found") and None), ("VRR from 28 Hz", refresh), ("VRR through a dock", lambda: system.need(not dockvrr.missing(), dockvrr.missing()) and None), ("Picture", lambda: self.picture.possible() and None), ("Wake with a controller", lambda: self.wake.possible() and None), *((f"Quiet sleep: {name}", lambda name=name: system.need(not quiet_sleep.missing(name), quiet_sleep.missing(name)) and None) for name in quiet_sleep.NAMES), ("Clock after sleep", clock.possible), ("Hibernate after sleep", lambda: system.need(not hibernate.missing(), hibernate.missing()) and None), ("Docked mode", dock.possible),
                ("OptiScaler download", lambda: system.need(any(system.has(p) for p in ("7z", "7zz", "7za", "bsdtar")), "no 7z program") and None),
                ("XeSS XMX installer", lambda: system.need(system.has("runuser") and system.has("curl"), "runuser or curl missing") and None))
        return [dict(zip(("name", "ok", "note"), (title, *system.attempt(job)))) for title, job in jobs]

    async def check_system(self):
        """-> what works here, and a report in the user's home folder"""
        if not self.supported:
            return {"system": system.name()[1], "checks": [], "file": None}
        async with self.lock, self.light_lock:
            checks = await asyncio.to_thread(self._check)
        text = await asyncio.to_thread(system.report, getattr(decky, "DECKY_PLUGIN_VERSION", "?"), checks)
        file = os.path.join(decky.DECKY_PLUGIN_LOG_DIR, "system-check.txt")
        try:
            os.makedirs(os.path.dirname(file), exist_ok=True)
            with open(file, "w") as f:
                f.write(text)
        except OSError:
            file = None
        return {"system": system.name()[1], "checks": checks, "file": file}

    async def _report(self, panel):
        """Everything needed to look into a problem. Also on other devices."""
        async def checks():
            async with self.lock, self.light_lock:
                return await asyncio.to_thread(self._check)

        async def tried(job, seconds):
            try:
                return await asyncio.wait_for(job, seconds)
            except Exception as e:  # what is broken must not keep the report from being made
                return e

        found = await tried(checks(), 30) if self.supported else []
        if isinstance(found, Exception):
            found = [{"name": "System check", "ok": False, "note": str(found) or type(found).__name__}]
        state = await tried(self.get_state(), 10)
        if isinstance(state, Exception):
            state = {"failed": str(state) or type(state).__name__}
        return await asyncio.to_thread(report.build, getattr(decky, "DECKY_PLUGIN_VERSION", "?"), found, self.settings, state,
                                       decky.DECKY_PLUGIN_LOG_DIR, os.path.dirname(os.path.abspath(__file__)), decky.DECKY_USER,
                                       decky.DECKY_USER_HOME, getattr(decky, "DECKY_VERSION", "?"), panel)

    async def feedback_write(self, answers, panel):
        """-> what would be sent, word for word. Nothing leaves the device here."""
        try:
            if not isinstance(answers, dict):
                raise ValueError("unexpected answers")
            panel = [str(line)[:300] for line in panel[-40:]] if isinstance(panel, list) else []
            text = await self._report(panel) if answers.get("kind") == "problem" else ""
            self.draft = compose(answers, text, getattr(decky, "DECKY_PLUGIN_VERSION", "?"), system.name()[1],
                                 lambda t: report.clean(t, decky.DECKY_USER, platform.node()))
        except Exception as e:
            return {"ok": False, "error": str(e) or type(e).__name__, "title": "", "body": "", "can_send": False}
        return {"ok": True, "error": None, "title": self.draft[0], "body": self.draft[1], "can_send": bool(feedback.CLIENT_ID)}

    async def feedback_save(self):
        """The same as a file in the user's home folder"""
        try:
            if not self.draft:
                raise RuntimeError("nothing written yet")
            user = pwd.getpwnam(decky.DECKY_USER)
            file = await asyncio.to_thread(report.write, decky.DECKY_USER_HOME, "\n\n".join(self.draft), user.pw_uid, user.pw_gid)
        except Exception as e:
            decky.logger.error("feedback file: %s", e)
            return {"ok": False, "error": str(e) or type(e).__name__, "file": None}
        return {"ok": True, "error": None, "file": file}

    async def feedback_send(self):
        """Exactly the text that feedback_write showed"""
        try:
            if not self.draft:
                raise RuntimeError("nothing written yet")
            run, job = await asyncio.to_thread(self.feedback.start, *self.draft)
        except Exception as e:
            decky.logger.error("feedback: %s", e)
            return {"ok": False, "error": str(e) or type(e).__name__}
        threading.Thread(target=self.feedback.wait, args=(run, job), daemon=True).start()
        return {"ok": True, "error": None}

    async def feedback_state(self):
        state = self.feedback.state
        return {**state, "left": max(0, round(state["until"] - time.time()))} if "until" in state else state

    async def feedback_cancel(self):
        self.feedback.cancel()

    async def set_keep(self, keep):
        async with self.lock:
            self.settings["keep"] = bool(keep)
            self._save()

    async def set_custom(self, watts, boost, speed):
        try:
            custom = self._clean_custom({"watts": watts, "boost": boost, "speed": speed})
        except (ValueError, TypeError) as e:
            return {"ok": False, "error": str(e)}
        async with self.lock:
            self._put(custom=custom)
            self._save()
        return await self.set_mode("custom")

    async def set_fans(self, fans):
        """One choice for all modes, or "auto"."""
        if not self.supported or fans not in FAN_CHOICES:
            return {"ok": False, "error": "not supported"}
        if fans == "curve" and (why := curve.missing()):
            return {"ok": False, "error": why}
        async with self.lock:
            self._put(fan=fans)
            self.curve.again()
            self._save()
            try:
                if mode := self._active():
                    await asyncio.to_thread(self._use, mode)
            except Exception as e:
                decky.logger.error("set_fans %s: %s", fans, e)
                return {"ok": False, "error": str(e)}
        await self.curve.follow()
        return {"ok": True, "error": None}

    async def set_curve(self, points):
        """Fan speed in percent at each of curve.TEMPS."""
        try:
            self.settings["curve"] = curve.clean(points)
        except (ValueError, TypeError) as e:
            return {"ok": False, "error": str(e)}
        self._save()
        return {"ok": True, "error": None}

    async def remove_steam_tdp(self):
        """Take out the earlier setup for Steam's own TDP slider."""
        if not self.supported:
            return {"ok": False, "error": "not supported"}
        try:
            await asyncio.to_thread(power.remove_steam_tdp, os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "steam-tdp-backup"), FOLLOW_SERVICE)
        except Exception as e:
            decky.logger.error("steam tdp: %s", e)
            return {"ok": False, "error": str(e)}
        return {"ok": True, "error": None}

    async def stop_follow(self):
        r = await asyncio.to_thread(systemctl, "disable", "--now", FOLLOW_SERVICE)
        return r.returncode == 0
