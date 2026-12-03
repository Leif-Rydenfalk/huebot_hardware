STATUS: WORKING (v0.1.0, 2026-09-11) — the Arduino UNO Q on this desk is on the
mesh as `ce.unoq`. Read ops answer live off the board (identity, temperature, GPIO,
LED state); `led`/`blink` drive a physical user LED and are gated by `unoq:actuate`.
Tests: `PYTHONPATH=../ce-py python3 -m unittest discover -s tests` (18, no hardware,
no network). Proven against the real board: `unoqctl blink green` blinked the LED.

# ce-unoq

The **Arduino UNO Q** — a Qualcomm Dragonwing board (Debian GNU/Linux 13 on an
aarch64 QRB2210/QCM2290-class SoC, plus an STM32 MCU) — attached to this node's
host over USB-C. This ceapp is the board's **mesh door**: it reaches the board
over `adb` and turns the board's own facts and its user LEDs into ops any node on
the mesh can call.

It is one app, one repo, one container (per the ceapp standard). It talks to the
world only through its node. The only place that knows adb exists is `unoq.py`;
`main.py` and the tests speak to a `Board`.

## What it does NOT do

- It does **not** flash firmware or write the board's OS.
- It does **not** change the board's boot configuration.
- It does **not** claim the board's CDC-ACM serial port (`/dev/cu.usbmodem*`) —
  that port is silent on this unit and is held open by twin-gateway.
- `led`/`blink` write only `/sys/class/leds/*/brightness` (group `gpiod`,
  no root). `gpio` is read-only.

## Wire — `ce.unoq` / `unoq/ctl`

| op | args | result |
|---|---|---|
| `describe` | | the API, the doctrine, the LED names, the capability |
| `reachable` | | is a board answering adb now, and which serial |
| `identity` | | model, hostname, kernel, arch, OS, RAM (MB), uptime (s) — live |
| `temp` | | named thermal zones (`cpu0`, `cpu1`, `gpu`) in degrees C |
| `leds` | | every user LED (`red`/`green`/`blue`) and whether it is lit |
| `gpio` | `chip=gpiochip1`, `line=0` | one GPIO line's level (read-only) |
| `led` | `name` (red\|green\|blue), `on` (bool) | set a user LED — **cap `unoq:actuate`** |
| `blink` | `name`, `count=3`, `on_ms=200`, `off_ms=200` | blink a user LED — **cap `unoq:actuate`** |

Read ops are open; the two actuate ops require `unoq:actuate`. The authorizer is
built from `CE_UNOQ_AUTH` (default `capiam` — ce-iam verifies, and an authorizer
that throws denies).

## CLI

```sh
python3 unoqctl.py describe
python3 unoqctl.py identity
python3 unoqctl.py temp
python3 unoqctl.py leds
python3 unoqctl.py blink green --count 5     # needs unoq:actuate
```

The CLI sends the identical envelope any node sends; it is never privileged.

## Config (env)

| var | meaning | default |
|---|---|---|
| `CE_NODE_URL` / `CE_API_TOKEN` | the node (via ce-py) | data-dir defaults |
| `CE_UNOQ_SERIAL` | which board (adb serial) | the single attached device |
| `CE_UNOQ_ADB` | the adb binary | `adb` on PATH, then known install dirs |
| `CE_UNOQ_AUTH` | posture for actuate ops (`capiam\|allowlist\|allow\|deny`) | `capiam` |

## Why not a `ce` node ON the board yet

The goal is a second physical ce-net node. The board is a full Debian aarch64 box
that could run one — but not today, and the reason is specific:

- There is **no aarch64-linux `ce` binary** on this Mac (the local build is
  Mach-O arm64, for macOS), and no ready way to make one here right now: the Mac's
  Docker daemon is down, there is no cross toolchain (`cross`/`zig`/`podman`
  absent, no `aarch64-unknown-linux-gnu` rustup target), and cross-building the
  full `ce` workspace under qemu on an 8 GB Mac while Leif is working is not a
  thing to start unasked.
- The board itself can't build or pull one today: it has **no network**
  (`wlan0` down; not on the LAN) and its **clock is wrong** (Aug 9, no NTP without
  a network), so TLS to GitHub fails. Its root disk has only **2.5 GB free** — the
  `ce` build tree is ~17 GB.

**What would change it** (any one unblocks a real node):
1. `docker buildx build --platform linux/arm64` a static/musl `ce` (or an image)
   on the Mac — exactly how `twinton-edge` produced its `twin-gateway-linux-arm64`
   — then push the binary over adb and start it `ce start --no-economy`, dialing
   this Mac's node as bootstrap over an `adb reverse` tunnel (proven: the board
   reached the Mac node's `/health` = 200 that way).
2. Put the board on the **TroubleMaker** Wi-Fi (the arduino user has NetworkManager
   `network-control`, so `nmcli dev wifi connect` needs no root — only the PSK,
   which is not in any vault on this Mac), which fixes the clock and gives it
   internet to `curl` the ce installer itself.

Until then, this app is the honest, working answer to "use the UNO Q": observe it
and drive its LEDs, live, from anywhere on the mesh.

## Tests

```sh
PYTHONPATH=../ce-py python3 -m unittest discover -s tests
```
