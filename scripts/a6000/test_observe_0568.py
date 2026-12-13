import ast
from pathlib import Path
import unittest
import observe_0568 as o

class ObservationContract(unittest.TestCase):
    def test_exact_outdoor_labels(self):
        native = (Path(__file__).resolve().parents[2]/'gen_autolayering.py').read_text()
        self.assertEqual(o.background_labels(native), [87,96,97,98,99,100,102,103,105,106,113,122,123,125,126,132,119,88])
        self.assertNotIn(130, o.background_labels(native))

    def test_native_inference_expressions_unchanged(self):
        native = ast.parse((Path(__file__).resolve().parents[2]/'gen_autolayering.py').read_text())
        diagnostic = ast.parse(Path(o.__file__).read_text())
        calls = [ast.unparse(n) for n in ast.walk(diagnostic) if isinstance(n, ast.Call)]
        native_calls = [ast.unparse(n) for n in ast.walk(native) if isinstance(n, ast.Call)]
        for call in ["processor(images=image, task_inputs=['panoptic'], return_tensors='pt')", "processor.post_process_panoptic_segmentation(outputs, target_sizes=[image.size[::-1]])", 'model(**panoptic_inputs)']:
            self.assertIn(call,native_calls)
            self.assertIn(call.replace('panoptic_inputs','inputs'),calls)
        self.assertFalse(any('.cuda(' in call or '.to(' in call for call in calls))

    def test_offline_loads_only(self):
        tree = ast.parse(Path(o.__file__).read_text())
        loads = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='from_pretrained']
        self.assertEqual(len(loads),2)
        for load in loads:
            self.assertEqual(ast.literal_eval(load.keywords[0].value),True)
            self.assertEqual(load.keywords[0].arg,'local_files_only')

if __name__=='__main__':unittest.main()
