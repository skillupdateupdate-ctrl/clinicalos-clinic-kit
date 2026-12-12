import sys
sys.path.insert(0, '.')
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

st.set_page_config(
    page_title="ClinicalOS • Clinic Kit", page_icon="🩺", layout="centered"
)
st.html("""<style>
.block-container{max-width:900px;padding:3rem 1rem 4rem}
header[data-testid=stHeader]{background:transparent;height:2rem}
.brand{background:linear-gradient(115deg,#103744,#075c58);color:white;padding:22px 24px;border-radius:18px}
.brand strong{font-size:1.6rem;letter-spacing:-.8px}.brand small{color:#9de6d5;letter-spacing:1.5px}
.brand span{float:right;border:1px solid #96d5ca;border-radius:30px;padding:4px 10px;font-size:.75rem}
.stTabs [role=tablist]{gap:1.4rem;overflow-x:auto}
.stTabs [role=tab]{min-height:46px}
.stButton button,.stDownloadButton button{min-height:44px;border-radius:12px}
@media(max-width:540px){.stTabs [role=tablist]{gap:.8rem}.brand{padding:16px}
.brand strong{font-size:1.3rem}.stTabs [role=tab] p{font-size:14px}}
</style>""")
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
    db = s.demo_db
else:
    db = data.connect(os.getenv("CLINIC_DB", "clinic.sqlite3"))
staff = demo or s.get("staff", False)
st.html(f"""<div class="brand"><span>{"DEMO" if demo else "STAFF" if staff else "INTAKE"}</span>
<small>✚ &nbsp; CLINICALOS</small><br><strong>Clinic Kit</strong> &nbsp; v1.0</div>""")
if demo:
    st.caption(
        "Private session demo · Use fictional details only. Refresh resets your data."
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
    st.subheader("How can we help?")
    st.caption(
        "Scheduling only · For an emergency in India call 112 immediately. This chat cannot dispatch help."
    )
    if not demo and os.getenv("AI_PROVIDER", "offline") != "offline":
        st.warning("Messages go to a configured AI service. Omit identifying details.")
    st.text_input(
        "Caregiver mobile · needed for callbacks",
        placeholder="+91 9XXXX XXXXX",
        key="mobile",
        max_chars=20,
    )
    if demo:
        with st.container(horizontal=True):
            for label, msg in [
                ("Book visit", "Book an appointment"),
                ("తెలుగు", "డాక్టర్ అపాయింట్మెంట్ కావాలి"),
                ("Emergency", "Chest pain"),
                ("అత్యవసరం", "ఊపిరి ఆడటం లేదు"),
                ("Ask fees", "What are your fees?"),
            ]:
                if st.button(label):
                    handle(msg)
    with st.form("ask", clear_on_submit=True):
        message = st.text_input(
            "Your message · English / తెలుగు",
            placeholder="I'd like to book a visit",
            max_chars=1000,
        )
        if st.form_submit_button("Send inquiry", width="stretch") and message.strip():
            handle(message)
    if "chat" in s:
        msg, kind = s.chat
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
    if st.button("Clear intake"):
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
    st.subheader("Reception queue")
    st.caption(
        "All times IST · Alerts stay open until acknowledged. Emergency services are never called automatically."
    )
    for r in db.execute("""SELECT *,datetime(created,'+330 minutes') AS local,
            datetime(created,'+340 minutes') AS due FROM inquiries WHERE done=0
            ORDER BY kind='urgent' DESC,created""").fetchall():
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
    selected = st.date_input(
        "Queue date",
        data.now().date() + timedelta(days=1) if demo else data.now().date(),
    )
    visits = db.execute(
        data.QUEUE + " WHERE a.slot LIKE ? ORDER BY a.slot",
        (selected.isoformat() + "%",),
    ).fetchall()
    st.caption(f"{len(visits)} scheduled · 30 minutes per visit")
    for r in visits:
        with st.container(border=True):
            st.write(f"**{r['slot'][11:16]}** · {r['doctor']} · #{r['id']}")
            st.text(f"{r['name'].title()} · {r['phone']} · DOB {r['dob']}")
            st.download_button(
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
        st.subheader("Pending claims")
        claims = data.pending(db)
        late = [r for r in claims if r["days"] > 45]
        st.metric("Outstanding beyond 45 days", f"₹{sum(r['rupees'] for r in late):,}")
        st.caption(
            f"{len(late)} overdue · {len(claims)} pending · Calendar days since filing"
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
        for r in claims:
            with st.container(border=True):
                st.markdown(f"**{r['scheme']}** · {r['ref']} · ₹{r['rupees']:,}")
                (st.warning if r["days"] > 45 else st.caption)(
                    f"{r['days']} days · Filed {r['filed']}"
                )
                if st.button("Mark settled", key="pay" + r["ref"]):
                    data.close_item(db, "claim", r["ref"])
                    st.rerun()
    else:
        st.info("Unlock staff access to view claims.")
with safety:
    st.subheader("Safety & accuracy")
    st.caption(
        "30 synthetic offline checks · No clinic records used. This is not clinical validation."
    )
    if st.button("Run 30 cases", type="primary") or "results" not in s:
        s.results = evaluate()
    rows, table = s.results
    st.markdown(table)
    with st.expander("Inspect all cases"):
        for expected, case, actual, ok in rows:
            st.text(f"{'✓' if ok else '✗'} {case} → {actual} (expected {expected})")
