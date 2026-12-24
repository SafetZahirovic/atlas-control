"""Wake the Atlas with a Bluetooth controller.

Two things are needed. Linux must allow the Bluetooth chip to wake the device, which is off by default. And controllers
have to be off before the device sleeps: sleep only cuts the connection, so a controller that is still on looks for the
device again and wakes it after a few seconds. An ordinary disconnect does turn it off (tried with an Xbox controller).

That disconnect goes to the kernel and not to BlueZ: after BlueZ's own Disconnect the controller is no longer waited for,
so it could not wake the device. If a controller stays on anyway, Bluetooth may not wake the device that time.
"""
import asyncio
import ctypes
import glob
import json
import os
import socket
import struct
import time

import atlas_sleep as sleep
import atlas_system as system

DISCONNECT, DONE, STATUS = 0x0014, 0x0001, 0x0002
PATIENCE = 3.5  # seconds. The system waits 5 at most


class Wake(sleep.Watch):
    why, patience = "Turn off Bluetooth controllers", PATIENCE + 1

    def __init__(self, log):
        super().__init__(log)
        self.ours = False

    def radio(self):
        """-> (number of the adapter, the file that says whether it may wake the device)"""
        for path in sorted(glob.glob("/sys/class/bluetooth/hci[0-9]*")):
            if ":" in path:
                continue  # a connection
            folder = os.path.realpath(f"{path}/device")
            while folder.startswith("/sys/devices/"):
                if os.path.exists(f"{folder}/power/wakeup"):
                    return int(path.rsplit("hci", 1)[1]), f"{folder}/power/wakeup"
                folder = os.path.dirname(folder)
        return None

    def possible(self):
        for program in ("busctl", "gdbus", "systemd-inhibit"):
            system.need(system.has(program), f"{program} is missing")
        return system.need(self.radio(), "the Bluetooth adapter can't wake this device, or Bluetooth is off")

    def allow(self, on):
        _, file = self.possible()
        want = "enabled" if on else "disabled"
        if system.read(file) != want:
            with open(file, "w") as f:
                f.write(want)
            system.need(system.read(file) == want, "Linux did not accept the change")
        self.ours = on

    def controllers(self):
        """Addresses of the connected ones. Keyboards, mice and headphones are left alone."""
        out = system.ask("busctl", "--system", "--json=short", "call", "org.bluez", "/", "org.freedesktop.DBus.ObjectManager",
                         "GetManagedObjects")
        if out is None:
            raise RuntimeError("Bluetooth does not answer")
        found = []
        for parts in json.loads(out)["data"][0].values():
            device = {key: value.get("data") for key, value in parts.get("org.bluez.Device1", {}).items()}
            if device.get("Connected") and device.get("Icon") == "input-gaming":
                found.append((device["Address"], device.get("AddressType", "public")))
        return found

    def turn_off(self, adapter, address, kind):
        """Disconnect in the kernel. Low energy is tried first, then classic Bluetooth."""
        raw = bytes.fromhex(address.replace(":", ""))[::-1]
        for number in ((2,) if kind == "random" else (1, 0)):
            try:
                if self.kernel(adapter, DISCONNECT, raw + bytes((number,))) == 0:
                    return
            except TimeoutError:
                pass  # whether it is gone is checked anyway

    def kernel(self, adapter, command, data):
        """One request to Bluetooth's management interface -> its status, 0 is success"""
        with socket.socket(31, socket.SOCK_RAW | socket.SOCK_CLOEXEC, 1) as s:  # AF_BLUETOOTH, BTPROTO_HCI
            libc = ctypes.CDLL(None, use_errno=True)
            if libc.bind(s.fileno(), struct.pack("<HHH", 31, 0xFFFF, 3), 6):  # Python itself can't choose this channel
                raise OSError(ctypes.get_errno(), "Bluetooth management is not available")
            s.settimeout(1.5)
            s.send(struct.pack("<HHH", command, adapter, len(data)) + data)
            end = time.monotonic() + 1.5
            while time.monotonic() < end:
                answer = s.recv(2048)
                event, _, _ = struct.unpack_from("<HHH", answer)
                if event in (DONE, STATUS) and struct.unpack_from("<H", answer, 6)[0] == command:
                    return answer[8]
        raise RuntimeError("no answer from Bluetooth")

    def before_sleep(self):
        """Turn the controllers off, or keep Bluetooth from waking the device this time"""
        start, off = time.monotonic(), False
        try:
            adapter, _ = self.possible()
            pads = self.controllers()
            for address, kind in pads:
                self.turn_off(adapter, address, kind)
            while pads:  # one that is still on comes back by itself within a moment
                time.sleep(.8)
                if not self.controllers():
                    break
                if time.monotonic() - start > PATIENCE - 1:
                    raise RuntimeError("a controller stayed on")
            off = True
            if pads:
                self.log("%d controller(s) turned off in %.1f s" % (len(pads), time.monotonic() - start))
        except Exception as e:
            self.log(f"Bluetooth may not wake the device this time: {e}")
        try:
            self.allow(off)
        except Exception as e:
            self.log(str(e))
        return off

    async def before(self):
        await asyncio.to_thread(self.before_sleep)

    async def after(self):
        await asyncio.to_thread(self.allow, True)

    async def stop(self):
        await super().stop()
        if self.ours:
            await asyncio.to_thread(self.allow, False)
