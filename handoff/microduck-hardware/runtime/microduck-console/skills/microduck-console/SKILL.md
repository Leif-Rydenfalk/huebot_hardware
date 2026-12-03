---
name: microduck-console
description: "Use when running, calling or extending microduck.console: The Microduck app group: one page with every servo's live metrics and the wave/stop controls, the live feeds, the Uno Q and servo-bus connections, the assembly guide and tutorial, wiring, parts, training/simulation and... Covers how it starts, its commands and doors, and how it becomes a typed cell."
---

# microduck.console

The Microduck app group: one page with every servo's live metrics and the wave/stop controls, the live feeds, the Uno Q and servo-bus connections, the assembly guide and tutorial, wiring, parts, training/simulation and the open-source upstreams, each link checked live from this Mac. Page and API on 127.0.0.1:8946, apps.ce-net.com/microduck/; `items` answers one item per link.

repo https://github.com/Leif-Rydenfalk/microduck-console.git, read at 7650cdd, checkout `/Users/leifrydenfalk/dev/microduck-console`. Written by skill.write from the cell's own files; rerun it after a change.

## Use it

From its ceapp.toml:

- runtime: `script`
- provides: `["ce.microduck.console"]`
- entry: `server.py`
- uses: `[]`
- requires: `["native"]`

Find it: `ce-find microduck.console` (every front door), `repo-index get microduck.console` (which machines have it), `ce-door list` (typed cells running here).

## Build with it

microduck.console has no typed `api!` yet, so other cells cannot call it by name. Call it with the commands above, or make it a cell:

1. `cell-forge new-cell <area>.<function>` per function it serves (one function per cell, ~/dev/ce-fleet/standards/a-cell-is-one-function.md).
2. Move the logic behind the typed ops; the old door forwards to the cell. Steps: ~/dev/rust-stack/docs/CELL-RECIPE.md and ~/dev/rust-stack/docs/FUNCTION-CELL-MIGRATION.md.
3. `skill-write <checkout> --save` writes the typed skill in place of this one.

<!-- skill.write: hand-written notes below this line are kept on rewrite -->

