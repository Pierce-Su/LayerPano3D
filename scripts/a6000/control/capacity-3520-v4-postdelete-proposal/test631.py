"""Run original exact reviewed218 IDs plus12 migration and6 lineage cases."""
import re,sys,unittest
from pathlib import Path
R=Path(__file__).resolve().parent;sys.path.insert(0,str(R/'offload-repo/scripts/a6000'))
text=(R/'window626-regressions.log').read_text()
ids=re.findall(r'^test_\w+ \(([^)]+)\) \.\.\. ok$',text,re.M)
assert len(ids)==218,(len(ids),len(set(ids)))
ids=list(dict.fromkeys(ids))
print('Original218 executed entries contain',len(ids),'unique IDs; deduplicated for this run',flush=True)
loader=unittest.defaultTestLoader
new=list(loader.getTestCaseNames(__import__('test_superseded_offload').SupersededOffloadTests))
ids += ['test_superseded_offload.SupersededOffloadTests.'+name for name in new]
cls=__import__('test_capacity_3520_derived').DerivedTests
ids += ['test_capacity_3520_derived.DerivedTests.'+name for name in loader.getTestCaseNames(cls) if name.startswith('test_derived_')]
assert len(ids)==192 and len(set(ids))==192
suite=unittest.TestSuite(loader.loadTestsFromName(i) for i in ids)
r=unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not r.wasSuccessful())
