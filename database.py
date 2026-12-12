"""SQLite unit of work. Store canonical local slot times and UTC event timestamps."""

import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
DOCTORS = ("General medicine", "Dental", "Diagnostics")
SCHEMES = ("TPA", "NTR Vaidya Seva", "Ayushman")
SCHEMA = """
CREATE TABLE IF NOT EXISTS households(
 id INTEGER PRIMARY KEY, phone TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS patients(
 id INTEGER PRIMARY KEY, household_id INTEGER NOT NULL REFERENCES households,
 name TEXT NOT NULL, dob TEXT NOT NULL, UNIQUE(household_id,name,dob));
CREATE TABLE IF NOT EXISTS appointments(
 id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL REFERENCES patients,
 doctor TEXT NOT NULL, slot TEXT NOT NULL, idempotency_key TEXT UNIQUE NOT NULL,
 UNIQUE(doctor,slot,idempotency_key), UNIQUE(doctor,slot));
CREATE INDEX IF NOT EXISTS by_slot ON appointments(slot);
CREATE INDEX IF NOT EXISTS by_patient ON appointments(patient_id);
CREATE TABLE IF NOT EXISTS claims_tracker(
 ref TEXT PRIMARY KEY NOT NULL, scheme TEXT NOT NULL, rupees INTEGER NOT NULL CHECK(rupees>0),
 filed TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'Pending' CHECK(state IN ('Pending','Settled')));
CREATE INDEX IF NOT EXISTS by_state ON claims_tracker(state,filed);
CREATE TABLE IF NOT EXISTS inquiries(
 id INTEGER PRIMARY KEY, kind TEXT NOT NULL, request_key TEXT UNIQUE, phone TEXT, message TEXT NOT NULL,
 created TEXT DEFAULT CURRENT_TIMESTAMP, done INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS inbox ON inquiries(done,kind,created);
CREATE TABLE IF NOT EXISTS audit_logs(
 id INTEGER PRIMARY KEY, event TEXT NOT NULL, record_id TEXT NOT NULL,
 created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS by_time ON audit_logs(created);
"""


def connect(path):
    db = sqlite3.connect(
        path, timeout=10, isolation_level=None, check_same_thread=path != ":memory:"
    )
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    return db


