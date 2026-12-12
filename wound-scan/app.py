from pathlib import Path
import sys, json, io

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[1]),
]
import streamlit as st, numpy as np
from PIL import Image, ImageOps
from datetime import date, timedelta
from core import measure, fixture, observation, pdf
from shared import spine

st.set_page_config(page_title="Wound-Scan", page_icon="◉")
st.html(
    "<style>.block-container{padding:4rem 1rem}button{min-height:46px}</style><div style='padding:25px;background:linear-gradient(110deg,#0c1b32,#155067);color:#8be9d6;border-radius:20px'>CLINICALOS &nbsp; / &nbsp; RESEARCH<br><strong style='color:white;font-size:32px'>Wound-Scan</strong><br>Area & colour over time</div>"
)
st.warning(
    "Experimental features only. Colour cannot establish tissue type, infection or healing. Use synthetic data on shared hosts."
)
demo = (
    st.radio("Source", ["Synthetic", "De-identified photo"], horizontal=True)
    == "Synthetic"
)
if demo:
    day = st.select_slider("Visit", [1, 7, 14], value=14)
    stamp = date.today() - timedelta(days=14 - day)
    rgb = fixture(day)
    mm, px = 10, 100
    st.caption("White reference · 10 mm / 100 pixels")
else:
    st.caption(
        "Centre a single target, keep a uniform border and include a known scale in the same plane. Match lighting, angle and distance across visits. Hosted images reach the server."
    )
    file = st.file_uploader("Photo", ["jpg", "jpeg", "png"], max_upload_size=6)
    if not file:
        st.stop()
    try:
        im = Image.open(io.BytesIO(file.getvalue()), formats=["JPEG", "PNG"])
        if im.width * im.height > 4000000 or min(im.size) < 64:
            raise ValueError
        rgb = np.asarray(ImageOps.exif_transpose(im).convert("RGB"))
    except Exception:
        st.error("Use a clear image between 64 px per side and 4 megapixels.")
        st.stop()
    stamp = st.date_input("Observation date", max_value=date.today())
    mm = st.number_input("Reference length (mm)", 0.1, 200.0, 10.0)
    px = st.number_input("Reference pixels at original resolution", 5, 10000, 100)
threshold = st.slider("Boundary contrast", 10, 65, 28)
try:
    area, colors, overlay = measure(rgb, mm, px, threshold)
except ValueError as exc:
    st.warning(str(exc))
    st.stop()
st.image(overlay, caption="Inspect the turquoise boundary", width="stretch")
if not demo and not st.checkbox("I verified the boundary and scale"):
    st.stop()
st.metric("Projected area", f"{area:.2f} mm²")
for k, v in zip(["Red", "Yellow", "Black", "Other"], colors):
    st.progress(v / 100, text=f"{k} · {v:.1f}%")
if demo:
    data = {
        str(date.today() - timedelta(days=14 - i)): measure(
            fixture(i), 10, 100, threshold
        )[:2]
        for i in (1, 7, 14)
        if i <= day
    }
else:
    data = st.session_state.setdefault("series", {})
    if st.button("Save point · same target only"):
        data[str(stamp)] = (area, colors)
    if st.button("Clear series"):
        data.clear()
    data = {**data, str(stamp): (area, colors)}
rows = []
for i, k in enumerate(sorted(data)):
    change = (
        ""
        if not i
        else f" / {(data[k][0] - data[prev][0]) / (date.fromisoformat(k) - date.fromisoformat(prev)).days:+.2f} mm2/day"
    )
    rows.append(f"{k}   {data[k][0]:.2f} mm2{change}   R/Y/B/other % {data[k][1]}")
    st.text(rows[-1])
    prev = k
st.download_button("Summary PDF", pdf(rows, overlay, demo), "wound.pdf")
code = st.text_input("ClinicalOS visit code")
if code:
    try:
        obj = observation(code, stamp, area, colors, demo)
        st.download_button("FHIR Observation", json.dumps(obj, indent=2), "wound.json")
        spine.bridge(
            lambda db, t: st.success(str(spine.submit(db, t, code, obj, demo)))
        )
    except ValueError:
        st.warning("Check the visit code.")
