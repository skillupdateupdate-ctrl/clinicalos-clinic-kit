# ClinicalOS Clinic Kit v1.1

A single-clinic scheduling, inquiry and claims prototype for India. Local demo and offline routing require no API key or paid service. Use synthetic data during evaluation. This is an administrative tool with red-flag prompts, not a diagnostic service or monitored emergency line.

## Start on your computer

Extract the ZIP, open a terminal in the folder containing app.py and use Python 3.12.

```sh
python -m venv .venv
# Windows PowerShell activation
.venv\Scripts\Activate.ps1
# On macOS or Linux use this instead
# source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open [localhost:8501](http://localhost:8501). Installation requires internet. After installation the default app runs locally without external AI, messaging or Google services.

1. **Intake** — Enter a fictional mobile such as 9000000000. Tap Book visit or తెలుగు. Supply a fictional name and date of birth. Choose a time and confirm once.
2. **Desk** — The demo opens on tomorrow's queue with three fictional appointments. Filter by provider or search by name or mobile. Download the booked visit as FHIR R4 JSON. Try Emergency or అత్యవసరం and inspect the open alert. Ask fees creates a callback. A booking inquiry with a mobile stays open until confirmed or handled.
3. **Claims** — The demo includes three fictional claims. Only the 58-day claim is overdue. The summary covers all pending balances. Payer and age filters narrow the list below. Add a reference, scheme, whole rupees and filing date. Mark settled removes a claim from the pending list.
4. **Safety** — Run the isolated offline checks and expand the case list. Each browser session starts with its own in-memory database. Reloading can discard it.

## Streamlit Community Cloud demo

[Open the prefilled deploy form](https://share.streamlit.io/deploy?repository=skillupdateupdate-ctrl%2Fclinicalos-clinic-kit&branch=main&mainModule=app.py)

The shortcut requires the source files to be on the named GitHub branch first. Keep the backend, evals, tests, automations and .streamlit folders intact. Include studio.py alongside app.py. Never upload credentials, databases or patient exports. For a different repo or if the shortcut does not prefill, open [Community Cloud](https://share.streamlit.io/), sign in with GitHub and choose **Create app → Deploy a public app from GitHub**. Select the repo, main branch and app.py. Choose Python 3.12 in Advanced settings. Leave secrets empty for demo mode and click **Deploy**. [Official guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

Treat hosted sessions as disposable demonstrations. Community Cloud runs the UI only. The separate REST process needs its own host. Keep persistent data off shared demo hosting.

## Persistent single-host pilot

On a trusted machine with synthetic records, activate the environment and set a random secret before starting Streamlit. Example for bash:

```sh
export CLINIC_TOKEN="$(python -c 'import secrets;print(secrets.token_urlsafe(32))')"
export CLINIC_DB="$PWD/clinic.sqlite3"
python -m streamlit run app.py --server.address 127.0.0.1
```

Save the generated token securely for the staff login and optional API. In PowerShell use `$env:CLINIC_TOKEN = python -c "import secrets;print(secrets.token_urlsafe(32))"` and `$env:CLINIC_DB = "$PWD/clinic.sqlite3"`. A missing token selects demo mode. A token shorter than 32 characters disables persistent mode. Use a separate staff browser, unlock **Staff access**, monitor the desk and lock it after use. The staff desk refreshes every 10 seconds while the session runs. The intake screen is open to anyone who can reach the server. Clear intake between patients.

- SQLite uses WAL and serialized writes. Use a local disk and a single app instance. Protect the file and its WAL, restrict host access, and test SQLite online backups. No automatic migrations.
- Each entry in DOCTORS is one bookable resource. Replace the three sample service labels with permanent unique doctor or room names before starting a pilot. Each day offers 30-minute slots from 09:00 to 17:30 IST. The UI offers up to 90 days ahead. Configure clinic hours, holidays and absences before operational use.
- A caregiver phone maps to one household. Patient identity within it uses normalized name and DOB. Check for shared numbers or identical names manually. Booking keys are single-use per payload. Same-key retries return the same ID. A changed payload or a competing key for an occupied slot fails.
- Claims are manual entries. Overdue means strictly more than 45 calendar days since filing in India. No payer portals are queried.

### REST export

In a second shell, use the same absolute database path and token. Start `python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000`. With a booked ID of 1:

```sh
curl -H "Authorization: Bearer $CLINIC_TOKEN" http://127.0.0.1:8000/fhir/Appointment/1
```

Returns an application/fhir+json collection Bundle with Patient, caregiver contact and linked Appointment. The example fullUrl base clinic.invalid must be replaced with a stable clinic namespace before exchange. The provider is display-only. Validate against the receiving system's profiles. No ABDM certification or full FHIR server is implied. [R4 Appointment](https://www.hl7.org/fhir/R4/appointment.html) · [R4 Patient](https://www.hl7.org/fhir/R4/patient.html)

### Optional model adapters

Persistent mode reads these environment variables. Leave AI_PROVIDER unset for ₹0 rule-based routing.

| AI_PROVIDER | Configuration |
|---|---|
| offline | Default. No model requests |
| ollama | Install a local model, set AI_MODEL to its name. OLLAMA_URL defaults to http://127.0.0.1:11434/api/generate |
| openai | AI_KEY, AI_MODEL and optional OPENAI_BASE_URL ending in /v1 |
| gemini | AI_KEY and AI_MODEL for Google generateContent |

Recognized red flags bypass the model. Other messages may be sent in full to the configured service. Obtain appropriate consent and review privacy and cost first. The model can only escalate to urgent or callback. Unrecognized output, timeouts and missing cloud keys fall back to deterministic rules. Free-form model answers never appear in chat.

### Optional n8n owner email

Import automations/n8n_clinic_intake_workflow.json via **Import from File**. The template uses email as the owner alert channel.

1. In the webhook select a Header Auth credential with name X-Clinic-Key and a fresh secret. Use a different secret from CLINIC_TOKEN.
2. Create a Google Sheet with tab Events and header cells event_id, kind, received. Connect Sheets OAuth, replace REPLACE_SHEET_ID and verify column mapping.
3. Select SMTP credentials and replace both example.invalid addresses. Publish the workflow. Set N8N_WEBHOOK to the production HTTPS webhook URL and N8N_KEY to its header secret. Restart the persistent app.
4. Send a synthetic event twice. Confirm one new row and one email. Use a new event ID per test.

```sh
curl -X POST "$N8N_WEBHOOK" -H "X-Clinic-Key: $N8N_KEY" -H 'Content-Type: application/json' -d '{"event_id":"urgent-test-1","kind":"urgent"}'
```

Only event ID and category leave the app through this hook. Deduplication uses previous execution history. Use one workflow per database. Monitor failed executions and reconcile with the desk. Webhook acceptance cannot confirm email delivery. The local queue remains authoritative. There is no guaranteed retry or external dispatch. Google, SMTP, model providers and hosting may incur fees.

## Verification and safety boundaries

```sh
pytest
python evals/run_evals.py
```

Read eval_report.md for all 30 synthetic cases. Adapter tests mock remote responses. No real credentials are needed. This benchmark cannot measure clinical sensitivity, Telugu coverage or reliability in real emergencies. Rules can overtrigger and miss paraphrases. The ten-minute callback is a staff target, dependent on valid contact details and staffing. The app does not call an ambulance, physician or patient. For emergencies in India call [112](https://112.gov.in/) immediately. Reference examples include [emergency symptoms](https://www.swast.nhs.uk/when-to-call-999) and [respiratory weakness](https://myasthenia.org/wp-content/uploads/Portals/0/Emergency%20Management%20for%20First%20Responders.pdf).

Before using real records obtain clinical and privacy review, implement individual staff accounts, session expiry, access auditing, TLS, rate limits, encryption, retention and deletion controls, tested recovery and monitored escalation with a staffed fallback. SQLite and the shared pilot token alone do not provide those protections.