@contextmanager
def write(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


def audit(db, event, ident):
    db.execute(
        "INSERT INTO audit_logs(event,record_id) VALUES(?,?)", (event, str(ident))
    )


def phone(value):
    digits = re.sub(r"[ +()-]", "", value)
    if not re.fullmatch(r"(?:91)?[6-9][0-9]{9}", digits):
        raise ValueError("Enter a 10-digit Indian mobile number.")
    return "+91" + digits[-10:]


def now():
    return datetime.now(IST)


def book(db, name, mobile, dob, doctor, slot, key):
    name = " ".join(name.split()).casefold()
    mobile = phone(mobile)
    if not name or len(name) > 90 or not key.strip() or doctor not in DOCTORS:
        raise ValueError("Check patient name, provider and request key.")
    if not date(1900, 1, 1) <= dob <= now().date():
        raise ValueError("Check date of birth.")
    if slot.tzinfo is None:
        raise ValueError("Time zone required.")
    slot = slot.astimezone(IST)
    if (
        slot.minute not in (0, 30)
        or slot.second
        or slot.microsecond
        or not 9 <= slot.hour < 18
    ):
        raise ValueError("Select a listed half-hour slot.")
    payload = (name, mobile, dob.isoformat(), doctor, slot.isoformat())
    with write(db):
        old = db.execute(
            """SELECT a.id,p.name,h.phone,p.dob,a.doctor,a.slot FROM appointments a
            JOIN patients p ON p.id=a.patient_id JOIN households h ON h.id=p.household_id
            WHERE idempotency_key=?""",
            (key,),
        ).fetchone()
        if old:
            if tuple(old)[1:] != payload:
                raise ValueError("Request key reused with different details.")
            return old["id"]
        if slot <= now():
            raise ValueError("Select a future slot.")
        db.execute("INSERT OR IGNORE INTO households(phone) VALUES(?)", (mobile,))
        hid = db.execute(
            "SELECT id FROM households WHERE phone=?", (mobile,)
        ).fetchone()[0]
        person = (hid, name, dob.isoformat())
        db.execute(
            "INSERT OR IGNORE INTO patients(household_id,name,dob) VALUES(?,?,?)",
            person,
        )
        pid = db.execute(
            "SELECT id FROM patients WHERE household_id=? AND name=? AND dob=?", person
        ).fetchone()[0]
        try:
            ident = db.execute(
                """INSERT INTO appointments(patient_id,doctor,slot,idempotency_key)
                VALUES(?,?,?,?)""",
                (pid, doctor, slot.isoformat(), key),
            ).lastrowid
        except sqlite3.IntegrityError as exc:
            raise ValueError("Slot already taken. Choose another time.") from exc
        db.execute(
            "UPDATE inquiries SET done=1 WHERE request_key=? AND kind='booking'", (key,)
        )
        audit(db, "booked", ident)
        return ident


def inquiry(db, kind, mobile, message, key=None):
    try:
        number = phone(mobile)
    except ValueError:
        number = None
    with write(db):
        ident = db.execute(
            "INSERT INTO inquiries(kind,phone,message,request_key) VALUES(?,?,?,?)",
            (kind, number, message, key),
        ).lastrowid
        audit(db, kind, ident)
        return ident


def claim(db, ref, scheme, rupees, filed):
    ref = ref.strip().upper()
    if (
        not re.fullmatch("[A-Z0-9/-]{1,40}", ref)
        or scheme not in SCHEMES
        or rupees <= 0
        or filed > now().date()
    ):
        raise ValueError("Check reference, scheme, amount and filing date.")
    with write(db):
        if not db.execute(
            "INSERT OR IGNORE INTO claims_tracker(ref,scheme,rupees,filed) VALUES(?,?,?,?)",
            (ref, scheme, rupees, filed.isoformat()),
        ).rowcount:
            raise ValueError("Claim reference already exists.")
        audit(db, "filed", ref)


def close_item(db, kind, ident):
    sql = {
        "claim": "UPDATE claims_tracker SET state='Settled' WHERE ref=? AND state='Pending'",
        "inquiry": "UPDATE inquiries SET done=1 WHERE id=? AND done=0",
    }[kind]
    with write(db):
        if db.execute(sql, (ident,)).rowcount:
            audit(db, "closed_" + kind, ident)


def pending(db):
    return db.execute(
        """SELECT *, CAST(julianday(?)-julianday(filed) AS INTEGER) AS days
       FROM claims_tracker WHERE state='Pending' ORDER BY filed""",
        (now().date().isoformat(),),
    ).fetchall()


QUEUE = """SELECT a.id,a.patient_id,a.slot,a.doctor,p.name,p.dob,h.phone FROM appointments a
 JOIN patients p ON p.id=a.patient_id JOIN households h ON h.id=p.household_id"""


def bundle(db, ident):
    r = db.execute(QUEUE + " WHERE a.id=?", (ident,)).fetchone()
    if not r:
        raise LookupError
    pid = str(r["patient_id"])
    patient = {
        "resourceType": "Patient",
        "id": pid,
        "name": [{"text": r["name"].title()}],
        "birthDate": r["dob"],
        "contact": [
            {
                "relationship": [{"text": "Primary caregiver"}],
                "telecom": [{"system": "phone", "value": r["phone"]}],
            }
        ],
    }
    end = datetime.fromisoformat(r["slot"]) + timedelta(minutes=30)
    appointment = {
        "resourceType": "Appointment",
        "id": str(ident),
        "status": "booked",
        "start": r["slot"],
        "end": end.isoformat(),
        "participant": [
            {"actor": {"reference": "Patient/" + pid}, "status": "accepted"},
            {"actor": {"display": r["doctor"]}, "status": "accepted"},
        ],
    }
    audit(db, "export", ident)
    return {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [
            {
                "fullUrl": f"https://clinic.invalid/fhir/{x['resourceType']}/{x['id']}",
                "resource": x,
            }
            for x in (patient, appointment)
        ],
    }
