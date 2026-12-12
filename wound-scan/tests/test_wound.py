from core import fixture, measure, pdf, observation
from uuid import uuid4
import pytest, numpy as np


def test_trend():
    a, b, c = [measure(fixture(day), 10, 100) for day in (1, 7, 14)]
    assert a[0] > b[0] > c[0] and sum(a[1]) == pytest.approx(100, abs=0.01)
    assert a[0] * 4 == pytest.approx(measure(fixture(1), 20, 100)[0])
    assert pdf(["test"], a[2], True).startswith(b"%PDF")
    assert (
        observation(f"{uuid4()}/{uuid4()}", "2026-01-01", *a[:2], True)[
            "valueQuantity"
        ]["code"]
        == "mm2"
    )


def test_rejection():
    with pytest.raises(ValueError):
        measure(np.zeros_like(fixture(1)), 10, 100)
    with pytest.raises(ValueError):
        measure(fixture(1), 10, 0)


def test_ui():
    from streamlit.testing.v1 import AppTest

    ui = AppTest.from_file("../app.py").run(timeout=20)
    assert not ui.exception and ui.metric
