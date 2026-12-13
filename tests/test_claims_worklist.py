import csv
from datetime import date, timedelta
from io import StringIO
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from backend import auth, claims
from backend import database as data


@pytest.fixture
def db():
    conn = data.connect(":memory:")
    try:
        for ref, days, amount in (
            ("AA-1", 45, 800),
            ("AA-2", 46, 400),
            ("BB", 21, 950),
        ):
            data.claim(
                conn, ref, "TPA", amount, data.now().date() - timedelta(days=days)
            )
        yield conn
    finally:
        conn.close()


def test_worklist(db):
    rows = data.pending(db)
    for age, expected in zip(claims.AGES, [2, 1, 1, 1], strict=True):
        selected = claims.worklist(rows, "TPA", age, " aa-", claims.ORDERS[0])
        assert len(selected) == expected
    assert (
        claims.worklist(rows, "TPA", claims.AGES[2], "", claims.ORDERS[0])[0]["ref"]
        == "AA-1"
    )
    assert (
        claims.worklist(rows, "All payers", claims.AGES[0], "", claims.ORDERS[1])[0][
            "ref"
        ]
        == "BB"
    )
    assert not claims.worklist(rows, "Ayushman", claims.AGES[0], "", claims.ORDERS[2])


def test_handover(db):
    data.claim(db, "PRIVATE", "Ayushman", 500, data.now().date())
    summary = claims.payer_summary(data.pending(db))
    report = claims.handover_csv(summary, date(2026, 1, 1)).decode("utf-8-sig")
    assert "PRIVATE" not in report and "AA-" not in report
    rows = list(csv.DictReader(StringIO(report)))
    assert len(rows) == 2
    assert rows[0] == {
        "As of IST": "2026-01-01",
        "Payer": "TPA",
        "Open": "3",
        "INR": "2150",
        "Day 45": "1",
        "Overdue": "1",
        "Overdue INR": "400",
    }
    assert rows[1]["INR"] == "500"
    assert claims.payer_summary([]) == []


def test_settlement_checks_access_and_records_once(db):
    for role in ("reception", "doctor"):
        auth.add(db, role, auth.DEMO, role)
    ticket = auth.login(db, "doctor", auth.DEMO)
    for denied in [auth.login(db, "reception", auth.DEMO), ticket | {"until": 0}]:
        with pytest.raises(PermissionError):
            data.settle_claim(db, denied, "AA-2", 400)
    assert not data.settle_claim(db, ticket, "AA-2", 401)
    assert data.settle_claim(db, ticket, "AA-2", 400)
    assert not data.settle_claim(db, ticket, "AA-2", 400)
    assert len(data.pending(db)) == 2
    events = db.execute(
        "SELECT actor FROM audit_logs WHERE event='closed_claim'"
    ).fetchall()
    assert [row[0] for row in events] == ["doctor"]


def test_demo_claim_search_and_confirmation(monkeypatch):
    monkeypatch.setenv("CLINICALOS_DEMO_MODE", "true")
    ui = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=20)
    ui.query_params["view"] = "staff"
    ui.run()
    ui.text_input[0].input("doctor")
    ui.text_input[1].input(auth.DEMO)
    ui.button[0].click().run()
    assert not ui.exception
    next(t for t in ui.text_input if t.label == "Find claim reference").input(
        "demo-100"
    ).run()
    buttons = [b for b in ui.button if b.label == "Mark settled"]
    assert len(buttons) == 1
    assert len(data.pending(ui.session_state["demo_db"])) == 3
    buttons[0].click().run()
    assert not ui.exception
    assert len(data.pending(ui.session_state["demo_db"])) == 2
    assert any("DEMO-100" in s.value for s in ui.success)
