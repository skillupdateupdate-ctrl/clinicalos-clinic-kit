import json
import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from uuid import uuid4

import requests
import streamlit as st

from backend import database as data
from backend.triage_agent import REPLIES, route
from evals.run_evals import evaluate
from studio import bars, header, heading, notice, tiles

st.set_page_config(page_title="ClinicalOS · Clinic Kit", page_icon="🩺", layout="wide")
s = st.session_state
token = os.getenv("CLINIC_TOKEN", "")
demo = not token
if token and len(token) < 32:
    st.error("Set CLINIC_TOKEN to at least 32 random characters.")
    st.stop()
if demo:
    if "demo_db" not in s:
        s.demo_db = data.connect(":memory:")
        for i, days in enumerate((58, 45, 16)):
            data.claim(
                s.demo_db,
                f"DEMO-10{i}",
                data.SCHEMES[i],
                [18500, 7200, 9600][i],
                data.now().date() - timedelta(days=days),
            )
        tomorrow = data.now().date() + timedelta(days=1)
        for idx, (name, hour) in enumerate(
            [("Demo A", 10), ("Demo B", 12), ("Demo C", 15)]
        ):
            when = datetime.combine(tomorrow, datetime.min.time(), data.IST).replace(
                hour=hour
            )
            data.book(
                s.demo_db,
                name,
                "9000000000",
                date(1990 + idx, 1, 1),
                data.DOCTORS[idx],
                when,
                "demo-" + str(idx),
            )
    db = s.demo_db
else:
    db = data.connect(os.getenv("CLINIC_DB", "clinic.sqlite3"))
staff = demo or s.get("staff", False)
header(status="Private demo" if demo else "Staff" if staff else "Patient intake")
if demo:
    st.caption(
        "Fictional records only   ·   Refreshing resets this demo   ·   All times in IST"
    )
else:
    with st.expander("Staff access"):
        if staff:
            if st.button("Lock staff desk"):
                s.clear()
                st.rerun()
        else:
            with st.form("login", clear_on_submit=True):
                password = st.text_input("Staff token", type="password")
                if st.form_submit_button("Unlock"):
                    if secrets.compare_digest(password.encode(), token.encode()):
                        s.staff = True
                        st.rerun()
                    st.error("Invalid token.")
intake, desk, radar, safety = st.tabs(["Intake", "Desk", "Claims", "Safety"])


def notify(kind, ident):
    url = os.getenv("N8N_WEBHOOK")
    if demo or not url:
        return
    try:
        requests.post(
            url,
            json={"event_id": f"{kind}-{ident}", "kind": kind},
            headers={"X-Clinic-Key": os.environ["N8N_KEY"]},
            timeout=3,
        ).raise_for_status()
    except (requests.RequestException, KeyError):
        data.audit(db, "webhook_failed_" + kind, ident)
        st.warning("External alert unconfirmed. Check the desk.")


def handle(message):
    provider = "offline" if demo else os.getenv("AI_PROVIDER", "offline")
    kind = route(message, provider)
    s.chat = (message, kind)
    s.pop("confirmed", None)
    s.request_id = uuid4().hex
    urgent_box.empty()
    if kind != "booking" or s.mobile.strip():
        if kind == "urgent":
            urgent_box.error(REPLIES[kind])
        try:
            ident = data.inquiry(db, kind, s.mobile, message, s.request_id)
            notify("request" if kind == "booking" else kind, ident)
        except sqlite3.Error:
            st.error("Desk unavailable. Contact the clinic directly.")


