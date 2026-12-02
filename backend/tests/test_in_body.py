"""The server's in-body gate (backend/services/in_body.py) must call in/out
exactly like the browser's (frontend/src/lib/inBody.ts), whose thresholds were
measured on real footage. Checked by running both on identical pixels."""
import json
import os
import shutil
import subprocess
import tempfile

import numpy as np
import pytest

from backend.services import in_body

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TS = os.path.join(ROOT, "frontend", "src", "lib", "inBody.ts")


def _mucosa(seed):
    rng = np.random.default_rng(seed)
    img = np.empty((96, 96, 3), np.uint8)
    img[..., 0] = rng.integers(150, 230, (96, 96))   # R
    img[..., 1] = rng.integers(40, 90, (96, 96))     # G
    img[..., 2] = rng.integers(30, 80, (96, 96))     # B
    img[:8] = 0                                      # black surround
    return img


def _room(seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, (96, 96, 3), dtype=np.uint8)


def _dark():
    return np.full((96, 96, 3), 20, np.uint8)


SAMPLES = [_mucosa(1), _mucosa(2), _room(3), _room(4), _dark(), np.zeros((96, 96, 3), np.uint8)]


def _js_features(images):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    with tempfile.TemporaryDirectory() as d:
        blobs = []
        for i, img in enumerate(images):
            rgba = np.concatenate([img, np.full((96, 96, 1), 255, np.uint8)], axis=2)
            path = os.path.join(d, f"{i}.bin")
            rgba.tofile(path)
            blobs.append(path)
        script = os.path.join(d, "run.mjs")
        with open(script, "w") as f:
            f.write(
                "import { readFileSync } from 'node:fs';\n"
                f"import {{ featuresFromPixels }} from {json.dumps('file:///' + TS.replace(os.sep, '/'))};\n"
                f"const files = {json.dumps(blobs)};\n"
                "console.log(JSON.stringify(files.map((p) => featuresFromPixels(readFileSync(p)))));\n")
        out = subprocess.run([node, script], capture_output=True, text=True, timeout=60)
        if out.returncode != 0 and "Unknown file extension" in out.stderr:
            pytest.skip("this node cannot run .ts directly")
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)


def test_features_match_the_browser_on_identical_pixels():
    js = _js_features(SAMPLES)
    for img, want in zip(SAMPLES, js):
        got = in_body.features_rgb(img).as_dict()
        for k, v in want.items():
            assert got[k] == pytest.approx(v, abs=1e-4), (k, got, want)


def test_mucosa_scores_inside_and_room_or_dark_scores_outside():
    assert in_body.p_in_body(in_body.features_rgb(_mucosa(1))) > 0.9
    assert in_body.p_in_body(in_body.features_rgb(_room(3))) < 0.1
    assert in_body.p_in_body(in_body.features_rgb(_dark())) == 0.0


def test_gate_needs_two_evaluations_to_leave_once_settled():
    g = in_body.InBodyGate()
    inside = in_body.features_rgb(_mucosa(1))
    outside = in_body.features_rgb(_room(3))
    assert g.update_features(inside) is True        # cold start: face value
    assert g.update_features(outside) is True       # one stray frame: ignored
    assert g.update_features(inside) is True
    assert g.update_features(outside) is True
    assert g.update_features(outside) is False      # two in a row: out
    assert g.update_features(inside) is False
    assert g.update_features(inside) is True        # two in a row: back in


def test_gate_works_on_a_full_bgr_frame():
    big = np.repeat(np.repeat(_mucosa(5)[..., ::-1], 6, axis=0), 6, axis=1)  # 576x576 BGR
    assert in_body.InBodyGate().update(np.ascontiguousarray(big)) is True
