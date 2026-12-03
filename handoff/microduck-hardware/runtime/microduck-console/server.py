#!/usr/bin/env python3
"""microduck.console: the Microduck app group, one page for everything Microduck.

Leif, 2026-10-02 09:2x: "I want a clean microduck app with all of the servo metrics and controls, all of the lvie
feeds and controllers and connections, all of the open source apps and training the microduck in a huge ce app group
which i can easily navigate around and see everything on one page in our distributed os" and "including teh assembly
instructions etc".

    python3 server.py [8946]        # launchd com.ce.microduck-console; apps.ce-net.com/microduck/ (ce-fleet door)

Routes (all GET unless said):
  /                    web/index.html, the one page
  /api/health          {"app": "microduck.console", "up": true}
  /api/sections        sections.json, every link in the group
  /api/status          each link probed from this Mac (cached 20 s), the servo bus, the cameras, the Uno Q on adb
  /api/items           one corpus item per link (ce-index corpus contract)
  /servos/...          the servo page, proxied (GET and POST) to SERVO_UPSTREAM; its absolute /api/ calls made relative
  /doc/<root>/<path>   a file from an allowlisted repo; .md rendered with work-show's mdview, anything else raw
Stdlib only. foreman/microduck-assembly.2, goal 77.
"""
import concurrent.futures as cf
import http.server
import json
import mimetypes
import os
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.expanduser("~/dev")
APP = "microduck.console"
SERVO_UPSTREAM = os.environ.get("MICRODUCK_SERVO_UPSTREAM", "http://127.0.0.1:8937")
CAMERAS = os.environ.get("MICRODUCK_CAMERAS", "http://127.0.0.1:8743/api/cameras")
ROOTS = {  # doc/<root>/... may read only under these
    "microduck": os.path.join(DEV, "ce-workshop/ce-designs/microduck"),
    "microduckling": os.path.join(DEV, "ce-workshop/ce-designs/microduckling"),
    "guide": os.path.join(DEV, "assembly-guide"),
    "servo-wifi": os.path.join(DEV, "servo-bus-over-wifi"),
}
STATUS_TTL = 20.0
_cache = {"at": 0.0, "body": None}
_lock = threading.Lock()
_building = False      # one background rebuild at a time; the API never blocks twice on GitHub


def sections():
    with open(os.path.join(HERE, "sections.json"), encoding="utf-8") as f:
        return json.load(f)


def doc_path(rel):
    """doc/<root>/<path> -> an absolute file inside that root, or None (unknown root, escape, missing)."""
    root, _, sub = rel.partition("/")
    base = ROOTS.get(root)
    if not base or not sub:
        return None
    full = os.path.realpath(os.path.join(base, urllib.parse.unquote(sub)))
    if not full.startswith(os.path.realpath(base) + os.sep) or not os.path.isfile(full):
        return None
    return full


def _probe_once(url, timeout):
    """One GET. -> (code, why) or raises. This Mac's network drops X25519 TLS handshakes to some hosts
    (GitHub, measured 2026-10-02: raw X25519 times out, prime256v1 answers in ~2 s, curl agrees), so the
    context pins prime256v1. Any https answer up on 2xx/3xx."""
    if not url.startswith("https"):
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "microduck.console probe"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read(256)
            return r.status, ""
    req = urllib.request.Request(url, method="GET", headers={"User-Agent": "microduck.console probe"})
    import http.client
    ctx = ssl.create_default_context()
    ctx.set_ecdh_curve("prime256v1")

    class Conn(http.client.HTTPSConnection):
        def connect(self):
            raw = socket.create_connection((self.host, self.port), self.timeout)
            self.sock = ctx.wrap_socket(raw, server_hostname=self.host)

    class Handler(urllib.request.HTTPSHandler):
        def https_open(self, r):
            return self.do_open(Conn, r)

    with urllib.request.build_opener(Handler).open(req, timeout=timeout) as r:
        r.read(256)
        return r.status, ""


