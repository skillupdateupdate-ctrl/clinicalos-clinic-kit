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


if __name__ == "__main__":
    results, table = evaluate()
    print(table)
    report = (
        "# ClinicalOS v1.0 · Offline benchmark\n\nSynthetic cases only. No estimate of clinical sensitivity.\n\n"
        + table
    )
    report += "\n\n| Expected | Case | Actual | Result |\n|---|---|---|---|\n"
    report += "".join(
        f"| {t} | {m} | {a} | {'PASS' if ok else 'FAIL'} |\n" for t, m, a, ok in results
    )
    (HERE.parent / "eval_report.md").write_text(report, encoding="utf-8")
    sys.exit(int(not all(r[3] for r in results)))