with intake:
    urgent_box = st.empty()
    heading(
        "Patient & caregiver",
        "How can we help?",
        "Book a visit or leave a question for reception. English and తెలుగు supported.",
    )
    notice("Emergency? Call 112 now. This form cannot dispatch help.", True)
    if not demo and os.getenv("AI_PROVIDER", "offline") != "offline":
        st.warning("Messages go to a configured AI service. Omit identifying details.")
    left, right = st.columns([1.25, 1], gap="medium")
    with left, st.container(key="contact"):
        st.markdown("#### Contact reception")
        st.text_input(
            "Caregiver mobile",
            placeholder="+91 9XXXX XXXXX",
            key="mobile",
            max_chars=20,
            help="Required to book a visit or receive a callback.",
        )
        with st.form("ask", clear_on_submit=True, border=False):
            message = st.text_input(
                "Your message · English / తెలుగు",
                placeholder="I'd like to book a visit",
                max_chars=1000,
            )
            if st.form_submit_button("Send inquiry", type="primary", width="stretch"):
                if message.strip():
                    handle(message)
                else:
                    st.warning("Enter your question or use a quick action.")
    with right, st.container(key="shortcuts"):
        st.markdown("#### Quick actions")
        if demo:
            st.caption("Try a booking, fee question or emergency alert.")
        first, second = st.columns(2)
        for key, label, msg, symbol in [
            (
                "visit",
                "Book visit",
                "Book an appointment",
                ":material/calendar_month:",
            ),
            ("te", "తెలుగు", "డాక్టర్ అపాయింట్మెంట్ కావాలి", ":material/translate:"),
            (
                "fees",
                "Ask fees",
                "What are your fees?",
                ":material/currency_rupee:",
            ),
            ("urgent", "Emergency", "Chest pain", ":material/emergency:"),
            ("urgent_te", "అత్యవసరం", "ఊపిరి ఆడటం లేదు", ":material/emergency:"),
        ]:
            if not demo and key in ("urgent", "urgent_te"):
                continue
            target = {"visit": first, "te": second}.get(key, st)
            if key == "urgent":
                emergency_en, emergency_te = st.columns(2)
                target = emergency_en
            elif key == "urgent_te":
                target = emergency_te
            if target.button(label, icon=symbol, key=key, width="stretch"):
                handle(msg)
        st.caption(
            "30 min per visit · Select a provider and an available time after choosing Book visit."
        )
    if "chat" in s:
        msg, kind = s.chat
        if kind == "urgent":
            st.error(REPLIES[kind])
        with st.chat_message("user"):
            st.text(msg)
        if kind == "urgent":
            urgent_box.error(REPLIES[kind])
        elif kind == "callback":
            st.warning(REPLIES[kind])
            st.caption(
                "If you omitted a valid mobile number, add it and send again, or contact the clinic directly."
            )
        else:
            st.success(REPLIES[kind])
        if kind == "booking" and "confirmed" not in s:
            with st.container(border=True):
                st.markdown("#### Schedule a visit")
                name = st.text_input("Patient name", max_chars=90)
                dob = st.date_input(
                    "Date of birth",
                    None,
                    min_value=date(1900, 1, 1),
                    max_value=data.now().date(),
                )
                doctor = st.selectbox("Provider", data.DOCTORS)
                day = st.date_input(
                    "Visit date · IST",
                    data.now().date() + timedelta(days=1),
                    min_value=data.now().date(),
                    max_value=data.now().date() + timedelta(days=90),
                )
                taken = {
                    r[0]
                    for r in db.execute(
                        "SELECT slot FROM appointments WHERE doctor=? AND slot LIKE ?",
                        (doctor, day.isoformat() + "%"),
                    )
                }
                start = datetime.combine(day, datetime.min.time(), data.IST).replace(
                    hour=9
                )
                slots = [start + timedelta(minutes=30 * i) for i in range(18)]
                slot = st.selectbox(
                    "Available time",
                    [v for v in slots if v > data.now() and v.isoformat() not in taken],
                    format_func=lambda v: v.strftime("%I:%M %p"),
                )
                if st.button(
                    "Confirm appointment",
                    type="primary",
                    width="stretch",
                    disabled=not slot,
                ):
                    try:
                        if dob is None:
                            raise ValueError("Enter the patient's date of birth.")
                        ident = data.book(
                            db, name, s.mobile, dob, doctor, slot, s.request_id
                        )
                        s.confirmed = f"Booked · #{ident} · {doctor} · {slot:%d %b %Y, %I:%M %p} IST"
                        notify("booking", ident)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
        if "confirmed" in s:
            st.success(s.confirmed)
    if ("chat" in s or s.mobile) and st.button("Clear intake"):
        for k in list(s):
            if k not in ("staff", "demo_db"):
                del s[k]
        st.rerun()


