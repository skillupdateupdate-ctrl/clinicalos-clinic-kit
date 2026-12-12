"""Database-backed credentials. Sessions live in server-side Streamlit state."""

import os, re, secrets, hashlib, time
from backend import database as d

FULL = ("Desk", "Claims", "Lab Reports", "Safety", "Audit Log", "Backups", "Research")
ROLES = {
    "admin": FULL + ("Admin",),
    "doctor": FULL,
    "lab_tech": ("Lab Reports",),
    "reception": ("Desk",),
}
DEMO = "Fictional-Only-25"


def schema(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='staff_accounts'").fetchone():
        return db
    with d.write(db):
        db.execute("""CREATE TABLE IF NOT EXISTS staff_accounts(username TEXT PRIMARY KEY NOT NULL,
         role TEXT NOT NULL CHECK(role IN ('admin','doctor','lab_tech','reception')),password TEXT NOT NULL,
         failures INTEGER DEFAULT 0,locked INTEGER DEFAULT 0,active INTEGER DEFAULT 1,revision INTEGER DEFAULT 1)""")
        db.execute("""CREATE TABLE IF NOT EXISTS neuro_events(id INTEGER PRIMARY KEY,visit_id INTEGER REFERENCES appointments(id),
         source TEXT UNIQUE NOT NULL,values_json TEXT NOT NULL CHECK(json_valid(values_json)),priority INTEGER NOT NULL,
         created TEXT DEFAULT CURRENT_TIMESTAMP,ack_by TEXT,ack_time TEXT)""")
        db.execute(
            "CREATE INDEX IF NOT EXISTS alerts ON neuro_events(priority,ack_time)"
        )
        for col in ("actor", "role", "ist"):
            if col not in [r[1] for r in db.execute("PRAGMA table_info(audit_logs)")]:
                db.execute(f"ALTER TABLE audit_logs ADD COLUMN {col} TEXT")
        db.execute(
            "UPDATE audit_logs SET actor='legacy',role='legacy',ist=datetime(created,'+330 minutes') WHERE actor IS NULL"
        )
        for operation in ("UPDATE", "DELETE"):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS immutable_{operation} BEFORE {operation} ON audit_logs
              BEGIN SELECT RAISE(ABORT,'Append only'); END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS immutable_id BEFORE INSERT ON audit_logs WHEN EXISTS
         (SELECT 1 FROM audit_logs WHERE id=NEW.id) BEGIN SELECT RAISE(ABORT,'Duplicate audit id'); END""")
    return db


def encode(password, salt=None):
    if not 12 <= len(password) <= 256:
        raise ValueError("Use 12–256 characters")
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), 600000
        ).hex()
    )


def add(db, name, password, role):
    name = name.strip().lower()
    if not re.fullmatch("[a-z][a-z0-9_.-]{2,39}", name) or role not in ROLES:
        raise ValueError("Check username or role")
    db.execute(
        "INSERT INTO staff_accounts(username,role,password) VALUES(?,?,?)",
        (name, role, encode(password)),
    )
    d.audit(db, "account_created", name)


def bootstrap(db, demo=False):
    if db.execute("SELECT 1 FROM staff_accounts LIMIT 1").fetchone():
        return
    if demo:
        if (
            os.getenv("CLINICALOS_DEMO_MODE", "").lower() != "true"
            or db.execute("PRAGMA database_list").fetchone()[2]
        ):
            raise ValueError("Demo requires isolated memory")
        with d.write(db):
            for role in ROLES:
                add(db, role, DEMO, role)
    else:
        password = os.getenv("CLINICALOS_ADMIN_PASSWORD", "")
        if not password or password == DEMO:
            raise ValueError(
                "Set CLINICALOS_ADMIN_PASSWORD in Secrets for first setup or CLINICALOS_DEMO_MODE=true for sample data."
            )
        with d.write(db):
            if not db.execute("SELECT 1 FROM staff_accounts LIMIT 1").fetchone():
                add(db, "admin", password, "admin")


def login(db, name, password, now=None):
    t = int(time.time() if now is None else now)
    name = name.lower().strip()
    with d.write(db):
        row = db.execute(
            "SELECT * FROM staff_accounts WHERE username=?", (name,)
        ).fetchone()
        db.actor = (name, row["role"]) if row else ("unknown", "none")
        if not row or not row["active"] or row["locked"] > t:
            d.audit(db, "login_denied", "session")
            return None
        correct = 12 <= len(password) <= 256 and secrets.compare_digest(
            encode(password, row["password"].split(":")[0]), row["password"]
        )
        failures = 0 if correct else row["failures"] + 1
        db.execute(
            "UPDATE staff_accounts SET failures=?,locked=? WHERE username=?",
            (failures % 5, t + 300 if failures >= 5 else 0, name),
        )
        d.audit(db, "login" if correct else "login_denied", "session")
        if correct:
            return dict(
                name=name,
                role=row["role"],
                revision=row["revision"],
                until=t + 900,
                active=True,
                tenant=db.execute("SELECT namespace FROM clinic_meta").fetchone()[0],
            )


def authorize(db, ticket, page=None):
    if not ticket or not ticket["active"] or time.time() >= ticket["until"]:
        raise PermissionError
    r = db.execute(
        """SELECT role,revision,namespace FROM staff_accounts CROSS JOIN clinic_meta
      WHERE username=? AND active=1""",
        (ticket["name"],),
    ).fetchone()
    if (
        not r
        or tuple(r) != (ticket["role"], ticket["revision"], ticket["tenant"])
        or (page and page not in ROLES[r[0]])
    ):
        raise PermissionError
    db.actor = (ticket["name"], ticket["role"])
    return r[0]
