Run645: read-only confirmed NAS campaign failure; NOT campaign completion

Original worker3244935 is absent. queue-exit exit1 at2026-12-14T17:32:50.142306Z,
scene0920 exit1 incoming-truncated at17:32:49.792399Z. Stream0 stderr says
connection closed by remote host. Receiver EOF causes scene failure; the existing
peer cancellation path explains second partial. No source Python error, disk-full,
credential failure or trust mismatch in captured stderr. Deeper remote-close cause
is UNKNOWN, not proven transient network.

Verified by real source and NAS reads:
  Frozen manifests exactly equal;306source files/3814384277bytes sizeSHA+stat PASS.
  256published NAS files/869082277bytes sizeSHA+stat PASS.
  50whole files/2945302000bytes missing.
  2old partials104038400+120094720=224133120bytes stable and prefixSHA PASS.
  Published+partial total1093215397bytes matches observer.
  59existing acceptance receipts preserved;0003 previously verified separately.
  No original worker or0920pull writer. No0920result/acceptance fabricated.

Bounded recovery proposal requiring PM decision BEFORE mutation/relaunch:
  Preserve original failures, state, logs, receipts and both partials.
  Version a successor queue using SAME writer.lock; inherit validated receipts.
  Use a new named0920attempt directory/exact frozen manifest/key/strict host pins.
  Rehash existing256 files; transfer only50missing whole files, ignoring preserved
  partials, then full306source+destinationSHA and independent acceptance.
  Continue serial queue with one writer and SAME watcher binding; no GPU mutation,
  no cleanup, no retired0003exporter, no key replacement/revocation.
  CPU fixtures must cover singlewriter, immutable oldexit/attempt, receipt inheritance,
  missing-only transfer, source/NAS mismatch failclosed, and0568failed terminal state.
  Exactversion review/GO then one launch and actual PID/log/receipt readbacks.
  Never remove exit.json and replay original worker: it resets verified=[] and
  destroys failure provenance. No recovery implementation or deployment in run645.

GPU135203/def1697c was independently read back still running; exact latest state,
model argv/memory/free bytes and counts are in run645-summary.json/current_generation.
No GPU signals, restarts, cleanup, key/trust changes, new watchers or remote writes.
Diagnostic scripts import existing workspace helpers; they are manual evidence
collectors, not production entrypoints. Bulk evidence remains in the ZIP, not Git.
