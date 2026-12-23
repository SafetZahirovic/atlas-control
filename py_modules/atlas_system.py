"""What this system offers, and a report testers can share. It only looks, and leaves out names, addresses and serial numbers."""
import glob
import os
import platform
import subprocess

PATHS = ("/usr/bin", "/bin", "/usr/sbin", "/usr/local/bin", "/home/linuxbrew/.linuxbrew/bin")


def read(path):
    try:
        with open(path, errors="replace") as f:
            return f.read().strip()
    except OSError:
        return None


def has(program):
    return any(os.access(f"{folder}/{program}", os.X_OK) for folder in PATHS)


def ask(*command):
    try:
        done = subprocess.run(command, env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=10)
        return done.stdout.strip() if done.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def name():
    """-> (id, name to show)"""
    values = dict(line.split("=", 1) for line in (read("/etc/os-release") or "").splitlines() if "=" in line)
    text = lambda key: values.get(key, "").strip("\"'")
    return text("ID"), " ".join(filter(None, (text("NAME") or text("ID") or "unknown", text("VERSION_ID") or text("BUILD_ID"))))


def attempt(job):
    """-> (works, note)"""
    try:
        note = job()
        return True, "" if note in (None, True) else str(note)
    except Exception as e:
        return False, str(e) or type(e).__name__


def need(value, problem):
    if not value:
        raise RuntimeError(problem)
    return value


def inputplumber():
    out = ask("busctl", "--system", "--json=short", "get-property", "org.shadowblip.InputPlumber",
              "/org/shadowblip/InputPlumber/Manager", "org.shadowblip.InputManager", "Version")
    return out.split('"data":')[-1].strip('"}') if out else None


def report(version, checks):
    lines = [f"Atlas Control {version}", f"System: {name()[1]} ({name()[0]})", f"Kernel: {platform.release()}",
             f"Python: {platform.python_version()}",
             f"Device: {read('/sys/class/dmi/id/sys_vendor')} {read('/sys/class/dmi/id/product_name')}, BIOS {read('/sys/class/dmi/id/bios_version')}",
             f"InputPlumber: {inputplumber() or 'not found, or no version reported'}",
             "Graphics driver: " + (", ".join(sorted({os.path.basename(os.path.realpath(d)) for d in glob.glob('/sys/class/drm/card*/device/driver')})) or "none"),
             "Programs: " + ", ".join(f"{p} {'yes' if has(p) else 'NO'}" for p in ("systemctl", "busctl", "mangoapp", "rpm-ostree", "runuser", "curl", "unzip", "bsdtar", "7z", "7zz")), ""]
    return "\n".join(lines + [f"{'OK ' if c['ok'] else 'NO '} {c['name']}{': ' + c['note'] if c['note'] else ''}" for c in checks]) + "\n"
