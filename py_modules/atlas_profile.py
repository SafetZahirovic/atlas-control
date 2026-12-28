"""Settings of a single game. Only what was changed for the game is stored; everything else follows the normal settings."""
import atlas_away as away
import atlas_buttons as buttons
import atlas_picture as picture
import atlas_power as power

# what can differ -> the group shown in the panel
PARTS = {"mode": "power", "custom": "power", "fan": "fans", "cpu_boost": "boost", "gpu_min": "clock", "picture": "picture", "picture_own": "picture",
         "picture_is_own": "picture", "buttons": "buttons"}


def choice(options):
    def check(value):
        if value not in options:
            raise ValueError("unknown choice")
        return value
    return check


def clean(stored, modes, fans, custom):
    """What was read from the disk, without anything that is not valid. custom: checks the custom power mode"""
    checks = {"mode": choice(modes), "custom": custom, "fan": choice(fans), "cpu_boost": choice(power.BOOSTS), "gpu_min": choice(power.CLOCKS), "picture": picture.clean,
              "picture_own": lambda v: None if v is None else picture.clean(v), "picture_is_own": bool, "buttons": buttons.clean}
    out = {}
    for app, profile in (stored if isinstance(stored, dict) else {}).items():
        if not str(app).isdigit() or not isinstance(profile, dict) or not isinstance(profile.get("own"), dict):
            continue
        own = {}
        for name, value in profile["own"].items():
            try:
                own[name] = checks[name](value)
            except (KeyError, ValueError, TypeError, AttributeError):
                pass  # the normal setting is used
        out[str(app)] = {"on": bool(profile.get("on")), "own": own}
    return out


def newest(running):
    """running: {reaper: app} -> the game that was started last"""
    started = {reaper: s[2] for reaper in running if (s := away._stat(reaper))}
    return running[max(started, key=started.get)] if started else None


def groups(own):
    return sorted({PARTS[name] for name in own})
