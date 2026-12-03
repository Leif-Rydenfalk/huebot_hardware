# The UNO Q project — what is in `~/dev/unoq/`

Started 2026-09-11 from Leif's ask: *"animate something cool on the aurdion uno q.
setup ce-net on it with wifi code Trouble maker … the test is to install stuff
remotely"*. His words, verbatim and in order, are in [LeifSays.md](LeifSays.md);
when any summary disagrees with that file, that file is right.

One folder, one repo per thing, each independently useful:

| repo | interface | what it is |
|---|---|---|
| **ce-unoq** (this one) | `ce.unoq` | the board's mesh door **over adb/USB**, from the Mac. Predates the board having its own node. Still the out-of-band path when wifi is down — which it was, twice, on the first day. |
| **[hw-led-matrix](https://github.com/ce-net/hw-led-matrix)** | `ce.hw.led-matrix` | the 13 × 8, 3-bit-grayscale panel. Life + boids at an MCU-confirmed 50.0 fps. |
| **[hw-rgb-led](https://github.com/ce-net/hw-rgb-led)** | `ce.hw.rgb-led` | LED3, the true PWM RGB LED, at 12 bits per channel, driven by live board state. |
| **[net-tunnel](https://github.com/ce-net/net-tunnel)** | `ce.net.tunnel` | the board's own outbound tunnel. google.com: blocked direct, `204` in 0.74 s through it. |

The board is also the hub of **[home-control](../../home-control)** (`ce.home.control`): lights, appliances and the front door, gated by ce-cap. Since 2026-09-26 the Mac ↔ board mesh answers in 44–58 ms (5/5).

Related, and living in their own repos because they are not about this board:
`ce-geo` (`ce.geo` — where every node is) and `gods-eye-view` (the globe).

## The state that took the longest to establish

| fact | value | how it was measured |
|---|---|---|
| board on wifi | `192.168.1.115`, `TroubleMaker-2.4G`, joined with **no root** | `nmcli dev wifi connect` as user `arduino`; polkit allowed it |
| the clock | fixed itself once there was a route (Aug 9 → Sep 11) | the RTC is dead at 1970 — this board cannot know the time offline |
| remote install | `gh release download` → `scp` → `ce install-service` | never cross-compiled; Docker's daemon was down and the tree pulls `openssl-sys` + `aws-lc-sys` |
| the node | `75ccba6e3540f4e5…`, systemd **user** unit with linger | root is never needed anywhere in the chain |
| BSSID visibility | the board **can** read BSSIDs; **macOS 26.6 cannot** | `nmcli … dev wifi list` vs `ipconfig getsummary` returning `<redacted>` |
| the panel | 13 × 8 = 104 px, 8 grey levels — **not** 20 × 10 | `mx_shape`, read back from the MCU |
| mesh vs ssh | mesh request by NodeId **70 ms**; fresh ssh **434 ms** | 7 and 5 samples, medians |

That last row is why the addressing changed. Leif: *"let ce-net handle the
routing dont do it manually with addresses."*

## Known broken, as of the end of 2026-09-11

- **Mac ↔ board mesh RPC is timing out.** Both nodes are individually healthy
  (Mac → Mac is 39 ms; `geoctl.py where` on the board is 0.55 s locally), and the
  peer link resolves, but cross-node `geo/ctl` requests hit the 20 s timeout in
  both directions. It worked at 32–70 ms earlier the same day. Not diagnosed.
  Not caused by the tunnel — it persists with `net-tunnel` stopped.
- `net-tunnel` is installed and carrying traffic as a **systemd unit**, but it
  is **not** running as a ceapp: the supervised copy crash-looped and was
  uninstalled. The tunnel works; its mesh service does not.
- The globe draws **no** ce-net nodes yet. See `ce-geo` and `gods-eye-view`.
