import json
import tempfile
import unittest
from pathlib import Path
import compact_storage as c

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.scene=Path(self.tmp.name)/'index_0003';self.scene.mkdir()
    def stage(self,number,files):
        p=self.scene/f'stage_{number}_fixture';(p/'payload').mkdir(parents=True)
        for rel,data in files.items():
            q=p/'payload'/rel;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data)
        c.save(p/'receipt.json',dict(exit=0,files={rel:c.sha(p/'payload'/rel) for rel in files}))
        return p
    def test_exact_duplicates_only(self):
        a=self.stage(2,{'layering/rgb':b'one','layering/depth':b'old'})
        b=self.stage(3,{'layering/rgb':b'one','layering/depth':b'new'})
        old=c.sha(b/'receipt.json');r=c.migrate(self.scene)
        self.assertEqual(r['removed_bytes'],3)
        self.assertTrue((b/'payload/layering/depth').exists())
        self.assertFalse((b/'payload/layering/rgb').exists())
        self.assertEqual(c.sha(b/'receipt.json'),old)
        self.assertEqual(c.migrate(self.scene)['removed_bytes'],0)
        self.assertTrue(c.verify(self.scene,c.plan(self.scene)))
    def test_preserve_partial_and_logs(self):
        self.stage(2,{'x':b'one'});self.stage(3,{'x':b'one'})
        p=self.scene/'.stage_4.partial';p.mkdir();(p/'x').write_bytes(b'one')
        log=self.scene/'stage_3_fixture/stdout.log';log.write_text('keep')
        c.migrate(self.scene)
        self.assertTrue((p/'x').exists());self.assertEqual(log.read_text(),'keep')
    def test_corrupt_original_no_delete(self):
        self.stage(2,{'x':b'one'});b=self.stage(3,{'x':b'one'})
        (b/'payload/x').write_bytes(b'bad')
        with self.assertRaises(RuntimeError):c.migrate(self.scene)
        self.assertTrue((b/'payload/x').exists())
    def test_changed_survivor_no_delete(self):
        a=self.stage(2,{'x':b'one'});b=self.stage(3,{'x':b'one'})
        plan=c.plan(self.scene);(a/'payload/x').write_bytes(b'bad')
        with self.assertRaises(RuntimeError):c.apply(self.scene,plan)
        self.assertTrue((b/'payload/x').exists())
    def test_symlink_rejected(self):
        a=self.stage(2,{'x':b'one'});b=self.stage(3,{'x':b'one'})
        (b/'payload/x').unlink();(b/'payload/x').symlink_to(a/'payload/x')
        with self.assertRaises(RuntimeError):c.migrate(self.scene)
    def test_unreceipted_rejected(self):
        a=self.stage(2,{'x':b'one'});(a/'payload/rogue').write_text('x')
        with self.assertRaises(RuntimeError):c.migrate(self.scene)
    def test_scene_binding(self):
        self.stage(2,{'x':b'one'});p=c.plan(self.scene);p['scene']='wrong'
        with self.assertRaises(RuntimeError):c.apply(self.scene,p)
    def test_traversal_rejected(self):
        for p in ('../outside','/etc/passwd'):
            with self.assertRaises(RuntimeError):c.safe(self.scene,p)
    def test_same_bytes_distinct_native_path_preserved(self):
        self.stage(2,{'rgb':b'one','mask':b'one'})
        self.assertEqual(c.migrate(self.scene)['canonical_files'],2)
    def test_new_stage_after_migration(self):
        self.stage(2,{'x':b'one'});self.stage(3,{'x':b'one'})
        c.migrate(self.scene);self.stage(4,{'x':b'one','y':b'two'})
        self.assertEqual(c.migrate(self.scene)['removed_bytes'],3)

    def test_preserved_explicit_partial(self):
        self.stage(2,{'x':b'one'});b=self.stage(3,{'x':b'one'})
        rel=b.name+'/payload/.x.relay-partial-test'
        p=self.scene/rel;p.write_bytes(b'partial')
        data=c.plan(self.scene,[rel]);c.apply(self.scene,data)
        self.assertEqual(p.read_bytes(),b'partial')
        self.assertEqual(c.migrate(self.scene)['removed_bytes'],0)
    def test_interrupted_unlink_resume(self):
        from unittest.mock import patch
        self.stage(2,{'x':b'one'});self.stage(3,{'x':b'one'})
        data=c.plan(self.scene)
        with patch.object(Path,'unlink',side_effect=OSError('interrupted')):
            with self.assertRaises(OSError):c.apply(self.scene,data)
        self.assertEqual(c.migrate(self.scene)['removed_bytes'],3)

if __name__=='__main__':unittest.main()
