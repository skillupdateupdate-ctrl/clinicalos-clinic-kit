import sys
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parent),
    str(Path(__file__).resolve().parents[1]),
]
from shared import spine
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import streamlit as st
from core.data_ingestor import ingest, KEYS
from quantum.neuro_q_benchmark import cross_validate
from quantum.ayush_vqe_demo import curve, descriptors
from quantum.runtime import remote

st.set_page_config(page_title="Sovereign Quantum Lab", page_icon="◈")
st.caption("CLINICALOS   /   RESEARCH     •     V1.0")
st.title("Sovereign Quantum Lab")
if remote():
    st.error("Hardware disabled on the web dashboard. Use a private CLI session.")
    st.stop()
st.info("CPU simulation · Artificial outcomes only · No diagnostic or treatment use")
cohort, neuro, ayush = st.tabs(["Data", "NEURO-Q", "AYUSH"])
with cohort:
    st.subheader("Inspect research exports")
    st.caption(
        "Use only synthetic examples on shared hosting. Uploaded files reach the host. Models run on a separate synthetic cohort."
    )

    def read_shared(db, t):
        import os
        from backend.research_export import build

        csv, _ = build(db, t, os.environ["RESEARCH_KEY"])
        st.dataframe(ingest(csv.encode())[:100])

    spine.bridge(read_shared)
    file = st.file_uploader(
        "ClinicalOS, HemoScan or RAKSHA", type=["csv", "json"], max_upload_size=8
    )
    if file:
        try:
            rows = ingest(file.getvalue())
            st.metric(
                "Complete four-feature visits",
                sum(all(k in r for k in KEYS) for r in rows),
            )
            st.dataframe(
                [{k: r.get(k) for k in KEYS} for r in rows[:100]], hide_index=True
            )
        except (
            ValueError,
            KeyError,
            AttributeError,
            IndexError,
            TypeError,
            RecursionError,
            OverflowError,
        ):
            st.warning(
                "Unsupported file. Use a research export or a single supported field."
            )
with neuro:
    st.subheader("Five stratified folds · five models")
    st.write("96 artificial samples · Train-only scaling · Aer · Seed 25")
    if st.button("Run local benchmark", type="primary"):
        st.session_state.models = cross_validate()
    if "models" in st.session_state:
        st.dataframe(st.session_state.models, hide_index=True)
    st.caption(
        "Compare accuracy, F1 and wall time. Prefer a faster classical model if it performs as well or better. A single simulation cannot show clinical utility or quantum advantage."
    )
with ayush:
    st.subheader("Hydrogen · H₂ / STO-3G")
    if st.button("Compute seven energies"):
        st.session_state.energies = curve()
    if "energies" in st.session_state:
        st.line_chart(st.session_state.energies, x="angstrom", y=["vqe_Ha", "fci_Ha"])
        st.dataframe(st.session_state.energies, hide_index=True)
    st.subheader("Descriptor sandbox")
    from quantum.ayush_vqe_demo import catalogue

    st.caption(
        "Literature search tags only. No efficacy inference. Review PMID 33794330 and PMC11597765."
    )
    st.dataframe(
        catalogue(),
        hide_index=True,
        column_config={
            "structure": st.column_config.LinkColumn("PubChem"),
            "literature": st.column_config.LinkColumn("PubMed"),
        },
    )
    smiles = st.text_input("SMILES", "Oc1ccccc1", max_chars=250)
    try:
        st.json(descriptors(smiles))
    except (ValueError, ImportError):
        st.warning("Check SMILES syntax")
    st.caption(
        "Rule of five descriptors do not establish safety or efficacy. The H₂ calculation is separate."
    )
