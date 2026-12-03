#!/usr/bin/env python3
"""Live servo page + smooth wave, one process owning the Uno Q bus.

    python3 servo_live.py [--ids 1,2,3] [--port 8937]
    open http://127.0.0.1:8937/

Why one process: two programs on the bus collide (09:07), and 20 position writes a second to
three servos lost the second and third servo's commands and made the first one shake (09:19).
Now each half-swing is ONE sync-write packet (no replies) with goal position, speed and
acceleration, so every servo runs its own smooth profile; between moves the loop only reads.

Metrics per servo, one 15-byte read from address 56 (Feetech STS table, checked on HD-1910
10-02: 56 position, 62 voltage and 63 temperature read back sane):
56 position, 58 speed, 60 load, 62 voltage (0.1 V), 63 temperature (C), 65 status, 66 moving,
69 current (raw units, scale not yet confirmed for HD-1910).
Limits: any servo >= 55 C, or the lowest voltage < 5.5 V on two reads in a row -> wave stops,
torque off. Signed: foreman/microduck-assembly, 2026-10-02.
"""
import argparse, json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv, _argv = ["x", "none"], sys.argv
exec(open(os.path.join(HERE, "bus.py")).read().replace("\nmain()", ""))
sys.argv = _argv

ap = argparse.ArgumentParser()
ap.add_argument("--ids", default="1,2,3")
ap.add_argument("--port", type=int, default=8937)
ap.add_argument("--wave", action="store_true", help="start the wave at once")
args = ap.parse_args()
IDS = [int(x) for x in args.ids.split(",")]
LO, HI = 1024, 3072              # Leif 09:2x: 1024 counts looked like 45 deg, so 90 deg = 2048 counts here (~8192/rev; scale from eye, not measured)
DEG_PER_COUNT = 90 / 2048
PERIOD = 3.0                     # one full out-and-back per servo
SPEED, ACC = 2400, 60            # steps/s, x100 steps/s^2: ~1.1 s per 90 deg glide
TEMP_MAX, V_MIN = 55, 5.5
TEMP_RESUME = 45                 # Leif "constantly moving": a hot stop rests limp and resumes here

lock = threading.Lock()
state = {"ids": IDS, "servos": {}, "wave": False, "why": "", "started": None, "moves": 0, "hist": []}


def s16(lo, hi):
    v = lo | hi << 8
    return -(v & 0x7FFF) if v & 0x8000 else v   # Feetech sign bit 15


def sync_write_pos(b, targets):
    """One packet, no replies: [acc, pos lo, pos hi, time lo, time hi, speed lo, speed hi] per id."""
    params = [41, 7]
    for i, p in targets:
        params += [i, ACC, p & 0xFF, p >> 8, 0, 0, SPEED & 0xFF, SPEED >> 8]
    b.call("bus_send", list(packet(0xFE, 0x83, params)), 2)


def torque_off(b):
    params = [40, 1]
    for i in IDS: params += [i, 0]
    b.call("bus_send", list(packet(0xFE, 0x83, params)), 2)


def poll(b):
    out = {}
    for i in IDS:
        r = None
        for _ in range(3):
            r = read(b, i, 56, 15)
            if r and len(r["data"]) == 15: break
            r = None
        if not r:
            out[i] = {"ok": False}; continue
        d = r["data"]
        out[i] = {"ok": True, "pos": d[0] | d[1] << 8, "deg": round(((d[0] | d[1] << 8) - LO) * DEG_PER_COUNT, 1),
                  "speed": s16(d[2], d[3]), "load": s16(d[4], d[5]), "volt": d[6] / 10, "temp": d[7],
                  "status": d[9], "moving": d[10], "current": d[13] | d[14] << 8, "err": r["err"]}
    return out


def loop():
    b = Bus(); b.call("bus_begin", 1000000)
    sag, nxt, phase_t0 = 0, {}, None
    while True:
        with lock:
            want, cmd = state["wave"], state.pop("cmd", None)
        if cmd == "stop":
            with lock: state["cooling"] = False
        if cmd == "stop" or (not want and phase_t0 is not None):
            torque_off(b); phase_t0 = None
        if want and phase_t0 is None:
            phase_t0 = time.time(); nxt = {i: phase_t0 + k * PERIOD / 3 for k, i in enumerate(IDS)}
            side = {i: 0 for i in IDS}
            with lock: state["started"] = time.strftime("%H:%M:%S"); state["moves"] = 0
        if want:
            now, due = time.time(), []
            for i in IDS:
                if now >= nxt[i]:
                    side[i] ^= 1; due.append((i, HI if side[i] else LO)); nxt[i] += PERIOD / 2
            if due:
                sync_write_pos(b, due)
                with lock: state["moves"] += len(due)
        m = poll(b)
        why = ""
        temps = [v["temp"] for v in m.values() if v.get("ok")]
        volts = [v["volt"] for v in m.values() if v.get("ok")]
        if temps and max(temps) >= TEMP_MAX: why = "hot: %d C" % max(temps)
        sag = sag + 1 if volts and min(volts) < V_MIN else 0
        if sag >= 2: why = "voltage sag: %.1f V" % min(volts)
        with lock:
            state["servos"] = m; state["t"] = time.time()
            state["hist"] = (state["hist"] + [[round(time.time(), 2)] + [m[i].get("pos") for i in IDS]])[-300:]
            if why and state["wave"]:
                state["wave"] = False; state["why"] = why + " at " + time.strftime("%H:%M:%S")
                state["cooling"] = why.startswith("hot")
            elif state.get("cooling") and temps and max(temps) <= TEMP_RESUME and not state["wave"]:
                state["cooling"] = False; state["wave"] = True
                state["why"] = "cooled to %d C, resumed at %s" % (max(temps), time.strftime("%H:%M:%S"))
        time.sleep(0.03)