def probe(url, timeout=4.0):
    """-> {ok, code, ms, why}. ok True = answered 2xx/3xx, False = checked and down (refused, HTTP error,
    wrong name on a local host), None = could not check (a timeout that survived the retry: this network
    drops TLS flows to some hosts for minutes; a grey dot says so, it does not claim the link is dead)."""
    t = time.time()
    why, code = "", 0
    for attempt in (0, 1):
        try:
            code, why = _probe_once(url, timeout)
            break
        except urllib.error.HTTPError as e:
            code, why = e.code, ""
            break
        except Exception as e:  # noqa: BLE001
            why = type(e).__name__ + ": " + str(e)[:120]
    ms = int((time.time() - t) * 1000)
    if code:
        return {"ok": 200 <= code < 400, "code": code, "ms": ms, "why": why}
    local = urllib.parse.urlsplit(url).hostname in ("localhost", "127.0.0.1") or urllib.parse.urlsplit(url).hostname.endswith(".localhost")
    refused = "ConnectionRefusedError" in why or "gaierror" in why
    if (refused and local) or "ConnectionRefusedError" in why:
        ok = False
    else:
        ok = None            # timeout on the wire: checked twice, no answer, no verdict
    return {"ok": ok, "code": 0, "ms": ms, "why": why}


def link_check(link, self_base):
    """Where this Mac checks a link: its local URL, our own server for doc/ and servos/, the internet for https."""
    href, local = link.get("href", ""), link.get("local")
    if href.startswith("doc/"):
        return {"ok": bool(doc_path(href[4:])), "code": 200 if doc_path(href[4:]) else 404, "ms": 0,
                "why": "" if doc_path(href[4:]) else "file not found"}
    if local and not local.startswith("http"):
        return probe(self_base + local)
    if local:
        return probe(local)
    if href.startswith("http"):
        return probe(href, timeout=5.0)
    return {"ok": None, "code": 0, "ms": 0, "why": "no local address to check"}


def signed(v, bit):
    """Feetech sign-magnitude: bit `bit` is the sign."""
    return -(v & ((1 << bit) - 1)) if v & (1 << bit) else v


def servo_bus():
    try:
        with urllib.request.urlopen(SERVO_UPSTREAM + "/api/state", timeout=3) as r:
            st = json.load(r)
    except Exception as e:  # noqa: BLE001
        return {"up": False, "why": "servo page not answering at %s (%s)" % (SERVO_UPSTREAM, type(e).__name__)}
    rows = []
    for sid in st.get("ids") or []:
        s = (st.get("servos") or {}).get(str(sid)) or {}
        rows.append({"id": sid, "ok": s.get("ok"), "pos": s.get("pos"), "deg": s.get("deg"), "temp": s.get("temp"),
                     "volt": s.get("volt"), "load": signed(s.get("load") or 0, 10), "speed": s.get("speed"),
                     "current": signed(s.get("current") or 0, 15), "moving": s.get("moving"), "err": s.get("err")})
    return {"up": True, "wave": st.get("wave"), "why": st.get("why") or "", "moves": st.get("moves"),
            "started": st.get("started"), "servos": rows}


def cameras():
    try:
        with urllib.request.urlopen(CAMERAS, timeout=3) as r:
            c = json.load(r)
    except Exception as e:  # noqa: BLE001
        return {"up": False, "why": "camera.stream not answering (%s)" % type(e).__name__, "live": [], "off": {}}
    return {"up": True, "live": sorted((c.get("cameras") or {}).keys()), "off": c.get("skipped") or {}}


def unoq():
    """The Uno Q shows on adb when its USB is in. -> {up, serials, why}"""
    adb = shutil.which("adb") or "/opt/homebrew/bin/adb"
    if not os.path.exists(adb):
        return {"up": None, "why": "adb is not installed on this Mac", "serials": []}
    try:
        out = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=5).stdout
    except Exception as e:  # noqa: BLE001
        return {"up": None, "why": "adb did not answer (%s)" % type(e).__name__, "serials": []}
    serials = [l.split()[0] for l in out.splitlines()[1:] if l.strip().endswith("device")]
    return {"up": bool(serials), "serials": serials, "why": "" if serials else "no device on adb"}


def build_status(self_base):
    links = [(s["id"], i, l) for s in sections()["sections"] for i, l in enumerate(s["links"])]
    with cf.ThreadPoolExecutor(12) as ex:
        res = list(ex.map(lambda x: link_check(x[2], self_base), links))
    checks = {"%s/%d" % (sid, i): r for (sid, i, _), r in zip(links, res)}
    return {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "links": checks, "servo": servo_bus(), "cameras": cameras(),
            "unoq": unoq(), "up": sum(1 for r in res if r["ok"] is True), "down": sum(1 for r in res if r["ok"] is False),
            "unknown": sum(1 for r in res if r["ok"] is None), "total": len(res)}


def refresh_status(self_base):
    """Rebuild the link checks in the background; the next caller reads the fresh cache."""
    global _building
    with _lock:
        if _building:
            return
        _building = True
    try:
        body = build_status(self_base)
        with _lock:
            _cache.update(at=time.time(), body=body)
    finally:
        with _lock:
            _building = False


