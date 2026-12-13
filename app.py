import json
import os
import sqlite3
import time
from datetime import date, datetime, timedelta
from io import BytesIO
from uuid import uuid4

from shared import spine, ui, sovereign_router, observability as obs
import qrcode
import requests
import streamlit as st

from backend import claims as claims_view
from backend import access, fhir, auth, backup, research_export
from backend import database as data
from backend.triage_agent import REPLIES, route
from evals.run_evals import evaluate
from studio import bars, header, heading, notice, tiles

st.set_page_config(page_title="ClinicalOS · Clinic Kit", page_icon="🩺", layout="wide")
s = st.session_state
demo = os.getenv("CLINICALOS_DEMO_MODE", "").lower() == "true"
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
    try:
        db = spine.connect()
    except (ValueError, RuntimeError, sqlite3.Error):
        st.error(
            "Storage unavailable. Check clinic ID, database credentials and connection. Contact reception directly. Emergency in India? Call 112."
        )
        st.stop()

try:
    auth.bootstrap(db, demo)
except ValueError as exc:
    header(status="Setup required")
    st.error(str(exc))
    st.caption(
        "Use Streamlit Settings → Secrets. Never enter credentials in the patient form."
    )
    st.stop()
db.actor = ("public", "intake")
view = st.query_params.get("view", "")
staff = view == "staff"
header(
    status=(
        "Demo" if demo else "Turso" if os.getenv("TURSO_DATABASE_URL") else "SQLite"
    )
    + ("  /  Staff" if staff else "  /  Intake")
)
if demo:
    st.caption("Demo · Fictional data only · Refresh resets this session · IST")
if not demo and os.getenv("ALLOW_SYNTHETIC") == "true":
    st.warning(
        "Persistent pilot · Fictional data only. Entries are saved. Do not submit patient information."
    )
if staff:
    try:
        role = auth.authorize(db, s.get("ticket"))
    except PermissionError:
        heading(
            "Private workspace", "Staff sign-in", "Use your individual clinic account."
        )
        if demo:
            st.info(
                "Isolated demo · Username admin, doctor, reception or lab_tech · Password "
                + auth.DEMO
            )
        with st.form("login", clear_on_submit=True):
            username = st.text_input("Username", max_chars=40)
            password = st.text_input("Password", type="password", max_chars=256)
            if st.form_submit_button("Unlock", type="primary"):
                ticket = auth.login(db, username, password)
                if ticket:
                    s.ticket = ticket
                    s.until = ticket["until"]
                    s.tenant = ticket["tenant"]
                    st.rerun()
                st.error(
                    "Access denied. Five failed attempts lock this account for five minutes."
                )
        if st.button("Patient intake"):
            st.query_params.clear()
            st.rerun()
        st.stop()
    with st.container(horizontal=True, vertical_alignment="center"):
        if st.button("Lock desk", icon=":material/lock:"):
            data.audit(db, "logout", "session")
            s.ticket["active"] = False
            for k in list(s):
                if k != "demo_db":
                    del s[k]
            st.rerun()
        if role != "lab_tech" and st.button("Patient intake"):
            s.ticket["active"] = False
            st.query_params.clear()
            st.rerun()
        st.caption(f"{s.ticket['name']} · {role} · 15 min session · IST")
    allowed = auth.ROLES[role]
    panels = dict(zip(allowed, st.tabs(allowed)))

    def panel(name):
        auth.authorize(db, s.ticket, name)
        return panels[name]

    @st.fragment(run_every="20s")
    def guard():
        if time.time() >= s.get("until", 0):
            st.rerun()

    guard()
