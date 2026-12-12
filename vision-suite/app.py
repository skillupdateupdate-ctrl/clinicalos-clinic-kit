import sys
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[1]),
]
from shared import spine
import csv
import json
from hashlib import sha256
from io import StringIO

import streamlit as st
from core.exchange import diagnostic
from core.images import decode
from core.morphometry import analyze
from core.report_generator import DISCLAIMER, make_pdf
from core.sample_generator import CLASSES, SCALE, generate
from evals.run_morphometry_eval import benchmark

from studio import bars, header, heading, tiles

st.set_page_config(page_title="HemoScanQuantum", page_icon="🔬", layout="wide")
header(lab=True, status="Research")
st.caption(DISCLAIMER)
scan, tests = st.tabs(["Analyze smear", "Eval Benchmark"])


@st.cache_data(max_entries=3, show_spinner=False)
def demo(label):
    return generate(label)[0]


def field():
    sidebar, viewer = st.columns([1, 2.15], gap="medium")
    with sidebar, st.container(key="controls"):
        heading(
            "Microscopy",
            "Review a field",
            "Choose a synthetic sample or a calibrated microscope image.",
        )
        mode = st.radio("Image source", ["Demo", "Gallery", "Camera"], horizontal=True)
        synthetic = mode == "Demo"
        factor = 1.0
        if synthetic:
            with st.container():
                for label in CLASSES:
                    st.button(
                        label,
                        type="primary"
                        if st.session_state.get("sample", "Normal") == label
                        else "secondary",
                        on_click=choose,
                        args=(label,),
                        width="stretch",
                    )
            label = st.session_state.get("sample", "Normal")
            image = demo(label)
            st.caption(f"Synthetic field · {label} · Known scale {SCALE:.2f} µm/px")
            key = "sample_" + label
        else:
            st.warning(
                "Use de-identified microscopy fields only. Cloud sessions transmit uploads to the host. Run locally to keep images on your device."
            )
            item = (
                st.camera_input("Capture through a microscope")
                if mode == "Camera"
                else st.file_uploader(
                    "Microscope field · JPG or PNG", type=["jpg", "jpeg", "png"]
                )
            )
            if item is None:
                with viewer, st.container(border=True):
                    st.markdown("### Before you capture")
                    st.write(
                        "Use a focused microscope field with separated cells. Keep labels, names and faces outside the frame."
                    )
                    st.image(
                        demo(CLASSES[0]),
                        caption="Illustration only · Synthetic smear",
                        width="stretch",
                    )
                    st.caption(
                        "Use the scale for the original image. Cropping or changing zoom can invalidate calibration."
                    )
                return
            raw = item.getvalue()
            key = sha256(raw).hexdigest()[:20]
            try:
                image, factor = decode(raw)
            except ValueError as exc:
                st.error(str(exc))
                return
        with st.expander(
            "Calibration   ·   µm per original pixel", expanded=not synthetic
        ):
            scale = st.slider(
                "Original calibration · µm per pixel",
                0.010,
                1.0,
                SCALE,
                0.001,
                format="%.3f",
                key="scale" + key,
                help="Divide the known distance on a stage micrometer by its pixel length at the same zoom and camera settings.",
            )
            from vision_quality import calibrate, quality

            if st.checkbox("Two-point stage reference"):
                st.caption(
                    "Enter coordinates on the original, same-zoom micrometer image."
                )
                a = st.columns(2)
                p1 = [
                    col.number_input(label, min_value=0)
                    for col, label in zip(a, ["X1", "Y1"])
                ]
                p2 = [
                    col.number_input(label, min_value=0, value=v)
                    for col, label, v in zip(a, ["X2", "Y2"], [100, 0])
                ]
                try:
                    scale = calibrate(
                        p1, p2, st.number_input("Known µm", 0.01, 10000.0, 14.0)
                    )
                except ValueError as exc:
                    st.warning(str(exc))
                    return
                st.write(f"{scale:.4f} µm/px")
        q = quality(image)
        st.caption(
            f"Focus {q['focus']} · glare {q['glare_pct']}% · uniformity {q['uniformity']:.2f}"
        )
        if q["warnings"]:
            st.warning(" / ".join(q["warnings"]) + " — recapture recommended")
            st.image(image)
            return
        if synthetic and scale != SCALE:
            st.warning(
                "Simulated scale change. Return to 0.140 for the demo's true calibration."
            )
        if not synthetic:
            st.caption(
                f"Analysis scale {scale * factor:.4f} µm/px after resizing. Confirm calibration at the original image resolution."
            )
            if not st.checkbox(
                "I verified the original scale with a calibration reference.",
                key=f"verified{key}{scale}",
            ):
                st.image(
                    image,
                    caption="Unverified field · measurements withheld",
                    width="stretch",
                )
                return
    with viewer, st.container(key="results"):
        show_result(image, scale * factor, synthetic)


