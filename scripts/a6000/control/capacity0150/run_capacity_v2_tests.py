import re,unittest,sys
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'offload-repo/scripts/a6000'))
old=(root/'recovery0568-all-final-tests.log').read_text()
ids=re.findall(r'^test_\w+ \(([^)]+)\) \.\.\. ok$',old,re.M)
assert len(ids)==141 and len(set(ids))==141
suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(i) for i in ids)
suite.addTests(unittest.defaultTestLoader.loadTestsFromName('test_capacity_continuation.CapacityTests'))
for name in ('test_readonly_proposal_uses_same_export_without_installed_sidecar','test_proposal_bad_snapshot_and_control_failclosed'):
    suite.addTests(unittest.defaultTestLoader.loadTestsFromName('test_offload_proposal.ProposalTests.'+name))
result=unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
