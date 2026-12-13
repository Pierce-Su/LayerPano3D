"""CPU-only native no-instance/validator contract, without model imports.

These tests execute selected unchanged AST nodes from native source. Synthetic
segment IDs demonstrate reachability, not the labels predicted for scene0568.
No inference, recovery, or production tree mutation occurs.
"""
import ast
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from typing import Any

REPO = Path(__file__).resolve().parents[2]
NATIVE = ast.parse((REPO / 'gen_autolayering.py').read_text())
PILOT = ast.parse((REPO / 'scripts/a6000/native_pilot.py').read_text())


def execute(nodes, namespace):
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), '<native AST contract>', 'exec'), namespace)


def bg_labels(scene):
    node = next(n for n in NATIVE.body if isinstance(n, ast.If)
                and ast.unparse(n.test) == "scene_type == 'indoor'")
    ns: dict[str, Any] = {'scene_type': scene}
    execute([node], ns)
    return ns['bg_labels']


def no_instance_branch(count):
    node = next(n for n in NATIVE.body if isinstance(n, ast.If)
                and ast.unparse(n.test) == 'len(sorted_indices) == 0')
    # Keep the exact native condition and zero branch. Do not run KMeans/models.
    test_node = ast.If(test=node.test, body=node.body,
                       orelse=[ast.parse('foreground_branch = True').body[0]])
    ns = {'sorted_indices': list(range(count)), 'foreground_branch': False}
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        execute([test_node], ns)
    return ns['foreground_branch'], out.getvalue()


def structural_validator():
    fn = next(n for n in PILOT.body if isinstance(n, ast.FunctionDef) and n.name == 'validate')
    # For autolayering, numpy/Pillow imports are unused. Strip imports ONLY so
    # the exact guard can run on stdlib-only hosts without loading model deps.
    fn = ast.FunctionDef(name=fn.name, args=fn.args,
                         body=[n for n in fn.body if not isinstance(n, (ast.Import, ast.ImportFrom))],
                         decorator_list=[])
    ns = {}
    execute([fn], ns)
    return ns['validate']


class ZeroLayerContract(unittest.TestCase):
    def test_empty_postprocess_reaches_native_zero_branch(self):
        foreground, out = no_instance_branch(0)
        self.assertFalse(foreground)
        self.assertIn('Zero Instance Detected!!!!!', out)

    def test_waterfall_background_only_also_reaches_same_branch(self):
        # Native background-filter continue happens BEFORE foreground append.
        # This demonstrates ambiguity; it does not assert actual scene labels.
        labels = [99, 103, 113, 119]
        retained = [label for label in labels if label not in bg_labels('outdoor')]
        self.assertEqual(retained, [])
        self.assertEqual(no_instance_branch(len(retained)), no_instance_branch(0))

    def test_rock_is_not_an_outdoor_background_label(self):
        self.assertNotIn(130, bg_labels('outdoor'))
        self.assertTrue(no_instance_branch(1)[0])

    def test_background_filter_precedes_depth_append(self):
        loop = next(n for n in NATIVE.body if isinstance(n, ast.For)
                    and ast.unparse(n.iter) == 'segments_info')
        condition = next(i for i, n in enumerate(loop.body)
                         if isinstance(n, ast.If) and ast.unparse(n.test) == 'segment_label_id in bg_labels')
        append = next(i for i, n in enumerate(loop.body)
                      if isinstance(n, ast.Expr) and 'panoptic_depths.append' in ast.unparse(n))
        self.assertLess(condition, append)
        background_node = loop.body[condition]
        assert isinstance(background_node, ast.If)
        self.assertTrue(any(isinstance(n, ast.Continue) for n in background_node.body))

    def test_no_layer_guard_rejects_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'layering').mkdir()
            with self.assertRaisesRegex(AssertionError, 'Zero layers: review scene'):
                structural_validator()('autolayering', root)

    def test_layer_named_file_is_not_a_layer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'layering').mkdir()
            (root / 'layering/layer0').write_text('not a directory')
            with self.assertRaisesRegex(AssertionError, 'Zero layers: review scene'):
                structural_validator()('autolayering', root)


if __name__ == '__main__':
    unittest.main(verbosity=2)
