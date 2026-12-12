import sys
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[1]),
]
from shared import spine
from uuid import uuid4
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fpdf import FPDF
from PIL import Image
import cv2
import streamlit as st
from core.sample_generator import CASES, pair
from core.ocular_morphometry import decode, compare
from core.nocturnal_risk import evaluate, TIERS, EMERGENCY
from core.fhir_handoff import bundle
from evals.run_neuro_eval import run

NOTICE = "Research & Early-Warning Support Only — Not a Diagnostic Device"
st.set_page_config(page_title="RAKSHA · Neuro-Alert", page_icon="◉")
st.html("""<style>.block-container{padding:3.5rem 1rem}.band{padding:24px;background:radial-gradient(circle at 95% 50%,#194e60,#102738 55%,#091a30);border-radius:18px;color:#74e7d7;letter-spacing:2px;font:600 12px monospace}.band strong{display:block;font:700 34px sans-serif;color:white;letter-spacing:-1px;margin:10px 0}.stTabs [role=tab]{min-height:46px;flex:1}.stTabs [role=tablist]{gap:4px}button{min-height:44px}</style>
<div class="band">PROJECT RAKSHA &nbsp; / &nbsp; 01<strong>Neuro-Alert</strong>OCULAR &nbsp; + &nbsp; NIGHT REVIEW</div>""")
st.caption(NOTICE)
st.warning(
    "Breathing or severe swallowing difficulty? "
    + EMERGENCY
    + " శ్వాస ఇబ్బంది ఉంటే వెంటనే 112కు కాల్ చేయండి."
)
eye, night, send, bench = st.tabs(["Eyes", "Night", "Handoff", "Checks"])
metrics = {}
frames = []
with eye:
    st.subheader("Compare two existing photos")
    st.caption(
        "Use matched frontal images, same lighting, gaze and camera orientation. No exercise required. Cloud uploads go to the host. Use synthetic data only on public hosting."
    )
    mode = st.radio(
        "Source", ["Demo", "Gallery", "Camera", "No images"], horizontal=True
    )
    if mode == "Demo":
        frames = pair(st.selectbox("Synthetic fixture", CASES))
    elif mode != "No images":
        st.info(
            "Crop a level strip showing both eyes. Use a local installation for private images."
        )
        items = [
            st.camera_input(label)
            if mode == "Camera"
            else st.file_uploader(label, type=["jpg", "jpeg", "png"])
            for label in ("Baseline", "Follow-up / post-gaze")
        ]
        if all(items):
            try:
                frames = [decode(i.getvalue()) for i in items]
            except (OSError, ValueError, Image.DecompressionBombError):
                st.error(
                    "Use two readable JPEG or PNG files up to 8 MB and 16 MP each."
                )
    if frames:
        try:
            a, b, delta = compare(*frames)
            for label, r in zip(("Baseline", "Follow-up"), (a, b)):
                st.image(
                    r["overlay"],
                    caption=label + " · Iris width in cyan, lid gap in gold",
                    width="stretch",
                )
                st.text(
                    f"MRD1 proxy   L {r['mrd'][0]:.3f}   R {r['mrd'][1]:.3f}    Gap difference {r['asymmetry']:.3f}"
                )
            st.info(
                f"Change from baseline · Image left {delta[0]:+.3f} · Right {delta[1]:+.3f}"
            )
            st.caption(
                "Ratios in iris diameters. Positive change means smaller estimated opening. Image sides may be mirrored. Pupil centre substitutes for the corneal reflex. Verify both overlays."
            )
            if mode == "Demo" or st.checkbox(
                "Both overlays match the iris and lid margins"
            ):
                metrics = dict(
                    zip(
                        [
                            "mrd-left",
                            "mrd-right",
                            "asymmetry",
                            "delta-left",
                            "delta-right",
                        ],
                        [*b["mrd"], b["asymmetry"], *delta],
                    )
                )
        except (ValueError, cv2.error, IndexError, AttributeError):
            st.warning(
                "Unable to verify both eyes. No measurement exported. Check crop, light and contrast."
            )
