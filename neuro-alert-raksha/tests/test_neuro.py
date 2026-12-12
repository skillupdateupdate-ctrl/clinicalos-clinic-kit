import pytest
from core.sample_generator import CASES, pair
from core.ocular_morphometry import compare, measure, decode
from core.nocturnal_risk import evaluate
from core.fhir_handoff import bundle
from evals.run_neuro_eval import run
from streamlit.testing.v1 import AppTest
from uuid import uuid4
import numpy as np


@pytest.mark.parametrize("i", range(3))
def test_geometry(i):
    a, b, delta = compare(*pair(CASES[i]))
    assert 0.3 < a["mrd"][0] < 0.4 and b["overlay"].shape == (220, 680, 3)
    assert (max(delta) == 0, b["asymmetry"] > 0.1, min(delta) > 0.15)[i]


def test_reject():
    with pytest.raises(ValueError):
        measure(np.zeros((200, 600, 3), np.uint8))
    with pytest.raises(OSError):
        decode(b"bad")


def test_rules():
    assert run()[0] == 15
    assert evaluate(1, True, "Usual", None, None)["tier"] == 2
    assert evaluate(0, False, "Usual", None, None)["tier"] == 1


def test_fhir():
    data = bundle(f"{uuid4()}/{uuid4()}", dict(tier=2, fatigue=9))
    assert data["entry"][0]["resource"]["status"] == "active"
    assert len(data["entry"]) == 3


def test_ui():
    ui = AppTest.from_file("../app.py", default_timeout=20).run()
    assert len(ui.tabs) == 4 and not ui.exception
    ui.checkbox[0].check().run()
    assert ui.error and not ui.exception
