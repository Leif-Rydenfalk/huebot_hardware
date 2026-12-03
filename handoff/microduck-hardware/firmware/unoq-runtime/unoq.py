#!/usr/bin/env python3
"""unoq.py — the board, over adb, as plain Python.

The Arduino UNO Q (Qualcomm Dragonwing, Debian on the aarch64 side plus an STM32
MCU) attaches to this Mac over USB. Three USB functions ride that cable: an
ADB gadget, a CDC-ACM serial port, and an HID keyboard+mouse. The serial port is
silent on this unit and is held open by twin-gateway, so **adb is the transport**:
`adb -s <serial> shell '<cmd>'`. This module is the only place that knows adb
exists — `main.py` and the tests speak to a `Board` and never shell out.

Nothing here needs root: the user LEDs are group-writable (the board's `arduino`
user is in group `gpiod`), the thermal zones and GPIO reads are world-readable.
Read ops are pure observation; the two actuate ops (`led`, `blink`) drive a named
user LED and are capability-gated in `main.py`.

Config (env):
  CE_UNOQ_ADB     path to the adb binary (default: `adb` on PATH, then
                  /opt/homebrew/bin/adb, then ~/Library/Android/sdk/.../adb)
  CE_UNOQ_SERIAL  the board's USB/adb serial to target (default: the single
                  attached device, or the first if several — a bare `Board`
                  refuses to guess when more than one is present)
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess

# The six user-facing LEDs the board exposes under /sys/class/leds, by a short
# name a caller can type. These are the group-writable ones (max_brightness 1).
LEDS = {
    "red": "unoq:user-red1",
    "green": "unoq:user-green1",
    "blue": "unoq:user-blue1",
}

# The thermal zones worth reporting, short name -> zone type as the kernel names it.
THERMAL = {
    "cpu0": "cpuss0-thermal",
    "cpu1": "cpuss1-thermal",
    "gpu": "gpu-thermal",
}

_ADB_FALLBACKS = (
    "/opt/homebrew/bin/adb",
    "/usr/local/bin/adb",
    os.path.expanduser("~/Library/Android/sdk/platform-tools/adb"),
)


def adb_path(env=None) -> str:
    """Resolve the adb binary: env override, then PATH, then known install dirs."""
    env = os.environ if env is None else env
    explicit = env.get("CE_UNOQ_ADB")
    if explicit:
        return explicit
    found = shutil.which("adb")
    if found:
        return found
    for cand in _ADB_FALLBACKS:
        if os.path.exists(cand):
            return cand
    return "adb"  # let the failure name the missing binary


class BoardError(RuntimeError):
    """The board could not be reached or a command failed — the message says how."""


class Board:
    """One Arduino UNO Q, addressed over adb.

    `runner` is `fn(argv: list[str]) -> (returncode, stdout, stderr)`; the default
    runs adb. Tests pass a fake runner and never touch hardware.
    """

    def __init__(self, serial: str = "", runner=None, env=None):
        self.env = os.environ if env is None else env
        self.serial = serial or self.env.get("CE_UNOQ_SERIAL", "")
        self._adb = adb_path(self.env)
        self._run = runner or self._run_adb

    # --- transport ---------------------------------------------------------
    def _run_adb(self, argv):
        proc = subprocess.run([self._adb, *argv], capture_output=True,
                              text=True, timeout=20)
        return proc.returncode, proc.stdout, proc.stderr

    def _adb_args(self, tail):
        return (["-s", self.serial] if self.serial else []) + tail

    def devices(self):
        """Every adb device attached, as (serial, state) — no board needed."""
        rc, out, err = self._run(["devices"])
        if rc != 0:
            raise BoardError(f"adb devices failed: {err.strip() or out.strip()}")
        found = []
        for line in out.splitlines()[1:]:
            line = line.strip()
            if line and "\t" in line:
                s, state = line.split("\t", 1)
                found.append((s, state.strip()))
        return found

    def resolve_serial(self):
        """Pin `self.serial` to a concrete device, refusing to guess between many."""
        if self.serial:
            return self.serial
        devs = [s for s, state in self.devices() if state == "device"]
        if not devs:
            raise BoardError("no adb device in state 'device' — is the UNO Q plugged in "
                             "and authorized? (`adb devices`)")
        if len(devs) > 1:
            raise BoardError(f"{len(devs)} adb devices attached {devs}; set CE_UNOQ_SERIAL "
                             "so I do not drive the wrong board")
        self.serial = devs[0]
        return self.serial

    def sh(self, command: str) -> str:
        """Run a shell command on the board, return stdout, raise on failure."""
        self.resolve_serial()
        rc, out, err = self._run(self._adb_args(["shell", command]))
        if rc != 0:
            raise BoardError(f"adb shell failed ({rc}): {err.strip() or out.strip()}")
        return out

    # --- read ops ----------------------------------------------------------
    def reachable(self) -> dict:
        """Is a board answering adb right now?"""
        try:
            devs = self.devices()
        except BoardError as e:
            return {"reachable": False, "reason": str(e), "devices": []}
        online = [{"serial": s, "state": st} for s, st in devs]
        ready = [d for d in online if d["state"] == "device"]
        return {"reachable": bool(ready), "devices": online,
                "serial": (self.serial or (ready[0]["serial"] if ready else ""))}

    def identity(self) -> dict:
        """SoC/OS/kernel/arch/uptime, each field straight off the board."""
        out = self.sh(
            "echo M:$(cat /proc/device-tree/model 2>/dev/null | tr -d '\\000'); "
            "echo H:$(uname -n); echo K:$(uname -r); echo A:$(uname -m); "
            "echo O:$(. /etc/os-release; echo \"$PRETTY_NAME\"); "
            "echo U:$(cut -d' ' -f1 /proc/uptime); "
            "echo R:$(free -m | awk '/^Mem:/{print $2}')"
        )
        f = _parse_kv(out)
        return {
            "model": f.get("M", "").strip(),
            "hostname": f.get("H", ""),
            "kernel": f.get("K", ""),
            "arch": f.get("A", ""),
            "os": f.get("O", ""),
            "uptime_s": _to_float(f.get("U")),
            "ram_mb": _to_int(f.get("R")),
            "serial": self.serial,
        }

    def temperature(self) -> dict:
        """Named thermal zones in degrees C, read from /sys/class/thermal."""
        # Build one command that prints "type value" per zone; map to our labels.
        out = self.sh(
            "for z in /sys/class/thermal/thermal_zone*; do "
            "printf '%s %s\\n' \"$(cat $z/type)\" \"$(cat $z/temp)\"; done"
        )
        by_type = {}
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 2:
                by_type[parts[0]] = _to_int(parts[1])
        readings = {}
        for label, ztype in THERMAL.items():
            milli = by_type.get(ztype)
            if milli is not None:
                readings[label] = round(milli / 1000.0, 1)
        return {"celsius": readings, "raw_zones": len(by_type)}

    def leds(self) -> dict:
        """Every user LED and whether it is on (brightness > 0)."""
        names = " ".join(f"/sys/class/leds/{sysname}" for sysname in LEDS.values())
        out = self.sh(
            f"for l in {names}; do "
            "printf '%s %s\\n' \"$(basename $l)\" \"$(cat $l/brightness 2>/dev/null || echo NA)\"; done"
        )
        by_sys = {}
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 2:
                by_sys[parts[0]] = parts[1]
        state = {}
        for label, sysname in LEDS.items():
            v = by_sys.get(sysname, "NA")
            state[label] = {"sysfs": sysname,
                            "on": (v not in ("0", "NA")),
                            "brightness": (_to_int(v) if v != "NA" else None)}
        return {"leds": state}

    def gpio(self, chip: str = "gpiochip1", line: int = 2) -> dict:
        """Read one GPIO line's level with gpioget (libgpiod v2).

        Line default 2: lines 0/1/4… on gpiochip1 are claimed by the kernel and
        cannot be requested; 2 and 3 are free inputs on this board. `--as-is`
        leaves the line's direction alone (never forces a driven line to input).
        """
        chip = _safe_token(chip)
        line = int(line)
        out = self.sh(f"gpioget --numeric --as-is -c {chip} {line} 2>&1")
        m = re.search(r"^\s*([01])\s*$", out, re.M)
        if not m:
            raise BoardError(f"gpioget -c {chip} {line}: {out.strip()}")
        return {"chip": chip, "line": line, "value": int(m.group(1))}

    # --- actuate ops -------------------------------------------------------
    def set_led(self, name: str, on) -> dict:
        """Turn a named user LED on or off."""
        sysname = _led_sysfs(name)
        value = "1" if _truthy(on) else "0"
        self.sh(f"echo {value} > /sys/class/leds/{sysname}/brightness")
        return {"led": name, "sysfs": sysname, "on": value == "1"}

    def blink(self, name: str, count: int = 3, on_ms: int = 200, off_ms: int = 200) -> dict:
        """Blink a named user LED `count` times, restoring it off."""
        sysname = _led_sysfs(name)
        count = max(1, min(int(count), 50))
        on_s = max(0.02, min(int(on_ms), 5000) / 1000.0)
        off_s = max(0.02, min(int(off_ms), 5000) / 1000.0)
        path = f"/sys/class/leds/{sysname}/brightness"
        self.sh(
            f"for i in $(seq 1 {count}); do echo 1 > {path}; sleep {on_s}; "
            f"echo 0 > {path}; sleep {off_s}; done"
        )
        return {"led": name, "sysfs": sysname, "blinked": count}


# --------------------------------------------------------------------------- helpers
def _parse_kv(out: str) -> dict:
    d = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def _led_sysfs(name: str) -> str:
    key = (name or "").strip().lower()
    if key in LEDS:
        return LEDS[key]
    # allow passing a full sysfs name if it is one we own
    if name in LEDS.values():
        return name
    raise BoardError(f"unknown LED {name!r}; known: {sorted(LEDS)}")


def _safe_token(s: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9._:-]+", s or ""):
        raise BoardError(f"unsafe chip token {s!r}")
    return s


def _truthy(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    return str(v).strip().lower() in ("1", "on", "true", "yes")


def _to_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def _to_float(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None
