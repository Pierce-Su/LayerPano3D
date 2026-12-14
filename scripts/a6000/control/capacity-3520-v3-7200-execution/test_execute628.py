"""Task-local operational payload syntax/scope checks, NOT production proof."""
import ast,json,unittest
from pathlib import Path
import execute628 as helper
class PayloadChecks(unittest.TestCase):
 def test_remote_payloads_compile(self):
  tree=ast.parse(Path(helper.__file__).read_text());names=[]
  for fn in tree.body:
   if not isinstance(fn,ast.FunctionDef):continue
   for node in ast.walk(fn):
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='run':
     expression=ast.Expression(node.args[0]);ast.fix_missing_locations(expression)
     env=dict(vars(helper),final={},source_end=0,argv=helper.d['argv'],prefix=' '.join(helper.d['argv'])+' ')
     payload=eval(compile(expression,'<controller-expression>','eval'),env)
     compile(payload,'<remote-'+fn.name+'>','exec');names.append(fn.name)
  self.assertEqual(set(names),{'freshsource','install','activate','cleanup','launch','inspect'})
 def test_exact_scope(self):
  rows=helper.source_rows;c=helper.candidate
  self.assertEqual(len(rows),27);self.assertEqual(len(c['files']),7074)
  self.assertEqual(sum(x['bytes'] for x in c['files']),124106941107)
  self.assertEqual(sum(len(r['controls']) for r in rows.values()),2862)
  self.assertEqual(sum(len(r['preserve_payload']) for r in rows.values()),108)
  self.assertEqual(set(map(int,rows)),set(c['indices']))
  self.assertEqual(len(helper.plan['offload_manifests']),38)
  for key,row in rows.items():
   self.assertEqual(row['pin'],helper.plan['offload_manifests'][key])
   self.assertFalse(set(x['source'] for x in row['remove']) & set(x['source'] for x in row['controls']+row['preserve_payload']))
 def test_irreversible_guards_present(self):
  text=Path(helper.__file__).read_text()
  self.assertIn("deadline();path.unlink()",text)
  self.assertIn("deadline();os.replace(temp,target)",text)
  self.assertIn("deadline();child=subprocess.Popen",text)
  self.assertIn("deadline();fcntl.flock(lock,fcntl.LOCK_UN)",text)
  self.assertIn("'deletion-ledger.jsonl').open('x')",text)
  self.assertIn("snapshot['stability']['started']>=",text)
if __name__=='__main__':unittest.main()
