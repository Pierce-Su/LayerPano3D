# NAS offload: isolated review candidate, not production deployment

Task t_07c283e2. Code/tests only. No source/NAS deletion, production auth/trust
change, pause/signal/restart, live HEAD edit or additional backup writer is authorized.
The original GPU32349 and white backup3244935 continue unchanged.

## Storage and resume contract

`.storage/offload.json` binds original scene/index/completion identity, exact frozen
backup manifest digest, original verified source/NAS acceptance and retained control
size/SHA256. `.storage/offload-manifest.json` preserves original entries. The plan
must pin `offload_manifests`, explicit `resume_identity` (current predecessor
b80829800c8b22a58ebd5a8ac3a5361ceb5430bec39837aa33d946705d758f34), and
transport configuration. Original receipts/artifacts/migration maps remain unchanged.

The runner checks the declaration before its stage loop. It verifies ALL remote
manifest entries, retained local controls, original stage receipts, logical inventories
and input identity before marking a scene complete and dispatching the next scene.
Failure means failed, never regenerate/replay. Partials cannot be skipped. Non-offloaded
scenes retain existing stage behavior and boundary admission. No deletion/fetch API.

## Explicit backends

Mounted backend remains supported with `offload_mounts` URI-prefix→read-only directory
mapping. It is not the default; the NAS mount is absent on Vast. Returned export
entries include an actual verified local `path` only in mounted mode.

Remote backend is `offload_remote` with explicit `namespace` and transport configuration.
It returns URI/size/SHA/manifest/original canonical mapping, NEVER a local `path`.
`require_local()` fails unsupported for remote entries. Local-byte consumers (training,
render, TensorBoard, tools directly reading old file URIs) cannot use this as automatic
byte access. Completed-scene resume and metadata/URI export need no local payload;
re-rendering an offloaded scene remains unsupported without a separately approved
read path. This is an intentional boundary, not an implicit download cache.

    python scripts/a6000/offload_storage.py PLAN.json 5 --remote CLIENT.json
    python scripts/a6000/offload_storage.py PLAN.json 5 --mounts MOUNTS.json

Modes are mutually exclusive. Namespace must match the sidecar exactly.

## Remote protocol and proposed production endpoint (NOT provisioned)

Endpoint: pierce@140.113.214.34 port22, the existing white host. Proposed dedicated
forced-command credential is separate from the white→Vast campaign pull key. The
client uses `/usr/bin/ssh -F /dev/null -T`, explicit identity/known_hosts, strict host
checking, IdentitiesOnly, IdentityAgent=none, no password/interactive auth, no forwards,
and NO remote command. No shell interpolation, implicit credential discovery or
fallback. Production config must use `transport: ssh`; `local-test` is an explicitly
named subprocess fixture transport, not a production substitute.

Proposed versioned server location:

    /mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D/_provenance/batch70-65255216-t_07c283e2/nas-read-v1/offload_remote.py

Proposed forced-command invocation (server-owned fixed command/config):

    /usr/bin/python3 <above-path> serve <same-dir>/server.json

server.json fixes data_root to /mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D and
control_root to the existing campaign-direct-v1 directory. `manifests` maps ONLY
separately approved exact digests to `scenes/index_NNNN/manifest.json` and
`scenes/index_NNNN/acceptance.json`. No glob/all-scenes auto-allowlist. Do not modify
backup worker files. New accepted scenes need explicit separately pinned plan/config.

One JSON stdin request, EOF-delimited, max2MB:

    {"protocol":"nas-hash/v1","manifest_sha256":"<pin>","paths":["<manifest-relative-path>"]}

The server reads actual immutable manifest/acceptance, validates the digest and
acceptance totals/flags, permits only requested entries in that manifest, rejects
symlinks/traversal, reads actual files in chunks, checks before/after stat stability
and exact size/SHA. Response contains protocol/pin/original acceptance and measured
path/size/SHA entries, no payload bytes. The client requires exact response equality,
not merely exit0. Completed-scene verification always requests the ENTIRE manifest;
bounded protocol audits may explicitly request a subset but cannot mark scene complete.
Timeout/nonzero/invalid output/changed data/acceptance/missing paths fail closed.
Response memory is bounded; temporary stdout is disk-backed and checked at completion.
Timeout applies to the locally spawned protocol subprocess, never either live queue.

