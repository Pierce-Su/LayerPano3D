Direct white pull — t_07c283e2, scene0003 only

This supersedes backup_scene0003.py/combined_watchdog.py for active transport.
The archived relay and failures remain evidence; do not restart that relay.
The GPU generation queue/HEAD/identity are independent and unchanged.

Current layout:
  white root: /mnt/NAS/E3DQA_project/assets/vv_t/LayerPano3D/
  white control: _provenance/batch70-65255216-t_07c283e2/direct0003-v1/
  source reader: /workspace/outputs/layerpano3d-direct0003-t_07c283e2/
  manifest: frozen0003 original mapping,1189files,14,252,966,985 logical bytes
  normalized manifest SHA256:
    61053dbb76e600a18502ccdbf6988c3a06cbe600d7435f75e2638369e38169a3

Only code/manifest/publickey/pinned-host metadata travels through minipc.
All bulk goes direct white SSH -> Vast forced reader -> white NAS destination.
Task private key is white LOCAL ~/.ssh/layerpano-t_07c283e2-direct0003 mode0600.
Never read/copy it. First unused NAS key was removed before registration after
NAS server-mapped mode0777 was detected; a new private key was generated locally.
No existing Matrix keys or original minipc identity were reused/copied.

The exact task public key is restricted with forced-command, OpenSSH restrict
(no pty/forwarding/user-rc), expiry20261215000000Z, manifest-only numeric indices.
It rejects arbitrary commands/paths and permits only pull, verify, bounded32MiB
probe against the frozen file set. Source files checked with stat/SHA. The host
pin is copied from existing canonical dedicated known_hosts under the exact
vast-instance-65255216 alias; strict=yes, agent=none, no proxy or forwarding.
Endpoint was dynamically resolved via existing canonical code, not old Matrix.
Changes in endpoint/hostkey require renewed exactID discovery, never trust reset.

Two direct streams selected after bounded measurements:
  one32MiB:138.6500557s,242008.067B/s
  two,total64MiB:90.8875085s,738372.799B/s
Both returned sameprefixSHA, independently compared with stable source read.
Different time windows and old relay concurrent: not controlled path comparison,
not full-scene throughput, not proof network congestion is solved.
Real negatives: shell denied/no stdout; index-1 denied/no stdout; bad alias255.
No four-stream experiment was needed or launched.

The receiver first rehashes ALL existing canonical files and refuses conflicts.
Only missing paths are selected, disjoint partitioned by bytes across two streams.
No byte-offset reuse: interrupted partials retained separately; only the current
incomplete file may need retransfer. Existing verified files are not downloaded.
Each stream checks hashes and uses atomic no-replace publication from the existing
nas_stream module. Final source verification covers ALL original1189 files,
including previously copied paths; destination is independently reopened/SHAed
again after both streams succeed. Only result.json+exit0 means verified backup.
transferred-result-N.json is intermediate subset evidence, not whole-scene success.

Handoff was exact-PID identity/pidfd checked (not killall): old receiver2271921,
source24669, local1847033 exited before white owner2300459 started. Old relay lock
was verified released. New owner holds white writer.lock; never run a second
controller. Do not run deployment/handoff scripts twice: they are archived actual
one-shot execution controls, not a general-purpose retry utility. They refuse
unexpected existing owners, code hashes, keys or exit receipts. No GPU changes.

Current receipts: owner.json, selection.json, settings.json, ssh-process-N.json,
progress.jsonl(stream indexed,10second updates), source-N-stderr.log, driver.log,
transferred-result-N.json, result.json, exit.json. Interrupted partials preserve
prior attempts, so NAS du is NOT verified file bytes or source backup coverage.
Result transfer_seconds includes per-stream receive verification; its separate
verification_seconds covers final source verification plus full destination
reread. Stream result records additionally expose transfer vs subset reread time.
Historical relay elapsed/bytes are separate, not included as direct goodput.

Direct watchdog uses readonly white snapshot plus original GPU watchdog; same
existing5minute cron entrypoint. Terminal/fault/lostPID/>10min stale progress
wakes SAME card via PM; no automatic replay, kill, cleanup or rental. Completion
still requires exact target readback, original manifest comparison, task-public-key
revocation through canonical admin route, and readback of revocation. Current
key remains authorized only while the real transfer runs. Retain source until
PM confirms the exact sizeSHA-backed cleanup list. This is not all68 completion.

Tests: python -m unittest -v test_direct_pull test_direct_watchdog test_nas_stream test_backup_watchdog
Includes real2subprocess source/receiver operation, disjoint partition and second
resume that requests only source verify (no already-present payload), plus prior
corrupt/truncate/collision/symlink/escape safeguards and monitor terminal fixtures.
The current lock file object is process-lifetime and emits a ResourceWarning in
in-process fixture calls; the OS lock is released at controller exit. This does
not authorize hotpatching the active deployed controller.

Terminal acceptance update (2026-12-12):
The failed SSH stream was inspected and recovered without changing transport
trust or credentials; see RECOVERY.txt. After controller exit0, collect_final_nas
independently reopened all1189 destination files and matched the original exact
path/sizeSHA set. revoke_verified_direct_key then removed only the exact scoped
public-key line, preserving other lines byte-for-byte, followed by a separate
canonical-admin readback. Historical result.json remains immutable (its old
key_revocation_pending flag is not rewritten). backup-acceptance.json records
the later audit/revocation outcome, with a normalized entries SHA.

The direct watchdog suppresses ONLY an audited backup terminal alert whose
manifest/count/bytes/source/destination verification and key-revocation audit
match. Missing/mismatched audits still alert. The original GPU watchdog is
unconditionally invoked even after backup closure or backup-monitor errors.
Full34-test command adds test_resume_direct to the command above; includes
negative audit fixtures and explicit GPU-supervision continuation tests.
No source or failed partial cleanup was performed or authorized by this close.
