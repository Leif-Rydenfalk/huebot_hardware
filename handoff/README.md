# Handoff: the full working set

**Public on purpose.** The owner decided on 2026-12-03 to publish the full working set, supplier contacts included. This folder and the supplier files contain contact names, addresses, quoted prices and order records.

| What | Where |
| --- | --- |
| Suppliers, prices, quote templates | [../SUPPLIERS.md](../SUPPLIERS.md) |
| Every maker contacted, with contacts and quotes (12 Nov 2026) | [../docs/SUPPLIERS-CRM.md](../docs/SUPPLIERS-CRM.md) |
| Snapshot of the `microduck-hardware` repository (commit `ff55087`), original paths kept: print sets and CAD, all PCB revisions and orders, firmware, UNO Q runtime, simulation, bench logs, build state, production and cost plans | [microduck-hardware/](microduck-hardware/) |
| Build state and what is left | [microduck-hardware/ROADMAP.md](microduck-hardware/ROADMAP.md), [../ROADMAP.md](../ROADMAP.md) (newer) |
| Cost, price and production plans | [microduck-hardware/docs/](microduck-hardware/docs/) |

## Notes

- The top level of this repository is the cleaned, current release. Where it and the snapshot differ, check dates; the snapshot keeps the original text and paths.
- Some documents linked from `SUPPLIERS.md` came from a second internal repository (`microduck-ce`) and were added to the snapshot so the links work: `orders/`, `docs/SERVO-1688-BENCH-TEST-2026-11-07.md`, `docs/suppliers/kojo-2026-10-30/REVIEW.md`, `docs/MOULDING-DFM-2026-11-02.md`, `COST-AND-PRICE.md`. Those documents may link further to files that are not here.
- The links inside the two top-level supplier files are relative to `handoff/microduck-hardware/`; open the copy there to follow them.
- Only macOS `._*` metadata files were left out.
- Scripts mention other internal repositories (`ce-workshop`, `servo-bus-control`) that are not part of this handoff.
- No passwords or keys belong here: everything in this repository is publicly readable.
- Prices and contacts are as of their dates. Do not order or pay from these files without the owner's approval.
