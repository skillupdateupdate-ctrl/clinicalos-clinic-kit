import itertools
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from backend import auth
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
    entries = r.json()["entry"]
    p, a = entries[0]["resource"], entries[-1]["resource"]
    assert p["resourceType"] == "Patient" and a["resourceType"] == "Appointment"
    assert a["participant"][0]["actor"]["reference"] == entries[0]["fullUrl"]
    assert "request" not in r.text


def test_eval():
    cases, _ = evaluate()
    assert len(cases) == 30 and all(r[-1] for r in cases)


def test_ui(monkeypatch):
    monkeypatch.setenv("CLINICALOS_DEMO_MODE", "true")
    monkeypatch.delenv("CLINIC_TOKEN", raising=False)
    ui = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=10).run()
    assert not ui.exception and not ui.tabs

    def click(label):
        next(b for b in ui.button if b.label == label).click().run()
        assert not ui.exception

    click("Emergency")
    assert any("112" in r.value for r in ui.error)
    click("Book visit")
    ui.text_input[0].input("9000000000")
    next(w for w in ui.text_input if w.label.startswith("Patient name")).input("Demo")
    ui.date_input[0].set_value(date(2000, 1, 1))
    click("Confirm appointment · ఖరారు చేయండి")
    assert any("Booked" in r.value for r in ui.success)
    unlock(ui)
    assert (
        len([x for x in ui.get("download_button") if x.label == "↓ FHIR R4"]) == 4
    )  # Three sample visits and the new booking


def test_locked(monkeypatch, tmp_path):
    monkeypatch.setenv("CLINIC_TOKEN", "a" * 32)
    monkeypatch.setenv("CLINIC_DB", str(tmp_path / "staff"))
    ui = AppTest.from_file(str(Path("app.py").resolve())).run()
    assert not ui.exception and not ui.metric
    assert ui.error and not ui.tabs
    monkeypatch.setenv("CLINICALOS_ADMIN_PASSWORD", "a-local-test-password")
    ui.query_params["view"] = "intake"
    ui.run()
    assert (
        not ui.tabs
        and not ui.exception
        and not any(b.label == "Staff sign-in" for b in ui.button)
    )
    ui.query_params["view"] = "staff"
    ui.run()
    ui.text_input[0].input("admin")
    ui.text_input[1].input("1234")
    ui.button[0].click().run()
    assert ui.error and not ui.tabs
    unlock(ui, "a-local-test-password")
    next(b for b in ui.button if b.label == "Lock desk").click().run()
    assert not ui.tabs and not ui.exception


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
    monkeypatch.setenv("CLINICALOS_DEMO_MODE", "true")
    monkeypatch.delenv("CLINIC_TOKEN", raising=False)
    ui = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=15).run()
    unlock(ui)
    assert len([x for x in ui.get("download_button") if x.label == "↓ FHIR R4"]) == 3
    next(w for w in ui.selectbox if w.label == "Filter provider").set_value(
        "Dental"
    ).run()
    assert len([x for x in ui.get("download_button") if x.label == "↓ FHIR R4"]) == 1
    next(w for w in ui.text_input if w.label == "Search visits").input("no match").run()
    assert not [x for x in ui.get("download_button") if x.label == "↓ FHIR R4"]
    next(w for w in ui.selectbox if w.label == "Age filter").set_value(
        "Over 45 days"
    ).run()
    actions = [w for w in ui.button if w.label == "Mark settled"]
    assert len(actions) == 1
    actions[0].click().run()
    assert not ui.exception and not [w for w in ui.button if w.label == "Mark settled"]


def unlock(ui, password=auth.DEMO, role="admin"):
    ui.query_params["view"] = "staff"
    ui.run()
    assert not ui.tabs and not ui.exception
    ui.text_input[0].input(role)
    ui.text_input[1].input(password)
    ui.button[0].click().run()
    assert not ui.exception and tuple(t.label for t in ui.tabs) == auth.ROLES[role]


