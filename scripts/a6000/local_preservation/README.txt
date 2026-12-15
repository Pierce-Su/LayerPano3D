Local preservation of terminal LayerPano3D campaign (t_07c283e2)

Scope
  Original instance65255216 only. Native0920/0922/0926/0930/0940/0950/0953,
  separately labelled manual-assisted0568, then missing pilot0000/0501 bytes.
  Original0568 remains native method_failed. This is NOT NAS acceptance.

Source inventory
  source_inventory.py runs read-only through the canonical Vast wrapper.
  Every selected physical file gets full SHA256 and five-field stat stability.
  It follows exact JSON-referenced existing input/output files, not arbitrary
  directories/models/environments. Rescue file symlinks resolve to included
  original input/depth files. Native artifacts.json aliases must resolve to
  matching full content; missing/offloaded content prevents launch.
  Historical pilot stage snapshots are represented logically, not recopied:
  identical content across stage paths/scenes is stored once.

Receiver
  preserve.py uses the existing vast_ssh configuration/credentials/query/
  endpoint/ssh_argv adapter. Only the approved instance ID is accepted.
  Task-private command timeout21600/output limit16777216, all trust/key/agent
  settings otherwise unchanged. No NAS connectivity is attempted.
  One flock, inherited by receiver children, protects the complete local queue.
  Use a durable user-systemd service. No automatic restart/retry is configured.

Local representation
  source-manifest-v2.json: frozen full original file inventory, source stat/SHA,
    logical aliases, source symlink targets and exact scientific namespaces.
  objects/<sha256>: one fully size/SHA-verified copy of missing unique bytes.
  local-dedupe.json: preexisting complete durable research files, individually
    SHA-verified; .INCOMPLETE/partial paths never count as complete.
  <scene>-resolver.json: for every original absolute source path, exact SHA/size
    and actual local file path. This is the authoritative offline resolver.
    To restore an old payload path, copy/link its resolved local content at that
    path in a new destination. Never use original file:// URIs as local proof.
  <scene>-receipt.json: only after all destination content is verified again,
    source pre/post stat stability passes and every file symlink target resolves.
  progress.json + owner.json: current owner/receiver PID/argv/scene/byte budget.
  <scene>-rsync.log: live real receiver throughput/progress.
  exit.json: exact terminal result; an exit1 never means the receiver was killed.

Preservation and recovery
  No source/NAS/old partial deletion, signals, stop/destroy or GPU operations.
  Receiving into a NEW scene staging tree only; existing staging is a hard stop.
  A failed rsync retains partials and NEVER automatically retries or promotes
  them. Inspect original owner and descendants, destination/source hashes and
  exact partial-prefix proof before authorizing any recovery invocation.
  Existing receipts also refuse replay. No restart blindly from scene1.
  Local disk admission requires missing unique bytes plus10,000,000,000B.
  Transfer time and verification time are recorded separately.

Validation
  /usr/bin/python3 scripts/a6000/local_preservation/test_preserve.py -v
  Tests cover full-content versus size-only acceptance, incomplete prefixes,
  symlink exclusion, a real subprocess executing source stat verification
  (unchanged and changed), and atomic fsynced receipts.

Operational acceptance is the real per-scene receipts, not passing CPU tests.
The current queue can run for hours; park this same Kanban card for a concrete
PM-supervised wake while the systemd owner continues. wait_exit.py is a read-only
one-shot inotify observer; in headless Kanban sessions terminal async notification
is unavailable, so its eventual stdout is persisted but is NOT a delivery or an
automatic card wake. The PM must honor the card's SCHEDULED_UNTIL handoff.
Do not mark it complete
or start a second owner just because an agent session ends.