def show_result(image, analysis_scale, synthetic):
    try:
        result = analyze(image, analysis_scale)
    except ValueError as exc:
        st.error(str(exc))
        return
    if result.flag == "Insufficient cells":
        st.warning(
            "Fewer than 10 accepted candidates. Field flag withheld. Check focus, scale and cell separation."
        )
    else:
        st.markdown(f"#### {result.flag}")
        st.caption(
            "Field morphology only · Does not determine whether anemia is present."
        )
    m = result.medians
    metrics = [
        ("Candidates", str(len(result.cells))),
        ("Median diameter", f"{m['diameter_um']:.2f} µm" if m else "—"),
        ("Median circularity", f"{m['circularity']:.3f}" if m else "—"),
        ("Median pallor", f"{m['pallor_ratio']:.1%}" if m else "—"),
    ]
    tiles(*metrics)
    left, right = st.columns(2)
    left.image(image, caption="Original field", width="stretch")
    right.image(result.overlay, caption="Detected candidates", width="stretch")
    st.markdown(
        ":blue[● Microcytic]　:green[● Normocytic]　:violet[● Macrocytic]　:orange[• Hypochromic center]"
    )
    st.caption(
        "Verify the outlines. Touching cells, leukocytes, debris, blur and uneven staining can bias these estimates."
    )
    if result.cells:
        sizes = [
            ("Microcytic", "#1260d1"),
            ("Normocytic", "#007968"),
            ("Macrocytic", "#8236ad"),
        ]
        counts = [sum(c["size"] == label for c in result.cells) for label, _ in sizes]
        n = len(result.cells)
        pale = sum(c["hypochromic"] for c in result.cells)
        col1, col2 = st.columns(2)
        with col1:
            bars(
                "Size distribution",
                [
                    (name, f"{num}  ·  {num / n:.0%}", num / n, color)
                    for (name, color), num in zip(sizes, counts, strict=True)
                ],
            )
        with col2:
            bars(
                "Central pallor",
                [
                    ("Above 50%", f"{pale} / {n}", pale / n, "#af550f"),
                    ("At or below 50%", f"{n - pale} / {n}", 1 - pale / n, "#4673ae"),
                ],
            )
            st.caption("Ratios describe the detected candidates in this field.")
        with st.expander("Inspect an individual cell"):
            index = st.selectbox(
                "Candidate ID",
                range(1, n + 1),
                format_func=lambda i: (
                    f"#{i}  ·  {result.cells[i - 1]['size']}  ·  {result.cells[i - 1]['diameter_um']:.2f} µm"
                ),
            )
            cell = result.cells[index - 1]
            x, y = cell["x_px"], cell["y_px"]
            radius = max(15, round(cell["diameter_um"] / result.scale))
            crop = (
                slice(max(0, y - radius), y + radius + 1),
                slice(max(0, x - radius), x + radius + 1),
            )
            l, r, desc = st.columns([1, 1, 1.5])
            l.image(image[crop], caption="Original · center", width="stretch")
            r.image(result.overlay[crop], caption="Detected border", width="stretch")
            desc.markdown(f"**Cell {index}** · {cell['size']}")
            desc.text(
                f"Diameter   {cell['diameter_um']:.2f} µm\nCircularity   {cell['circularity']:.3f}\nPallor   {cell['pallor_ratio']:.1%}\nCenter   ({x}, {y}) px"
            )
        with st.expander("Per-cell measurements"):
            st.dataframe(result.cells, hide_index=True, width="stretch")
        buf = StringIO()
        writer = csv.DictWriter(buf, fieldnames=result.cells[0].keys())
        writer.writeheader()
        writer.writerows(result.cells)
        st.download_button(
            "Download measurements · CSV",
            buf.getvalue(),
            "cell_metrics.csv",
            "text/csv",
            width="stretch",
        )
    pdf = make_pdf(result, synthetic)
    st.download_button(
        "Download report · PDF",
        pdf,
        "hemoscan-report.pdf",
        "application/pdf",
        type="primary",
        width="stretch",
    )
    if len(result.cells) >= 10:
        with st.expander("ClinicalOS handoff · FHIR R4"):
            st.caption(
                "Preliminary only. Copy the visit code from Lab Reports. Excludes images and demographics. Share files securely."
            )
            code = st.text_input(
                "ClinicalOS visit code",
                max_chars=80,
                key="code-" + sha256(result.overlay.tobytes()).hexdigest(),
            )
            if code:
                try:
                    report = diagnostic(result, code, synthetic, pdf)
                    spine.bridge(
                        lambda db, t: st.success(
                            str(spine.submit(db, t, code, report, synthetic))
                        )
                    )
                    st.download_button(
                        "Download DiagnosticReport",
                        json.dumps(report, indent=2),
                        "hemoscan.json",
                        "application/fhir+json",
                    )
                except ValueError as exc:
                    st.warning(str(exc))
    with st.expander("How to interpret the measurements"):
        st.write(
            "Equivalent diameter uses the area of a disk. The size flag uses the field median with boundaries at 6 and 9 µm. Circularity approaches one for a smooth circle. Central pallor is the equivalent diameter of the bright central region divided by cell diameter. Above 50% triggers the hypochromic flag."
        )
        st.caption(
            "These are heuristic image descriptors. A normocytic result cannot exclude anemia."
        )


def choose(label):
    st.session_state.sample = label
    st.session_state.pop("scalesample_" + label, None)


with scan:
    field()
with tests:
    heading(
        "Quality checks",
        "Synthetic performance",
        "These development fixtures cannot validate clinical performance.",
    )
    st.write(
        "Generate 15 fields from three classes and compare measurements with the drawn cell counts."
    )
    if st.button("Run 15-field benchmark", type="primary"):
        with st.spinner("Analyzing synthetic fields…"):
            st.session_state.report = benchmark()
    if "report" in st.session_state:
        report, hits, score = st.session_state.report
        tiles(
            ("Classification", f"{hits}/15"),
            ("Count agreement", f"{score:.2%}"),
            ("Classes", 3),
            ("Fields", 15),
        )
        st.markdown(report)
        st.download_button(
            "Download benchmark",
            report,
            "eval_report.md",
            "text/markdown",
        )

with tests:
    if st.button("Stress test · 12 degraded fields"):
        from evals.stress_benchmark import report as run_stress

        st.markdown(run_stress())
