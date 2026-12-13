# NAS offload: isolated review candidate, not production deployment

Task t_07c283e2. Code/tests only. No source/NAS deletion, production auth/trust
change, pause/signal/restart, live HEAD edit or additional backup writer is authorized.
The original GPU32349 and white backup3244935 continue unchanged.

## Current approved control path (supersedes the old inbound-SSH proposal below)

The dedicated Vast→white reader endpoint was provisioned, tested and exactly
revoked after pre-auth banner timeout. Its key stays retired. Do NOT reprovision,
change ports/trust/firewalls or deploy admin credentials on Vast. The historical
SSH proposal below describes the isolated alternative backend, not the current
production handoff route.

`offload_boundary.py` supplies the PM-approved metadata-only controller:

1. Freeze a NEW immutable candidate plan at the natural capacity pause (no early
   signal). Keep original compact-plan/state/exit/receipts and code provenance.
   Pin exact `offload_manifests`, predecessor `resume_identity`, new repo/module
   hashes and `offload_remote` below. The snapshot FILE CONTENT is deliberately
   outside the plan digest (otherwise the plan identity is circular).
2. A trusted controller generates independent random 32-byte hex nonce/launch ID.
   The plan includes both. Compute the final plan identity before requesting NAS
   validation. Request protocol `controller-preverified-boundary/v1`, nonce,
   launch_id, plan_identity, issued/expires and exact manifest digest list.
   Maximum lifetime is 900 seconds; controller clocks must agree. Any delay or
   timeout needs fresh verification, never reuse a historical acceptance as proof.
3. Execute `offload_boundary.attest(request, server_config)` on WHITE via the
   existing authenticated admin control channel (or CLI below). It reopens exact
   server-configured manifests/acceptances and hashes EVERY requested manifest
   entry on NAS, including controls. Unknown/missing/bad manifests, bad acceptance,
   corrupt/missing/symlink bytes, unreachable control channel, expired request or
   nonce/identity mismatch fail closed. No assets leave white. `collect(argv,...)`
   uses explicit argv/subprocess without shell=True or implicit credential lookup;
   its only output is small JSON, checked against the exact request.
4. Controller transfers that JSON over the existing canonical authenticated Vast
   control channel to a NEW protected snapshot file, and separately reads back
   exact JSON/sizeSHA. JSON is NOT a cryptographic signature: authority is the
   existing authenticated controller plus protected local plan/snapshot files.
   No public HTTP, minipc asset relay, NAS mount, new credential or Vast→white
   network connection is involved.
5. Only the separately approved versioned generation launch may use the new plan.
   Under the EXISTING `.batch.lock`, the candidate requires predecessor state
   paused/safe_boundary=true, matching predecessor exit75/identity/PID and no
   remaining `/proc/PID`. A PID reused by an unrelated process also refuses.
   `predecessor_exit` can explicitly pin a subsequent version's relative exit
   receipt (defaults to original compact-driver-exit.json).
6. Runtime validates snapshot launch/nonce/new plan identity/exact manifest set
   and freshness, then exclusively consumes `control/boundary-launch-ID.json`.
   It preflights ALL offloaded scenes' retained controls, original receipt lineage,
   source PNG hashes and logical→canonical mapping before dispatching ANY stage.
   It checks snapshot entries exactly, skips complete offloaded scenes wholesale,
   and retains original behavior for non-offloaded scenes. No stage/model replay,
   regeneration or materialization. One token permits one attempt even on failure;
   ambiguous failures require manual diagnosis and a fresh identity/nonce snapshot.
   Kernel batch lock prevents parallel owners. There is no retry/launch daemon.
7. Verification is cached for this single launch: no per-stage full NAS rehash or
   mid-run expiry failure. It means a controller-preverified boundary snapshot,
   NOT ongoing/runtime NAS readability. Later export/resume needs a fresh snapshot.
   Remote exports label that distinction and NEVER return a local Path;
   `require_local` still rejects local-byte consumers. Old file-URI consumers and
   TensorBoard must be separately handled before source cleanup.

Plan config (explicit backend; no mounted/SSH fallback):

    offload_remote = {
      "transport": "boundary-snapshot",
      "namespace": "ssh://white.nycu.edu.tw/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D",
      "snapshot": "/workspace/outputs/.../control/boundary-LAUNCH.json",
      "nonce": "<64 lowercase hex>", "launch_id": "<64 lowercase hex>"
    }

White CLI (stdin request, stdout metadata only):

    python scripts/a6000/offload_boundary.py SERVER.json < REQUEST.json > SNAPSHOT.json

Candidate runner accepts a separate immutable plan path; it does NOT replace the
original plan and writes `control/boundary-driver-exit-IDENTITY.json`, preserving
the predecessor exit. Failed gates do not replace predecessor state. Launch from
the approved code checkout only AFTER PM's version/consumer/cleanup go-ahead:

    python scripts/a6000/native_compact.py ROOT EXACT_NEW_IDENTITY IMMUTABLE_PLAN.json

No launch is performed by the controller verifier itself. The ordinary runner
continues durable scene-major execution after the single explicit launch.

The real control audit hashed all364 accepted0005 NAS files/4565684600 bytes and
sent only about76kB JSON through minipc to actual Vast65255216. In-memory candidate
validated context and refused the still-live original32349 writer. This proves
usable metadata control transport, not a production resume or permission to delete.
Its audit nonce/plan descriptor is NOT an approved production plan. Revalidate at
the natural boundary; all cleanup remains HOLD until PM confirms exact lists,
current source/NAS stability, no-reader/KEEP prerequisites and new runtime proof.

Tests (actual reader/export subprocess, timeout/nonzero, corrupt/missing NAS,
expired/wrong context, stopped/live writer gates, one-shot/no-model-replay,
all-scenes-preflight, next-scene-only and predecessor exit preservation):

    cd scripts/a6000
    python -m unittest -v test_offload_boundary test_offload_storage test_offload_remote test_offload_gate test_nas_read_watchdog test_native_compact test_compact_storage test_native_batch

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
