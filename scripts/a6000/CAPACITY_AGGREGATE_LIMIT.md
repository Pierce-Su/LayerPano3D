Serial capacity aggregate metadata ceiling

The new 352032b boundary has 38 cumulative offload manifest pins and 14,092
entries. Its JSON responses need at least 2,902,304 bytes even before acceptance
records. The prior controller collector incorrectly reused the per-manifest
2,000,000-byte ceiling for the aggregate response, so it could not accept this
boundary regardless of successful hashes.

The only runtime change is offload_boundary.SNAPSHOT_LIMIT = 8,000,000 for
controller collect output. offload_remote.LIMIT remains 2,000,000; request
schemas, per-manifest limits, exact response comparison, path/pin/acceptance
checks, stopped-writer checks, nonce/launch binding, <=900 second freshness and
one-shot launch consumption remain unchanged. No native/model/recipe changes.
The new tests exercise actual subprocess output above the previous ceiling,
reproduce rejection under the old ceiling, and reject output above the new one.
These are explicitly transport fixtures, NOT production NAS acceptance proof.

Production is NOT deployed by this patch. The first 420-second foreground
collector was canceled and a tracked 850-second read-only collector timed out;
neither produced a usable NAS snapshot. Refresh all pins after exact PM GO,
within the original freshness window; never promote these failures or earlier
preparation hashes to deletion authority. NAS throughput remains unverified for
this full cumulative set: if another actual attempt exceeds 900 seconds, fail
closed and report it rather than relax freshness or fabricate a snapshot.
