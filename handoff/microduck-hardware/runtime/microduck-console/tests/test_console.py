"""microduck.console: routes, the servo proxy rewrite, the doc allowlist, and that every link in sections.json answers.

    python3 -m unittest discover -s tests -v

The live check (test_every_link_answers) runs against the services on this Mac; set MICRODUCK_OFFLINE=1 to skip it.
"""
import http.server
import json
import os
import sys
import threading
import unittest
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)


class FakeServo(http.server.BaseHTTPRequestHandler):
    posts = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/":
            body, ctype = b"<script>fetch('/api/state');fetch('/api/'+c,{method:'POST'})</script>", "text/html"
        else:
            body = json.dumps({"ids": [1], "servos": {"1": {"ok": True, "pos": 2048, "deg": 90.0, "temp": 40, "volt": 7.2,
                                                              "load": 1024 + 5, "current": 32768 + 3, "speed": 0}},
                               "wave": False}).encode()
            ctype = "application/json"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        FakeServo.posts.append(self.path)
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")


def serve(handler):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class ConsoleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = serve(FakeServo)
        os.environ["MICRODUCK_SERVO_UPSTREAM"] = "http://127.0.0.1:%d" % cls.fake.server_address[1]
        import server
        server.SERVO_UPSTREAM = os.environ["MICRODUCK_SERVO_UPSTREAM"]
        cls.server = server
        cls.srv = serve(server.H)
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_address[1]

    def get(self, path, data=None):
        req = urllib.request.Request(self.base + path, data=data, method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read(), r.headers.get("Content-Type")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers.get("Content-Type")

    def test_page_and_health(self):
        code, body, _ = self.get("/")
        self.assertEqual(code, 200)
        self.assertIn(b"Microduck", body)
        self.assertEqual(json.loads(self.get("/api/health")[1]), {"app": "microduck.console", "up": True})

    def test_sections_cover_every_area_leif_named(self):
        ids = [s["id"] for s in json.loads(self.get("/api/sections")[1])["sections"]]
        for want in ("servos", "feeds", "connections", "opensource", "training", "assembly", "electronics", "parts"):
            self.assertIn(want, ids)

    def test_servo_proxy_makes_api_relative_and_passes_controls(self):
        code, body, ctype = self.get("/servos/")
        self.assertEqual(code, 200)
        self.assertNotIn(b"fetch('/api/", body)
        self.assertIn(b"fetch('api/state')", body)
        self.assertEqual(self.get("/servos/api/stop", data=b"")[0], 200)
        self.assertIn("/api/stop", FakeServo.posts)

    def test_servo_counts_are_signed(self):
        bus = self.server.servo_bus()
        self.assertTrue(bus["up"])
        s = bus["servos"][0]
        self.assertEqual((s["load"], s["current"]), (-5, -3))

    def test_doc_renders_markdown_and_refuses_escape(self):
        code, body, ctype = self.get("/doc/microduck/docs/SERVO-TEST-LEIF-2026-10-01.md")
        self.assertEqual(code, 200)
        self.assertTrue(ctype.startswith("text/html"))
        self.assertIn(b"&larr; Microduck", body)
        self.assertEqual(self.get("/doc/microduck/../../../../.ssh/config")[0], 404)
        self.assertEqual(self.get("/doc/nope/README.md")[0], 404)

    def test_items(self):
        items = json.loads(self.get("/api/items")[1])["items"]
        self.assertGreater(len(items), 30)
        self.assertTrue(all(i["url"].startswith("https://") for i in items))

    @unittest.skipIf(os.environ.get("MICRODUCK_OFFLINE"), "offline")
    def test_every_link_answers(self):
        # the real servo page for this one, not the fake
        self.server.SERVO_UPSTREAM = "http://127.0.0.1:8937"
        try:
            st = json.loads(self.get("/api/status")[1])
        finally:
            self.server.SERVO_UPSTREAM = os.environ["MICRODUCK_SERVO_UPSTREAM"]
            self.server._cache.update(at=0.0, body=None)
        bad = {k: v for k, v in st["links"].items() if v["ok"] is False}
        self.assertEqual(bad, {}, "links checked and down (ok None = could not check, not a dead link)")


if __name__ == "__main__":
    unittest.main()