else:
    s.get("ticket", {})["active"] = False
    s.pop("until", None)
    s.pop("tenant", None)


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
    s.pop("chat", None)
    s.pop("confirmed", None)
    with obs.signals.request() as trace:
        wait = obs.bucket.take(
            st.context.ip_address or s.setdefault("session", uuid4().hex)
        )
        if wait:
            trace["status"] = "limited"
            if route(message) == "urgent":
                urgent_box.error(REPLIES["urgent"])
            st.warning(
                f"Not submitted. Retry after {wait}s. For an emergency call 112 now."
            )
            return
        try:
            kind = sovereign_router.route(db, message, demo=demo)
        except ValueError as exc:
            trace["status"] = "blocked"
            st.warning(str(exc))
            return
        deliver(message, kind, trace)


def deliver(message, kind, trace):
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
            trace["status"] = "error"
            st.error("Desk unavailable. Contact the clinic directly.")


if not staff:
    urgent_box = st.empty()
    heading(
        "Patient & caregiver",
        "Book a visit · అపాయింట్మెంట్",
        "Book a visit or leave a question for reception. English and తెలుగు supported.",
    )
    notice(
        "Emergency? Call 112 now. అత్యవసరమైతే వెంటనే 112కు కాల్ చేయండి. This form cannot dispatch help.",
        True,
    )
    if not demo and (
        os.getenv("AI_PROVIDER", "offline") != "offline"
        or os.getenv("ROUTE_FAST_INTAKE")
    ):
        st.warning("Messages go to a configured AI service. Omit identifying details.")
    left, right = st.columns([1.25, 1], gap="medium")
    with left, st.container(key="contact"):
        st.markdown("#### Contact reception")
        st.text_input(
            "Caregiver mobile · ఫోన్ నంబర్",
            placeholder="+91 9XXXX XXXXX",
            key="mobile",
            max_chars=20,
            help="Required to book a visit or receive a callback.",
        )
        with st.form("ask", clear_on_submit=True, border=False):
            message = st.text_input(
                "Your message · మీ ప్రశ్న",
                placeholder="I'd like to book a visit",
                max_chars=1000,
            )
            if st.form_submit_button(
                "Send inquiry · పంపండి", type="primary", width="stretch"
            ):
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
                "Fees · ఫీజు",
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
            st.warning(REPLIES[kind] + " · సిబ్బంది తిరిగి కాల్ చేయడానికి ఫోన్ నంబర్ ఇవ్వండి.")
            st.caption(
                "If you omitted a valid mobile number, add it and send again, or contact the clinic directly."
            )
        else:
            st.success(REPLIES[kind])
        if kind == "booking" and "confirmed" not in s:
            with st.container(border=True):
                st.markdown("#### Schedule a visit")
                name = st.text_input("Patient name · రోగి పేరు", max_chars=90)
                relation = st.selectbox(
                    "Relationship to caregiver · బంధం",
                    ["self", "parent", "child", "spouse"],
                )
                dob = st.date_input(
                    "Date of birth · పుట్టిన తేదీ",
                    None,
                    min_value=date(1900, 1, 1),
                    max_value=data.now().date(),
                )
                doctor = st.selectbox(
                    "Provider · విభాగం",
                    data.DOCTORS,
                    filter_mode=None,
                    format_func=lambda x: (
                        x
                        + " · "
                        + dict(zip(data.DOCTORS, ["వైద్యం", "దంత వైద్యం", "పరీక్షలు"]))[x]
                    ),
                )
                day = st.date_input(
                    "Visit date · తేదీ (IST)",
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
                    "Available time · సమయం",
                    [v for v in slots if v > data.now() and v.isoformat() not in taken],
                    filter_mode=None,
                    format_func=lambda v: v.strftime("%I:%M %p"),
                )
                if st.button(
                    "Confirm appointment · ఖరారు చేయండి",
                    type="primary",
                    width="stretch",
                    disabled=not slot,
                ):
                    try:
                        if dob is None:
                            raise ValueError("Enter the patient's date of birth.")
                        ident = data.book(
                            db,
                            name,
                            s.mobile,
                            dob,
                            doctor,
                            slot,
                            s.request_id,
                            relation,
                        )
                        s.confirmed = f"Booked · ఖరారైంది · #{ident} · {doctor} · {slot:%d %b %Y, %I:%M %p} IST"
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

    with st.expander("Reception QR · స్కాన్ చేయండి"):
        try:
            url = access.intake_url(
                os.getenv("CLINIC_PUBLIC_URL")
                or st.context.url
                or "http://localhost:8501"
            )
            png = BytesIO()
            qrcode.make(url, box_size=14, border=4).save(png, format="PNG")
            st.image(png.getvalue(), width=210)
            st.code(url, language=None, wrap_lines=True)
            st.download_button(
                "Print QR · Download PNG",
                png.getvalue(),
                "clinic-intake.png",
                "image/png",
            )
            st.caption(
                "Scan on another phone before printing. Localhost works only on this device. Demo sessions are separate."
            )
        except ValueError as exc:
            st.warning(str(exc))
    if view != "intake" and st.button("Staff sign-in", icon=":material/lock:"):
        st.query_params["view"] = "staff"
        st.rerun()
    st.stop()


