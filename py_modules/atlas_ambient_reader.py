"""Prints the colours of eight parts of the screen, one for each joystick light. A program of its own, run as the user.

Gamescope shares its picture over PipeWire. A smaller copy would be cheaper, but a recorder that joins would get the small
one too, so this takes the full size, reads a few hundred pixels and keeps the picture for a moment, so that Gamescope
doesn't copy every frame. It ends when somebody else wants the picture (code 3) or when the plugin closes its input.
Nothing is stored.
"""
import ctypes as C
import os
import struct
import subprocess
import sys
import threading
import time

NAME = "atlas-lights"
GAP, COLUMNS, ROWS = 0.08, 32, 20  # 12 times a second
BUSY, FAILED = 3, 4
HOLD = 0.3
# Which light shows which part of the screen: the left ring has the left half. LibHandheld measured where they sit.
ZONES = (6, 5, 1, 0), (7, 4, 2, 3)


def others(links):
    """Who else reads Gamescope's picture? From the list that pw-link prints."""
    found, ours = [], False
    for line in links.splitlines():
        if not line.startswith(" "):
            ours = line.startswith("gamescope:")
        elif ours and "|->" in line:
            found.append(line.split("|->")[1].strip().rsplit(":", 1)[0])
    return [name for name in found if name != NAME]


def glow(pixels):
    """Average of (blue, green, red) pixels, with more weight on strong colours, as LEDs show it best."""
    total, red, green, blue = 0, 0, 0, 0
    for b, g, r in pixels:
        weight = max(r, g, b) - min(r, g, b) + 16
        total += weight
        red, green, blue = red + r * weight, green + g * weight, blue + b * weight
    colour = [v / max(total, 1) for v in (red, green, blue)]
    middle = sum(colour) / 3
    strong = [min(255, max(0, middle + (v - middle) * 1.6)) for v in colour]
    return [(v / 255) ** 1.6 * 255 for v in strong]  # LEDs look brighter than the same value on a screen