def test_storage(tmp_path, monkeypatch):
    import sqlite3

    path = str(tmp_path / "upgrade")
    with closing(sqlite3.connect(path)) as c:
        c.executescript(d.SCHEMA)
        c.execute("INSERT INTO households VALUES(1,'+919000000000')")
        c.commit()
    monkeypatch.setenv("CLINIC_DB", path)
    with closing(d.configured()) as c:
        assert d.book(c, *args()) == 1
        d.set_abha(c, 1, "01234567890123")
    with closing(d.configured()) as c:
        assert c.execute(d.QUEUE).fetchone()["abha_number"] == "01234567890123"
        assert c.execute("select count(*) from households").fetchone()[0] == 1
    monkeypatch.setenv("CLINIC_ID", "other")
    with pytest.raises(RuntimeError):
        d.configured()
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://test.turso.io")
    with pytest.raises(ValueError):
        d.configured()


def test_libsql(tmp_path, monkeypatch):
    import libsql

    connect = libsql.connect
    monkeypatch.setenv("TURSO_DATABASE_URL", "libsql://test.turso.io")
    monkeypatch.setenv("TURSO_AUTH_TOKEN", "dummy")

    def local(url, auth_token, isolation_level):
        assert url == "libsql://test.turso.io" and auth_token == "dummy"
        return connect(str(tmp_path / "db"), isolation_level=isolation_level)

    monkeypatch.setattr(libsql, "connect", local)
    with closing(d.configured()) as c:
        d.book(c, *args())
        d.set_abha(c, 1, "12345678901234")
    with closing(d.configured()) as c:
        assert d.book(c, *args()) == 1
        assert "12345678901234" in json.dumps(d.bundle(c, 1))


def test_access(db):
    from urllib.parse import unquote

    from backend.access import intake_url, whatsapp

    auth.add(db, "tester", auth.DEMO, "admin")

    for i in range(5):
        assert not auth.login(db, "tester", "wrong", 100)
    assert not auth.login(db, "tester", auth.DEMO, 101)
    assert auth.login(db, "tester", auth.DEMO, 401)
    assert (
        intake_url("https://clinic.example/app?view=staff&token=bad#foo")
        == "https://clinic.example/app?view=intake"
    )
    d.book(db, *args())
    row = db.execute(d.QUEUE).fetchone()
    assert whatsapp(row).startswith("https://wa.me/919000000000?text=")
    assert "మీ" in unquote(whatsapp(row, True))
    assert "9000000000" not in whatsapp(row, demo=True)


def test_abha_and_report(db, monkeypatch):
    import sqlite3

    from backend import fhir
    from evals.run_evals import sample

    d.book(db, *args())
    a = args()
    a[0], a[3], a[-1] = "Another", d.DOCTORS[1], "second"
    d.book(db, *a)
    for value in ("", "0" * 13, "1" * 15, "x" * 14, "౧" * 14):
        with pytest.raises(ValueError):
            d.set_abha(db, 1, value)
    d.set_abha(db, 1, "12345678901234")
    with pytest.raises(ValueError):
        d.set_abha(db, 2, "12345678901234")
    raw = sample(db)
    for invalid in (
        "{}",
        raw.replace('"um"', '"mm"'),
        raw.replace("preliminary", "final"),
        "x" * 65537,
    ):
        with pytest.raises(ValueError):
            fhir.import_report(db, 1, invalid, demo=True)
    with pytest.raises(ValueError):
        fhir.import_report(db, 2, raw, demo=True)
    with pytest.raises(ValueError):
        fhir.import_report(db, 1, raw)
    assert (
        fhir.import_report(db, 1, raw, demo=True)
        == fhir.import_report(db, 1, raw, demo=True)
        == 1
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE diagnostic_reports SET patient_id=2")
    for base in ("", "https://clinic.example/fhir"):
        monkeypatch.setenv("CLINIC_FHIR_BASE_URL", base)
        entries = d.bundle(db, 1)["entry"]
        urls = {e["fullUrl"] for e in entries}
        assert len(urls) == len(entries) and all(
            x.startswith(base or "urn:uuid:") for x in urls
        )
        r = entries[-1]["resource"]
        assert r["resourceType"] == "DiagnosticReport" and all(
            ref["reference"] in urls for ref in r["result"]
        )
        assert r["subject"]["reference"] == entries[0]["fullUrl"]
        assert "https://healthid.abdm.gov.in" in json.dumps(entries[0])
        assert "DiagnosticReport" not in json.dumps(d.bundle(db, 2))


@pytest.mark.parametrize("role", ["lab_tech", "reception", "doctor"])
def test_roles(role, monkeypatch):
    monkeypatch.setenv("CLINICALOS_DEMO_MODE", "true")
    ui = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=20)
    unlock(ui, role=role)
    if role != "doctor":
        assert not ui.get("download_button")
    if role == "reception":
        assert not ui.get("file_uploader")


