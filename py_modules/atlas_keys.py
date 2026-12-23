"""A small virtual keyboard, for OptiScaler's shortcuts: a game has no other live control."""
import fcntl
import os
import struct
import time

UI_SET_EVBIT, UI_SET_KEYBIT, UI_DEV_SETUP = 0x40045564, 0x40045565, 0x405C5503
UI_DEV_CREATE, UI_DEV_DESTROY = 0x5501, 0x5502
# Windows virtual-key code -> Linux key code
KEYS = {0x21: 104, 0x22: 109, 0x23: 107, 0x24: 102, 0x2D: 110, 0x2E: 111,
        **{0x70 + i: code for i, code in enumerate((59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 87, 88))}}


class Keyboard:
    def __init__(self):
        self.fd = None

    def open(self):
        if self.fd is not None:
            return
        fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            fcntl.ioctl(fd, UI_SET_EVBIT, 1)
            for code in range(1, 128):  # a full set, so the system accepts it as a keyboard
                fcntl.ioctl(fd, UI_SET_KEYBIT, code)
            fcntl.ioctl(fd, UI_DEV_SETUP, struct.pack("@HHHH80sI", 0x06, 0, 0, 1, b"Atlas Control keyboard", 0))
            fcntl.ioctl(fd, UI_DEV_CREATE)
        except OSError:
            os.close(fd)
            raise
        self.fd = fd
        time.sleep(1.5)  # Game Mode has to notice the new keyboard

    def press(self, virtual_key):
        code = KEYS.get(virtual_key)
        if code is None:
            raise RuntimeError("this shortcut key is not supported; use Insert, Home, End, Page Up/Down, Delete or F1-F12")
        self.open()
        for value in (1, 0):
            os.write(self.fd, struct.pack("@llHHi", 0, 0, 1, code, value) + struct.pack("@llHHi", 0, 0, 0, 0, 0))
            time.sleep(0.08)  # long enough for a game to see it at a low frame rate

    def close(self):
        if self.fd is not None:
            try:
                fcntl.ioctl(self.fd, UI_DEV_DESTROY)
            except OSError:
                pass
            os.close(self.fd)
            self.fd = None