def download(ident, local, expires, ticket, tenant):
    if not ticket["active"] or time.time() >= expires:
        raise PermissionError("Sign in again")

    if local is not None:
        auth.authorize(local, ticket, "Lab Reports")
        return json.dumps(data.bundle(local, ident), indent=2)
    from contextlib import closing

    with closing(spine.connect()) as conn:
        auth.authorize(conn, ticket, "Lab Reports")
        if str(fhir.namespace(conn)) != tenant:
            raise PermissionError("Clinic changed")
        return json.dumps(data.bundle(conn, ident), indent=2)


@st.fragment(run_every="10s" if staff else None)
def queue():
    if time.time() >= s.get("until", 0):
        st.rerun()

    if demo:
        render_queue(s.demo_db)
    else:
        from contextlib import closing

        with closing(spine.connect()) as conn:
            if str(fhir.namespace(conn)) != s.tenant:
                st.rerun()
            render_queue(conn)


def render_queue(db):
    try:
        auth.authorize(db, s.ticket, "Desk")
    except PermissionError:
        st.rerun()
    for alert in db.execute(
        """SELECT n.*,p.name FROM neuro_events n JOIN appointments a ON a.id=n.visit_id JOIN patients p ON p.id=a.patient_id WHERE priority>0 AND ack_time IS NULL ORDER BY priority DESC,n.id"""
    ):
        if alert["priority"] == 2:
            st.error(
                "Urgent respiratory flag · Alert the doctor and seek emergency care immediately. India 112."
            )
        else:
            st.warning("RAKSHA · Clinical review requested")
        st.text(
            f"Visit #{alert['visit_id']} · {alert['name']} · {alert['created']} UTC"
        )
        if role in ("doctor", "admin") and st.button(
            "Acknowledge", key=f"ack{alert['id']}"
        ):
            fhir.acknowledge(db, s.ticket, alert["id"])
            st.rerun()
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
    provider = c2.selectbox(
        "Filter provider", ["All providers", *data.DOCTORS], filter_mode=None
    )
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
                late = (
                    data.now().replace(tzinfo=None) - datetime.fromisoformat(r["due"])
                ).total_seconds()
                if late > 0:
                    st.error(
                        f"Callback overdue · {int(late // 60)} min · Due {r['due']}"
                    )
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
    if matches:
        lang = st.radio("WhatsApp confirmation", ["English", "తెలుగు"], horizontal=True)
        st.caption(
            "Verify the number and consent before sending. Demo leaves recipient blank."
            if demo
            else "Verify consent and recipient. WhatsApp opens a draft only."
        )
    linked = dict(
        db.execute(
            "SELECT visit_id,COUNT(*) FROM diagnostic_reports d JOIN appointments a ON a.id=d.visit_id WHERE a.slot LIKE ? GROUP BY visit_id",
            (selected.isoformat() + "%",),
        ).fetchall()
    )
    for r in matches:
        with st.container(border=True):
            info, export = st.columns([2, 1])
            info.markdown(
                f"**{r['slot'][11:16]}** &nbsp; · &nbsp; {r['doctor']} &nbsp; · &nbsp; #{r['id']}"
            )
            info.text(f"{r['name'].title()} · {r['phone']} · DOB {r['dob']}")
            if r["id"] in linked:
                info.info(
                    f"{linked[r['id']]} preliminary lab report(s) · Check Lab Reports"
                )
            export.link_button(
                "WhatsApp",
                access.whatsapp(r, lang == "తెలుగు", demo),
                icon=":material/chat:",
                width="stretch",
            )
            if role == "reception":
                continue
            if r["abha_number"]:
                info.caption("ABHA linked · •••• " + r["abha_number"][-4:])
            else:
                with (
                    info.expander("Link optional ABHA"),
                    st.form("abha" + str(r["id"]), clear_on_submit=True),
                ):
                    abha = st.text_input("14 digits", max_chars=14)
                    consent = st.checkbox("Identity and consent checked")
                    if st.form_submit_button("Link ABHA"):
                        try:
                            if not consent:
                                raise ValueError("Verify identity and consent first.")
                            data.set_abha(db, r["patient_id"], abha)
                            st.rerun()
                        except ValueError as exc:
                            st.error(str(exc))
            export.download_button(
                "↓ FHIR R4",
                lambda i=r["id"], local=db if demo else None, expires=s.until, ticket=s.ticket, tenant=s.tenant: (
                    download(i, local, expires, ticket, tenant)
                ),
                file_name=f"visit-{r['id']}.json",
                mime="application/fhir+json",
                key=f"dl{r['id']}",
            )