PAGE = r"""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Microduck servos</title><style>
:root{--bg:#fafaf7;--fg:#1c1c1a;--mut:#6b6b66;--card:#fff;--line:#e4e2dc;--acc:#d9480f;--ok:#2f9e44;--bad:#e03131}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--fg:#eceae4;--mut:#9a988f;--card:#20201d;--line:#34332e}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.4 -apple-system,system-ui,sans-serif;padding:16px;max-width:980px;margin:auto}
h1{font-size:20px;margin:0 0 4px}.mut{color:var(--mut);font-size:13px}
.bar{display:flex;gap:8px;align-items:center;margin:12px 0;flex-wrap:wrap}
button{font:inherit;padding:10px 18px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}
button.go{background:var(--acc);color:#fff;border-color:var(--acc)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
.card h2{font-size:16px;margin:0 0 8px;display:flex;justify-content:space-between}
.row{display:flex;justify-content:space-between;padding:3px 0;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}
.row:last-child{border:0}.big{font-size:28px;font-weight:600;font-variant-numeric:tabular-nums}
canvas{width:100%;height:180px;background:var(--card);border:1px solid var(--line);border-radius:12px;margin-top:12px}
.dot{width:10px;height:10px;border-radius:5px;display:inline-block}
</style></head><body>
<h1>Microduck servos, live</h1><div class=mut id=sub>connecting</div>
<div class=bar><button class=go onclick="cmd('wave')">Start wave</button><button onclick="cmd('stop')">Stop</button><span id=wave class=mut></span></div>
<div class=grid id=grid></div><canvas id=c></canvas>
<div class=mut style="margin-top:8px">Position in degrees from the wave's low end (0 to 90). Current is the servo's raw reading; its unit is not yet confirmed for the HD-1910.</div>
<script>
const C=['#d9480f','#1971c2','#2f9e44'];
async function cmd(c){await fetch('/api/'+c,{method:'POST'});tick()}
function row(k,v){return `<div class=row><span>${k}</span><b>${v}</b></div>`}
async function tick(){try{const s=await (await fetch('/api/state')).json();
document.getElementById('sub').textContent='Updated '+new Date(s.t*1000).toLocaleTimeString()+' · Uno Q bus 1 Mbit/s';
document.getElementById('wave').textContent=s.wave?('Wave running since '+s.started+', '+s.moves+' moves'):('Stopped'+(s.why?': '+s.why:''));
document.getElementById('grid').innerHTML=s.ids.map((i,k)=>{const v=s.servos[i]||{};if(!v.ok)return `<div class=card><h2>Servo ${i}<span style="color:var(--bad)">no reply</span></h2></div>`;
return `<div class=card><h2><span><span class=dot style="background:${C[k]}"></span> Servo ${i}</span><span style="color:${v.moving?'var(--acc)':'var(--mut)'}">${v.moving?'moving':'still'}</span></h2>
<div class=big>${v.deg}°</div>${row('Position',v.pos+' / 4095')}${row('Speed',v.speed+' steps/s')}${row('Load',v.load)}
${row('Voltage',v.volt.toFixed(1)+' V')}${row('Temperature',v.temp+' °C')}${row('Current (raw)',v.current)}${row('Status byte',v.status)}</div>`}).join('');
draw(s)}catch(e){document.getElementById('sub').textContent='no connection to servo_live.py'}}
function draw(s){const cv=document.getElementById('c'),r=devicePixelRatio||1;cv.width=cv.clientWidth*r;cv.height=cv.clientHeight*r;
const g=cv.getContext('2d'),h=s.hist;if(h.length<2)return;const t0=h[0][0],t1=h[h.length-1][0],W=cv.width,H=cv.height;
g.lineWidth=2*r;s.ids.forEach((id,k)=>{g.strokeStyle=C[k];g.beginPath();h.forEach((p,j)=>{if(p[k+1]==null)return;const x=(p[0]-t0)/(t1-t0||1)*W,y=H-(p[k+1]-900)/(3200-900)*H;j?g.lineTo(x,y):g.moveTo(x,y)});g.stroke()})}
setInterval(tick,250);tick();
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype):
        b = body.encode(); self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith("/api/state"):
            with lock: self._send(200, json.dumps(state), "application/json")
        else: self._send(200, PAGE, "text/html; charset=utf-8")
    def do_POST(self):
        with lock:
            if self.path == "/api/wave": state["wave"] = True; state["why"] = ""
            elif self.path == "/api/stop": state["wave"] = False; state["cmd"] = "stop"; state["why"] = "stopped from the page"
            else: return self._send(404, "{}", "application/json")
        self._send(200, "{}", "application/json")


if __name__ == "__main__":
    if args.wave: state["wave"] = True
    threading.Thread(target=loop, daemon=True).start()
    print("servo_live on http://127.0.0.1:%d/ ids %s" % (args.port, IDS), flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), H).serve_forever()
