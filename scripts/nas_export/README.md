# Preservation export to white NAS (t_b3d7913d)

This utility exports already verified local preservation files. It does not
contact Vast, generate new scenes, delete files, change trust/credentials, or
copy complete cumulative stage snapshots.

## Contract

- Method root: `/mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D`.
- Nine new native scenes keep their original indices under `photorealistic`.
- Assisted0568 uses `_variants/manual-assisted-rescue-0568/photorealistic`.
  Native0568 remains `method_failed`.
- Historical60 acceptance is inherited from the preserved indexed receipts,
  not reasserted as a fresh full-payload scan.
- `portable.json` is the NAS recovery authority. Each `nas_relative` is relative
  to methodroot. Original source URIs and original JSON/log contents are parent
  provenance, not active filesystem dependencies.
- `stage_indexes` identifies portable stage reference files. Where a preexisting
  artifacts.json has different representation bytes, it is retained; the new
  version is immutable under provenance and explicitly indexed.
- Content deduplication is global across newly required content. The first
  stage-owned canonical payload owns the bytes, later aliases resolve via the
  portable map. Selected matching historical controls are reused only after
  fresh destination size+SHA verification. No stage snapshot is copied.

## Execution

Use a fresh workspace output directory for build. Payload files are read-only;
only small manifests are generated locally.

    python scripts/nas_export/build.py /home/pierce/research/LayerPano3D OUTPUT
    python scripts/nas_export/client.py prepare OUTPUT
    python -m unittest discover -s scripts/nas_export -v
    python scripts/nas_export/client.py run OUTPUT

`prepare` inventories exact destinations, freshly verifies historical reuse
candidates and freezes mapping/conflict routing. `run` acquires a local lock and
the receiver holds both the existing NAS `.batch.lock` and an export owner lock.
Owner/argv, immutable wire plan, progress JSONL, group receipts, stderr and exit
are durable. SHA-pinned receiver code is created exclusively on NAS and read
back. SSH uses the existing identity and host trust without weakening checks.
The export/provenance version is deliberately fixed; this is a task-specific
operator tool, not a generic unattended backup service.

Receiver protocol: exact-length data frames, full-size+SHA skip before sending
any payload, prefix-SHA agreement before resuming only this task's partial,
fsync, whole incoming SHA and atomic no-replace hardlink publication. Partial
files remain as hardlinks to completed files, consuming no duplicate payload
bytes. Old campaign partials/receipts are neither adopted nor modified. Every
referenced destination is independently rehashed before group acceptance.
No automatic retry is attempted: every error writes HOLD and preserves evidence.
At most three network-only gated retries may be authorized by the supervisor;
first establish receiver exit, locks free, pinned source unchanged and verified
partial prefix. Auth/trust/source/hash errors require escalation, not retry.

## Independent recovery check

Run `verify_export.py METHODROOT PROVENANCE_RELATIVE` on white. It requires only
Python stdlib, git and ffprobe, and no original/minipc paths. It independently
hashes the NAS closure, verifies all stage/logical/symlink mappings, validates
full GS PLY vertex/record sizes, camera matrices and video frame metadata, and
reconstructs only the small original published bare git tree using hardlinks
before `git fsck --full`. The report separates native69 from assisted1. It never
creates a second scene snapshot or deletes the restoration check.

To recover an original file, find its source_uri in portable.json, verify its
size+SHA and copy/link `METHODROOT/nas_relative` into your chosen recovery tree.
Original symlinks are represented as logical aliases to NAS-owned regular bytes;
no absolute minipc symlink is required. Recreate cumulative legacy stage views
only on demand using the logical stage mappings, not as part of backup.

## Verification scope and limits

Unit fixtures exercise traversal/symlink rejection, size+hash mismatch, raw
transfer, verified skip, verified resume, wrong-prefix preservation and no-clobber
conflicts. Live acceptance is separate from fixture success. Original metadata
can contain historical absolute paths; do not execute it as a current launcher.
This export preserves research results, controls, published code and recipes,
not model weights, installed environments, secrets or a machine disk image.

Historical pilot0000/0501 did not emit render-camera JSON. Do not invent those
as original artifacts: all 24-view per-layer training NPY cameras are preserved,
and exact render trajectory sources are recoverable at runtime commit
`5bcc2ac0d81cb83247455a16d769f3595db71029`, bound by original pilot stdout.
The verifier checks those git blobs and reports the distinction explicitly.
Cumulative pilot stage9 references to prior 360 movies are aliases, not six
unique final movies: the four distinct original movie names are verified.