if "Desk" in panels:
    with panel("Desk"):
        if staff:
            queue()
            ui.household(db, s.ticket)
        else:
            st.info("Unlock staff access to view appointments and alerts.")
if "Claims" in panels:
    with panel("Claims"):
        ui.readiness(db)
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
                    for (label, _, _, color), value in zip(
                        buckets, amounts, strict=True
                    )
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
            if "claim_result" in s:
                changed, reference = s.pop("claim_result")
                if changed:
                    st.success(f"Settlement recorded for {reference}.")
                else:
                    st.warning("Claim changed or already settled. Check the latest list.")
            if claims:
                with st.expander("Shift handover · all pending claims"):
                    st.caption("All payers before filters. No individual references. Keep totals private.")
                    summary = claims_view.payer_summary(claims)
                    st.dataframe(summary, hide_index=True, width="stretch")
                    today = data.now().date()
                    st.download_button(
                        "Download payer totals · CSV",
                        claims_view.handover_csv(summary, today),
                        f"claims-summary-{today}.csv",
                        "text/csv",
                    )
            st.markdown("#### Follow-up list")
            left, right = st.columns(2)
            payer = left.selectbox("Payer filter", ["All payers", *data.SCHEMES])
            age = right.selectbox("Age filter", claims_view.AGES)
            term = left.text_input("Find claim reference", max_chars=40)
            order = right.selectbox("Sort claims", claims_view.ORDERS)
            shown = claims_view.worklist(claims, payer, age, term, order)
            if shown:
                total = sum(r["rupees"] for r in shown)
                st.write(f"Showing {len(shown)} of {len(claims)} pending · ₹{total:,}")
                st.caption("Day 45 is the last day before the clinic flags a claim overdue.")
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
                    with st.popover("Review settlement"):
                        st.text(f"{r['ref']} · {r['scheme']} · ₹{r['rupees']:,}")
                        st.caption("Confirm only after verifying full payment. This removes the claim from pending.")
                        if st.button("Mark settled", key="pay" + r["ref"]):
                            changed = data.settle_claim(db, s.ticket, r["ref"], r["rupees"])
                            s.claim_result = (changed, r["ref"])
                            st.rerun()
        else:
            st.info("Unlock staff access to view claims.")
