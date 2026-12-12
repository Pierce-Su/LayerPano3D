# Remaining68 native batch (t_07c283e2)

This is a thin authorized batch entrypoint, not an alternate model pipeline.
`native_batch.py` imports the unchanged `native_pilot.plan`, `commands`, stage
validators, inventory/verification, and payload accounting. The pilot's two-scene
CLI and historical100GiB policy remain intact for its original scope; the new
batch has an explicit independent capacity policy and immutable plan. No guard is
monkeypatched or shell-bypassed. No stage1 generation or re-encoding occurs.

Selection is the manifest's exact70 nested photorealistic sample IDs minus0/501,
sorted by original index (68, disjoint union70 checked). Native source checks
validate metadata SHA, original path, prompt, seed, PNG SHA/dimensions, repo HEAD,
weights manifest, and unchanged recipe. Batch identity additionally includes its
runner SHA, output/input paths, full selection, commands and capacity policy.
Plan-only is the default; execution requires the exact plan digest. Never modify
the checkout while its batch runs. Old pilot receipts/identities are not rewritten.

Default output is `/workspace/outputs/layerpano3d-vvt-batch70-65255216/` with the
same `LayerPano3D/photorealistic/index_NNNN/stage_N_NAME` partition. All stages
remain full-quality: PASD upscale2/20steps/seed16806; training `--sr`; unchanged
native GS and360/zigzag commands and full output validation.

Capacity policy is explicit in plan.json: reserve_bytes=10000000000 (decimal10GB,
not10GiB), growth_bytes by stage=[1,1,2,2,8,12,2,2]GiB. Original0000/0501 measured
stage payload totals were ~52MB,59MB,73-75MB,105-111MB,1.25-1.26GB,
3.98-4.10GB,4.09-4.23GB,4.18-4.32GB. These growth allowances deliberately exceed
observed incremental growth (including up to~2.85GB GS growth), but unknown layer
counts are not bounded by two samples. Full previous-payload snapshots remain:
copy bytes + growth bytes + reserve are admitted before any copy/attempt creation;
a second growth+reserve admission follows the copy before model launch. Stage1
is read in place, not copied by the driver. Insufficient headroom pauses safely
without treating a partial scene as completed/failed. No automatic deletion.

Every15s during the active stage disk.jsonl records UTC, monotonic time, free,
allocated/logical-max payload bytes and growth. GPU CSV is every1s. Exceeded
growth or reserve writes warning.json and stops subsequent dispatch at the
completed stage boundary; this does NOT guarantee an in-stage hard quota and does
NOT kill models blindly. Growth allowances and snapshot policy are conservative
admission estimates, not hard filesystem enforcement. Any truly emergency stop
requires separate recorded intervention preserving partials.

Resume: rerun the identical approved command only when the original driver is
confirmed stopped. Completed receipts are verified and skipped; never rerun0/501.
A fully copied but never-launched prepared partial can be verified and resumed
without recopy. Incomplete copies, launch-intent or model-job partials fail closed
and require inspection, not silent replay/overwrite. No automatic failure skip.
Root .batch.lock prevents concurrent writers; immutable plan.json rejects changed
code/input/settings. state.json has running/paused/failed/completed, completed
scene IDs and current stage. pause.json records safe boundary/budget. Exit75 is
pause, exit0 completion, nonzero other than75 failure. A stale pause.json from a
previous attempt is historical; current state.json and driver-exit.json are
canonical. Stage job.json/exit.json, time.txt, stdout.log, GPU/disk logs and SHA
receipts preserve provenance; per-scene retained.json/complete.json record bytes.

CPU checks (source env.sh first on instance):

    python -m unittest discover -s scripts/a6000 -p 'test_*pilot*.py' -v
    PYTHONPATH=scripts/a6000 python -m unittest discover -s scripts/a6000 -p test_native_batch.py -v

Plan:

    python scripts/a6000/native_batch.py --input-method-root /workspace/inputs/layerpano3d-t_137e52b7/generation-output-t_137e52b7/LayerPano3D > batch-plan-candidate.json

Execute only with that exact output's approval_identity, via a durable detached
queue wrapper which sources env.sh and persists launch PID, log and driver exit.
Verify /proc PID/argv and actual stage log, not merely a shell/tmux session.

At capacity pause report exact completed/partial IDs, retained bytes, relative-path
size/SHA manifests, free space and safe boundary to PM. No NAS connection/writes
before PM confirms destination; no instance deletion until exact file size/SHA
backup and PM's explicit cleanup list. Never delete models/cache/env/input/repo
or unbacked partials. Do not rent, stop, recycle or destroy the instance.
