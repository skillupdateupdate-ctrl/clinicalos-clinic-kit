from io import BytesIO
from math import pi
from pathlib import Path

import cv2
import numpy as np
import pytest
from core.images import decode
from core.morphometry import analyze, size_flag
from core.report_generator import DISCLAIMER, make_pdf
from core.sample_generator import CLASSES, SCALE, generate
from evals.run_morphometry_eval import benchmark
from PIL import Image
from streamlit.testing.v1 import AppTest


@pytest.mark.parametrize(
    "index,expected,d",
    [
        (0, "Normocytic", 7.55),
        (1, "Microcytic Hypochromic", 5.3),
        (2, "Macrocytic", 10.45),
    ],
)
def test_demo(index, expected, d):
    rgb, n = generate(CLASSES[index])
    snapshot = rgb.copy()
    result = analyze(rgb, SCALE)
    assert result.flag == expected
    assert abs(len(result.cells) - n) <= 1
    assert result.medians["diameter_um"] == pytest.approx(d, rel=0.07)
    assert np.array_equal(rgb, snapshot)
    assert rgb.shape == result.overlay.shape and np.any(result.overlay != rgb)
    for c in result.cells:
        assert 0 < c["circularity"] <= 1 and 0 <= c["pallor_ratio"] <= 1
        assert c["diameter_um"] == pytest.approx(2 * (c["area_px"] / pi) ** 0.5 * SCALE)
        assert c["hypochromic"] == (c["pallor_ratio"] > 0.5)


def test_touching_pair_and_border():
    rgb = np.full((180, 220, 3), 245, np.uint8)
    for cx in (0, 90, 143):
        cv2.circle(rgb, (cx, 90), 28, (201, 125, 150), -1)
        cv2.circle(rgb, (cx, 90), 10, (232, 212, 215), -1)
    r = analyze(rgb, 0.14)
    assert len(r.cells) == 2
    assert r.flag == "Insufficient cells"
    assert sorted(c["x_px"] for c in r.cells) == pytest.approx([90, 143], abs=2)


@pytest.mark.parametrize(
    "v,label",
    [(5.99, "Microcytic"), (6, "Normocytic"), (9, "Normocytic"), (9.01, "Macrocytic")],
)
def test_cutoffs(v, label):
    assert size_flag(v) == label


@pytest.mark.parametrize("bad", [0, -1, 1.1, float("inf"), float("nan")])
def test_invalid_scale(bad):
    with pytest.raises(ValueError):
        analyze(np.zeros((100, 100, 3), np.uint8), bad)


def test_calibration():
    rgb, _ = generate()
    a, b = analyze(rgb, 0.14), analyze(rgb, 0.20)
    assert b.medians["diameter_um"] == pytest.approx(
        a.medians["diameter_um"] * 0.20 / 0.14
    )
    assert b.medians["circularity"] == a.medians["circularity"]
    assert b.flag == "Macrocytic"


@pytest.mark.parametrize("level", [0, 128, 255])
def test_blank(level):
    r = analyze(np.full((128, 128, 3), level, np.uint8), 0.14)
    assert not r.cells and not r.medians and r.flag == "Insufficient cells"
    assert make_pdf(r, False).startswith(b"%PDF")


def test_pdf():
    r = analyze(generate()[0], SCALE)
    pdf = make_pdf(r)
    assert pdf.startswith(b"%PDF-") and b"/Subtype /Image" in pdf and b"%%EOF" in pdf
    assert (
        DISCLAIMER
        == "Research & Screening Support Only — Requires Pathologist Verification"
    )


def test_resize():
    data = BytesIO()
    Image.new("L", (3600, 1200)).save(data, format="JPEG")
    rgb, factor = decode(data.getvalue())
    assert rgb.shape == (600, 1800, 3) and factor == 2


@pytest.mark.parametrize("raw", [b"bad image", b"x" * (12 * 1024 * 1024 + 1)])
def test_invalid_input(raw):
    with pytest.raises(ValueError):
        decode(raw)


def test_benchmark():
    report, hits, accuracy = benchmark()
    assert hits == 15 and accuracy == 1
    assert "Exact counts in 15/15" in report


def test_streamlit():
    ui = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=20).run()
    assert not ui.exception and len(ui.tabs) == 2
    next(b for b in ui.button if b.label == "Macrocytic").click().run()
    assert not ui.exception and any("Macrocytic" in m.value for m in ui.markdown)
    assert len(ui.get("download_button")) == 2
    ui.radio[0].set_value("Gallery").run()
    assert not ui.exception and len(ui.get("file_uploader")) == 1
    ui.radio[0].set_value("Camera").run()
    assert not ui.exception and len(ui.get("camera_input")) == 1


def test_inspector_and_benchmark():
    ui = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=30).run()
    next(w for w in ui.selectbox if w.label == "Candidate ID").set_value(2).run()
    assert any("Cell 2" in w.value for w in ui.markdown)
    next(b for b in ui.button if b.label == "Run 15-field benchmark").click().run()
    assert not ui.exception and len(ui.get("download_button")) == 3
    assert any("15/15" in w.value for w in ui.markdown)


def test_exchange():
    import json
    from uuid import uuid4

    from core.exchange import diagnostic

    result = analyze(generate(CLASSES[0])[0], SCALE)
    code = str(uuid4()) + "/" + str(uuid4())
    with pytest.raises(ValueError):
        diagnostic(result, "wrong", True, b"pdf")
    a = diagnostic(result, code, True, b"pdf")
    assert a["resourceType"] == "DiagnosticReport" and a["status"] == "preliminary"
    assert a["subject"]["identifier"]["value"] == "urn:uuid:" + code.split("/")[0]
    assert len(a["contained"]) == len(a["result"]) == 5
    assert a["id"] == diagnostic(result, code, True, b"pdf")["id"]
    assert "pbs-demo" in json.dumps(a) and "image/" not in json.dumps(a)