Least-privilege lifecycle, requiring PM approval BEFORE execution:

1. Generate a NEW dedicated key on Vast only, private mode0600. Never move a private
   key, reuse source-reader credentials, or forward an agent. Public key only goes to
   white via existing admin channel. Pin white's host key from separately verified
   existing trust material, not unauthenticated scan/accept-new.
2. Register one exact `restrict,expiry-time=...,command="<fixed reader invocation>"`
   authorized_keys line on white. Choose/document exact expiry at approval. If a
   dedicated read-only OS principal is required, provision separately; none assumed.
   Current account-level permissions are broader than protocol access, so enforced
   command and audited server/config ownership are mandatory, not an OS sandbox claim.
3. Record exact public-key fingerprint/line, endpoint/trust fingerprints, immutable
   module/config SHA and manifest pins. Independently exercise real Vast→white strict
   SSH with this credential, all entries plus rejection cases while sources exist.
4. Revoke that exact line on runtime retirement/expiry/campaign closure, independently
   read back and prove authentication no longer works. Do not revoke the different
   continuous-backup key before its own queue closes. No unbounded credential growth.

No reader/key/config/forced-command is installed by this change. The production SSH
credential path and host trust must be explicitly approved/provisioned; do not invent
files or silently use admin login from the generation runtime.

## Verified scope

Tests execute actual local protocol subprocesses and the actual export CLI after ONLY
fixture payload removal. Coverage includes valid URI export, no local Path, no-stage/
no-model replay, next-scene-only dispatch, corrupted/missing/symlink data, mismatched
acceptance/manifest, unreachable reader, actual timeout/nonzero/malformed/forged output,
unsafe paths, strict explicit SSH argv and all existing mounted/storage/batch tests.

    cd scripts/a6000
    python -m unittest -v test_offload_remote test_offload_storage test_native_compact test_compact_storage test_native_batch

A separate bounded real-NAS audit executes this exact protocol implementation in
memory through the EXISTING admin SSH trust, reading two small payload files and two
controls from accepted0005 and rejecting an unapproved path. It changes no remote files,
keys, trust or generation code. This proves protocol reads real NAS bytes; it does NOT
prove the proposed dedicated forced-command Vast→white production credential exists.
No repeated full source/NAS bulk rehash was used to restate the known cleanup blocker.

Broad discovery baseline environment errors remain: compute-only pilot fixture paths
absent locally and local numpy unavailable. They are not reported as passing.

## Safe versioned handoff proposal (NOT executed)

Keep all source cleanup HOLD and original owners running. Review code, exact manifests,
endpoint/credential lifecycle above. After separate authorization, provision/test the
read-only endpoint without editing live generation. Wait for natural capacity pause or
completion; do not request early pause/signal under this authorization. Prove old driver
and model are no longer writing; preserve state/exit/partials, leave backup independent.

Publish a NEW immutable plan/code/recipe with original parent identity, explicit exact
predecessor resume identity, manifest pins and module/config hashes. Preflight full
remote export while local bytes still exist. Publish separately authorized sidecars/
offload receipts, preserving original controls. Diagnose all legacy consumers and open
FDs (TensorBoard1650 still has readonly0005 event FDs); no automatic consumer migration.
Only after independent runtime/consumer proof and PM's exact scene-specific approval,
revalidate source+NAS hashes/KEEP/paths/no-reader and precise deletion list. No deletion
executor is supplied here. Reclaimed bytes remain0.

Continuation, if approved, uses one new versioned owner at that natural boundary;
never replay retired launches, silently hotpatch current HEAD, or create a parallel
writer. Supervise GPU and continuous backup with the existing watchdog. The original
68-scene campaign is NOT complete merely because this isolated code passes tests.
