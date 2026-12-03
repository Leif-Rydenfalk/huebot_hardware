//! `microduck-ui-state serve`: microduck.ui-state over state.store (app `microduck`, collection `ui`). The state.store cap comes from
//! `$CE_STATE_CAP` (hex chain granting state.microduck.ui.read/write: `ce-iam wallet show state.store:microduck`).
use microduck_ui_state_api::*;
use ce_wire::{Client, Server};
use state_store_api as ss;
use std::time::Instant;

fn at() -> ss::Coll {
    ss::Coll { app: "microduck".into(), coll: "ui".into() }
}

/// The state.store grant for app `microduck`: `$CE_STATE_CAP`, else this node's wallet entry `state.store:microduck@<node16>`
/// (minted with `state-grant <node> microduck ui --read --write --wallet`).
fn cap() -> Result<String, StateError> {
    if let Some(c) = std::env::var("CE_STATE_CAP").ok().filter(|c| !c.is_empty()) {
        return Ok(c);
    }
    let me = ce_gate::node_identity().map_err(|e| StateError::Store(e.to_string()))?;
    let n16: String = me.node_id().as_ref().iter().map(|b| format!("{b:02x}")).collect::<String>()[..16].to_string();
    // wallet.toml first: a cell started by the door has no ce-iam on its PATH, which is all ss::kv::wallet_cap tries
    let toml = std::fs::read_to_string(ce_wire::ce_data_dir().join("wallet.toml")).unwrap_or_default();
    [format!("state.store:microduck@{n16}"), format!("state.store@{n16}")].iter().find_map(|l| wallet_entry(&toml, l))
        .or_else(|| ss::kv::wallet_cap("microduck", &n16))
        .ok_or_else(|| StateError::Store(format!("no wallet grant state.store:microduck@{n16}")))
}

/// `cap` of `[entries."<label>"]` in a ce-iam wallet.toml.
fn wallet_entry(toml: &str, label: &str) -> Option<String> {
    let head = format!("[entries.\"{label}\"]");
    let mut inside = false;
    for l in toml.lines().map(str::trim) {
        if l.starts_with('[') {
            inside = l == head;
        } else if let (true, Some(("cap", v))) = (inside, l.split_once('=').map(|(k, v)| (k.trim(), v.trim().trim_matches('"')))) {
            return Some(v.to_string()).filter(|v| !v.is_empty());
        }
    }
    None
}

async fn store() -> Result<Client<ss::StateStore>, StateError> {
    let me = ce_gate::node_identity().map_err(|e| StateError::Store(e.to_string()))?;
    let token = ce_gate::self_proof::<ss::StateStore>(60).map_err(|e| StateError::Store(e.to_string()))?;
    let _ = me;
    Client::<ss::StateStore>::by_name(token).await.map_err(|e| StateError::Store(e.to_string()))
}

fn entry(d: ss::Doc) -> Entry {
    Entry { key: d.key, value: d.value, version: d.version }
}

async fn serve() -> Result<(), String> {
    let me = ce_gate::node_identity().map_err(|e| e.to_string())?;
    let started = Instant::now();
    let gate = ce_gate::Gate::<MicroduckUiState>::new(me.node_id(), ce_gate::mesh_roots()).into_fn();
    Server::<MicroduckUiState>::new(gate)
        .on::<HealthOp, _, _>(move |_: (), _| async move { Ok(Health { ok: true, version: env!("CARGO_PKG_VERSION").into(), uptime_s: started.elapsed().as_secs() }) })
        .on::<Get, _, _>(|key: String, _| async move {
            Ok(match (store().await, cap()) {
                (Err(e), _) | (_, Err(e)) => Err(e),
                (Ok(s), Ok(cap)) => s.call::<ss::Get>(&ss::GetReq { at: at(), key, cap }).await.map(|d| d.map(entry)).map_err(|e| StateError::Store(e.to_string())),
            })
        })
        .on::<Put, _, _>(|s: Set, _| async move {
            Ok(match (store().await, cap()) {
                (Err(e), _) | (_, Err(e)) => Err(e),
                (Ok(c), Ok(cap)) => c
                    .call::<ss::Put>(&ss::PutReq { at: at(), key: s.key, value: s.value, if_version: None, insert_only: false, cap })
                    .await
                    .map(entry)
                    .map_err(|e| StateError::Store(e.to_string())),
            })
        })
        .serve_door()
        .await
        .map_err(|e| e.to_string())
}

/// The shell over the mesh: the running cell answers, as the app would reach it.
async fn shell(op: &str, a: Vec<String>) -> Result<(), String> {
    let token = ce_gate::self_proof::<MicroduckUiState>(60).map_err(|e| e.to_string())?;
    let c = Client::<MicroduckUiState>::by_name(token).await.map_err(|e| e.to_string())?;
    let r = match (op, a.as_slice()) {
        ("get", [k]) => format!("{:?}", c.call::<Get>(k).await.map_err(|e| e.to_string())?),
        ("put", [k, v]) => format!("{:?}", c.call::<Put>(&Set { key: k.clone(), value: v.clone() }).await.map_err(|e| e.to_string())?),
        _ => return Err("usage: get KEY | put KEY VALUE".into()),
    };
    println!("{r}");
    Ok(())
}

fn main() {
    let r = match std::env::args().nth(1).as_deref() {
        Some("serve") => tokio::runtime::Builder::new_multi_thread().enable_all().build().unwrap().block_on(serve()),
        Some(op @ ("get" | "put")) => {
            let a: Vec<String> = std::env::args().skip(2).collect();
            tokio::runtime::Builder::new_multi_thread().enable_all().build().unwrap().block_on(shell(op, a))
        }
        _ => Err("usage: microduck-ui-state serve | get KEY | put KEY VALUE".into()),
    };
    if let Err(e) = r {
        eprintln!("microduck-ui-state: {e}");
        std::process::exit(1);
    }
}
