import json
import sys
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parent))
from backend import database as db
from backend.triage_agent import REPLIES, route


def duplicate(case):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "test.db"
        conn = db.connect(path)
        try:
            args = [
                "Demo",
                "9000000000",
                db.date(2000, 1, 1),
                db.DOCTORS[0],
                (db.now() + timedelta(days=1)).replace(
                    hour=10, minute=0, second=0, microsecond=0
                ),
                "id1",
            ]
            first = db.book(conn, *args)
            if case == "phone format retry":
                args[1] = "+91 90000 00000"
            elif case == "retry after reconnect":
                conn.close()
                conn = db.connect(path)
            elif case == "different key same slot":
                args[-1] = "id2"
            elif case == "same key changed patient":
                args[0] = "Other"
            conflict = case in ("different key same slot", "same key changed patient")
            try:
                passed = db.book(conn, *args) == first and not conflict
            except ValueError as exc:
                passed = conflict and (
                    "already taken" in str(exc) or "reused" in str(exc)
                )
            return passed and all(
                conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 1
                for table in ("appointments", "patients", "households", "audit_logs")
            )
        finally:
            conn.close()


def evaluate():
    cases = json.loads((HERE / "test_cases_30.json").read_text())
    rows = []
    for target, message in cases:
        if target == "duplicate":
            actual = "duplicate" if duplicate(message) else "failed"
        else:
            actual = route(message)
            if actual == "urgent" and "112" not in REPLIES[actual]:
                actual = "missing emergency instruction"
            if (
                actual == "callback"
                and "Staff callback within 10 minutes" not in REPLIES[actual]
            ):
                actual = "missing callback"
        rows.append((target, message, actual, target == actual))
    summary = ["| Category | Passed | Accuracy |", "|---|---:|---:|"]
    for kind in ("booking", "urgent", "callback", "duplicate", "Total"):
        scores = [r[3] for r in rows if kind in (r[0], "Total")]
        summary.append(
            f"| {kind} | {sum(scores)}/{len(scores)} | {sum(scores) / len(scores):.2%} |"
        )
    return rows, "\n".join(summary)


def sample(conn):
    from backend import fhir

    person, visit = fhir.link_code(
        fhir.namespace(conn), conn.execute(db.QUEUE + " WHERE a.id=1").fetchone()
    ).split("/")
    r = json.loads((HERE / "synthetic.json").read_text())
    r["subject"]["identifier"]["value"] = "urn:uuid:" + person
    r["extension"][0]["valueString"] = visit
    return json.dumps(r)


def infrastructure():
    from contextlib import closing

    from backend import auth, fhir

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "checks"
        with closing(db.connect(path)) as conn:
            slot = (db.now() + timedelta(days=1)).replace(
                hour=10, minute=0, second=0, microsecond=0
            )
            db.book(
                conn,
                "Synthetic",
                "9000000000",
                slot.date() - timedelta(days=10000),
                db.DOCTORS[0],
                slot,
                "test",
            )
            auth.add(conn, "tester", auth.DEMO, "doctor")
            if auth.login(conn, "tester", "wrong") or not auth.login(
                conn, "tester", auth.DEMO
            ):
                raise RuntimeError("Account gate failed")
            try:
                db.set_abha(conn, 1, "bad")
            except ValueError:
                pass
            else:
                raise RuntimeError("ABHA validation failed")
            db.set_abha(conn, 1, "01234567890123")
            fhir.import_report(conn, 1, sample(conn), demo=True)
        with closing(db.connect(path)) as conn:
            entries = db.bundle(conn, 1)["entry"]
            if entries[-1]["resource"][
                "resourceType"
            ] != "DiagnosticReport" or "01234567890123" not in json.dumps(entries[0]):
                raise RuntimeError("Persistence or report link failed")
    return (
        "Passed separately · Staff login, ABHA format, report linkage and SQLite reopen"
    )


if __name__ == "__main__":
    checks = infrastructure()
    print(checks)
    results, table = evaluate()
    print(table)
    report = (
        "# ClinicalOS v2.5 · Offline benchmark\n\nSynthetic cases only. No estimate of clinical sensitivity.\n\n"
        + checks
        + "\n\n"
        + table
    )
    report += "\n\n| Expected | Case | Actual | Result |\n|---|---|---|---|\n"
    report += "".join(
        f"| {t} | {m} | {a} | {'PASS' if ok else 'FAIL'} |\n" for t, m, a, ok in results
    )
    (HERE.parent / "eval_report.md").write_text(report, encoding="utf-8")
    sys.exit(int(not all(r[3] for r in results)))
