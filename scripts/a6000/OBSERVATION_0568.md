# Scene0568: measured isolated observation, not recovery

Exact diagnostic-only fork commit908e9641414f1c7ce75ea9644327d58099e42b8c;
parent fault milestone2edb3eea711d8202a5c5b5ca3f73a135a1ad88ad.
One observation88084 exited0 without timeout. Original native OneFormer runs
on CPU; no model/device/threshold/preprocessing/targetsize change was made.
Offline-only existing checkpoint revision3a263017ca5c75adbea145f25f81b118243d4394,
all snapshot size/SHA and resolved configs captured in observation0568-handoff.json.
Original RGB SHAcc3badc9a1eacf0ab72af898de79fbf16688fe6e63b91fda474f3b6f71757f4a.

Measured segments
-----------------
Sky119: score0.999167,525076pixels.
Sand102: score0.962772,451227pixels.
Water-other113: score0.941010,355487pixels.
All three are native outdoor-background labels. No retained foreground IDs.
Assigned1331790pixels (63.504696%); unassigned765362pixels
(36.495304%). Both model output tensor sets finite.
This is NOT an empty postprocess result, nor proof every pixel is background.
Preview shows visible cliff/rock structures; large cliff regions are unassigned.
No numerical/model-loading/copy defect is evidenced; the native filter consumes
a plausible but incomplete segmentation and returns no foreground layers.
Historical predictions were not persisted, so exact historical labels remain
unknown. Fresh corroboration cannot retroactively recover them.

Historical full0568 file inventory unchanged before/after SHA. Diagnostic ended,
no generation/GPU compute process remains, independent batch lock available.
Old state/exit remains failed1, NOT paused75. No stage replay, identity rewrite,
cleanup or generation deployment. White backup3244935 remained live,
20 accepted at snapshot, current0304; failed0568 excluded.

ONE proposed recovery, requires separate PM GO
--------------------------------------------
Record0568 explicit method-failed/no-retained-foreground, retain all failed
artifacts, continue other exact29 rows without changing native quality.
Original68 partition:38complete+1failed+29pending. Never describe this as68success.
Pending exact IDs: 0587, 0603, 0605, 0606, 0614, 0615, 0627, 0647, 0702, 0717, 0736, 0739, 0741, 0746, 0766, 0800, 0819, 0831, 0833, 0841, 0876, 0893, 0920, 0922, 0926, 0930, 0940, 0950, 0953.

No current runtime silently supports this exception: native_compact.execute
loops every plan row and stops on its launched partial. Merely dropping0568
and declaring plan complete would lose original-campaign accounting. Minimal
follow-up is one versioned explicit failed-scene evidence/hash gate + partition
validation, predecessor fault archive and aggregate accounting in existing
backup/watchdog. Completed receipts verify/read-only; launched0568 partial
never replayed or rewritten. One new exact plan/owner only after tests and
scoped GO. Keep original input/model/solver/quality and10GB admission policy.
Do not reactivate preplanned offload deployment: failedexit1 does not satisfy
pausedexit75 gate. Any cleanup remains separate exact-list HOLD.

Validation
----------
112 focused CPU tests PASS (109 prior+3 new pipeline/offline/labels contracts).
Broad discovery first hit11 environment errors in legacy pilot tests (requires
local /workspace directory and numpy). This is reported, not hidden or claimed
as a full-suite pass. Real single inference exit0 and exact result readback
provide the observation evidence; AST tests alone do not prove segmentation.
