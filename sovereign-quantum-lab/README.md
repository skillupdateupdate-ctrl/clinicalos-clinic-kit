# Sovereign Quantum Lab v1.0

CPU research exercises. No patient predictions, clinical decisions, molecular efficacy conclusions or demonstrated quantum advantage.

## Python 3.12

In a separate virtual environment from this directory run

~~~sh
python -m pip install -r requirements.txt
python -m pytest -W error::DeprecationWarning
python -W error::DeprecationWarning notebooks/quick_demo.py
python -m streamlit run app.py --server.address 127.0.0.1
~~~

For Community Cloud choose skillupdateupdate-ctrl/clinicalos-clinic-kit, main, sovereign-quantum-lab/app.py and Python 3.12. Use app.py for an independent repository. The hosted dashboard disables hardware. CPU and memory limits apply. Keep all uploaded data synthetic.

## Data contract

core/data_ingestor.py reads ClinicalOS research_bundle.csv and deidentified_fhir.json, HemoScan cell_metrics.csv or preliminary DiagnosticReport, and RAKSHA Bundle. Standalone exports may contain pseudonymous references and must stay private. Only numerical features are extracted from single-module inputs. Link reports inside ClinicalOS before export to combine modalities. Never join by row order. No missing-value imputation, patient identifiers as features or automatic training from uploads. The research tier is not a clinical outcome.

## NEURO-Q

Seed 25 generates 96 artificial records with diameter, pallor, image asymmetry and fatigue. The label is an artificial noisy function for a software exercise. The same stratified 72/24 split and training-only scaling feed logistic regression, random forest and a precomputed-kernel SVM. A four-qubit, two-repetition linear zz_feature_map runs on AerSimulator. The Gram matrix is squared state overlap. Time includes model fitting, simulation where applicable and prediction, excluding data generation. Full simulation grows exponentially in qubits, pairwise kernels quadratically in observations. A small single split does not estimate clinical performance. Retain a classical baseline whenever faster or more accurate. A hardware study would require repeated splits, shot uncertainty and comparable budgets.

## AYUSH-Quantum

Two qubits encode the occupied alpha and beta spatial orbital indices for H₂, one electron per spin, real canonical orbitals and STO-3G. At each of seven distances the diagonal is the sum of one-body terms, Coulomb repulsion and nuclear energy. The off-diagonal coupling is (01|01) X⊗X. A single Ry and CNOT span the even-parity ground-state sector. SciPy minimizes StatevectorEstimator V2 expectations in Hartree against PySCF full configuration interaction in the same finite basis. Optional regeneration with pyscf==2.15.1 and python quantum/integrals.py writes h2.json. This is a sampled curve, not a continuous potential.

The separate RDKit sandbox counts rule-of-five threshold violations for molecular weight, logP, donors and acceptors. SMILES descriptors do not demonstrate activity, absorption or safety. No herb is modeled by the hydrogen circuit.

## Optional hardware

The default CLI is local. On a private workstation install a compatible qiskit-ibm-runtime, configure your IBM account outside source control and choose an accessible backend using IBM_BACKEND. Only Q_ENGINE=ibm together with ALLOW_QPU_JOBS=YES enables jobs. Review quotas and costs before use. SamplerV2 measures inverse circuit overlaps with 1024 shots and a reduced 12-sample cohort. EstimatorV2 uses layout-adjusted observables. No IBM account, entitlement, free quota, queue time or Amaravati hardware access is assumed. Hardware mode is untested and not directly comparable with the 96-sample local benchmark. Other providers may require adapters. Never send clinical data.

[Local workspace](local_survival/EMPIRE_BRAIN.md) · [Qiskit primitives](https://quantum.cloud.ibm.com/docs/en/api/qiskit/primitives) · [IBM Runtime](https://quantum.cloud.ibm.com/docs/en/api/qiskit-ibm-runtime)

## v3 study controls

Run python -m quantum.neuro_q_benchmark for the five-fold analysis. See benchmark.md for mean accuracy, spread, F1, runtime and the old split. Local exact Aer overlaps use Z, linear ZZ and Pauli Z/XX feature maps. The catalogue links individual PubChem structures and PubMed searches. See [polyphenol review](https://pubmed.ncbi.nlm.nih.gov/33794330/) and [eugenol review](https://pmc.ncbi.nlm.nih.gov/articles/PMC11597765/). Search topics are hypotheses. The H₂ variational example computes no plant or drug energy. The dashboard cannot run paid jobs. Switch only private CLI runs to IBM using Q_ENGINE=ibm, ALLOW_QPU_JOBS=YES and IBM_BACKEND after checking entitlement. Five-fold training stays local.
