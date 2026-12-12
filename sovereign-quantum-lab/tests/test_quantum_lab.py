import json
import pytest
import numpy as np
from core.data_ingestor import ingest, cohort
from quantum.neuro_q_benchmark import benchmark, kernel
from quantum.ayush_vqe_demo import curve, descriptors


def test_aer():
    g = kernel(cohort(5)[0])
    assert np.allclose(np.diag(g), 1) and np.linalg.eigvalsh(g).min() > -1e-9
    rows = benchmark()
    assert len(rows) == 3 and all(
        0 <= r["accuracy"] <= 1 and 0 <= r["f1"] <= 1 and r["seconds"] >= 0
        for r in rows
    )


def test_hydrogen():
    rows = curve()
    assert len(rows) == 7 and max(r["error_Ha"] for r in rows) < 1e-7
    assert abs(rows[2]["vqe_Ha"] + 1.13728) < 0.0001


def test_chemistry():
    assert descriptors("Oc1ccccc1")["HBD"] == 1
    with pytest.raises(ValueError):
        descriptors("")


def test_csv():
    assert ingest("diameter_um,pallor_ratio\n8,.2\n6,.4")[0]["diameter"] == 7
    with pytest.raises(ValueError):
        ingest("name,fatigue\nx,2")
    with pytest.raises(ValueError):
        ingest("fatigue\nnan")


def test_fhir():
    r = dict(
        resourceType="Observation",
        code={"text": "Research visit"},
        identifier=[{"value": "a" * 64}],
        component=[{"code": {"text": "fatigue"}, "valueString": "4"}],
    )
    assert (
        ingest(json.dumps(dict(resourceType="Bundle", entry=[dict(resource=r)])))[0][
            "fatigue"
        ]
        == 4
    )


def test_dashboard():
    from streamlit.testing.v1 import AppTest

    ui = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not ui.exception
    ui.button[1].click().run()
    assert not ui.exception


def test_folds_and_library():
    from quantum.neuro_q_benchmark import cross_validate
    from quantum.ayush_vqe_demo import catalogue

    rows = cross_validate()
    assert len(rows) == 5 and all(
        0 <= r["accuracy"] <= 1 and 0 <= r["f1"] <= 1 for r in rows
    )
    assert len(catalogue()) == 10 and all(x["MW"] > 100 for x in catalogue())
