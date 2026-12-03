# Microduck app group

**Open it:** https://apps.ce-net.com/microduck/ (phone and Mac, behind the ce-net sign-in). On this Mac: http://127.0.0.1:8946/.

Leif, 2026-10-02 09:2x: "I want a clean microduck app with all of the servo metrics and controls, all of the lvie feeds and controllers and connections, all of the open source apps and training the microduck in a huge ce app group which i can easily navigate around and see everything on one page in our distributed os" and "including teh assembly instructions etc".

![Mac](proof/mac-final.png)

## What is on the page

1. **Servos**: a live table per servo (angle, encoder, temperature, voltage, load, current, speed), Start wave and Stop, and the full servo page folded in below.
2. **Live feeds**: servo encoders, cameras on camera.stream (live or not plugged in), the print farm cameras.
3. **Controllers and connections**: Uno Q on USB, the URT-2 servo bus, the 7.4 V supply, each with a live dot.
4. **Assembly instructions**: the assembly guide (46 steps, timers, voice notes), the 3D tutorial, the production line, the build book, the CAD.
5. **Electronics and wiring**, **Parts**, **Training and simulation**, **Open-source apps** (Pollen microduck, microduck_rl, Rhoban bam, Open Duck Mini, with licences).

Every link has a dot: green answers now, red is down, grey could not be checked. A section chip at the top turns red when one of its links is down.

## Checked 2026-10-02 13:15

- 41 of 42 links answer. The servo page (:8937) is down right now, so the servo row shows red. That is the page being honest: the servo prototype was stopped by the bench lane.
- Tests: `python3 -m unittest discover -s tests` in this repo, 6 of 7 pass; the 7th is the live-link check and fails on that same servo page.
- Adding a page: one line in `sections.json`, no code change.

## Where it lives

Repo `~/dev/microduck-console` (ceapp `microduck.console`), launchd `com.ce.microduck-console`, door route in `ce-fleet/door/gate.py` (commit 7db564e), launchpad card `microduck-console`.

Phone view: [proof/phone-final.png](proof/phone-final.png).

foreman/microduck-assembly.2, goal 77.
