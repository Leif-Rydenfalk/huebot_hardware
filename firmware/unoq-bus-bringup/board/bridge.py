"""Arduino RouterBridge client - stdlib only, no `msgpack`, no docker.

The board's own python SDK (arduino.app_utils.Bridge) lives inside the
python-apps-base container image. This is the same wire protocol spoken
directly at /var/run/arduino-router.sock so a plain systemd --user service
can drive the MCU:

    notify   -> [2, method, params]
    call     -> [0, msgid, method, params]
    response <- [1, msgid, error, result]

Verified against the router on the bench UNO Q, 2026-09-11.
"""
import fcntl
import os
import socket
import threading
import time

import minipack

MCU_LOCK = os.environ.get("MCU_LOCK", "/tmp/arduino-mcu-call.lock")
DEFAULT_ADDR = os.environ.get("ARDUINO_ROUTER_SOCK", "/var/run/arduino-router.sock")


class BridgeError(Exception):
    pass


class LockBusy(Exception):
    """Another process holds the MCU call lock (only with wait_lock=False)."""


class Bridge:
    def __init__(self, path=DEFAULT_ADDR, connect_timeout=5.0):
        self.path = path
        self._sock = None
        self._msgid = 0
        self._lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._pending = {}
        self._unpacker = minipack.Unpacker()
        self._stop = threading.Event()
        self._reader = None
        self._connect_timeout = connect_timeout
        self.reconnects = 0

    # -- connection ------------------------------------------------------
    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self._connect_timeout)
        s.connect(self.path)
        s.settimeout(None)
        self._sock = s
        self._unpacker = minipack.Unpacker()
        if self._reader is None or not self._reader.is_alive():
            self._reader = threading.Thread(target=self._read_loop, daemon=True)
            self._reader.start()
        return self

    def close(self):
        self._stop.set()
        s, self._sock = self._sock, None
        if s:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass

    def _reconnect(self):
        try:
            s, self._sock = self._sock, None
            if s:
                s.close()
        except OSError:
            pass
        while not self._stop.is_set():
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.settimeout(self._connect_timeout)
                s.connect(self.path)
                s.settimeout(None)
                self._sock = s
                self._unpacker = minipack.Unpacker()
                self.reconnects += 1
                return True
            except OSError:
                self._stop.wait(2.0)
        return False

    def _read_loop(self):
        while not self._stop.is_set():
            s = self._sock
            if s is None:
                if not self._reconnect():
                    return
                continue
            try:
                data = s.recv(4096)
            except OSError:
                data = b""
            if not data:
                if self._stop.is_set():
                    return
                self._fail_all("router connection lost")
                if not self._reconnect():
                    return
                continue
            self._unpacker.feed(data)
            try:
                msgs = list(self._unpacker)
            except ValueError:
                self._unpacker = minipack.Unpacker()
                continue
            for m in msgs:
                self._handle(m)

    def _fail_all(self, why):
        with self._lock:
            pend = list(self._pending.items())
            self._pending.clear()
        for _, box in pend:
            box["err"] = why
            box["ev"].set()

    def _handle(self, m):
        if not isinstance(m, list) or not m:
            return
        if m[0] == 1 and len(m) == 4:
            _, msgid, err, res = m
            with self._lock:
                box = self._pending.pop(msgid, None)
            if box is not None:
                box["err"] = err
                box["res"] = res
                box["ev"].set()

    # -- rpc -------------------------------------------------------------
    def _send(self, obj):
        s = self._sock
        if s is None:
            raise BridgeError("not connected")
        # One sendall at a time: the frame loop and the verify thread share
        # this socket, and two interleaved sendalls would splice two msgpack
        # messages into one unparseable stream.
        with self._send_lock:
            s.sendall(minipack.packb(obj))

    def notify(self, method, *params):
        """Fire-and-forget. This is what an animation frame uses: no
        round trip, so frame rate is not hostage to MCU latency."""
        try:
            self._send([2, method, list(params)])
            return True
        except (OSError, BridgeError):
            return False

    def call(self, method, *params, timeout=5.0, wait_lock=True):
        """wait_lock=False: if another process is mid-call, raise LockBusy at once instead of waiting (the LED
        matrix skips a frame rather than make the walking leg wait). One MCU call at a time across ALL processes on the board (flock on MCU_LOCK). Two processes calling
        at once (leg bus_batch + LED matrix mx_draw) froze the MCU twice on 2026-10-03 (14:49 and 14:56 UTC):
        every call timed out until the app was restarted."""
        fd = os.open(MCU_LOCK, os.O_CREAT | os.O_RDWR, 0o666)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait_lock else fcntl.LOCK_NB))
            except BlockingIOError:
                raise LockBusy(method)
            return self._call(method, *params, timeout=timeout)
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def _call(self, method, *params, timeout=5.0):
        with self._lock:
            self._msgid = (self._msgid + 1) & 0x7FFFFFFF
            msgid = self._msgid
            box = {"ev": threading.Event(), "err": None, "res": None}
            self._pending[msgid] = box
        try:
            self._send([0, msgid, method, list(params)])
        except (OSError, BridgeError) as e:
            with self._lock:
                self._pending.pop(msgid, None)
            raise BridgeError(str(e))
        if not box["ev"].wait(timeout):
            with self._lock:
                self._pending.pop(msgid, None)
            raise TimeoutError("%s timed out after %ss" % (method, timeout))
        if box["err"]:
            raise BridgeError("%s failed: %r" % (method, box["err"]))
        return box["res"]


if __name__ == "__main__":
    import sys
    b = Bridge().connect()
    meth = sys.argv[1]
    args = []
    for a in sys.argv[2:]:
        try:
            args.append(int(a))
        except ValueError:
            args.append({"true": True, "false": False}.get(a, a))
    t0 = time.time()
    try:
        print("result:", b.call(meth, *args, timeout=5.0), "in %.0fms" % ((time.time() - t0) * 1000))
    except Exception as e:
        print("ERROR:", type(e).__name__, e)
    b.close()
