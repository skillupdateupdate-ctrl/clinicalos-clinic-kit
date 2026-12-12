# ClinicalOS v3.0 · operating guide

Use synthetic data only. This release is a local engineering pilot. No clinical decision, reimbursement guarantee, autonomous prescription, live monitoring or emergency dispatch. The source of truth is skillupdateupdate-ctrl/clinicalos-clinic-kit on main. Download a new archive after each release. Preserve all directories when extracting.

## Workspace

| Folder | Entry point | Purpose |
|---|---|---|
| root | app.py | Patient QR and staff desk, household, review, claims, safety and admin |
| shared | spine.py | Database connections, visit matching, receipts and baseline history |
| shared | sovereign_router.py, security_guard.py, observability.py | Message policy, ordered adapters and process telemetry |
| backend | database.py, auth.py, backup.py, fhir.py, research_export.py, document_intake.py, api.py | Transactional services |
| vision-suite | app.py | HemoScan quality gate and preliminary DiagnosticReport |
| neuro-alert-raksha | app.py | Flag and Observation collection, baseline comparison |
| wound-scan | app.py | Area and colour proxy Observation |
| sovereign-quantum-lab | app.py | Research intake, five-model study and H₂ VQE |
| docs | index.html | Static hub and printable clinic brief |
| automations | README_VOICE.md | Callback ingress and 18:00 IST counts |

The separate hemoscan-quantum-v1 deployment predates the combined suite. Use the vision-suite entry point for the shared features. Do not flatten uploads. Python packages named core and evals are isolated by launching each app in its own process.

## Recovery and installation

On a trusted machine install Python 3.12. In each app folder run the following in a new shell. Windows CMD activation uses .venv\\Scripts\\activate.bat. Tesseract is optional for photographs. Install the tesseract-ocr operating system package or enter lines manually.

~~~sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip download -r requirements.txt -d wheels
python -m pip install --no-index --find-links wheels -r requirements.txt
pytest -W error
python -m streamlit run app.py --server.address 127.0.0.1
~~~

Use ports 8501 through 8505 with --server.port when running concurrently. Preserve offline wheel caches outside git on a matching system. Use a different environment per project. To run the root integration tests also install wound-scan/requirements.txt for its image fixture. For the portal use python -m http.server 8080 --directory docs --bind 127.0.0.1.

| Directory | Verification after pytest |
|---|---|
| root | python evals/run_evals.py |
| neuro-alert-raksha | python evals/run_neuro_eval.py |
| vision-suite | python evals/run_morphometry_eval.py then python evals/stress_benchmark.py |
| wound-scan | pytest -W error tests/test_wound.py |
| sovereign-quantum-lab | python -W error -m quantum.neuro_q_benchmark then python -W error notebooks/quick_demo.py |
| root | node --check docs/script.js |

## Storage, access and deployment

1. For isolated play set CLINICALOS_DEMO_MODE=true on the root app. For persistent local use remove demo mode, set CLINIC_ID to a stable slug, CLINICALOS_ADMIN_PASSWORD to a unique random password and CLINIC_DB to the same absolute file on every process. Do not share database files across network drives.
2. For Turso use one SQLite-compatible libSQL database per clinic. Choose a region after a residency review. Generate a scoped token, save TURSO_DATABASE_URL and TURSO_AUTH_TOKEN in Streamlit Secrets with the same CLINIC_ID on each participating app. See README.md for the commands. Never paste them into chat or source. Rotate tokens and test recovery. No automatic failover. Keep billing caps and monitor usage. Free tiers can change.
3. Deploy each entry point from main separately in Streamlit Community Cloud with Python 3.12. Keep CLINICALOS_DEMO_MODE=false for persistent storage. Use CLINICALOS_SHARED=true on siblings to show the authenticated submit form. Root admin bootstrap is required only on first launch. Use admin to create named staff. Keep RESEARCH_KEY consistent only for authorized research processes. Use ALLOW_SYNTHETIC=true only in a separate synthetic pilot database across all writers. Never mix synthetic and operational storage. Use a separate tenant and reviewed infrastructure before real-world use. A sibling holding a database token is trusted at the database level, regardless of UI permissions.
4. On Desk verify household identity by independent means. A phone match alone cannot authorize disclosure. Confirm reminders manually. In Lab Reports select a visit and copy its confidential linkage code. Each module uses UUID subject and appointment extension. Upload JSON offline or submit using an authorized staff identity. Raw images stay out of the database. Review extracted lines against the source. Only a doctor approves drafts. Desk prioritizes unacknowledged alerts. The file and direct paths both validate visits. Claims settings are local mappings only. Use payer-specific validation before exchange.
5. Record a fictional visit, refresh, sign in again, confirm exactly one row, submit the same handoff twice, check the audit and rehearse encrypted restore into a staging file. Roll back code and data together. A source ZIP contains no clinic data. Keep recovery keys separately. Publish the informational hub using Settings → Pages → main → /docs. Paste full verified app links in docs/script.js. Test a signed-out phone.

