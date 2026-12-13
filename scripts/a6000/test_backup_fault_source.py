import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import backup_fault_source as s
import native_pilot as n

class BackupSourceTests(unittest.TestCase):
    def test_only_source_catalog_replaced_protocol_and_predecessor_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);old=root/'campaign_backup.pre-fault.py'
            old.write_text('from pathlib import Path\nBATCH=Path("/fixed/batch")\nIDENTITY="'+s.f.ORIGINAL_IDENTITY+'"\ndef catalog(target=BATCH):raise RuntimeError("old")\ndef serve(root):\n print(catalog())\n print("original-protocol:"+str(root))\n')
            config=dict(source_root=str(root),batch='/fixed/batch',plan='/fixed/plan',identity='new',predecessor_module_sha256=n.sha(old))
            p=root/'config.json';p.write_text(json.dumps(config));out=io.StringIO()
            with patch.object(s.f,'catalog',return_value={'completed':[3],'failed':[568]}) as catalog,contextlib.redirect_stdout(out):
                s.serve(p)
            catalog.assert_called_once_with(Path('/fixed/batch'),'/fixed/plan','new')
            self.assertIn('original-protocol:'+str(root),out.getvalue())
            old.write_text('changed')
            with self.assertRaises(RuntimeError):s.serve(p)

if __name__=='__main__':unittest.main()