with night:
    st.subheader("Evening check · రాత్రి సమీక్ష")
    st.caption(
        "Illustrative rules only. No live monitoring. Normal wearable values cannot rule out danger."
    )
    dysp = st.checkbox("Short of breath or trouble lying flat · ఊపిరి ఇబ్బంది")
    swallow = st.checkbox("Severe trouble swallowing · మింగడం చాలా కష్టం")
    cough = st.radio(
        "Cough strength · దగ్గు బలం", ["Usual", "Weak", "Ineffective"], horizontal=True
    )
    fatigue = st.slider("Evening fatigue · అలసట", 0, 10, 2)
    spo = st.number_input(
        "SpO₂ nadir % · కనిష్ఠ ఆక్సిజన్", 0, 100, value=98 if mode == "Demo" else None
    )
    drift = st.number_input(
        "Resting pulse change (bpm) · నాడి మార్పు",
        -150,
        150,
        value=0 if mode == "Demo" else None,
    )
    travel = st.checkbox("Recent travel · ప్రయాణం")
    infection = st.checkbox("Recent infection · ఇన్ఫెక్షన్")
    outcome = evaluate(fatigue, dysp, cough, spo, drift, travel, infection, swallow)
    tier = outcome["tier"]
    (st.info, st.warning, st.error)[tier](
        TIERS[tier] + " · " + ("సాధారణం", "వైద్య సమీక్ష అవసరం", "అత్యవసరం")[tier]
    )
    st.write(" · ".join(outcome["reasons"]))
    if tier == 2:
        st.error(EMERGENCY)
    elif tier:
        st.warning(
            "Contact a clinician promptly. Seek emergency care for worsening symptoms."
        )
    st.caption(
        "Two points trigger review. Urgent rules override scores. Neither score nor photos establish safety."
    )
    metrics.update(fatigue=fatigue, tier=tier)
if tier == 2:
    st.error(EMERGENCY)
with send:
    st.subheader("ClinicalOS handoff")
    st.caption(
        "Demo generates synthetic records. No images or names in JSON. Downloading a file does not alert a clinician."
    )
    st.write(TIERS[tier])
    st.json(metrics)
    if "episode" not in st.session_state:
        st.session_state.episode = uuid4().hex
    if st.button("Start a distinct alert for a new check-in"):
        st.session_state.episode = uuid4().hex
    st.caption(
        "A repeat download of unchanged results keeps the same IDs. Start a new alert only for a separate event."
    )
    code = st.text_input(
        "Paste the visit code from Lab Reports", max_chars=80, key="link" + mode
    )
    if code:
        try:
            payload = bundle(code, metrics, mode == "Demo", st.session_state.episode)
            from backend.database import now

            day = st.date_input(
                "Observation date (IST)", value=now().date(), max_value=now().date()
            )
            pulse = st.number_input("Resting pulse · bpm", 30, 240, value=None)
            st.caption(
                "One baseline entry/day. After five prior days, unusual changes trigger high-priority desk review. Experimental only. No automatic dispatch."
            )

            def send(db, t):
                if pulse is not None and spo is not None and "mrd-left" in metrics:
                    status = spine.longitudinal(
                        db, t, code, day, metrics, pulse, spo, bundle, mode == "Demo"
                    )
                    if status["drift"]:
                        st.warning(
                            "High-priority desk review · " + ", ".join(status["drift"])
                        )
                    st.write(status)
                else:
                    st.write(spine.submit(db, t, code, payload, mode == "Demo"))
                st.success("Desk handoff recorded")

            spine.bridge(send)
            st.download_button(
                "Download Flag + Observations",
                json.dumps(payload, indent=2),
                "raksha.json",
                "application/fhir+json",
            )
        except ValueError:
            st.error("Copy the entire visit code.")
    pdf = FPDF()
    pdf.core_fonts_encoding = "cp1252"
    pdf.add_page()
    pdf.set_fill_color(12, 39, 55)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(
        190, 22, "  RAKSHA   /   " + mode, fill=True, new_x="LMARGIN", new_y="NEXT"
    )
    pdf.set_text_color(20, 47, 60)
    pdf.set_font("Helvetica", "B", 12)
    pdf.multi_cell(180, 11, TIERS[tier], new_x="LMARGIN")
    pdf.set_font("Helvetica", size=11)
    for line in [
        NOTICE,
        *outcome["reasons"],
        "MRD proxy, gap asymmetry and baseline minus follow-up in iris diameters.",
        *[f"{k}   {v:.3f}" for k, v in metrics.items()],
        "Breathing difficulty? " + EMERGENCY,
    ]:
        pdf.multi_cell(180, 8, line, new_x="LMARGIN")
    st.download_button(
        "Save PDF summary", bytes(pdf.output()), "raksha.pdf", "application/pdf"
    )
with bench:
    _, text = run()
    st.markdown(text)
    st.download_button("Save evaluation", text, "eval_report.md")
