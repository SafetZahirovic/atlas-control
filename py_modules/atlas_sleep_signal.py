"""Tell the firmware that the Atlas goes to sleep or woke up, which switches the power light off and on again.

Run by a systemd unit right before and after sleep, see atlas_quiet_sleep.py: atlas_sleep_signal.py sleep|wake|check

Linux makes these calls itself (_DSM 11e00d56-ce64-47ce-837b-1f898f9aa461: 7 before sleep, 8 and 4 after it), but with
revision 1. This firmware only takes revision 0, so nothing happens. The commands that the firmware would send to the
controller chip are sent here instead, and only if the same commands are found in the firmware.
"""
import os
import re
import sys
import time

COMMAND, DATA, BUSY = 0x6E, 0x6A, 0x02
SIGNALS = {
    "sleep": ((COMMAND, 0xEC), (COMMAND, 0xE4), (COMMAND, 0xE7), (DATA, 0)),
    "wake": ((COMMAND, 0xE5), (COMMAND, 0xE7), (DATA, 1)),
}
PRODUCT, TABLE = "/sys/class/dmi/id/product_name", "/sys/firmware/acpi/tables/DSDT"
FIRMWARE = re.compile(rb"EC6E\x0a\xec.{0,24}EC6E\x0a\xe4.{0,24}EC6E\x0a\xe7.{0,24}ECDW\x00", re.S)


def supported():
    with open(PRODUCT) as f:
        if f.read().strip() != "Predator PA08-I51":
            return False
    with open(TABLE, "rb") as f:
        return bool(FIRMWARE.search(f.read()))


def send(signal):
    port = os.open("/dev/port", os.O_RDWR | os.O_CLOEXEC)
    try:
        def wait():
            end = time.monotonic() + 1
            while os.pread(port, 1, COMMAND)[0] & BUSY:
                if time.monotonic() > end:
                    sys.exit("the controller chip is busy")
                time.sleep(0.005)

        for address, value in signal:
            wait()
            os.pwrite(port, bytes((value,)), address)
        wait()
    finally:
        os.close(port)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in (*SIGNALS, "check"):
        sys.exit("usage: atlas_sleep_signal.py sleep|wake|check")
    if not supported():
        sys.exit("this device or firmware is not known, nothing was sent")
    if sys.argv[1] == "check":
        print("supported")
    else:
        send(SIGNALS[sys.argv[1]])
