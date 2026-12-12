import itertools
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from backend import database as d
from backend import triage_agent as t
from backend.api import app
from evals.run_evals import evaluate


@pytest.fixture
def db(tmp_path):
    with closing(d.connect(tmp_path / "clinic")) as conn:
        yield conn


def args():
    slot = (d.now() + timedelta(days=2)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    return ["Demo", "9000000000", date(2000, 1, 1), d.DOCTORS[0], slot, "request"]


def test_household(db):
    a = args()
    d.book(db, *a)
    a[0], a[1], a[3], a[5] = "Other", "+91 90000 00000", d.DOCTORS[1], "two"
    d.book(db, *a)
    assert db.execute("select count(*) from households").fetchone()[0] == 1
    assert db.execute("select count(*) from patients").fetchone()[0] == 2


def test_rollback(db):
    a = args()
    d.book(db, *a)
    a[4] = a[4].astimezone(UTC)
    assert d.book(db, *a) == 1
    a[1], a[5] = "8111111111", "other"
    with pytest.raises(ValueError, match="taken"):
        d.book(db, *a)
    assert db.execute("select count(*) from households").fetchone()[0] == 1


@pytest.mark.parametrize("same", [True, False])
def test_race(tmp_path, same):
    path = tmp_path / "race"
    d.connect(path).close()

    def attempt(i):
        with closing(d.connect(path)) as conn:
            a = args()
            if not same:
                a[-1] = str(i)
            try:
                return d.book(conn, *a)
            except ValueError as e:
                assert "taken" in str(e)
                return None

    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(attempt, range(8))).count(1) == (8 if same else 1)


def test_claims(db):
    for n in (45, 46):
        d.claim(db, str(n), "TPA", 100, d.now().date() - timedelta(days=n))
    assert [r["ref"] for r in d.pending(db) if r["days"] > 45] == ["46"]
    d.close_item(db, "claim", "46")
    assert len(d.pending(db)) == 1


@pytest.mark.parametrize(
    "message",
    [
        "can't breathe",
        "breathing is shallow",
        "my face is drooping",
        "acute dyspnoea",
        "can't lift my arm",
        "book me for chest-pressure",
        "severe blood loss",
        "weak cough",
        "respiratory muscle fatigue",
        "శ్వాస కష్టం",
        "మాట తడబడుతోంది",
        "sudden slurred speech",
    ],
)
def test_red_first(message, monkeypatch):
    monkeypatch.setattr(t, "model_vote", lambda *_: pytest.fail("model reached"))
    assert t.route(message, "openai") == "urgent"


@pytest.mark.parametrize("provider", ["openai", "gemini", "ollama"])
def test_adapter(monkeypatch, provider):
    monkeypatch.setenv("AI_KEY", "fake")

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [{"message": {"content": "urgent"}}],
                "candidates": [{"content": {"parts": [{"text": "urgent"}]}}],
                "response": "urgent",
            }

    monkeypatch.setattr(t.requests, "post", lambda *a, **kw: Response())
    assert t.route("book", provider) == "urgent"

    def timeout(*a, **kw):
        raise t.requests.Timeout

    monkeypatch.setattr(t.requests, "post", timeout)
    assert t.route("book", provider) == "booking"


def test_no_guess(monkeypatch):
    for vote in ("booking", "Try a drug", ""):
        monkeypatch.setattr(t, "model_vote", lambda *_, vote=vote: vote)
        assert t.route("What is my diagnosis?", "gemini") == "callback"


def test_endpoint(db, tmp_path, monkeypatch):
    d.book(db, *args())
    monkeypatch.setenv("CLINIC_DB", str(tmp_path / "clinic"))
    monkeypatch.setenv("CLINIC_TOKEN", "k" * 32)
    client = TestClient(app)
    url = "/fhir/Appointment/"
    assert client.get(url + "1").status_code == 401
    client.headers["Authorization"] = "Bearer " + "k" * 32
    assert client.get(url + "99").status_code == 404
    r = client.get(url + "1")
    assert r.headers["content-type"] == "application/fhir+json"
    p, a = [entry["resource"] for entry in r.json()["entry"]]
    assert p["resourceType"] == "Patient" and a["resourceType"] == "Appointment"
    assert a["participant"][0]["actor"]["reference"] == "Patient/" + p["id"]
    assert "request" not in r.text


def test_eval():
    cases, _ = evaluate()
    assert len(cases) == 30 and all(r[-1] for r in cases)


def test_ui(monkeypatch):
    monkeypatch.delenv("CLINIC_TOKEN", raising=False)
    ui = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10).run()
    assert not ui.exception and len(ui.tabs) == 4

    def click(label):
        next(b for b in ui.button if b.label == label).click().run()
        assert not ui.exception

    click("Emergency")
    assert any("112" in r.value for r in ui.error)
    click("Book visit")
    ui.text_input[0].input("9000000000")
    next(w for w in ui.text_input if w.label == "Patient name").input("Demo")
    ui.date_input[0].set_value(date(2000, 1, 1))
    click("Confirm appointment")
    assert any("Booked" in r.value for r in ui.success)
    assert (
        len(ui.get("download_button")) == 4
    )  # Three sample visits and the new booking


def test_locked(monkeypatch, tmp_path):
    monkeypatch.setenv("CLINIC_TOKEN", "a" * 32)
    monkeypatch.setenv("CLINIC_DB", str(tmp_path / "staff"))
    ui = AppTest.from_file(str(Path("app.py").resolve())).run()
    assert not ui.exception and not ui.metric
    assert len(ui.info) == 2


def test_workflow():
    workflow = json.loads(
        Path("automations/n8n_clinic_intake_workflow.json").read_text()
    )
    steps = workflow["nodes"]
    assert [n["type"].split(".")[-1] for n in steps] == [
        "webhook",
        "removeDuplicates",
        "googleSheets",
        "emailSend",
    ]
    assert steps[0]["parameters"]["authentication"] == "headerAuth"
    assert steps[1]["parameters"]["operation"] == "removeItemsSeenInPreviousExecutions"
    for a, b in itertools.pairwise(steps):
        assert workflow["connections"][a["name"]]["main"][0][0]["node"] == b["name"]


def test_unfinished_booking(db):
    a = args()
    d.inquiry(db, "booking", a[1], "Book please", a[-1])
    d.inquiry(db, "urgent", a[1], "Chest pain", "different")
    d.book(db, *a)
    assert [
        r["kind"] for r in db.execute("SELECT kind FROM inquiries WHERE done=0")
    ] == ["urgent"]


def test_demo_filters(monkeypatch):
    monkeypatch.delenv("CLINIC_TOKEN", raising=False)
    ui = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=15).run()
    assert len(ui.get("download_button")) == 3
    next(w for w in ui.selectbox if w.label == "Filter provider").set_value(
        "Dental"
    ).run()
    assert len(ui.get("download_button")) == 1
    next(w for w in ui.text_input if w.label == "Search visits").input("no match").run()
    assert not ui.get("download_button")
    next(w for w in ui.selectbox if w.label == "Age filter").set_value(
        "Over 45 days"
    ).run()
    actions = [w for w in ui.button if w.label == "Mark settled"]
    assert len(actions) == 1
    actions[0].click().run()
    assert not ui.exception and not [w for w in ui.button if w.label == "Mark settled"]
