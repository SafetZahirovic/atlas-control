"""Why is a game not using more power? Only reads. Run while the game is running:
sudo python3 atlas_diag.py"""
import glob
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import atlas_power as power  # noqa: E402

CPU = "/sys/devices/system/cpu"


def stat():
    with open("/proc/stat") as f:
        rows = [line.split() for line in f if line.startswith("cpu") and line[3].isdigit()]
    return [(sum(map(int, r[1:9])), int(r[4]) + int(r[5])) for r in rows]


def each(pattern):
    values = [power.read(p) for p in glob.glob(pattern)]
    return ", ".join(f"{v} x{values.count(v)}" for v in sorted({v for v in values if v}))


print("profile:", power.read("/sys/firmware/acpi/platform_profile"), "| cpu governor:", each(f"{CPU}/cpu[0-9]*/cpufreq/scaling_governor"))
print("cpu preference:", each(f"{CPU}/cpu[0-9]*/cpufreq/energy_performance_preference"))
print("cpu max MHz:", each(f"{CPU}/cpu[0-9]*/cpufreq/scaling_max_freq"), "| cpu turbo off:", power.read(f"{CPU}/intel_pstate/no_turbo"))
for zone in sorted(glob.glob("/sys/class/powercap/intel-rapl*:*")):
    limits = [f"{power.read(n)} {int(power.read(n.replace('_name', '_power_limit_uw')) or 0) / 1e6:.0f} W" for n in sorted(glob.glob(f"{zone}/constraint_*_name"))]
    print(f"{os.path.basename(zone)} ({power.read(zone + '/name')}):", ", ".join(limits) or "no limits")
for supply in glob.glob("/sys/class/power_supply/*"):
    print("supply", os.path.basename(supply), "online", power.read(f"{supply}/online"), "status", power.read(f"{supply}/status"))
meter, graphics = power.Meter(), power.Graphics()
meter.watts()
graphics.read()
before = stat()
print(f"{'watts':>6} {'gpu busy':>8} {'gpu MHz':>11} {'cpu avg':>7} {'busiest':>7} {'cpu MHz':>7}  held back by")
for _ in range(10):
    time.sleep(1.5)
    now, gpu = stat(), graphics.read() or {}
    load = [100 - 100 * (b[1] - a[1]) / max(1, b[0] - a[0]) for a, b in zip(before, now)]
    before = now
    clocks = [int(power.read(p) or 0) // 1000 for p in glob.glob(f"{CPU}/cpu[0-9]*/cpufreq/scaling_cur_freq")] or [0]
    print(f"{meter.watts() or 0:6} {str(gpu.get('busy')) + ' %':>8} {str(gpu.get('clock')) + '/' + str(gpu.get('top')):>11} "
          f"{sum(load) / len(load):5.0f} % {max(load):5.0f} % {max(clocks):7}  {gpu.get('held')}")
