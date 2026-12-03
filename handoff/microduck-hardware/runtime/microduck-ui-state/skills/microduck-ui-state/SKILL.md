---
name: microduck-ui-state
description: "Use when calling or building on the microduck.ui-state cell (ce-net api microduck.ui-state v1): The UI state of microduck, shared by every face (web, native, phone), stored in state.store (app `microduck`, collection `ui`). Covers finding and starting it by name, the rights each op needs, every op (Get, Put) with Rust, Python and TypeScript calls, its errors, and depending on it from another cell."
---

# microduck.ui-state

The UI state of microduck, shared by every face (web, native, phone), stored in state.store (app `microduck`, collection `ui`). Ops: `HealthOp`, `Get(key)`, `Put{key,value}`. Depends on `state.store@2`.

api `microduck.ui-state` v1, types crate `microduck-ui-state-api`, repo https://github.com/Leif-Rydenfalk/microduck-ui-state.git, read at e1d8da6, checkout `/home/asdfghj/dev/microduck-ui-state`. Written by skill.write from the cell's own files; rerun it after a change.

## Use it

### Find it and start it

Callers never use a host or port. `by_name` tries this machine's door (port 7700), then net.find's healthy replicas, then every net.mesh peer's door, then starts the cell here from its cell.toml.

- Running here? `ce-door list | grep '^microduck.ui-state '`
- Start: nobody starts it by hand. The door reads cell.toml when a caller asks for it (cell.toml runs `target/release/microduck-ui-state` with args ["serve"]).
- Depends on `state.store@2`: the door starts those first.
- Move or place it: `ce-door place microduck.ui-state <ip>`, `ce-door move microduck.ui-state <ip>`, `ce-door stop microduck.ui-state`.

### Rights

Every op needs one right, checked at the door by ce-cap (default deny).

| op | right |
|---|---|
| HealthOp | `microduck.ui-state:health` |
| Get | `microduck.ui-state:read` |
| Put | `microduck.ui-state:write` |

- On a node the cell's node roots (every net.mesh peer), sign for yourself: Rust `ce_gate::self_proof::<MicroduckUiState>(60)?`, Python `self_proof()`, TypeScript `selfProof()`. It covers `microduck.ui-state:*` for 60 s.
- Any other caller needs a grant minted on the cell's node: `ce-iam grant --to <caller node hex> --action 'microduck.ui-state:*' --nonce <unique n>`, then `ce_gate::proof::<MicroduckUiState>(&id, &chain)`. Get the caller's hex with `ce-iam whoami` on the caller.

### Connect

```rust
use ce_wire::Client;
use microduck_ui_state_api::*;

let token = ce_gate::self_proof::<MicroduckUiState>(60)?;
let mut c = Client::<MicroduckUiState>::by_name(token).await?;
c.deadline = std::time::Duration::from_secs(30); // default 1 s
```

```ts
import { MicroduckUiStateClient } from '<checkout>/sdk/ts/MicroduckUiState.ts';
const c = await MicroduckUiStateClient.byName();
```

### Ops

#### HealthOp `(()) -> Health`, needs `microduck.ui-state:health`

```rust
let r = c.call::<HealthOp>(&()).await?;
```
```ts
const r = await c.healthOp();
```

#### Get `(String) -> Result<Option<Entry>, StateError>`, needs `microduck.ui-state:read`

```rust
let r = c.call::<Get>(&"state.store".to_string()).await?;
```
```ts
const r = await c.get("state.store");
```

The reply is the op's own `Result`: Rust `r` is `Ok(..)` or `Err(..)` inside the wire `Result`; Python returns `Ok(ok=..)` or `Err(err=..)`; TypeScript `{ok}` or `{err}`.

#### Put `(Set) -> Result<Entry, StateError>`, needs `microduck.ui-state:write`

- `key: String`
- `value: String`

```rust
let r = c.call::<Put>(&Set { key: "k1".to_string(), value: "{\"note\":\"hi\"}".to_string() }).await?;
```
```ts
const r = await c.put({ key: "k1", value: "{\"note\":\"hi\"}" });
```