def status(self_base):
    """Last known link checks, the servo bus always fresh. A stale answer is served at once and a
    rebuild starts in the background (an-app... a slow GitHub probe must not blank the page's dots)."""
    with _lock:
        have = _cache["body"] is not None
        fresh = have and time.time() - _cache["at"] < STATUS_TTL
        if have:
            body = dict(_cache["body"])
    if fresh:
        body.update(servo=servo_bus())
        return body
    if have:
        threading.Thread(target=refresh_status, args=(self_base,), daemon=True).start()
        body.update(servo=servo_bus(), stale=True)
        return body
    refresh_status(self_base)          # first ever call builds inline; main() prewarms so this is rare
    with _lock:
        body = dict(_cache["body"] or {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "links": {}})
    body.update(servo=servo_bus())
    return body


def items():
    out = []
    for s in sections()["sections"]:
        for l in s["links"]:
            href = l["href"]
            url = href if href.startswith("http") else "https://apps.ce-net.com" + (href if href.startswith("/") else "/microduck/" + href)
            out.append({"id": "microduck.console:" + s["id"] + ":" + href, "title": l["title"], "kind": "link",
                        "section": s["title"], "url": url, "text": l.get("note", "")})
    return {"app": APP, "items": out}


class H(http.server.BaseHTTPRequestHandler):
    server_version = "microduck.console"

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % a))

    def send(self, code, body, ctype="application/json", extra=()):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def self_base(self):
        return "http://127.0.0.1:%d/" % self.server.server_address[1]

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path in ("/", "/index.html"):
            with open(os.path.join(HERE, "web", "index.html"), "rb") as f:
                return self.send(200, f.read(), "text/html; charset=utf-8")
        if path == "/api/health":
            return self.send(200, {"app": APP, "up": True})
        if path == "/api/sections":
            return self.send(200, sections())
        if path == "/api/status":
            return self.send(200, status(self.self_base()))
        if path == "/api/items":
            return self.send(200, items())
        if path == "/servos":
            return self.send(301, b"", "text/plain", [("Location", "servos/")])
        if path.startswith("/servos/"):
            return self.proxy(path[len("/servos"):])
        if path.startswith("/doc/"):
            return self.doc(path[5:])
        return self.send(404, {"error": "no such route", "path": path})

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/servos/"):
            return self.proxy(path[len("/servos"):])
        return self.send(404, {"error": "no such route"})

    def proxy(self, sub):
        n = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(n) if n else (b"" if self.command == "POST" else None)
        req = urllib.request.Request(SERVO_UPSTREAM + sub, data=data, method=self.command if self.command != "HEAD" else "GET")
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                body, code, ctype = r.read(), r.status, r.headers.get("Content-Type", "application/octet-stream")
        except urllib.error.HTTPError as e:
            body, code, ctype = e.read(), e.code, e.headers.get("Content-Type", "text/plain")
        except Exception as e:  # noqa: BLE001
            return self.send(502, "the servo page at %s is not answering: %s" % (SERVO_UPSTREAM, e), "text/plain")
        if ctype.startswith("text/html"):
            body = rewrite_servo_html(body)
        return self.send(code, body, ctype)

    def doc(self, rel):
        full = doc_path(rel)
        if not full:
            return self.send(404, "not in the Microduck group: " + rel, "text/plain")
        if full.endswith(".md"):
            sys.path.insert(0, os.path.join(DEV, "work-show"))
            import mdview
            with open(full, encoding="utf-8") as f:
                page = mdview.page(f.read())
            back = '<p style="margin:0 0 1em"><a href="%s">&larr; Microduck</a></p>' % ("../" * rel.count("/") + "../")
            return self.send(200, page.replace('<main class="prose">', '<main class="prose">' + back, 1),
                             "text/html; charset=utf-8")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if full.endswith((".log", ".yaml", ".yml", ".py", ".json", ".ino", ".csv")):
            ctype = "text/plain; charset=utf-8"
        with open(full, "rb") as f:
            return self.send(200, f.read(), ctype)


def rewrite_servo_html(body):
    """The servo page calls /api/... from the root; under /microduck/servos/ that must be relative."""
    return body.replace(b"fetch('/api/", b"fetch('api/").replace(b'fetch("/api/', b'fetch("api/')


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8946
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=refresh_status, args=("http://127.0.0.1:%d/" % port,), daemon=True).start()
    print("microduck.console on http://127.0.0.1:%d (apps.ce-net.com/microduck/)" % port, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
