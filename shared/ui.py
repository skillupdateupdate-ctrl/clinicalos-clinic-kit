import streamlit as st
from backend import database as d, fhir, auth, document_intake as doc
from shared import observability as obs, sovereign_router as router
import json, time


def household(db, ticket):
    auth.authorize(db, ticket, "Desk")
    with st.expander("Household · family follow-ups"):
        mobile = st.text_input("Find by verified caregiver mobile")
        if not mobile:
            return
        try:
            mobile = d.phone(mobile)
        except ValueError:
            st.warning("Enter the full mobile number.")
            return
        members = {
            r[0]: f"{r[1]} · {r[2]} · {r[3] or 'unverified'}"
            for r in db.execute(
                "SELECT p.id,p.name,p.dob,f.relation FROM patients p JOIN households h ON h.id=p.household_id LEFT JOIN family f ON f.patient_id=p.id WHERE h.phone=?",
                (d.phone(mobile),),
            )
        }
        if not members:
            st.info("No members.")
            return
        for pid, label in members.items():
            st.text(label)
            for slot, doctor in db.execute(
                "SELECT slot,doctor FROM appointments WHERE patient_id=? ORDER BY slot DESC LIMIT 5",
                (pid,),
            ):
                st.caption(slot[:16] + " · " + doctor)
            for i, topic, due in db.execute(
                "SELECT id,topic,due FROM reminders WHERE patient_id=? AND done=0 ORDER BY due",
                (pid,),
            ):
                if st.button(f"Complete · {topic} · {due}", key=f"done{i}"):
                    with d.write(db):
                        db.execute("UPDATE reminders SET done=1 WHERE id=?", (i,))
                        d.audit(db, "reminder_completed", i)
                    st.rerun()
        member = st.selectbox("Family member", members.keys(), format_func=members.get)
        topic = st.selectbox(
            "Follow-up", ["Cardiac", "Diabetes", "Neuromuscular", "Vaccination"]
        )
        day = st.date_input("Reminder date")
        if st.button("Save desk reminder"):
            with d.write(db):
                db.execute(
                    "INSERT OR IGNORE INTO reminders(patient_id,topic,due) VALUES(?,?,?)",
                    (member, topic, day.isoformat()),
                )
                d.audit(db, "reminder", member)
            st.rerun()


def slips(db, ticket, visit):
    with st.expander("Document intake · doctor review"):
        st.caption(
            "De-identified files only. Confirm all transcribed values against source. PDF reads page one, text layer only."
        )
        choice = st.selectbox("Source", ["Manual / upload", *doc.SLIPS])
        file = st.file_uploader(
            "Slip",
            type=["jpg", "jpeg", "png", "pdf"],
            max_upload_size=4,
            key=f"slip{visit}",
        )
        vision = st.checkbox("Use configured local Ollama vision for images")
        key = f"transcript-{visit}-{choice}"
        if file and st.button("Transcribe"):
            try:
                st.session_state[key] = doc.read_file(
                    file.getvalue(), file.name.lower().endswith(".pdf"), vision
                )
            except Exception:
                st.warning("Cannot transcribe. Enter text manually.")
        text = st.text_area(
            "Label: value per line", value=doc.SLIPS.get(choice, ""), key=key
        )
        if st.button("Stage recognized lines"):
            try:
                doc.stage(db, ticket, visit, text)
            except ValueError as e:
                st.error(str(e))
        for i, line, state in db.execute(
            "SELECT id,content,state FROM drafts WHERE visit=?", (visit,)
        ):
            st.text(f"#{i} · {state} · {line}")
            if ticket["role"] == "doctor" and state == "PENDING_DOCTOR_REVIEW":
                edited = st.text_input("Verified transcription", line, key=f"edit{i}")
                if st.button(
                    "Approve" if edited == line else "Edit & approve", key=f"approve{i}"
                ):
                    try:
                        doc.approve(db, ticket, i, edited)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
        for day, area, colors in db.execute(
            "SELECT day,area,colors FROM wounds WHERE visit=? ORDER BY day", (visit,)
        ):
            st.text(f"{day} · {area:.2f} mm² · RGB proxy R/Y/B/other % {colors}")


def readiness(db):
    mode = fhir.profile(db)
    with st.expander("Pre-submission claim readiness · " + mode):
        st.caption(
            "Local completeness check only. Use fictional codes. No payer submission."
        )
        values = {
            k: st.text_input(k.replace("_", " ").title(), key="check" + k)
            for k in fhir.checklist(mode, {})
        }
        if st.button("Check missing fields"):
            missing = fhir.checklist(mode, values)
            st.info(
                "Missing · " + ", ".join(missing)
                if missing
                else "Fields populated. Verify codes and coverage with payer."
            )
            st.json(fhir.stubs(mode, values))


def settings(db, ticket):
    auth.authorize(db, ticket, "Admin")
    mode = st.radio(
        "Local profile · mapping preview",
        fhir.PROFILES,
        index=fhir.PROFILES.index(fhir.profile(db)),
    )
    if st.button("Save profile"):
        with d.write(db):
            db.execute("INSERT OR REPLACE INTO settings VALUES('profile',?)", (mode,))
            d.audit(db, "profile", mode)
        st.rerun()


@st.fragment(run_every="15s")
def health(ticket):
    if (
        time.time() >= ticket["until"]
        or not ticket["active"]
        or ticket["role"] != "admin"
    ):
        return
    st.subheader("System Health & Telemetry")
    m = obs.signals.summary()
    st.caption("Public intake · this process · last 2,000 requests")
    for col, (k, v) in zip(
        st.columns(4),
        [
            ("P50 ms", m["p50"]),
            ("P99 ms", m["p99"]),
            ("Requests/min", m["rpm"]),
            ("Error rate", f"{m['errors']:.1%}"),
        ],
    ):
        col.metric(k, v)
    st.write(f"Throttled · {m['throttled']}")
    st.text(
        " · ".join(
            f"{n} {'open' if c.until > time.monotonic() else 'ready'} ({c.failures})"
            for n, c in router.breakers.items()
        )
    )
    if m["recent"]:
        st.dataframe(m["recent"], hide_index=True)
