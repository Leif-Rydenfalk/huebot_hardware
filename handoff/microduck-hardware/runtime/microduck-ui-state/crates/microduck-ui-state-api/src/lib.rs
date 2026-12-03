//! `microduck.ui-state`: the UI state of microduck (view, selection, drafts, prefs), one typed api every face reads and writes.
//! Values are JSON text; the state lives in state.store (app `microduck`, collection `ui`).

ce_wire::api! {
    api MicroduckUiState = "microduck.ui-state", version 1;
    types {
        pub struct Health { pub ok: bool, pub version: String, pub uptime_s: u64 }
        pub struct Set { pub key: String, pub value: String }
        pub struct Entry { pub key: String, pub value: String, pub version: u64 }
        pub enum StateError { Store(String), Denied(String) }
    }
    ops {
        1 => HealthOp(()) -> Health, needs "microduck.ui-state:health";
        2 => Get(String) -> Result<Option<Entry>, StateError>, needs "microduck.ui-state:read";
        3 => Put(Set) -> Result<Entry, StateError>, needs "microduck.ui-state:write";
    }
}
