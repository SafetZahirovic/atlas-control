"""Tell a tap from a hold. InputPlumber reports the button as a D-Bus signal instead of passing it on, and this
sends back what a tap or a hold should do. It talks D-Bus itself, because starting a program for every press
would be too slow."""
import os
import select
import socket
import struct
import threading
import time

SERVICE = "org.shadowblip.InputPlumber"
DEVICE = "org.shadowblip.Input.CompositeDevice"
SIGNAL = f"type='signal',sender='{SERVICE}',interface='org.shadowblip.Input.DBusDevice',member='InputEvent'"
HOLD_SECONDS, TAP_SECONDS = 0.5, 0.08


def pad(data, size):
    return data + b"\0" * (-len(data) % size)


def text(value):
    raw = value.encode()
    return struct.pack("<I", len(raw)) + raw + b"\0"


class Bus:
    """The few parts of D-Bus this needs."""

    def __init__(self, address="/run/dbus/system_bus_socket"):
        self.serial, self.data = 0, b""
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.socket.settimeout(5)
            self.socket.connect(address)
            self.socket.sendall(b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\n")
            if not self.socket.recv(200).startswith(b"OK"):
                raise OSError("the system bus refused the connection")
            self.socket.sendall(b"BEGIN\r\n")
            self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "Hello")
        except BaseException:
            self.socket.close()
            raise

    def call(self, service, path, interface, method, signature="", body=b""):
        """Send without waiting for the answer."""
        fields = b""
        for code, kind, value in ((1, "o", path), (2, "s", interface), (3, "s", method), (6, "s", service), (8, "g", signature)):
            if value:
                fields = pad(fields, 8) + bytes((code, 1)) + kind.encode() + b"\0"
                fields = fields + bytes((len(value),)) + value.encode() + b"\0" if kind == "g" else pad(fields, 4) + text(value)
        self.serial += 1
        # No answer wanted, except for Hello, which the bus insists on.
        head = struct.pack("<cBBBIII", b"l", 1, 0 if method == "Hello" else 1, 1, len(body), self.serial, len(fields))
        self.socket.sendall(pad(head + fields, 8) + body)

    def signals(self):
        """-> [(name, value)] of the InputEvent signals that have arrived"""
        got = self.socket.recv(65536)
        if not got:
            raise OSError("the system bus closed the connection")
        self.data += got
        found = []
        while len(self.data) >= 16:
            order = "<" if self.data[:1] == b"l" else ">"
            body, _, fields = struct.unpack_from(order + "III", self.data, 4)
            start = (16 + fields + 7) & ~7
            if len(self.data) < start + body:
                break
            header, content, kind = self.data[16:16 + fields], self.data[start:start + body], self.data[1]
            self.data = self.data[start + body:]
            if kind == 4 and b"\0InputEvent\0" in header and b"\x02sd\0" in header:
                length = struct.unpack_from(order + "I", content)[0]
                found.append((content[4:4 + length].decode(errors="replace"),
                              struct.unpack_from(order + "d", content, (4 + length + 1 + 7) & ~7)[0]))
        return found


class Holds:
    def __init__(self, address="/run/dbus/system_bus_socket"):
        self.address = address
        self.path, self.config = None, {}  # signal name -> (tap, hold)
        self.lock = threading.Lock()
        self.thread, self.quit, self.ready = None, False, threading.Event()
        self.wake = os.pipe()

    def set(self, path, config):
        """Start listening before the buttons are redirected, so no press is lost."""
        with self.lock:
            self.path, self.config = path, dict(config)
            running = self.thread and self.thread.is_alive()
            if config and not running:
                self.quit = False
                self.ready.clear()
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()
            elif running:
                self.quit = not config
                os.write(self.wake[1], b"x")
        if config:
            if not self.ready.wait(5):
                raise RuntimeError("no connection to the system bus")
        elif self.thread:
            self.thread.join(3)
            self.thread = None

    def _run(self):
        while not self.quit:
            try:
                bus = Bus(self.address)
                try:
                    bus.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "AddMatch", "s", text(SIGNAL))
                    self.ready.set()
                    self._listen(bus)
                finally:
                    bus.socket.close()
            except (OSError, ValueError, struct.error):
                select.select([self.wake[0]], [], [], 2)

    def _listen(self, bus):
        pressed = {}   # signal name -> when it becomes a hold; None: it is one
        release = {}   # button -> when to let go of it, None: when the real button is let go
        held = {}      # signal name -> button

        def send(button, down):
            if button != "None":
                body = text(f"Gamepad:Button:{button}") + b"\x01b\0"
                bus.call(SERVICE, self.path, DEVICE, "SendEvent", "sv", pad(body, 4) + struct.pack("<I", down))

        def let_go(button):
            release.pop(button, None)
            send(button, False)

        try:
            while not self.quit:
                now = time.monotonic()
                for button in [b for b, t in release.items() if t <= now]:
                    let_go(button)
                for name in [n for n, t in pressed.items() if t is not None and t <= now]:
                    pressed[name] = None
                    held[name] = self.config[name][1] if name in self.config else "None"
                    if held[name] in release:
                        let_go(held[name])
                    send(held[name], True)
                times = [t for t in (*pressed.values(), *release.values()) if t is not None]
                ready, _, _ = select.select([bus.socket, self.wake[0]], [], [], max(0, min(times) - time.monotonic()) if times else None)
                if self.wake[0] in ready:
                    os.read(self.wake[0], 100)
                if bus.socket not in ready:
                    continue
                for name, value in bus.signals():
                    if value > 0.5:
                        if name in self.config and name not in pressed:
                            pressed[name] = time.monotonic() + HOLD_SECONDS
                    elif name in pressed:
                        if pressed.pop(name) is None:
                            send(held.pop(name), False)
                        elif name in self.config:
                            button = self.config[name][0]
                            if button in release:
                                let_go(button)
                            send(button, True)
                            release[button] = time.monotonic() + TAP_SECONDS
        finally:
            try:
                for button in (*release, *held.values()):
                    send(button, False)
            except OSError:
                pass
