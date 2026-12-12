"""One clinic per database. All writers use the same authenticated import contract."""

import os, json, hashlib, statistics, math
from datetime import date
from pathlib import Path
from backend import database as d, auth, fhir

DDL = """
CREATE TABLE IF NOT EXISTS family(patient_id INTEGER PRIMARY KEY REFERENCES patients,relation TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY,patient_id INTEGER REFERENCES patients,topic TEXT,due TEXT,done INTEGER DEFAULT 0,UNIQUE(patient_id,topic,due));
CREATE INDEX IF NOT EXISTS due_dates ON reminders(done,due);
CREATE TABLE IF NOT EXISTS drafts(id INTEGER PRIMARY KEY,visit INTEGER REFERENCES appointments,source TEXT UNIQUE,original TEXT,content TEXT,state TEXT DEFAULT 'PENDING_DOCTOR_REVIEW',reviewer TEXT);
CREATE INDEX IF NOT EXISTS review ON drafts(state,visit);
CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY,value TEXT);
CREATE TABLE IF NOT EXISTS skills(digest TEXT PRIMARY KEY,vote TEXT);
CREATE TABLE IF NOT EXISTS wounds(id INTEGER PRIMARY KEY,visit INTEGER REFERENCES appointments,source TEXT UNIQUE,day TEXT,area REAL,colors TEXT);
CREATE INDEX IF NOT EXISTS wound_visit ON wounds(visit,day);
CREATE TABLE IF NOT EXISTS daily(patient INTEGER REFERENCES patients,day TEXT,metrics TEXT,signal TEXT,PRIMARY KEY(patient,day));
CREATE TABLE IF NOT EXISTS receipts(key TEXT PRIMARY KEY,digest TEXT,result TEXT);
CREATE TABLE IF NOT EXISTS links(code TEXT PRIMARY KEY,visit INTEGER UNIQUE REFERENCES appointments);
"""


def schema(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='links'").fetchone():
        with d.write(db):
            for statement in DDL.strip().strip(";").split(";"):
                db.execute(statement)
    return db


def connect():
    return d.configured()


def register(db, visit):
    row = db.execute(d.QUEUE + " WHERE a.id=?", (visit,)).fetchone()
    code = fhir.link_code(fhir.namespace(db), row)
    db.execute("INSERT OR IGNORE INTO links VALUES(?,?)", (code, visit))
    return code


def resolve(db, code):
    match = db.execute("SELECT visit FROM links WHERE code=?", (code,)).fetchone()
    if not match:
        raise ValueError("Reopen the visit in ClinicalOS and copy its code.")
    return match[0]


def once(db, key, body, action):
    digest = hashlib.sha256(
        json.dumps(body, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    with d.write(db):
        old = db.execute(
            "SELECT digest,result FROM receipts WHERE key=?", (key,)
        ).fetchone()
        if old:
            if old[0] != digest:
                raise ValueError("Conflicting request key")
            return json.loads(old[1])
        result = action()
        db.execute(
            "INSERT INTO receipts VALUES(?,?,?)", (key, digest, json.dumps(result))
        )
        return result


def submit(db, ticket, code, obj, synthetic=False):
    auth.authorize(db, ticket, "Lab Reports")
    if synthetic != (os.getenv("ALLOW_SYNTHETIC") == "true"):
        raise ValueError("Use a dedicated synthetic test database.")
    visit = resolve(db, code.strip())
    raw = json.dumps(obj, sort_keys=True, allow_nan=False)
    key = "module:" + hashlib.sha256(raw.encode()).hexdigest()
    return once(
        db,
        key,
        [visit, obj, synthetic],
        lambda: list(fhir.ingest(db, visit, raw, "", synthetic)),
    )


def longitudinal(
    db, ticket, code, day, metrics, pulse, spo, make_bundle, synthetic=False
):
    auth.authorize(db, ticket, "Lab Reports")
    if day > d.now().date() or not (30 <= pulse <= 240 and 0 <= spo <= 100):
        raise ValueError("Check date, pulse and oxygen inputs.")
    visit = resolve(db, code.strip())
    pid = db.execute(
        "SELECT patient_id FROM appointments WHERE id=?", (visit,)
    ).fetchone()[0]
    stamp = day.isoformat()
    values = [
        min(metrics["mrd-left"], metrics["mrd-right"]),
        metrics["fatigue"],
        pulse,
        spo,
    ]

    def record():
        history = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT metrics FROM daily WHERE patient=? AND day<? ORDER BY day DESC LIMIT 14",
                (pid, stamp),
            )
        ]
        flags = []
        if len(history) >= 5:
            for col, (label, direction, floor) in enumerate(
                zip(
                    ["lid ratio", "fatigue", "pulse", "oxygen"],
                    [-1, 1, 1, -1],
                    [0.08, 2, 10, 3],
                )
            ):
                sample = [v[col] for v in history]
                if direction * (values[col] - statistics.mean(sample)) >= max(
                    floor, 2 * statistics.stdev(sample)
                ):
                    flags.append(label)
        outgoing = dict(metrics)
        if flags:
            outgoing["tier"] = 2
        result = submit(
            db, ticket, code, make_bundle(code, outgoing, synthetic, stamp), synthetic
        )
        db.execute(
            "INSERT INTO daily VALUES(?,?,?,?)",
            (pid, stamp, json.dumps(values), json.dumps(flags)),
        )
        d.audit(db, "baseline", visit)
        return dict(event=result, prior_days=len(history), drift=flags)

    return once(db, f"daily:{pid}:{stamp}", [visit, metrics, values, synthetic], record)


def bridge(callback):
    import streamlit as st

    if os.getenv("CLINICALOS_SHARED") != "true":
        return
    with st.expander("ClinicalOS · authenticated connection"):
        with st.form("bridge", clear_on_submit=True):
            user = st.text_input("Staff username")
            password = st.text_input("Staff password", type="password")
            submit_now = st.form_submit_button("Connect and submit")
        if submit_now:
            from contextlib import closing

            try:
                with closing(connect()) as db:
                    ticket = auth.login(db, user, password)
                    if not ticket:
                        raise PermissionError
                    callback(db, ticket)
            except PermissionError:
                st.error("Access denied. Check account and role.")
            except Exception:
                st.error(
                    "Unable to confirm. Check the visit, mode and storage. Retry with identical inputs."
                )