def download(ident, local):
    if local is not None:
        return json.dumps(data.bundle(local, ident))
    from contextlib import closing

    with closing(data.connect(os.getenv("CLINIC_DB", "clinic.sqlite3"))) as conn:
        return json.dumps(data.bundle(conn, ident))


@st.fragment(run_every="10s" if staff and not demo else None)
def queue():
    if demo:
        render_queue(s.demo_db)
    else:
        from contextlib import closing

        with closing(data.connect(os.getenv("CLINIC_DB", "clinic.sqlite3"))) as conn:
            render_queue(conn)


def render_queue(db):
    heading(
        "Reception desk",
        "Visit schedule",
        "Times in IST · Handle urgent alerts immediately. The app cannot dispatch help.",
    )
    alerts = db.execute("""SELECT *,datetime(created,'+330 minutes') AS local,
            datetime(created,'+340 minutes') AS due FROM inquiries WHERE done=0
            ORDER BY kind='urgent' DESC,created""").fetchall()
    c1, c2, c3 = st.columns(3)
    selected = c1.date_input(
        "Queue date",
        data.now().date() + timedelta(days=1) if demo else data.now().date(),
    )
    provider = c2.selectbox("Filter provider", ["All providers", *data.DOCTORS])
    query = (
        c3.text_input("Search visits", placeholder="Name or mobile").strip().casefold()
    )
    visits = db.execute(
        data.QUEUE + " WHERE a.slot LIKE ? ORDER BY a.slot",
        (selected.isoformat() + "%",),
    ).fetchall()
    matches = [
        r
        for r in visits
        if (provider == "All providers" or r["doctor"] == provider)
        and (query in r["name"].casefold() or query in r["phone"])
    ]
    tiles(
        ("Visits on date", len(visits)),
        ("Shown", len(matches)),
        ("Open inquiries", len(alerts)),
        ("Urgent", sum(r["kind"] == "urgent" for r in alerts)),
    )
    if alerts:
        st.markdown("#### Open inquiries · all dates")
    for r in alerts:
        with st.container(border=True):
            if r["kind"] == "urgent":
                st.error("Urgent • Alert doctor / ER immediately")
            elif r["kind"] == "booking":
                st.info("Booking started · Follow up if unfinished")
            else:
                st.warning("Callback due by " + r["due"])
            st.text(r["message"])
            st.text(f"{r['phone'] or 'No valid number'} · {r['local']}")
            if st.button("Mark handled", key=f"in{r['id']}"):
                data.close_item(db, "inquiry", r["id"])
                st.rerun()
    st.markdown(f"#### {selected:%A, %d %B} · {len(matches)} visits")
    if not matches:
        notice(
            "No matching appointments. Check the date and filters or book a visit in Intake."
        )
    for r in matches:
        with st.container(border=True):
            info, export = st.columns([3, 1])
            info.markdown(
                f"**{r['slot'][11:16]}** &nbsp; · &nbsp; {r['doctor']} &nbsp; · &nbsp; #{r['id']}"
            )
            info.text(f"{r['name'].title()} · {r['phone']} · DOB {r['dob']}")
            export.download_button(
                "↓ FHIR R4",
                lambda i=r["id"], local=db if demo else None: download(i, local),
                file_name=f"visit-{r['id']}.json",
                mime="application/fhir+json",
                key=f"dl{r['id']}",
            )


with desk:
    if staff:
        queue()
    else:
        st.info("Unlock staff access to view appointments and alerts.")
