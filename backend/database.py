"""SQLite unit of work. Store canonical local slot times and UTC event timestamps."""

import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from uuid import uuid4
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


V2 = """
CREATE UNIQUE INDEX IF NOT EXISTS patient_visit ON appointments(patient_id,id);
CREATE UNIQUE INDEX IF NOT EXISTS abha_unique ON patients(abha_number) WHERE abha_number IS NOT NULL;
CREATE TABLE IF NOT EXISTS diagnostic_reports (
 id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL REFERENCES patients(id),
 visit_id INTEGER NOT NULL REFERENCES appointments(id), source_id TEXT NOT NULL UNIQUE,
 morphometry TEXT NOT NULL CHECK(json_valid(morphometry)), summary TEXT NOT NULL,
 pdf_metadata TEXT CHECK(pdf_metadata IS NULL OR json_valid(pdf_metadata)),
 interpreter TEXT, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(patient_id, visit_id) REFERENCES appointments(patient_id,id));
CREATE INDEX IF NOT EXISTS report_visit ON diagnostic_reports(visit_id,created);
CREATE TABLE IF NOT EXISTS clinic_meta (
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), clinic TEXT NOT NULL, namespace TEXT NOT NULL,
 failures INTEGER NOT NULL DEFAULT 0, locked_until INTEGER NOT NULL DEFAULT 0);
"""


class NamedRow(tuple):
    def __new__(cls, values, names):
        row = super().__new__(cls, values)
        row.names = names
        return row

    def __getitem__(self, key):
        return super().__getitem__(
            self.names.index(key) if isinstance(key, str) else key
        )


class Cursor:
    def __init__(self, cur):
        self.cur = cur
        self.names = [col[0] for col in cur.description or []]
        self.rowcount = cur.rowcount
        self.lastrowid = cur.lastrowid

    def fetchone(self):
        row = self.cur.fetchone()
        return NamedRow(row, self.names) if row is not None else None

    def fetchall(self):
        return [NamedRow(row, self.names) for row in self.cur.fetchall() or []]

    def __iter__(self):
        return iter(self.fetchall())


class Remote:
    """Adapt libsql tuple rows without assuming sqlite3.Row support."""

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        try:
            return Cursor(self.raw.execute(sql, params))
        except Exception as exc:
            if "constraint failed" in str(exc).lower():
                raise sqlite3.IntegrityError("Database constraint failed") from None
            raise sqlite3.OperationalError("Clinic database operation failed") from None

    def commit(self):
        self.execute("COMMIT")

    def rollback(self):
        self.execute("ROLLBACK")

    def close(self):
        self.raw.close()


def migrate(db, clinic):
    from backend.auth import schema

    from shared.spine import schema as upgrade

    return upgrade(schema(_base(db, clinic)))


def _base(db, clinic):
    db.execute("PRAGMA foreign_keys=ON")
    if db.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise RuntimeError("Foreign key enforcement unavailable")
    # Fast path avoids DDL and write locks during normal desk refreshes.
    if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='clinic_meta'"
    ).fetchone():
        item = db.execute("SELECT clinic FROM clinic_meta WHERE singleton=1").fetchone()
        if not item or item[0] != clinic:
            raise RuntimeError("Clinic does not match database")
        return db
    with write(db):
        for stmt in SCHEMA.split(";"):
            if stmt.strip():
                db.execute(stmt)
        if "abha_number" not in [
            r[1] for r in db.execute("PRAGMA table_info(patients)")
        ]:
            db.execute("""ALTER TABLE patients ADD COLUMN abha_number TEXT
                CHECK(abha_number IS NULL OR (length(abha_number)=14 AND abha_number NOT GLOB '*[^0-9]*'))""")
        for stmt in V2.split(";"):
            if stmt.strip():
                db.execute(stmt)
        db.execute(
            "INSERT OR IGNORE INTO clinic_meta(singleton,clinic,namespace) VALUES(1,?,?)",
            (clinic, str(uuid4())),
        )
        if db.execute("SELECT clinic FROM clinic_meta").fetchone()[0] != clinic:
            raise RuntimeError("Clinic does not match database")
    return db


class Local(sqlite3.Connection):
    pass