def zones(memory, stride, width, height):
    """-> red, green and blue for each of the eight lights, from a grid of pixels"""
    lights = [[] for _ in range(8)]
    for row in range(ROWS):
        line = (2 * row + 1) * height // (2 * ROWS) * stride
        for column in range(COLUMNS):
            at = line + (2 * column + 1) * width // (2 * COLUMNS) * 4
            lights[ZONES[row * 2 // ROWS][column * 4 // COLUMNS]].append(memory[at:at + 3])
    return [v for pixels in lights for v in glow(pixels)]


# --- PipeWire's own description of a format
def pod(kind, body):
    return struct.pack("<II", len(body), kind) + body + b"\0" * (-len(body) % 8)


def choice(kind, of, *values):
    return pod(19, struct.pack("<IIII", kind, 0, len(values[0]), of) + b"".join(values))


def thing(kind, number, *entries):
    return pod(15, struct.pack("<II", kind, number) + b"".join(struct.pack("<II", key, 0) + value for key, value in entries))


def pair(a, b):
    return struct.pack("<II", a, b)


FORMAT = thing(0x40003, 3, (1, pod(3, struct.pack("<I", 2))), (2, pod(3, struct.pack("<I", 1))), (0x20001, pod(3, struct.pack("<I", 8))),  # raw BGRx video
               (0x20003, choice(1, 10, pair(1920, 1200), pair(1, 1), pair(16384, 16384))), (0x20004, choice(1, 11, pair(0, 1), pair(0, 1), pair(1000, 1))))
BUFFERS = thing(0x40004, 5, (1, choice(1, 4, *(struct.pack("<i", v) for v in (2, 2, 4)))), (6, choice(4, 4, struct.pack("<i", 1 << 2))))  # shared memory


def size_of(raw):
    """Width and height in a format that was agreed on."""
    at = raw.find(struct.pack("<II", 0x20003, 0))
    if at < 0:
        return None
    kind = struct.unpack_from("<I", raw, at + 12)[0]
    return struct.unpack_from("<II", raw, at + (32 if kind == 19 else 16))


class Data(C.Structure):
    _fields_ = [("type", C.c_uint32), ("flags", C.c_uint32), ("fd", C.c_int64), ("offset", C.c_uint32), ("most", C.c_uint32),
                ("data", C.c_void_p), ("chunk", C.POINTER(C.c_int32 * 4))]


class Buffer(C.Structure):
    _fields_ = [("metas", C.c_uint32), ("count", C.c_uint32), ("meta", C.c_void_p), ("datas", C.POINTER(Data))]


class Reader:
    def __init__(self):
        self.target, self.now, self.size, self.kept = None, None, None, []
        self.loop = self.stream = None
        void, number = C.c_void_p, C.c_uint32
        self.pw = C.CDLL("libpipewire-0.3.so.0")
        for name, result, wants in (
                ("init", None, [void, void]), ("thread_loop_new", void, [C.c_char_p, void]), ("thread_loop_get_loop", void, [void]), ("thread_loop_start", C.c_int, [void]),
                ("thread_loop_lock", None, [void]), ("thread_loop_unlock", None, [void]), ("stream_set_active", C.c_int, [void, C.c_bool]),
                ("properties_new_string", void, [C.c_char_p]), ("stream_new_simple", void, [void, C.c_char_p, void, void, void]),
                ("stream_connect", C.c_int, [void, C.c_int, number, C.c_int, void, number]), ("stream_update_params", C.c_int, [void, void, number]),
                ("stream_dequeue_buffer", void, [void]), ("stream_queue_buffer", C.c_int, [void, void])):
            function = getattr(self.pw, "pw_" + name)
            function.restype, function.argtypes = result, wants

    def params(self, raw):
        memory = C.create_string_buffer(raw, len(raw))
        array = (C.c_void_p * 1)(C.addressof(memory))
        self.kept += [memory, array]
        return array

    def pause(self):
        """Gamescope stops drawing for us, but keeps its pictures until we go."""
        if self.stream:
            self.pw.pw_thread_loop_lock(self.loop)
            self.pw.pw_stream_set_active(self.stream, False)
            self.pw.pw_thread_loop_unlock(self.loop)

    def on_state(self, _, old, new, error):
        if leaving.is_set():
            return  # it holds the lock that pause() needs
        if new == -1 or (new == 0 and old > 0):
            end(FAILED, (error or b"the picture is gone").decode(errors="replace"))

    def on_param(self, _, number, value):
        if number == 4 and value:
            length = C.cast(value, C.POINTER(C.c_uint32))[0]
            self.size = size_of(C.string_at(value, length + 8))
            self.pw.pw_stream_update_params(self.stream, self.params(BUFFERS), 1)

    def on_picture(self, _):
        got = []
        while buffer := self.pw.pw_stream_dequeue_buffer(self.stream):
            got.append(buffer)
        if not got:
            return
        try:
            data = C.cast(got[-1], C.POINTER(C.POINTER(Buffer)))[0].contents.datas[0]
            offset, size, stride, _flags = data.chunk.contents
            if data.data and self.size:
                width, height = self.size
                if width * 4 <= stride and stride * height <= min(size, data.most - offset):
                    self.target = zones((C.c_char * (stride * height)).from_address(data.data + offset), stride, width, height)
        finally:
            leaving.wait(GAP)  # without free buffers Gamescope copies nothing. Pausing the stream instead can stall it for good
            if not leaving.is_set():
                for buffer in got:
                    self.pw.pw_stream_queue_buffer(self.stream, buffer)

    def tell(self):
        """Follows softly, also when the picture stands still and Gamescope sends nothing new."""
        said = None
        while True:
            if self.target:
                now = self.now or [0.0] * 24
                self.now = [a + (b - a) * 0.4 for a, b in zip(now, self.target)]
                text = "".join(f"{round(v):02x}" for v in self.now)
                if text != said:
                    print(text, flush=True)
                    said = text
            time.sleep(GAP)

    def run(self):
        pw, void = self.pw, C.c_void_p
        kinds = C.CFUNCTYPE(None, void, C.c_int, C.c_int, C.c_char_p), C.CFUNCTYPE(None, void, C.c_uint32, void), C.CFUNCTYPE(None, void)
        self.calls = [kind(job) for kind, job in zip(kinds, (self.on_state, self.on_param, self.on_picture))]
        state, param, picture = (C.cast(call, void).value for call in self.calls)
        events = struct.pack("<II11Q", 2, 0, 0, state, 0, 0, param, 0, 0, picture, 0, 0, 0)
        self.events = C.create_string_buffer(events, len(events))
        pw.pw_init(None, None)
        self.loop = loop = pw.pw_thread_loop_new(None, None)
        pw.pw_thread_loop_lock(loop)
        properties = pw.pw_properties_new_string(b"media.type=Video media.category=Capture media.role=Screen target.object=gamescope node.dont-reconnect=true")
        self.stream = pw.pw_stream_new_simple(pw.pw_thread_loop_get_loop(loop), NAME.encode(), properties, C.addressof(self.events), None)
        if not self.stream or pw.pw_stream_connect(self.stream, 0, 0xFFFFFFFF, 1 | 4, self.params(FORMAT), 1) < 0:
            end(FAILED, "no connection to PipeWire")
        if pw.pw_thread_loop_start(loop) < 0:
            end(FAILED, "PipeWire did not start")
        pw.pw_thread_loop_unlock(loop)
        self.tell()


def log_of_gamescope(level):
    """It would write a line for every frame that finds no free buffer. "info" is how it starts."""
    try:
        done = subprocess.run(["gamescopectl", "log_pipewire", level], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
        return done.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


quiet = threading.Lock()
leaving, reader = threading.Event(), None


def end(code, why=""):
    if not quiet.acquire(blocking=False):  # another thread is ending already
        time.sleep(10)
    # Gamescope 3.17.2 can crash, and the game with it, if the reader goes while it draws a picture for it (paint_pipewire)
    # or takes one to draw on (destroy_buffer). So keep every picture, let it stop drawing, and go only then.
    leaving.set()
    if reader:
        reader.pause()
        time.sleep(HOLD)
    log_of_gamescope("info")
    if why:
        print(why, file=sys.stderr, flush=True)
    os._exit(code)


def links():
    done = subprocess.run(["pw-link", "-l"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
    if done.returncode:
        end(FAILED, "no connection to PipeWire")
    return done.stdout


def shared():
    """Gamescope offers its picture until PipeWire stops once. After that only a restart of Gamescope helps."""
    done = subprocess.run(["pw-cli", "ls", "Node"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
    return 'node.name = "gamescope"' in done.stdout


def watch():
    while True:
        time.sleep(0.5)
        if others(links()):
            end(BUSY)


def leave_with_plugin():
    while os.read(0, 64):
        pass
    end(0)


def guarded(job):
    def run():
        try:
            job()
        except Exception as e:
            end(FAILED, f"{type(e).__name__}: {e}")
    return run


if __name__ == "__main__":
    def start():
        threading.Thread(target=guarded(leave_with_plugin), daemon=True).start()
        if others(links()):
            end(BUSY)
        if not shared():
            end(FAILED, "Gamescope does not share the screen any more. Restart the device to get it back")
        if not log_of_gamescope("silent"):
            end(FAILED, "this Gamescope can't be asked to keep its log short")
        threading.Thread(target=guarded(watch), daemon=True).start()
        global reader
        reader = Reader()
        reader.run()
    guarded(start)()
