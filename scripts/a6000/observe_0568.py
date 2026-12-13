"""ONE observation-only 0568 inference. No native stage execution or recovery.
Run in the existing sourced env.sh; output must be a fresh diagnostic directory.
Native OneFormer remains on CPU (as in gen_autolayering.py), not moved to GPU.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

BATCH = Path('/workspace/outputs/layerpano3d-vvt-batch70-65255216')
REPO = Path('/workspace/LayerPano3D')
SOURCE = Path('/workspace/inputs/layerpano3d-t_137e52b7/generation-output-t_137e52b7/LayerPano3D/photorealistic/index_0568/stage_1_t2p/rgb.png')
RGB_SHA = 'cc3badc9a1eacf0ab72af898de79fbf16688fe6e63b91fda474f3b6f71757f4a'
MODEL = 'shi-labs/oneformer_coco_swin_large'
REVISION = '3a263017ca5c75adbea145f25f81b118243d4394'
PARTIAL = BATCH / 'LayerPano3D/photorealistic/index_0568/.stage_3_autolayering.partial-6ead0b8eef5d480a93450473fa18ae22'


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def background_labels(native):
    tree = ast.parse(native)
    branch = next(n for n in tree.body if isinstance(n, ast.If) and ast.unparse(n.test) == "scene_type == 'indoor'")
    outdoor = branch.orelse[0]
    assert ast.unparse(outdoor.test) == "scene_type == 'outdoor'"
    return ast.literal_eval(outdoor.body[0].value)


def summarize(segmentation, segments, labels, background):
    # numpy API deliberately kept independent of torch for CPU fixture tests.
    import numpy as np
    ids, counts = np.unique(segmentation, return_counts=True)
    counts = {int(k): int(v) for k, v in zip(ids, counts)}
    rows = [dict(s, label=labels[int(s['label_id'])], pixels=counts.get(int(s['id']), 0), filtered=int(s['label_id']) in background) for s in segments]
    known = {int(s['id']) for s in segments}
    assigned = sum(v for k, v in counts.items() if k in known)
    return dict(segments=rows, segmentation_id_counts=counts, assigned_pixels=assigned,
                unassigned_pixels=int(segmentation.size)-assigned,
                filtered_ids=[s['id'] for s in rows if s['filtered']],
                retained_ids=[s['id'] for s in rows if not s['filtered']])


def main(out):
    import fcntl
    assert out.parent == Path('/workspace/outputs/layerpano3d-diagnostics-t_07c283e2')
    assert out.is_dir() and not (out/'started.json').exists(), 'one-shot namespace already used'
    assert os.environ.get('HF_HOME') == '/workspace/layerpano3d-a6000/hf'
    assert os.environ.get('HF_HUB_OFFLINE') == '1' and os.environ.get('TRANSFORMERS_OFFLINE') == '1'
    with (BATCH/'.batch.lock').open('r') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = json.loads((BATCH/'state.json').read_text())
        assert state['status'] == 'failed' and state['index'] == 568
        assert not (Path('/proc') / str(state['pid'])).exists(), 'original driver still present'
        gpu = subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid', '--format=csv,noheader'], text=True)
        assert not gpu.strip(), 'GPU compute process present'
        writers = []
        for p in Path('/proc').glob('[0-9]*/cmdline'):
            try:
                args = p.read_bytes().split(b'\0')
                names = [Path(x.decode()).name for x in args[:3] if x]
                if any(n in ('native_compact.py','native_batch.py','gen_autolayering.py','gen_panodepth.py','gen_layerdata.py','run_layers_pasd.py','gen_traindata.py','run_layerpano.py') for n in names):
                    writers.append(int(p.parent.name))
            except (OSError, UnicodeError):
                continue
        assert not writers, writers
        assert sha(SOURCE) == RGB_SHA
        # Entire failed partial + prior receipt/control files hashed, never written.
        scene = PARTIAL.parent
        before = {str(p): sha(p) for p in scene.rglob('*') if p.is_file()}
        native = (REPO/'gen_autolayering.py').read_text()
        background = background_labels(native)
        cache = Path(os.environ['HF_HOME'])/'hub/models--shi-labs--oneformer_coco_swin_large'
        assert (cache/'refs/main').read_text().strip() == REVISION
        snapshot = cache/'snapshots'/REVISION
        checkpoint = {p.name: dict(bytes=p.stat().st_size, sha256=sha(p)) for p in snapshot.iterdir() if p.is_file()}
        started = dict(pid=os.getpid(), argv=sys.argv, utc=time.time(), native_sha=sha(REPO/'gen_autolayering.py'), code_sha=sha(__file__), rgb_sha=sha(SOURCE), revision=REVISION, checkpoint=checkpoint, historical_hashes=before, batch_state=state, writer_pids=writers, gpu_pids=gpu, batch_lock='held throughout diagnostic', device='cpu/native')
        (out/'started.json').write_text(json.dumps(started, indent=2))
        import torch
        import transformers
        import numpy as np
        from PIL import Image
        from transformers import AutoProcessor, AutoModelForUniversalSegmentation
        # Only additional load arguments force offline local cache; no model/config override.
        processor = AutoProcessor.from_pretrained(MODEL, local_files_only=True)
        image = Image.open(SOURCE).convert('RGB')
        inputs = processor(images=image, task_inputs=['panoptic'], return_tensors='pt')
        processor.tokenizer.batch_decode(inputs.task_inputs)
        model = AutoModelForUniversalSegmentation.from_pretrained(MODEL, local_files_only=True)
        (out/'model-config.json').write_text(model.config.to_json_string())
        processor.save_pretrained(out/'resolved-processor')
        with torch.no_grad():
            outputs = model(**inputs)
        result = processor.post_process_panoptic_segmentation(outputs, target_sizes=[image.size[::-1]])[0]
        segmentation = result['segmentation'].detach().cpu().numpy()
        summary = summarize(segmentation, result['segments_info'], model.config.id2label, background)
        tensors = {}
        for name in ['class_queries_logits', 'masks_queries_logits']:
            tensor = getattr(outputs, name)
            tensors[name] = dict(shape=list(tensor.shape), finite=bool(torch.isfinite(tensor).all()), min=float(tensor.min()), max=float(tensor.max()))
        scores, labels = outputs.class_queries_logits.softmax(-1).max(-1)
        raw = [dict(query=i, label_id=int(label), label=model.config.id2label.get(int(label), 'null/no-object'), score=float(score)) for i,(score,label) in enumerate(zip(scores[0],labels[0]))]
        # Small deterministic mask preview, not a replacement input or generated layer.
        colors = np.stack([(segmentation*67)%256,(segmentation*131)%256,(segmentation*197)%256], axis=-1).astype('uint8')
        preview = Image.fromarray(colors); preview.thumbnail((512,256), Image.Resampling.NEAREST); preview.save(out/'mask-preview.png')
        after = {str(p): sha(p) for p in scene.rglob('*') if p.is_file()}
        assert before == after, 'historical scene changed'
        report = dict(summary, raw_queries=raw, tensor_stats=tensors, input_shapes={k:list(v.shape) for k,v in inputs.items()}, target_size=list(image.size[::-1]), background_labels=background, model_training=model.training, device=str(next(model.parameters()).device), torch=torch.__version__, transformers=transformers.__version__, resolved_config_sha=sha(out/'model-config.json'), historical_unchanged=True, completed_utc=time.time(), limitation='Fresh observation; original historical predictions were not persisted and cannot be recovered.')
        (out/'result.json').write_text(json.dumps(report, indent=2))
        print(json.dumps(report), flush=True)


def supervise(out):
    """Dedicated diagnostic owner, bounded child; never restarts or retries."""
    argv = ['/bin/bash', '-lc', 'source /workspace/layerpano3d-a6000/env.sh; export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1; exec /workspace/layerpano3d-a6000/venv/bin/python ' + str(Path(__file__).resolve()) + ' ' + str(out)]
    with (out/'stdout.log').open('x') as log:
        child = subprocess.Popen(argv, cwd=REPO, stdout=log, stderr=subprocess.STDOUT)
        (out/'job.json').write_text(json.dumps(dict(supervisor_pid=os.getpid(), pid=child.pid, argv=argv, started_utc=time.time()), indent=2))
        timed_out = False
        try:
            code = child.wait(timeout=600)
        except subprocess.TimeoutExpired:
            timed_out = True
            child.kill()  # dedicated observation only, never a campaign process
            code = child.wait()
        (out/'exit.json').write_text(json.dumps(dict(exit=code, timeout=timed_out, pid=child.pid, utc=time.time()), indent=2))


if __name__ == '__main__':
    if sys.argv[1] == '--supervise':
        supervise(Path(sys.argv[2]))
    else:
        main(Path(sys.argv[1]))
