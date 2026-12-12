"""Authenticated logical snapshots. Restore only into a fresh, isolated database."""

import json, secrets, base64, hashlib, sqlite3
from cryptography.fernet import Fernet, InvalidToken
from backend import database as d, auth

TABLES = (
    "clinic_meta",
    "staff_accounts",
    "households",
    "patients",
    "appointments",
    "inquiries",
    "claims_tracker",
    "diagnostic_reports",
    "neuro_events",
    "audit_logs",
    "family",
    "reminders",
    "drafts",
    "settings",
    "skills",
    "wounds",
    "daily",
    "receipts",
    "links",
)


def cipher(password, salt):
    if not 14 <= len(password) <= 256:
        raise ValueError("Use a separate 14–256 character recovery passphrase.")
    return Fernet(
        base64.urlsafe_b64encode(
            hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000, 32)
        )
    )


def snapshot(db):
    return {
        name: [list(row) for row in db.execute(f"SELECT * FROM {name} ORDER BY rowid")]
        for name in TABLES
    }


def encrypt(db, ticket, password):
    auth.authorize(db, ticket, "Backups")
    salt = secrets.token_bytes(16)
    key = cipher(password, salt)
    with d.write(db):
        d.audit(db, "encrypted_backup", "clinic")
        raw = json.dumps(snapshot(db), allow_nan=False).encode()
    if len(raw) > 24000000:
        raise ValueError("Over pilot backup size limit. Use managed storage recovery.")
    return json.dumps(
        dict(version=1, salt=salt.hex(), token=key.encrypt(raw).decode())
    ).encode()


def verify(db, ticket, raw, password):
    auth.authorize(db, ticket, "Admin")
    try:
        if len(raw) > 34000000:
            raise ValueError
        env = json.loads(raw)
        if env["version"] != 1:
            raise ValueError
        tables = json.loads(
            cipher(password, bytes.fromhex(env["salt"])).decrypt(env["token"].encode())
        )
        if set(tables) == set(TABLES[:10]):
            tables.update({k: [] for k in TABLES[10:]})
        if (
            set(tables) != set(TABLES)
            or tables["clinic_meta"][0][1]
            != db.execute("SELECT clinic FROM clinic_meta").fetchone()[0]
        ):
            raise ValueError
        restored = d.connect(":memory:")
        try:
            with d.write(restored):
                restored.execute("DELETE FROM clinic_meta")
                for name in TABLES:
                    count = len(
                        restored.execute(f"PRAGMA table_info({name})").fetchall()
                    )
                    restored.executemany(
                        f"INSERT INTO {name} VALUES(" + ",".join(["?"] * count) + ")",
                        tables[name],
                    )
            if (
                restored.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                or restored.execute("PRAGMA foreign_key_check").fetchall()
                or snapshot(restored) != tables
            ):
                raise ValueError
            restored.actor = db.actor
            d.audit(restored, "restore_staged", "clinic")
            result = restored.serialize()
        finally:
            restored.close()
    except (
        InvalidToken,
        ValueError,
        KeyError,
        AttributeError,
        IndexError,
        TypeError,
        OverflowError,
        sqlite3.Error,
        RecursionError,
    ):
        d.audit(db, "restore_rejected", "clinic")
        raise ValueError("Wrong passphrase, clinic or invalid backup") from None
    d.audit(db, "restore_verified", "clinic")
    return result
