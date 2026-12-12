"""Server-side access and outbound link helpers."""

import os
import re
import secrets
import time
from datetime import datetime
from urllib.parse import quote, urlsplit

from backend import database as data


def settings():
    pin = os.getenv("STAFF_PIN", "")
    if not pin and not any(
        k in os.environ
        for k in (
            "STAFF_PIN",
            "CLINIC_TOKEN",
            "CLINIC_DB",
            "CLINIC_ID",
            "TURSO_DATABASE_URL",
            "TURSO_AUTH_TOKEN",
        )
    ):
        return "1234", True
    if not re.fullmatch("[0-9]{8,16}", pin):
        raise ValueError("Configure STAFF_PIN with 8–16 random digits in Secrets.")
    return pin, False


def authenticate(db, pin, attempt, now=None):
    now = int(time.time() if now is None else now)
    with data.write(db):
        failures, until = db.execute(
            "SELECT failures,locked_until FROM clinic_meta"
        ).fetchone()
        if now < until:
            return False
        ok = secrets.compare_digest(pin.encode(), attempt.encode())
        failures = 0 if ok else failures + 1
        db.execute(
            "UPDATE clinic_meta SET failures=?,locked_until=?",
            (failures % 5, now + 300 if failures >= 5 else 0),
        )
        data.audit(db, "staff_login" if ok else "login_failed", "staff")
        return ok


def intake_url(url):
    u = urlsplit(url)
    if (
        not u.hostname
        or u.username
        or u.password
        or len(url) > 512
        or not (
            u.scheme == "https"
            or (u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1", "::1"))
        )
    ):
        raise ValueError("Set CLINIC_PUBLIC_URL to the public HTTPS app address.")
    return u._replace(query="view=intake", fragment="").geturl()


def whatsapp(row, telugu=False, demo=False):
    when = datetime.fromisoformat(row["slot"]).strftime("%d-%m-%Y %H:%M IST")
    msg = (
        f"మీ అపాయింట్మెంట్ {when} కు ఖరారైంది. మార్పుల కోసం క్లినిక్‌ను సంప్రదించండి."
        if telugu
        else f"Your appointment is confirmed for {when}. Contact reception for changes."
    )
    number = "" if demo else data.phone(row["phone"])[1:]
    return f"https://wa.me/{number}?text=" + quote(msg, safe="")