def test_security(db, monkeypatch):
    from backend import backup, research_export
    import sqlite3

    monkeypatch.delenv("CLINICALOS_DEMO_MODE", raising=False)
    with pytest.raises(ValueError):
        auth.bootstrap(db, True)
    assert auth.encode(auth.DEMO) != auth.encode(auth.DEMO)
    auth.add(db, "demo", auth.DEMO, "lab_tech")
    user = auth.login(db, "demo", auth.DEMO)
    assert auth.authorize(db, user, "Lab Reports") == "lab_tech"
    with pytest.raises(PermissionError):
        backup.encrypt(db, user, "recovery-password")
    with pytest.raises(PermissionError):
        research_export.build(db, user, "k" * 32)
    with pytest.raises(PermissionError):
        auth.authorize(db, user | dict(until=0))
    db.execute("UPDATE staff_accounts SET active=0")
    with pytest.raises(PermissionError):
        auth.authorize(db, user)
    for action in (
        "DELETE FROM audit_logs",
        "UPDATE audit_logs SET role='admin'",
        "INSERT OR REPLACE INTO audit_logs(id,event,record_id) VALUES(1,'x','y')",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(action)


def test_roundtrip(db, tmp_path):
    from backend import backup, fhir, research_export
    from evals.run_evals import sample
    import sqlite3

    auth.add(db, "operator", auth.DEMO, "admin")
    ticket = auth.login(db, "operator", auth.DEMO)
    args1 = args()
    args1[0] = "FictionalSurname"
    d.book(db, *args1)
    d.set_abha(db, 1, "12345678901234")
    args1[4] += timedelta(days=1)
    args1[-1] = "request2"
    d.book(db, *args1)
    fhir.ingest(db, 1, sample(db), demo=True)
    pid, vid = fhir.link_code(
        fhir.namespace(db), db.execute(d.QUEUE + " WHERE a.id=1").fetchone()
    ).split("/")
    obj = json.loads(Path("evals/alert.json").read_text())
    for e in obj["entry"]:
        e["resource"]["extension"][0]["valueString"] = vid
        e["resource"]["subject"]["identifier"]["value"] = "urn:uuid:" + pid
    raw = json.dumps(obj)
    with pytest.raises(ValueError):
        fhir.ingest(db, 2, raw, demo=True)
    assert (
        fhir.ingest(db, 1, raw, demo=True)
        == fhir.ingest(db, 1, raw, demo=True)
        == ("Alert", 1)
    )
    assert db.execute("SELECT priority FROM neuro_events").fetchone()[0] == 2
    fhir.acknowledge(db, ticket, 1)
    assert db.execute("SELECT ack_by FROM neuro_events").fetchone()[0] == "operator"
    for e in obj["entry"][:2]:
        fhir.ingest(db, 1, json.dumps(e["resource"]), demo=True)
    csvtext, js = research_export.build(db, ticket, "k" * 32)
    assert csvtext.splitlines()[1][:64] == csvtext.splitlines()[2][:64]
    assert csvtext != research_export.build(db, ticket, "z" * 32)[0]
    for bad in [
        "fictionalsurname",
        "9000000000",
        "2000-01-01",
        "12345678901234",
        "operator",
        pid,
        vid,
    ]:
        assert bad not in (csvtext + js).lower()
    phrase = "a-separate-long-key"
    raw = backup.encrypt(db, ticket, phrase)
    assert b"fictionalsurname" not in raw
    for bad, pw in [(raw, "wrong-password-here"), (raw[:-5], phrase)]:
        with pytest.raises(ValueError):
            backup.verify(db, ticket, bad, pw)
    restored = backup.verify(db, ticket, raw, phrase)
    p = tmp_path / "restored"
    p.write_bytes(restored)
    with closing(sqlite3.connect(p)) as copy:
        assert copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert copy.execute("SELECT count(*) FROM appointments").fetchone()[0] == 2
        assert (
            copy.execute("SELECT ack_by FROM neuro_events").fetchone()[0] == "operator"
        )
        assert (
            copy.execute(
                "SELECT actor FROM audit_logs WHERE event='lab_import'"
            ).fetchone()[0]
            == "operator"
        )
