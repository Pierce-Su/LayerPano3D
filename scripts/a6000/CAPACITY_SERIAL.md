# Serial capacity continuation proposal (bc66 boundary)

Scope: preparation only. No remote code/sidecar/snapshot deployment, source/NAS
unlink, model launch, worker/key replacement or watchdog changes are authorized
by this commit. The accepted live runtime remains f786393 and native9abcf.

The accepted capacity0150 gate is intentionally fixed to0150/0627/44+1+23.
Reusing it for the natural bc66/0647/45+1+22 boundary is invalid. This change
adds an opt-in `capacity_continuation.schema = serial-capacity/v1` metadata gate
through the existing five capacity facade functions. Original plans retain their
original branch, checks and semantics. Native stage preparation, copy budgets,
scientific commands, solver, models and renderer are not modified.

A serial plan pins its own archived predecessor plan/state/exit75/control hashes
and pending-stage prefix. Its predecessor must recursively validate back to the
accepted original capacity0150 lineage and original0568 fault evidence. Forward
completion must be an ordered prefix of the previous pending list; no failure
may be added/removed, failed0568 may never complete, and pending scenes cannot be
offload candidates. The first pending scene must be the exact safe GS boundary.
All previous offload manifest pins survive; only additional completed-scene pins
may be declared. Namespace/quality/reserve/growth/native policy are unchanged.
Each plan has distinct nonce, launch ID and snapshot path; existing boundary gate
still consumes a launch once. Unexpected partials, model writer/GPU occupancy,
changed historical controls, failed tree or pending inputs fail closed.

Catalog handling retains exact SHA-pinned historical complete/receipt controls.
It is an accounting/receipt-lineage catalog, NOT a repeated full failed-tree or
payload-integrity attestation. Full0568 tree/diagnostic and all retained controls
are rehashed at each actual preflight/launch gate. Current boundary control hashes
supersede an ancestor's storage-index.json ONLY for that ancestor's once-pending
scene: the new exact pointer must be pinned in the fresh archive and its referenced
migration/equivalence/receipts/canonical bytes must verify. Ancestor archives and
immutable migration records are never rewritten or silently ignored.
A newly completed scene must have the new identity; any older stage receipts
must be the exact archived prefix bytes, not merely an allowed ancestor identity.
This covers mixed0647 completion without weakening original0627 provenance.

This is not an automatic cleanup engine. The proposed operational sequence is:

1. Freeze/review one exact multi-scene list plus its source manifest pins and
   immutable runtime/plan. Every candidate is a completed, NAS-accepted scene.
2. Under the original batch lock, refresh paused predecessor/no-writer/no-GPU,
   controls/failed tree/partials/input dependencies and each exact source sizeSHA.
   Reject symlink/traversal, KEEP or write FDs. Preserve every control, event,
   log/text payload, and any currently open read-only payload.
3. Stage a NEW immutable runtime and sidecars only after separate explicit GO;
   read back code/plan/sidecar hashes and installed URI-only production resolver.
   Preserve source entrypoint bytes before switching only its catalog shim.
   Original white3244935/credential/key/expiry/queue must continue unchanged.
4. Obtain fresh full-NAS sizeSHA attestation for ALL declared manifests, including
   already offloaded0005, bound to this plan/nonce/launch and <=900s TTL. Prehash
   candidates before this final attestation. If the snapshot expires at any gate,
   reattest; stale review evidence is never launch/deletion authorization.
5. Only the separately approved exact payload list may be unlinked, with fsynced
   per-entry intent/deleted ledger. No glob/rmtree, controls/events/KEEP/FD files,
   input/model/env/cache/partials or NAS deletion. A partial interruption requires
   ledger reconciliation, not blind replay. Recheck retained set+SHA, NAS URI-only
   resolver and actual free after unlink. No later cleanup is implicit.
6. Recompute actual GS growth+decimal10GB reserve+copy admission. Bind the sole
   existing watcher to the actual new owner; one durable launch under original
   lock, read back PID/argv/identity/exitnull and real0647 GS child/growing log.
   Read original white credential catalog before/after. Continue unchanged to
   natural capacity/fault/exhaustion. No new fault exemption or backup/writer.

Runway is a projection, not a hard quota or guarantee all22 will fit. Report
logical deleted bytes separately from filesystem allocation/free delta. Maximum
campaign success remains67 because0568 is method_failed. The campaign is not
complete at this preparation milestone.

CPU verification includes ordered dispatch only22, before-model space pause,
partial retention, historical/fault/control corruption, recipe/pin/nonce/exit
rejection, proposal without installed files, and real mixed-lineage catalog.
Read-only source proof loads candidate modules in memory; it does NOT establish
installed runtime/resolver/sidecar or grant a launch.