if "Lab Reports" in panels:
    with panel("Lab Reports"):
        heading(
            "HemoScanQuantum / RAKSHA",
            "Reports & alerts",
            "Preliminary measurements only. Verify identity and source before linking.",
        )
        reports = db.execute(
            """SELECT r.*,p.name FROM diagnostic_reports r JOIN patients p ON p.id=r.patient_id ORDER BY r.id DESC LIMIT 100"""
        ).fetchall()
        visits = db.execute(data.QUEUE + " ORDER BY a.slot DESC").fetchall()
        if not visits:
            notice("Book a visit before importing a lab report.")
        else:
            options = {
                v[
                    "id"
                ]: f"#{v['id']} · {v['name'].title()} · {v['dob']} · {v['slot'][:16]} · {v['doctor']}"
                for v in visits
            }
            visit = st.selectbox(
                "1   Select visit · Verify name, birth date and time",
                list(options),
                format_func=options.get,
            )
            row = next(v for v in visits if v["id"] == visit)
            st.text(options[visit])
            st.caption(
                "2   Copy this code into HemoScan, Wound-Scan or RAKSHA → ClinicalOS handoff. Treat it as confidential."
            )
            st.code(spine.register(db, visit), language=None, wrap_lines=True)
            ui.slips(db, s.ticket, visit)
            with st.form(f"lab-{visit}", clear_on_submit=True):
                upload = st.file_uploader(
                    "3   DiagnosticReport, Flag, Observation or RAKSHA Bundle · JSON up to 64 KB",
                    type="json",
                    max_upload_size=1,
                )
                pasted = st.text_area("Or paste report JSON", max_chars=65536)
                reader = st.text_input(
                    "Actual interpreting practitioner, if reviewed", max_chars=100
                )
                verified = st.checkbox("I checked the source, patient and visit")
                if st.form_submit_button("Link report", type="primary"):
                    try:
                        if (
                            not verified
                            or (upload and pasted)
                            or (upload and upload.size > 65536)
                        ):
                            raise ValueError(
                                "Verify the visit and submit one report up to 64 KB."
                            )
                        kind, ident = fhir.ingest(
                            db,
                            visit,
                            upload.getvalue() if upload else pasted,
                            reader,
                            demo or os.getenv("ALLOW_SYNTHETIC") == "true",
                        )
                        s.receipt = f"{kind} #{ident} linked to visit #{visit}"
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
        if "receipt" in s:
            st.success(s.pop("receipt"))
        with st.expander("RAKSHA · Recent 100 events"):
            for event in db.execute(
                "SELECT * FROM neuro_events ORDER BY id DESC LIMIT 100"
            ):
                st.text(
                    f"Visit #{event['visit_id']} · {event['created']} UTC · {event['ack_by'] or 'No acknowledgment'}"
                )
                st.json(json.loads(event["values_json"]))
        st.markdown("#### Recent reports · Latest 100")
        if not reports:
            notice(
                "No linked reports yet. Use a synthetic field for the demo."
                if demo
                else "No linked reports yet."
            )
        for r in reports:
            with st.container(border=True):
                st.text(
                    f"Visit #{r['visit_id']} · {r['name'].title()} · {r['created']} UTC"
                )
                st.text(r["summary"])
                m = json.loads(r["morphometry"])
                tiles(
                    ("Candidates", m["count"]),
                    ("Diameter", f"{m['diameter']:.2f} µm"),
                    ("Circularity", f"{m['circularity']:.3f}"),
                    ("Pallor", f"{m['pallor']:.1%}"),
                )
                st.caption(f"Scale {m['scale']} µm/px · Preliminary · Export from Desk")
if "Safety" in panels:
    with panel("Safety"):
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

if "Audit Log" in panels:
    with panel("Audit Log"):
        heading("Accountability", "Audit log", "Append-only events · IST · Latest 250")
        rows = db.execute(
            "SELECT ist,actor,role,event,record_id FROM audit_logs ORDER BY id DESC LIMIT 250"
        ).fetchall()
        st.dataframe(
            [
                dict(zip(["IST", "Account", "Role", "Action", "Record"], r))
                for r in rows
            ],
            hide_index=True,
        )
