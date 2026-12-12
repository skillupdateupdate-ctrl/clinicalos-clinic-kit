# Neuro-Alert / Project RAKSHA v1.0

**Research & Early-Warning Support Only — Not a Diagnostic Device**

Synthetic demonstrations only. No continuous monitoring, emergency dispatch, medication advice or validated crisis prediction. In India dial [112](https://112.gov.in/) for emergencies. Severe breathing or swallowing difficulties need immediate help. Do not wait for this software or rely on normal oxygen readings. See [NHS](https://www.nhs.uk/conditions/myasthenia-gravis/symptoms/) and [MGFA](https://myasthenia.org/wp-content/uploads/Portals/0/Emergency%20Alert%20Card.pdf).

## Run or deploy

From this directory on Python 3.12 create a fresh virtual environment and activate it. Installation requires internet. After installation all demo, PDF and measurement paths run on CPU without API keys, camera access or model downloads.

~~~sh
python -m pip install -r requirements.txt
pytest
python evals/run_neuro_eval.py
python -m streamlit run app.py --server.address 127.0.0.1
~~~

Streamlit Community Cloud → Create app → GitHub → skillupdateupdate-ctrl/clinicalos-clinic-kit → main → neuro-alert-raksha/app.py → Advanced settings → Python 3.12 → Deploy. Use app.py if published separately. No secrets needed. Keep opencv-python-headless only. In a shared repository Streamlit may use the root theme. Public hosting transmits uploads to the server. Never submit personal photos or patient details.

## Method

Geometric OpenCV fallback only. No MediaPipe runtime required. Frontal faces use the bundled Haar detector. A level strip of both eyes bypasses face detection. The algorithm seeks a dark pupil candidate per side and estimates the opening and iris edges from local contrast. Check the overlay. It may fail silently on reflections, dark lashes, low contrast, glasses, altered gaze, occlusion or other objects. Reject implausible measurements. Screens and cameras can mirror sides.

The upper gap from pupil centroid divided by apparent horizontal iris diameter is a relative proxy. Actual [MRD1](https://pmc.ncbi.nlm.nih.gov/articles/PMC5330793/) uses a light reflex. Fissure asymmetry is the absolute difference of normalized gaps. Droop is baseline minus follow-up per image side. Never infer a diagnosis or millimetres from these ratios. Compare previously collected matched images only.

Night uses illustrative developer-selected thresholds. Breathing difficulty, severe swallowing difficulty, ineffective cough or entered nadir ≤92 trigger immediate escalation. Otherwise missing values prompt review. Fatigue ≥6, weak cough, oxygen below 95, absolute pulse drift ≥15 bpm or infection each add two, travel one. Two points prompt review. These are software fixtures without clinical calibration. Routine does not exclude a crisis. The benchmark checks deterministic agreement with 15 hand-authored scenarios, not outcomes.

Copy the ClinicalOS Lab Reports visit code into Handoff. Download JSON and import at that same visit. Demo mode generates synthetic files. An isolated test of the non-demo path can use artificial gallery inputs. Start a distinct alert for each new check-in. Flag and Observation use local codes and a visit UUID extension. An unacknowledged urgent flag is shown only after staff import. No automatic transmission.

## ICMR STS protocol outline for institutional review

1. Research question · How reproducible are normalized eye-opening ratios against independent masked clinician measurements?
2. Design · Prospective agreement study with a faculty supervisor, predefined inclusion criteria, paired observations and a separate independent validation group. Plan sample size around desired confidence intervals with a statistician.
3. Ethics · Obtain institutional approval and informed consent before collection. Specify withdrawal, access control, encrypted storage and deletion dates. Treat facial images as identifiable. Exclude emergency presentations from experimental procedures and follow clinical escalation protocols.
4. Analysis · Prespecify rejection rate, inter-reader reliability, repeatability, Bland–Altman limits and subgroup performance across lighting and devices. Split by participant. Evaluate night rules separately against adjudicated outcomes, emphasizing missed urgent cases. Report uncertainty, failures and selection bias.
5. Deliverables · Locked protocol, data dictionary, analysis code, aggregate results and negative findings. Confirm current institutional and programme requirements. No ICMR approval or eligibility is implied.

## Shared longitudinal check-in

After configuring shared storage, enter a visit code, confirmed ocular measurements, fatigue, oxygen and resting pulse. Submit once per date with staff credentials. The previous 5–14 recorded days define the mean and sample SD. An adverse directional deviation at least two SD and at least the engineering floor (0.08 relative lid opening, 2 fatigue units, 10 bpm increase or 3 oxygen points decrease) requests high-priority human review. These are illustrative thresholds, not validated clinical criteria or a significance test. Drift is computed on the authenticated submission only. Missing measurements leave the static alert available. No background monitoring. Never wait for a dashboard, prediction or message in an emergency.
