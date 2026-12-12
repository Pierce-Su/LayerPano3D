NAS scene0003 relay (task t_07c283e2)

This directory contains the actual owner-side relay used to measure a complete
14,252,966,985-byte, 1189-file scene backup. It is NOT a generation driver.
The original GPU queue/HEAD/root/identity remain unchanged.

Inputs beside the script:
  nas-layout-and-sample-manifest.json: approved full source/destination mapping
  vast-transfer-config.json: same canonical wrapper metadata/trust/identity,
    with only command_timeout=21600 (six hours), owner mode0600, never a global
    config change (the wrapper rejects group/world-readable configuration)

Run from its durable task workspace only after inspecting any previous process,
exit receipt, both endpoint processes, destination files, and old logs. Do NOT
blindly rerun the command after timeout. Existing exit receipts prohibit replay.
Use the task's approved exact instance ID and NAS root only.

  python -m unittest -v test_nas_stream
  python -u backup_scene0003.py

The canonical vast-ssh noninteractive adapter intentionally does not forward
stdin and defaults to a 120-second command timeout. Those defaults are suitable
for probes, not a 14GB stream. Only compressed metadata (bounded <120KB) enters
argv; binary payload stays source SSH stdout -> minipc pipe -> strict white SSH
stdin. No full bulk copy lands locally; no private key is forwarded to Vast.
The scoped timeout avoids killing the local stream after 120 seconds. The
original shared config is preserved; later launches assert the sole difference.

Sender validates every byte against the owner manifest and stable stat before/
after streaming. Receiver validates the manifest SHA bound in its command,
checks all existing collisions before writing, streams in bounded 1MB chunks,
checks incoming SHA, fsyncs its temporary, then atomically publishes via link
without replacing canonical data. Existing identical paths are not rewritten
(their stream bytes are consumed/verified on a resume); conflicts stop the run.
Interrupted temporary files remain distinct .relay-partial-* files, never
canonical data and never silently deleted. Successful publication removes only
the receiver's own just-verified temporary hardlink; no research asset is deleted.

After transfer, receiver independently reopens and rehashes EVERY destination
file; local driver compares all returned relative paths, sizes and SHA values
with the approved owner manifest, and requires BOTH SSH legs exit0. Transfer
elapsed and separate reread verification elapsed are in the final result. A
partial transfer is not a throughput result for a complete scene.

Durable logs/receipts:
  backup-scene0003-launch.json / processes.json / progress.jsonl
  backup-scene0003-source.log / destination.log
  backup-scene0003-exit.json / result.json
  backup-attempt1-wrapper-stdin/: EOF before any NAS payload
  backup-attempt2-wrapper-timeout/: 124 after 120s, preserved NAS partial

At an interrupted resume, keep old logs, verify old sender/receiver dead, then
archive owner-side attempt receipts (not NAS assets). Canonical identical files
are checked and skipped; partials remain untouched. Partial source generation
is never transferred as a completed scene.

combined_watchdog.py reads the durable backup process/progress/exit AND invokes
the original GPU watcher. The same existing every5m job delivers to PM. Backup
exit, lost PID, or >10m stale progress explicitly requests same-card Developer
wake; it must NOT wait until GPU capacity. Completion notices repeat until
owner continuation. Do not relaunch, kill, clean files, or rent through watchdog.

The scene0003 result does not imply remaining68 generation completion or NAS
integration of original0/501. No instance cleanup before exact verified manifest
and PM-confirmed list. No slowdown claim based solely on adapter failures.