if "Backups" in panels:
    with panel("Backups"):
        heading(
            "Recovery",
            "Encrypted snapshot",
            "Contains all accounts and records. Keep your passphrase separately.",
        )
        with st.form("backup", clear_on_submit=True):
            phrase = st.text_input("Recovery passphrase", type="password")
            confirm = st.text_input("Repeat passphrase", type="password")
            create = st.form_submit_button("Encrypt and prepare")
        if create:
            try:
                if phrase != confirm:
                    raise ValueError("Passphrases differ")
                encrypted = backup.encrypt(db, s.ticket, phrase)
                st.download_button(
                    "Save encrypted backup",
                    encrypted,
                    "clinic.enc.json",
                    "application/json",
                )
            except ValueError as exc:
                st.error(str(exc))
if "Research" in panels:
    with panel("Research"):
        heading(
            "Controlled release",
            "Research export",
            "Pseudonymous data can still identify people. Obtain ethics approval and permission before use.",
        )
        key = os.getenv("RESEARCH_KEY", "")
        if demo:
            if "demo_key" not in s:
                s.demo_key = uuid4().hex
            key = s.demo_key
        if len(key) < 32:
            st.info("Set a project-specific RESEARCH_KEY in Secrets.")
        else:

            def release(conn, ticket, secret, index):
                return research_export.build(conn, ticket, secret)[index]

            for i, file in enumerate(["research_bundle.csv", "deidentified_fhir.json"]):

                def fetch(i=i, local=db if demo else None, ticket=s.ticket, secret=key):
                    from contextlib import closing

                    if local is not None:
                        return release(local, ticket, secret, i)
                    with closing(spine.connect()) as fresh:
                        return release(fresh, ticket, secret, i)

                st.download_button(
                    file, fetch, file, "text/csv" if i == 0 else "application/fhir+json"
                )
if "Admin" in panels:
    with panel("Admin"):
        ui.health(s.ticket)
        ui.settings(db, s.ticket)
        heading(
            "Access control",
            "Staff accounts",
            "One login per staff member. Disable access when a team member leaves.",
        )
        with st.form("new", clear_on_submit=True):
            new = st.text_input("New username", max_chars=40)
            secret = st.text_input("New password", type="password", max_chars=256)
            position = st.selectbox(
                "Role", ["reception", "doctor", "lab_tech", "admin"]
            )
            if st.form_submit_button("Create account"):
                try:
                    with data.write(db):
                        auth.add(db, new, secret, position)
                    st.success("Created")
                except (ValueError, sqlite3.IntegrityError):
                    st.error("Check unique username and password length (12–256).")
        for account in db.execute(
            "SELECT username,role FROM staff_accounts WHERE active=1"
        ):
            if account[0] != s.ticket["name"] and st.button(
                f"Disable {account[0]} · {account[1]}"
            ):
                with data.write(db):
                    db.execute(
                        "UPDATE staff_accounts SET active=0,revision=revision+1 WHERE username=?",
                        (account[0],),
                    )
                    data.audit(db, "disabled", account[0])
                st.rerun()
        st.subheader("Verified restore")
        st.warning(
            "Restores to an isolated, unencrypted SQLite file. Use only on a protected device. Active data stays unchanged."
        )
        with st.form("restore", clear_on_submit=True):
            blob = st.file_uploader("Encrypted backup", type="json", max_upload_size=34)
            password = st.text_input("Backup passphrase", type="password")
            restore = st.form_submit_button("Verify and restore to new file")
        if restore and blob:
            try:
                result = backup.verify(db, s.ticket, blob.getvalue(), password)
                st.download_button(
                    "Download restored database",
                    result,
                    "restored.sqlite3",
                    "application/octet-stream",
                )
            except ValueError as exc:
                st.error(str(exc))
