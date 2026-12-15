import tempfile
from pathlib import Path
import unittest
from launch_io_corrected import map_existing


class MappingTests(unittest.TestCase):
    def test_nested_placeholders_preserved_and_models_referenced(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); src=p/'source';dst=p/'dest'
            src.mkdir();dst.mkdir();(src/'weights').write_bytes(b'model');(dst/'placeholder').touch()
            map_existing(src,dst)
            self.assertTrue((dst/'weights').is_symlink())
            self.assertEqual((dst/'weights').read_bytes(),b'model')
            self.assertTrue((dst/'placeholder').exists())

    def test_different_existing_file_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'a').write_bytes(b'a');(p/'b').write_bytes(b'b')
            with self.assertRaisesRegex(RuntimeError,'conflicts'):map_existing(p/'a',p/'b')
            self.assertEqual((p/'b').read_bytes(),b'b')

    def test_same_existing_file_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'a').write_bytes(b'a');(p/'b').write_bytes(b'a')
            map_existing(p/'a',p/'b')
            self.assertFalse((p/'b').is_symlink())


if __name__=='__main__':unittest.main()
