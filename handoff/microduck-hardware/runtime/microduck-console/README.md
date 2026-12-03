# microduck.console — the Microduck app group

One page for everything Microduck: Leif 2026-10-02 09:2x, "I want a clean microduck app with all of the
servo metrics and controls, all of the live feeds and controllers and connections, all of the open source
apps and training the microduck in a huge ce app group which i can easily navigate around and see everything
on one page in our distributed os" and "including teh assembly instructions etc".

- Page: **https://apps.ce-net.com/microduck/** (ce-fleet door, session-gated: the controls move servos)
- Local: http://127.0.0.1:8946/ · launchd `com.ce.microduck-console` · launchpad card `microduck-console`
- ceapp: installed with `ce app install ~/dev/microduck-console` (daemon disabled — launchd supervises, the
  ce supervisor must not fight it for the port)

## Sections

Servos (live table + wave/stop + the full servo page embedded) · Live feeds · Controllers and connections ·
Assembly instructions · Electronics and wiring · Parts · Training and simulation · Open-source apps.
Every link carries a live dot, probed from this Mac every 20 s. `sections.json` is the whole menu — edit it
without touching code.

## API

- `GET /api/health` — `{"app": "microduck.console", "up": true}`
- `GET /api/sections` — the menu
- `GET /api/status` — every link's probe result, the servo bus, cameras, the Uno Q on adb
- `GET /api/items` — one corpus item per link (ce-index corpus contract)
- `/servos/...` — proxied to the servo page (:8937), absolute `/api/` calls rewritten relative
- `/doc/<root>/<path>` — allowlisted repos: microduck, microduckling, assembly-guide, servo-bus-over-wifi

## How the status stays honest and fast

- **Stale-while-revalidate**: the last known checks answer at once; a background rebuild starts when the
  20 s TTL passes; the build is prewarmed at boot. A slow probe never blanks the page's dots.
- **prime256v1 TLS**: this Mac's network drops X25519 TLS handshakes to some hosts (measured 2026-10-02:
  raw X25519 times out every time, prime256v1 answers in ~2 s, curl agrees). `probe()` pins prime256v1.
- **One retry** on a dropped flow, then **grey, not red**: a timeout that survives the retry means "could
  not check", never "the link is dead". Red is reserved for decisive failures (refused, HTTP error, a
  missing allowlisted file).
- The 7.4 V supply dot reads the servos that actually answer; a dead servo cannot paint the supply red.

## Tests and proof

`python3 -m unittest discover -s tests` — 7 tests: routes, proxy rewrite, doc allowlist (including the
`../../` escape), items, and every link in sections.json answers (set `MICRODUCK_OFFLINE=1` to skip).
Proof screenshots, signed in through the public door: `docs/proof/mac-final.png`, `docs/proof/phone-final.png`.

foreman/microduck-assembly.2, goal 77, 2026-10-02.


## Recovery and replica requirements

The installed and committed com.ce.microduck-console recipes matched on October8,
including Homebrew Python, server.py8946, its working directory and KeepAlive.
The launch contract now records that interpreter and protects stop under the
existing job. Restore through the Microduck device owner; do not fork another copy.

Startup binds the listener, then builds status using twelve link-probe workers,
servo/camera service reads and adb devices. That ADB command may start the local
ADB server. Startup does not send a wave or servo-motion command, but it does
perform device-related probes. Recovery therefore declares hardware effects and
automatic startup off pending the device owner's review. The HTTP health response
alone does not prove that links, the board, servo state or cameras are ready.

Restore server.py, sections.json and web/, plus the document roots declared in
ROOTS: Microduck/Microduckling designs, Assembly Guide and servo-bus-over-wifi.
Markdown rendering also needs work-show's mdview. Preserve the existing upstream
configuration, gate identity/access policy and the device owners' services; review
all machine-local paths before restoring the launchd recipe. This review read
source and recipes only. No probe, ADB command, hardware or live restart ran.
Signed foreman/win-6ffb.
