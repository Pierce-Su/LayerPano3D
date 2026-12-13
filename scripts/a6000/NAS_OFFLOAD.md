# NAS offload candidate: isolated review only

Task t_07c283e2. This is NOT deployed and does NOT authorize deletion, mounting,
SSH setup, pausing, restarting, or changing the live generation/backup workers.

## Contract

`offload_storage.py` adds an opt-in read-only resolver/export for COMPLETED scenes.
A sidecar `.storage/offload.json` binds the original absolute scene, original
completion identity/index, exact frozen backup manifest and its SHA256, verified
source/destination acceptance, and all retained local control-file size/SHA256.
`.storage/offload-manifest.json` holds the original entries without normalization.
`build_record` returns a proposal only; it does not publish a production sidecar.
There is no deletion API. Original receipts, artifacts, migration maps and input
URIs remain immutable historical lineage, not silently rewritten local-path claims.

A future approved plan must explicitly pin:

- `offload_manifests`: `{ "5": "<exact manifest digest>", ... }`
- `resume_identity`: exact previous compact-plan identity (b80829800c8b22a58ebd5a8ac3a5361ceb5430bec39837aa33d946705d758f34 for this campaign).
  Keep the existing parent_identity for legacy stages. Do not edit old receipts.
- `offload_mounts`: `{ "ssh://white/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D": "/explicit/trusted/read-only/mount" }`.

The URI is an identifier, NOT a command or an implicit SSH connection. This
candidate uses an explicitly supplied trusted read-only mounted filesystem;
there is deliberately no credential lookup, network mount, SSH key copying,
cache, bulk staging, automatic fallback, or regeneration. An absent/unreachable
mount, missing bytes, incorrect sizes/hashes, changed local controls, mismatched
identity/manifest, symlink/traversal, or retained partial fails closed.

Verification hashes every manifest entry on the NAS (including controls/extras),
checks local retained controls, and reconciles every native stage logical inventory
with its original receipt and canonical backup entry. It returns per-logical-file
URI, verified mount path, original canonical path, size, SHA256 and manifest digest.
Shared canonical files are read once per verification, not once per logical ref.

The new compact runner checks this sidecar BEFORE entering its per-stage loop.
Only after the whole completed scene verifies does it skip to the next scene.
Failures are persisted as failed, never treated as completed or a replay request.
Unfinished/non-offloaded scenes keep existing stage behavior. Explicit predecessor
identity permits old successful stage receipts at a versioned continuation; launched
partials still cannot be replayed. Pause requests retain boundary semantics.

Read-only export CLI (against approved plan and explicit mount mapping):

    python scripts/a6000/offload_storage.py PLAN.json 5 --mounts MOUNTS.json

Output is JSON on stdout. It does not copy artifacts into the generation tree.
Legacy tools that ignore the sidecar and read `artifacts.json` file URIs directly
are NOT magically NAS-aware. Such consumers must use this verified export mapping
or be diagnosed separately before source cleanup. This includes TensorBoard paths.

## What was actually tested

CPU fixture tests create a real second filesystem directory as the mounted NAS,
copy/hash real fixture bytes, retain immutable controls, remove ONLY fixture local
payload, then exercise actual resolver, compact execute, and export subprocess.
Tests cover complete-scene no-stage/no-model replay, next-scene-only dispatch,
old identity preservation, corrupt/missing/unreachable NAS, all controls, altered
manifest/record, unapproved manifest, source/index mismatch, partials, traversal,
symlinks, and pause handling. No test is a claim of a real GPU render or live NAS
mount validation. Existing compact storage/batch regressions are also run.

    cd scripts/a6000
    python -m unittest -v test_offload_storage test_native_compact test_compact_storage test_native_batch

Broad `unittest discover` currently also attempts older pilot tests tied to the
compute-only `/workspace/layerpano3d-a6000` directory and missing local `numpy`
for the pilot safety import in this local workspace. Those environment-dependent discovery
errors are recorded, not reported as passing or patched out in this change.

## Concrete deployment boundary (proposal, NOT executed)

1. Keep GPU PID32349 and white backup owner3244935 unchanged; source cleanup HOLD.
2. Review this isolated branch and exact scene manifests separately. No blanket
   cleanup authorization transfers to newly verified scenes.
3. Decide/authorize the runtime read path. Fresh observation on live Vast shows
   the expected `/mnt/NAS/.../LayerPano3D` root is absent. Therefore this mounted
   backend CANNOT currently validate an offloaded scene from Vast. Do NOT hotpatch
   and assume the white host's mount exists on Vast. Options for a separate approved
   handoff are an explicitly secured read-only userspace mount, or a separately
   tested pinned read-only remote-verification adapter. Neither is installed here.
   Do not move white's campaign private key to Vast, open public HTTP, relax host
   keys, add a second backup writer, or reroute bulk through the minipc.
4. After code and transport approval, wait for a user-approved safe natural driver
   boundary (space pause/completion), prove old owner/model is no longer writing,
   preserve state/exit/partials. Do not request a pause or send signals under the
   present isolated-code authorization. Backup queue remains independent.
5. Version a new immutable code/recipe/plan with exact predecessor identity, scene
   manifest pins, runner/module hashes, endpoint/mount configuration and approval.
   Preflight NAS resolver/export using retained controls while local bytes still
   exist. Independently validate real production transport, not just fixture paths.
6. Publish sidecars/manifest-bound offload receipt only under separate authorization,
   without touching original controls/receipts. Verify export and resume with the
   new plan; require proof that all downstream consumers use resolver-aware paths.
7. Only then may PM revalidate an exact frozen source-payload deletion list with
   fresh per-file source+NAS sizeSHA, path/KEEP/no-reader checks and durable receipts.
   Preserve controls, inputs/models/env/repo, every partial and all NAS bytes. No
   deletion executor is supplied by this candidate.
8. Any future continuation uses a single new owner, never replays prior launch.
   Monitor both queues using existing watchdog. Revoke only exact campaign key on
   actual campaign queue closure with readback; not between accepted scenes.

Current unresolved production blockers are transport availability, undeployed
versioned runtime, legacy URI consumers and TensorBoard read-only open fds. Fixture
success does NOT satisfy those deployment/cleanup preconditions. Reclaimed bytes=0.
