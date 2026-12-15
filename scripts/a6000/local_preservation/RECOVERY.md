# Explicit local recovery

The original invocation remains fail-closed on existing receipts/staging. Use
`--recovery-attempt <new-alphanumeric-name> --prefix-evidence <json>` only after
an authorized source identity/frozen-stat check and remote prefix hash match.
The prefix evidence fields are instance, manifest_sha256, returncode,
prefix_verified, partial (absolute local path), source, bytes, local_sha256.
It is a trusted operator-produced record, not a substitute for source inspection.

Recovery takes the SAME destination transfer.lock before writing anything. Control
files/logs go under attempts/<name>/; historical root owner/progress/exit/logs
are not overwritten. Existing acceptance receipts/resolvers must pass exact
manifest, logical mapping and full local size/SHA checks before skip. Staged
whole files are rehashed and reused in place, remaining available via the resolver.
A mismatched/unproven partial fails closed, preserving bytes and issuing no
receipt; isolation/fresh-file retry needs explicit handling, not an automatic
fallback. Preserve a read-only snapshot of historical controls and partial basis
before starting: normal rsync consumes its partial basis on successful completion.
No file/source cleanup is authorized by recovery.

Only missing/unverified objects enter the rsync list. Delta resume uses the
original --partial-dir=.rsync-partials semantics, NOT append/trust-size. Tests
exercise actual local rsync with --no-whole-file (the remote default), including
nonzero matched basis bytes. Whole destination hashes, logical dependency checks
and source post-stat all precede new acceptance. Source checks use canonical
adapter SSH argv with stdin, avoiding the per-argument Linux size limit.
Transfer errors generate attempt-specific failure evidence without receipt and
without automatic retry. Never blindly restart the failed original service.

Run offline regression:

    python -m unittest discover -s scripts/a6000/local_preservation -p 'test*.py' -v

Point the existing singleton preservation supervisor at the new named service,
PID and attempts/<name>/{owner,progress,exit}. Keep source generation and NAS
supervision unchanged; do not create a parallel watcher or transfer owner.