The reply is the op's own `Result`: Rust `r` is `Ok(..)` or `Err(..)` inside the wire `Result`; Python returns `Ok(ok=..)` or `Err(err=..)`; TypeScript `{ok}` or `{err}`.

### Types

- `struct Entry` { key: String, value: String, version: u64 }
- `enum StateError` { Store(String), Denied(String) }

### Errors and fixes

- `StateError::Store`
- `StateError::Denied`
- `WireError::Refused` at connect: the token lacks a right or the node is not rooted. Use self_proof on a mesh node or get a grant (Rights above).
- `WireError::Refused` naming a schema: your `microduck-ui-state-api` (or sdk file) is older or newer than the running cell. Pull the cell's repo, rebuild against its rev, regenerate the sdk.
- `WireError::Unreachable`: its text names the cell, the dependency that failed and why, e.g. `microduck.ui-state@1 could not start: ... exit 1`. Check `ce-door list`, then build the cell (`cargo build --release` in its checkout) and read the cause.
- `WireError::Timeout`: the default deadline is 1 s. Raise `c.deadline` for slow ops.

## Build with it

### Depend on it from a Rust cell

cell.toml of your cell: `depends_on = ["microduck.ui-state@1"]` (the door starts it before yours).

```toml
[dependencies]
microduck-ui-state-api = { git = "https://github.com/Leif-Rydenfalk/microduck-ui-state" }
ce-wire = { git = "https://github.com/Leif-Rydenfalk/rust-stack", rev = "8d3ae1f4562dc3c5ae4a3873e21f9f8f272db918" }
ce-gate = { git = "https://github.com/Leif-Rydenfalk/rust-stack", rev = "8d3ae1f4562dc3c5ae4a3873e21f9f8f272db918" }
```

Use the same rust-stack rev as `microduck-ui-state-api`, or the two ce-wire copies do not share traits and the build fails.

```rust
/// Call microduck.ui-state from inside your cell's handler.
pub async fn ask() -> Result<Result<Option<Entry>, StateError>, String> {
    use ce_wire::Client;
    use microduck_ui_state_api::*;
    let token = ce_gate::self_proof::<MicroduckUiState>(60).map_err(|e| e.to_string())?;
    let c = Client::<MicroduckUiState>::by_name(token).await.map_err(|e| e.to_string())?;
    c.call::<Get>(&"state.store".to_string()).await.map_err(|e| e.to_string())
}
```

Python and TypeScript callers copy the generated file from the cell's `sdk/` or run `ce-wire-gen --lang py|ts <microduck-ui-state-api src/lib.rs> -o <dir>`.

### Test against a stub

Serve the api in-process with fixed rights and call it through a real connection; no door, no network:

```rust
use ce_wire::{Caller, Client, Server};
use microduck_ui_state_api::*;

#[tokio::test]
async fn uses_get() {
    let l = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = l.local_addr().unwrap();
    let s = Server::<MicroduckUiState>::new(|_| Ok(Caller { name: "t".into(), rights: vec!["microduck.ui-state:read".into()] }))
        .on::<Get, _, _>(|_req, _| async move { Ok(Ok(None)) });
    tokio::spawn(s.serve(l));
    let c = Client::<MicroduckUiState>::connect(addr, vec![]).await.unwrap();
    // call your code with `c` here
}
```

A caller without the right gets `WireError::Refused`; test that too.

### Change this cell

1. Edit the `api!` block in `microduck-ui-state-api`. Adding an op keeps v1; changing an existing op or type means v2.
2. `cargo test` in the checkout; CI regenerates `sdk/py` and `sdk/ts` and fails on drift.
3. `skill-write <checkout> --save` rewrites this skill; `skill-write check <checkout>` fails when it is stale.
4. Contract for health, versions and depends_on: ~/dev/rust-stack/docs/CELL-RECIPE.md.

<!-- skill.write: hand-written notes below this line are kept on rewrite -->