## Offline routing and telemetry

Default route is offline. ROUTE_FAST_INTAKE, ROUTE_CLINICAL_VERIFIER and ROUTE_RESEARCH_SYNTHESIZER are ordered comma-separated chains. Provider choices include ollama, modal, openai, gemini and offline. AI_PROVIDER is the fallback configuration. Use provider-specific uppercase _MODEL and _API_KEY variables. MODAL_BASE_URL and OPENAI_BASE_URL should end in /v1. For local experiments run ollama serve and ollama pull llama3.2:1b, set OLLAMA_MODEL=llama3.2:1b and ROUTE_FAST_INTAKE=ollama,offline. A cloud app cannot access your laptop localhost. For scanned images set VISION_MODEL to an installed local vision model and ROUTE_CLINICAL_VERIFIER=ollama,offline. Only use de-identified fixtures. Optical text is untrusted. No tools execute from images. Confirm source manually. Hosted models may receive text if enabled. No external provider is needed.

The local_survival folder includes an Ollama client and a Modal deployment sketch. Check free credits and set spend controls before deploying. Keep the model endpoint private, use TLS and a per-service token. Do not assume free hosting or GPU capacity. Admin metrics cover this Streamlit worker, including the last 2,000 intake attempts. The FastAPI worker has separate counters. Per-process throttles reset on restart. Use an edge gateway, identity-aware controls, centralized metrics, durable external audit and incident staffing for real traffic. A regex guard cannot detect every attack.

## Research and education

ICMR STS 2027 concept only. Verify current call, mentor and eligibility directly with the institution. Propose a preregistered observational feasibility study of repeatability and measurement failure under varying capture conditions. Start with phantoms, obtain ethics review and consent before human data, predefine exclusions and stopping criteria, and use independent blinded reference readers. Estimate sample size with a statistician. Split by participant and site. Report abstentions, count error, agreement intervals, subgroup performance and missingness. Research exports remain pseudonymous. Restrict re-identification keys and delete according to approved retention limits.

For NIELIT, ANU and Amaravati coursework keep a reproducible CPU notebook, exact versions, circuits, seeds, baselines, hardware budget and timing log. Confirm any actual access or programme dates separately. Reproduce the 24-case historical holdout before comparing five-fold results. Do not turn simulated metrics into clinical claims. Private IBM use requires explicit local configuration and permission. See sovereign-quantum-lab/README.md.

## Vijayawada and Eluru · 30-day pilot

- Days 1–5 — Interview an owner and receptionist per prospect. Ask about missed calls, duplicate entries, overdue claims and actual desk time. Gather aggregate numbers only.
- Days 6–10 — Invite three willing clinics for a free 14-day fictional-data test. Walk through one phone booking, one retry and one payer checklist. Assign a named support contact.
- Days 11–24 — Time the same tasks at baseline and end. Check daily failures, duplicate bookings, callback completion, review errors and restore success. Stop if data leaks, a wrong visit links or an urgent route fails. Keep existing processes active.
- Days 25–30 — Share a short outcome report. Compare owner willingness to pay with onboarding, support, compliance and infrastructure costs. ₹999 monthly and ₹25,000 setup are alternative test prices only. Do not treat pending claims as revenue. Require separate regional review before any GCC trial.

For future coding agents read AGENTS.md, preserve the original evaluations, inspect git status and never publish secrets, raw exports or patient fixtures. Test migrations on disposable copies. Do not enable network calls or change clinical thresholds silently.
