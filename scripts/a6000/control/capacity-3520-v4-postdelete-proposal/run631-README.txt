Run631 focused exact-version review -- campaign NOT complete

Requested decision: review once and hand operational execution back to SAME
Developer on t_07c283e2. No new user permission or new card is needed. Do not
mark the campaign complete. Runtime has NOT been installed or launched.

Exact runtime: 88ac4e2ce9f9fa87d97c525cc0ad659ff46af944
Fork branch: capacity3520-7200-t_07c283e2 (push and ls-remote confirmed)
New plan identity: def1697c916e7deb3ed1d83e499c69bb0d91ac5d4407b9ef1f364b805b0ad1fd
New plan file SHA: f128cef0a4dfa22e4c932a8bfebc828166c14b9b2dfa8d4be9458d7e54a04578
New remote base: /workspace/outputs/layerpano3d-vvt-batch70-65255216/control/capacity-3520-v4-postdelete
Parent identity: 5a03657e0a5d4b547144881098f0e949d67443c971185b5ac8d73deb6b103433
Parent snapshot SHA: d955f98612ddf010e0d565f3e9196f4a80abe61d7a0e86a81e4d75e82296ffd5
Final ledger SHA: 33c8d11bff487df4a0da0791f2a4eb4c7576d5efc36953c8d0c3b78f0d1851ea
Original executed candidate SHA: c0a88563ed1cfc8ed2e0f3ad78cb1d022c1ad3a3a36012e69851b2809c226b1e
Original predecessor352032b/driver106935 exit75 is unchanged.

FIX
  serial_capacity verifies only superseded historical storage pointers through
  the current plan's installed production offload resolver. It still checks
  pointer SHA, migration SHA, scene, receipt SHA, preserved extras, each canonical
  SHA/size/local URI and its exact NAS URI/manifest export. The normal migration
  writer and local-byte consumers remain local-only. No wholesale skip gate.
  offload_boundary adds explicit parent-proof dispatch. The campaign-specific
  derived module pins the old snapshot/candidate/final ledger; reconciles all
  7074 alternating intent/deleted entries and actual absences. No delete API:
  its cleanup entry always raises ALREADY_EXECUTED. There is no cleanup-result
  fabrication and no rewritten old receipt/identity.
  The derived envelope preserves the original fullhash started/finished,
  responses, stat identities, semantics, issued and expires; records an explicit
  proof_lineage parent plus new plan/nonce/launch ID. Fresh final ALL38 five-field
  NAS stat is mandatory and must bind the new envelope. Old stability alone
  cannot validate the derived envelope. Parent expiry cannot be renewed.

REAL VERIFICATION
  run631-unique-regressions.log: 192 unique tests PASS in36.892s.
  They cover all174 unique IDs in the previous218-execution review log, plus
  12 new superseded/offload regressions and6 new derived-proof regressions.
  The prior218 log contained44 repeated IDs; this run explicitly deduplicates.
  Earlier related155 executed tests also PASS49.419s; these overlap and must not
  be added to192 as extra unique coverage.
  Real source read-only audit with proposed serial module in memory PASS:
    7074intent/deleted each exactly originalcandidate; all local payload absent;
    2862 retained controls +108 events size/SHA/pathsets;38pins URI exports;
    original0568/partials/native/key protections; preflight now PASS;
    free144408936448B; true10GB reserve+12884901888B GS growth admission PASS.
  Real parent module in-memory audit PASS on actual installed immutable parent
  snapshot/ledger/candidate, not a synthetic proof. Newpath and new oneshot absent.
  White original3244935 still live/catalog56; no matching hashcollector process;
  existing key/worker unchanged. 38 sampled stat support checks are NOT a fresh
  complete ALL-file stability proof. No such claim is made here.

SAFE STATE
  56complete +0568failed +11pending; next0833GS; maximum67successes.
  Cleanup already happened in run628:7074files124106941107B.
  Old cleanup command exit1 was a post-delete verifier failure, not rollback.
  Old cleanup-result absent. No cleanup replay, install, activation, new collector,
  launch-intent, one-shot, model launch or signal was performed in run631.

EXACT CONDITIONAL EXECUTION AFTER REVIEW
  Keep original issued1797247268.2901142 / expires1797254468.2901142.
  Original fullhash evidence and late ALL-file stability fromrun628 are included.
  1. Reconcile exact original source/runtime/key/white/solewatcher and final ledger
     under original batch lock; original newpath absent. NEVER call obsolete
     execute628.py cleanup/launch, stage3520_metadata, or regenerate frozen nonce.
  2. Stage ONLY this new named runtime/plan/archive/config/shim; read back exact
     runtime HEAD/code SHA, native SHA, metadata freeze, and parent lineage.
     Do not reinstall or rewrite27sidecars/38NASpins or mutate data assets.
  3. Rehash retained controls/events and originalinputs, verify0568/partials,
     pending0833 five-stage prefix and immutable canonical bytes, KEEP/FD/deps,
     no writer, final7074 ledger/pathsets. No missing deleted payload sourcehash.
  4. On original pinned white channel, run ONE fresh ALL38 ALL14092-file five-field
     stability check against the derived envelope AFTER source checks finish.
     This is an explicit derived proof, not new fullhash or stamped timestamp.
     Validate on source through new production boundary/parent gate before
     installing a new snapshot. No asset/fullhash/stat mutation is allowed.
     Expiry/changed stat/binding failure => HOLD and report; no old-window refresh.
     PM authorized a new fullhash only if needed; never quietly stamprefresh.
  5. Verify installed URI+retainedpathset+ledger again; activate new source shim
     only with exact old-shim SHA and unchanged originalwhite/key compatibility.
  6. Under original lock, preflight newplan and newproof, admission10GB reserve,
     all inputs/partials/state; write ONE exclusive launch-intent then launch
     deployment argv once. No fabricated cleanup-result is a launch prerequisite.
     New continuation.json + original immutable finalledger are the explicit
     reconciliation proof, not a new cleanup receipt.
  7. Read back PID/argv/log/native model start and single consumed oneshot; bind
     the existing sole watcher to exact newidentity/PID/runtime/exit path, do not
     create another watcher. Observe real0833GS then natural events/capacity.

Limitations / review focus
  Derived proof trusts the existing authenticated controller channel, like the
  original boundary model; a JSON SHA is not a cryptographic remote signature.
  Installed old production runtime remainsd14fb52 and oldv3shim until reviewed
  deployment. The new envelope file is explicitly NEEDS-FRESH-STAT and unusable
  as-is. No new production collector has run. Review acceptance is conditional
  execution handback, not a claim that generation resumed or campaign completed.
