# Scene 0568 terminal fault: bounded diagnostic decision

This is not a generation recovery approval or a capacity pause.

Observed 2026-12-13, original identity
b80829800c8b22a58ebd5a8ac3a5361ceb5430bec39837aa33d946705d758f34:

- Driver PID32349 exited1 at17:00:45.911986Z. State is failed/autolayering,
  38 execution-complete scenes through0541. Failed0568 is not completed.
- Native autolayering child87482 exited0 after22.06s, printing
  `Zero Instance Detected!!!!!`. Its partial has no layer directories and no
  successful stage receipt. The driver correctly rejected this output with
  `Zero layers: review scene instead of silently proceeding`.
- Source RGB is original2048x1024, SHA
  cc3badc9a1eacf0ab72af898de79fbf16688fe6e63b91fda474f3b6f71757f4a;
  source, panodepth RGB and prepared autolayering RGB match exactly. All five
  panodepth receipt hashes match the retained originals and prepared inputs.
  Depth and autolayering's depth_pred are finite, spatially varying. No input
  substitution, missing-copy, or constant-depth defect is evidenced.
- Live generation HEAD remains9abcf26e98933a38b18367d164e764ea798474db;
  native autolayering and validator source SHA match this diagnostic checkout.
  No generation deployment or native/model/solver/quality change was made.
- Independent nonblocking .batch.lock acquisition succeeded; old driver and
  child are gone. No open FDs to0568 at the recorded inspection. This does not
  make failed/exit1 eligible for a paused/exit75-only offload boundary gate.
- Original NAS queue remains independently running on completed immutable
  scenes. Its completed catalog excludes0568; do not revoke its campaign key.

Cause established, and limit of evidence
---------------------------------------
The native script computes OneFormer panoptic segments, discards every segment
whose label ID belongs to the outdoor background list, and only clusters the
remaining instances. With no retained instances it prints the above message
and exits normally WITHOUT constructing any layers. The driver then fails its
structural layer requirement. The guard is doing its job, not causing a model
failure.

Both an empty panoptic postprocess result and nonempty all-background segments
reach this exact branch. Outdoor labels river99/sea103/water-other113/sky119
are filtered; rock130 is NOT filtered. Scene metadata calls0568 a Majestic
Waterfall with rocky cliffs, so all-background filtering is plausible but NOT
proven. Normal non-debug execution did not persist segments_info, segmentation,
class scores or masks. Neither current artifacts nor six CPU synthetic tests
establish the actual predicted labels, segmentation quality, or a scientifically
valid zero-layer reconstruction. Do not call this a validated background-only
scene or silently skip it. Rerunning unchanged native code may simply repeat it.

Smallest next decision requested from PM
---------------------------------------
Approve ONE isolated observation-only OneFormer segmentation diagnostic for
0568, not a stage replay or campaign resume:

1. Existing exact source RGB and local checkpoint/processor only. Record native
   code SHA, RGB SHA, model/processor resolved revision/config SHA before run.
2. Use the exact native RGB conversion, panoptic task, target size and default
   postprocessing. No changed labels, thresholds, sampling, model, input, seed,
   or quality. Do not rerun panodepth or write to the historical scene/partial.
3. Run one dedicated process in a new approved diagnostic namespace. If a GPU
   diagnostic is approved, recheck old writers/lock/GPU before starting; use only
   the existing environment. No automatic downloads, package installation or
   fallback transport. Keep a bounded timeout and explicit PID/argv/log/exit.
4. Persist small JSON segment IDs/label IDs/label text/scores/pixel counts,
   total assigned/unassigned pixels, filtered versus retained IDs, tensor shape
   and finiteness; optional diagnostic images stay on Vast. Exchange JSON only.
5. Report exact outcome. If all-background, seek an explicit method-valid policy
   decision before any background-only path; if foreground exists but is lost,
   identify the minimal adapter/native defect with evidence before patching.
   If segmentation is empty/bad, diagnose model/preprocessing without reroll.

No generation launch is proposed now. Preserve the launched oldidentity partial:
.stage_3_autolayering.partial-6ead0b8eef5d480a93450473fa18ae22
It contains prepared.json, launch-intent.json, job.json, exit0 and native outputs.
It is NOT an unlaunched prepared-stage resume. Current no-replay safeguards must
continue to reject it; do not rewrite its identity or remove it to bypass checks.
Preplanned offload plan de3dd484... is NOT activated by this terminal failure.
All cleanup remains HOLD, including0005/0014/0030. No signal, deletion, model
launch, source mutation, instance action, credential or trust change is authorized
by this diagnostic handoff.

CPU verification
----------------
`test_zero_layer_contract` executes selected native AST nodes without importing
models. Tests cover empty-result reachability, all-background branch ambiguity,
rock-not-background, background-filter ordering, absent-layer refusal, and
layer-named-file refusal. It does not predict real0568 segmentation. The existing
boundary/no-replay/identity/space/reader suites are rerun alongside these tests.