with radar:
    if staff:
        heading(
            "Insurance & TPA",
            "Pending claims",
            "Prioritize claims pending more than 45 calendar days.",
        )
        claims = data.pending(db)
        late = [r for r in claims if r["days"] > 45]
        balance = sum(r["rupees"] for r in claims)
        overdue = sum(r["rupees"] for r in late)
        tiles(
            ("Outstanding", f"₹{balance:,}"),
            ("Open claims", len(claims)),
            ("Over 45 days", f"₹{overdue:,}"),
            ("Overdue claims", len(late)),
        )
        buckets = [
            ("0–30 days", 0, 30, "#08786c"),
            ("31–45 days", 31, 45, "#4166b5"),
            ("46+ days", 46, 10**9, "#ca562b"),
        ]
        amounts = [
            sum(r["rupees"] for r in claims if a <= r["days"] <= b)
            for _, a, b, _ in buckets
        ]
        bars(
            "Outstanding by age",
            [
                (label, f"₹{value:,}", value / max(1, balance), color)
                for (label, _, _, color), value in zip(buckets, amounts, strict=True)
            ],
        )
        with st.expander("Add a claim"), st.form("claim", clear_on_submit=True):
            ref = st.text_input("Claim reference")
            scheme = st.selectbox("Payer", data.SCHEMES)
            amount = st.number_input("Amount in rupees", 1, 100000000)
            filed = st.date_input(
                "Filed on", data.now().date(), max_value=data.now().date()
            )
            if st.form_submit_button("Save claim"):
                try:
                    data.claim(db, ref, scheme, amount, filed)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        l, rcol = st.columns(2)
        payer = l.selectbox("Payer filter", ["All payers", *data.SCHEMES])
        age = rcol.selectbox(
            "Age filter", ["All pending", "Over 45 days", "Up to 45 days"]
        )
        shown = [
            r
            for r in claims
            if (payer == "All payers" or r["scheme"] == payer)
            and (age == "All pending" or (r["days"] > 45) == (age == "Over 45 days"))
        ]
        if not shown:
            notice("No pending claims match these filters.")
        for r in shown:
            with st.container(border=True):
                st.markdown(f"**{r['scheme']}** · {r['ref']} · ₹{r['rupees']:,}")
                notice(
                    f"{r['days']} days pending · Filed {r['filed']}"
                    + (" · Follow up" if r["days"] > 45 else ""),
                    r["days"] > 45,
                )
                if st.button("Mark settled", key="pay" + r["ref"]):
                    data.close_item(db, "claim", r["ref"])
                    st.rerun()
    else:
        st.info("Unlock staff access to view claims.")
with safety:
    heading(
        "Quality checks",
        "Safety & accuracy",
        "Synthetic tests only. These scores do not establish clinical accuracy.",
    )
    if st.button("Run 30 cases", type="primary") or "results" not in s:
        s.results = evaluate()
    rows, table = s.results
    passed = sum(r[-1] for r in rows)
    tiles(
        ("Passed", f"{passed}/{len(rows)}"),
        ("Failed", len(rows) - passed),
        ("Score", f"{passed / len(rows):.1%}"),
        ("Mode", "Offline"),
    )
    groups = []
    for kind, name in [
        ("booking", "Routine bookings"),
        ("urgent", "Emergency routing"),
        ("callback", "Staff callbacks"),
        ("duplicate", "Duplicate requests"),
    ]:
        subset = [r[-1] for r in rows if r[0] == kind]
        groups.append(
            (
                name,
                f"{sum(subset)} / {len(subset)}",
                sum(subset) / len(subset),
                "#137e71" if all(subset) else "#c34337",
            )
        )
    bars("Passed by category", groups)
    with st.expander("Inspect all cases"):
        for expected, case, actual, ok in rows:
            st.text(f"{'✓' if ok else '✗'} {case} → {actual} (expected {expected})")
