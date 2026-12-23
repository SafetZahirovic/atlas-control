"""Remap the buttons through InputPlumber (https://github.com/ShadowBlip/InputPlumber), which Bazzite uses for the controller."""
import json
import re
import subprocess

from atlas_hold import Holds

SERVICE, ROOT = "org.shadowblip.InputPlumber", "/org/shadowblip/InputPlumber"
DEVICE = "org.shadowblip.Input.CompositeDevice"
DEFAULT_PROFILE = "/usr/share/inputplumber/profiles/default.yaml"
NAME = "Atlas Control"
OLD_SERVICE = "atlas-button-swap.service"  # an earlier script that swaps Guide and Select
SOURCES = ("Guide", "QuickAccess", "QuickAccess2", "Select", "Start", "South", "East", "North", "West",
           "LeftBumper", "RightBumper", "LeftStick", "RightStick", "RightPaddle1", "LeftPaddle1",
           "DPadUp", "DPadDown", "DPadLeft", "DPadRight")
# What holding a button does. "None": no difference between a tap and a hold.
HOLDS = {"SelectHold": ("Select", "atlas_select"), "StartHold": ("Start", "atlas_start")}
TARGETS = SOURCES[:2] + SOURCES[3:] + ("Screenshot", "Keyboard", "None")
USUAL = {"QuickAccess2": "Screenshot", "SelectHold": "None", "StartHold": "None"}  # what InputPlumber's default profile does; other buttons are themselves


holds = Holds()


def run(*command):
    # A clean environment: Decky's bundled libraries break system programs otherwise.
    p = subprocess.run(command, env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=10)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[-200:] or f"{command[0]} failed")
    return p.stdout


def device():
    """The D-Bus path of the built-in controller."""
    try:
        tree = run("busctl", "--system", "tree", "--list", SERVICE)
    except (OSError, RuntimeError):
        raise RuntimeError("InputPlumber is not running, so buttons can't be remapped on this system") from None
    paths = re.findall(rf"^{ROOT}/CompositeDevice\d+$", tree, re.M)
    names = {p: json.loads(run("busctl", "--system", "--json=short", "get-property", SERVICE, p, DEVICE, "Name"))["data"] for p in paths}
    found = [p for p, name in names.items() if re.search(r"atlas", name, re.I)] or (paths if len(paths) == 1 else [])
    if len(found) != 1:
        raise RuntimeError("InputPlumber is not handling the built-in controller")
    return found[0]


def loaded_name(path):
    """Name of the loaded profile; a single quick question, for checking often."""
    return json.loads(run("busctl", "--system", "--json=short", "get-property", SERVICE, path, DEVICE, "ProfileName"))["data"]


def call(path, method, *args):
    out = run("busctl", "--system", "--json=short", "call", SERVICE, path, DEVICE, method, *args)
    return json.loads(out)["data"][0] if out.strip() else None


def clean(mapping):
    """Only real changes, only known names."""
    for source, target in mapping.items():
        if source not in SOURCES + tuple(HOLDS) or target not in TARGETS:
            raise ValueError("unknown button")
    return {s: mapping[s] for s in SOURCES + tuple(HOLDS) if s in mapping and mapping[s] != USUAL.get(s, s)}


def held(mapping):
    """-> {signal name: (tap, hold)} for the buttons that need it"""
    return {signal: (mapping.get(button, button), mapping[hold]) for hold, (button, signal) in HOLDS.items() if hold in mapping}


def to_profile(mapping):
    lines = ["version: 1", "kind: DeviceProfile", f"name: {NAME}", "mapping:"]
    for hold, (button, signal) in HOLDS.items():
        if hold in mapping:
            lines += [f"  - name: tap {mapping.get(button, button)} hold {mapping[hold]}", "    source_event:", "      gamepad:",
                      f"        button: {button}", "    target_events:", f"      - dbus: {signal}"]
    done = [button for hold, (button, _) in HOLDS.items() if hold in mapping]
    for source, target in {**USUAL, **mapping}.items():
        if source in HOLDS or source in done:
            continue
        lines += [f"  - name: {source}", "    source_event:", "      gamepad:", f"        button: {source}"]
        lines += ["    target_events: []"] if target == "None" else [
            "    target_events:", "      - gamepad:", f"          button: {target}"]
    return "\n".join(lines) + "\n"


def from_profile(text):
    """-> (profile name, mapping). Things this plugin can't show, such as keyboard keys, are left out."""
    name = re.search(r"^name:[ \t]*['\"]?(.*?)['\"]?[ \t]*$", text, re.M)
    mapping = {}
    for block in re.split(r"(?m)^[ \t]*- name:", text.partition("\nmapping:")[2])[1:]:
        source, _, target = block.partition("target_events:")
        sources, targets = (re.findall(r"\bbutton:[ \t]*['\"]?(\w+)", part) for part in (source, target))
        if len(sources) != 1 or sources[0] not in SOURCES:
            continue
        own = re.search(r"\bdbus:[ \t]*(\w+)", target)
        for hold, (button, signal) in HOLDS.items():
            named = re.match(r"[ \t]*['\"]?tap (\w+) hold (\w+)", block)
            if own and own[1] == signal and named and button == sources[0] and {*named.groups()} <= {*TARGETS}:
                mapping[button], mapping[hold] = named.groups()
        if re.match(r"[ \t]*\[\]", target):
            mapping[sources[0]] = "None"
        elif len(targets) == 1 and targets[0] in TARGETS:
            mapping[sources[0]] = targets[0]
    return name[1] if name else "", clean(mapping)


def read():
    path = device()
    return from_profile(call(path, "GetProfileYaml"))


def snapshot():
    """What is loaded now, to go back to."""
    return call(device(), "GetProfileYaml")


def load(text):
    path, wanted = device(), held(from_profile(text)[1])
    if wanted:
        holds.set(path, wanted)
    call(path, "LoadProfileFromYaml", "s", text)
    if not wanted:
        holds.set(path, {})


def apply(mapping):
    mapping = clean(mapping)
    path, wanted = device(), held(mapping)
    if wanted:
        holds.set(path, wanted)
    if mapping:
        call(path, "LoadProfileFromYaml", "s", to_profile(mapping))
    else:
        call(path, "LoadProfilePath", "s", DEFAULT_PROFILE)
    if from_profile(call(path, "GetProfileYaml"))[1] != mapping:
        raise RuntimeError("InputPlumber did not take the new buttons")
    if not wanted:
        holds.set(path, {})


def resume(mapping):
    """The profile is still loaded, but this plugin started anew: listen again."""
    if held(mapping) and not holds.config:
        holds.set(device(), held(mapping))


def pause(mapping):
    """Without the plugin nobody handles taps and holds, so give those buttons back."""
    if held(mapping):
        apply({k: v for k, v in mapping.items() if k not in HOLDS})


def old_service():
    p = subprocess.run(["systemctl", "is-enabled", OLD_SERVICE], env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=10)
    return p.stdout.strip() == "enabled"