def connect(path, clinic="default"):
    db = sqlite3.connect(
        path,
        factory=Local,
        timeout=10,
        isolation_level=None,
        check_same_thread=path != ":memory:",
    )
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA journal_mode=WAL")
        return migrate(db, clinic)
    except Exception:
        db.close()
        raise


def configured():
    clinic = os.getenv("CLINIC_ID", "default")
    if not re.fullmatch("[a-z0-9_-]{1,48}", clinic):
        raise ValueError("Invalid CLINIC_ID")
    url = os.getenv("TURSO_DATABASE_URL", "")
    token = os.getenv("TURSO_AUTH_TOKEN", "")
    if url or token:
        if not token or not re.fullmatch(
            r"(?:libsql|https)://[a-zA-Z0-9.-]+\.turso\.io/?", url
        ):
            raise ValueError("Provide a Turso libSQL URL and token together")
        import libsql

        try:
            db = Remote(
                libsql.connect(url.rstrip("/"), auth_token=token, isolation_level=None)
            )
            try:
                return migrate(db, clinic)
            except Exception:
                db.close()
                raise
        except Exception:
            raise RuntimeError(
                "Turso unavailable or clinic mismatch. No local fallback."
            ) from None
    default = "clinic.sqlite3" if clinic == "default" else f"clinic-{clinic}.sqlite3"
    return connect(
        os.getenv(
            "CLINIC_DB",
            os.path.join(os.path.dirname(os.path.dirname(__file__)), default),
        ),
        clinic,
    )


def set_abha(db, pid, value):
    if not re.fullmatch("[0-9]{14}", value):
        raise ValueError("ABHA must contain exactly 14 digits.")
    with write(db):
        try:
            changed = db.execute(
                "UPDATE patients SET abha_number=? WHERE id=? AND abha_number IS NULL",
                (value, pid),
            )
        except sqlite3.IntegrityError:
            raise ValueError(
                "ABHA already assigned. Review patient identity."
            ) from None
        if changed.rowcount != 1:
            raise ValueError("Patient missing or already linked.")
        audit(db, "abha_linked", pid)


@contextmanager
def write(db):
    # Connections are request-scoped. Nested service calls belong to the outer transaction.
    if getattr(db, "writing", False):
        yield
        return
    db.execute("BEGIN IMMEDIATE")
    db.writing = True
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.writing = False


def audit(db, event, ident):
    user, role = getattr(db, "actor", ("public", "intake"))
    db.execute(
        "INSERT INTO audit_logs(event,record_id,actor,role,ist) VALUES(?,?,?,?,?)",
        (event, str(ident), user, role, now().isoformat(timespec="seconds")),
    )


def phone(value):
    digits = re.sub(r"[ +()-]", "", value)
    if not re.fullmatch(r"(?:91)?[6-9][0-9]{9}", digits):
        raise ValueError("Enter a 10-digit Indian mobile number.")
    return "+91" + digits[-10:]


def now():
    return datetime.now(IST)


def book(db, name, mobile, dob, doctor, slot, key, relation="self"):
    if relation not in ("self", "parent", "child", "spouse"):
        raise ValueError("Invalid relationship")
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
        db.execute("INSERT OR IGNORE INTO family VALUES(?,?)", (pid, relation))
        from shared.spine import register

        register(db, ident)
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


QUEUE = """SELECT a.id,a.patient_id,a.slot,a.doctor,p.name,p.dob,h.phone,p.abha_number FROM appointments a
 JOIN patients p ON p.id=a.patient_id JOIN households h ON h.id=p.household_id"""


def bundle(db, ident):
    from backend.fhir import visit_bundle

    return visit_bundle(db, ident)


def settle_claim(db, ticket: dict, ref: str, amount: int) -> bool:
    """Recheck access and the reviewed balance inside the settlement transaction."""
    from backend import auth

    with write(db):
        auth.authorize(db, ticket, "Claims")
        changed = db.execute(
            "UPDATE claims_tracker SET state='Settled' "
            "WHERE ref=? AND rupees=? AND state='Pending'",
            (ref, amount),
        )
        if changed.rowcount != 1:
            return False
        audit(db, "closed_claim", ref)
        return True
