"""Run prior155 exact unique focused tests plus new serial capacity cases."""
import re,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'offload-repo/scripts/a6000'))
prior=(ROOT/'capacity-bc66-regressions.log').read_text()
ids=re.findall(r'^test_\w+ \(([^)]+)\) \.\.\. ok$',prior,re.M)
assert len(ids)==155 and len(set(ids))==155
suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(i) for i in ids)
suite.addTests(unittest.defaultTestLoader.loadTestsFromName('test_serial_capacity.SerialTests'))
result=unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
