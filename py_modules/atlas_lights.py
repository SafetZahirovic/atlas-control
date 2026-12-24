"""Light effects. The controller plays up to eight steps by itself and fades from one to the next."""
import colorsys

EFFECTS = ("solid", "breathing", "flash", "cycle", "wave", "rainbow", "two", "chase", "heartbeat", "fire", "screen", "off")
LEDS = 4  # in each ring
BLACK = b"\0\0\0"
BEATS = (100, 15, 70, 10, 0, 0, 0, 0)
FLAMES = ("ff5a00", "ff2000", "ff8000", "a01000", "ff3c00", "ff7000", "c01800", "ff4a00")

# How the logo's own chip plays them (its modes were mapped by the kbrgb project). It is asked first if it can.
LOGO = {"off": 1, "breathing": 4, "heartbeat": 4, "cycle": 5, "rainbow": 5, "wave": 7}
SOLID, ASK_FIRST = 2, (5, 7)


def _hue(part):
    return bytes(round(v * 255) for v in colorsys.hsv_to_rgb(part % 1, 1, 1))


def _dim(colour, percent):
    return bytes(v * percent // 100 for v in colour)


def frames(effect, left, right, second):
    """-> one (left ring, right ring) per step, each ring as four colours."""
    def whole(a, b):
        return [a] * LEDS, [b] * LEDS

    if effect == "breathing":
        return [whole(left, right), whole(BLACK, BLACK)]
    if effect == "flash":  # half on and half off, so it blinks slowly
        return [whole(left, right)] * 4 + [whole(BLACK, BLACK)] * 4
    if effect == "cycle":  # six, so that every fade in between is a pure colour
        return [whole(_hue(i / 6), _hue(i / 6)) for i in range(6)]
    if effect == "wave":  # the right ring gets each colour a little after the left one
        return [whole(_hue(i / 6), _hue((i - 1) / 6)) for i in range(6)]
    if effect == "rainbow":
        rings = [[_hue(i / 8 + led / LEDS) for led in range(LEDS)] for i in range(8)]
        return [(ring, ring) for ring in rings]
    if effect == "two":
        return [whole(left, right), whole(second, second)]
    if effect == "chase":
        return [tuple([c if led == i else BLACK for led in range(LEDS)] for c in (left, right)) for i in range(LEDS)]
    if effect == "heartbeat":
        return [whole(_dim(left, p), _dim(right, p)) for p in BEATS]
    if effect == "fire":  # each light takes the flames in another order
        flame = [bytes.fromhex(f) for f in FLAMES]
        return [tuple([flame[(i * 3 + led * 5 + side) % 8] for led in range(LEDS)] for side in (0, 3)) for i in range(8)]
    return [whole(left, right)]


def logo_mode(effect, can):
    """Number of the logo's effect. `can(mode)` asks the chip; what it can't play becomes a steady light."""
    mode = LOGO.get(effect, SOLID)
    return SOLID if mode in ASK_FIRST and not can(mode) else mode
