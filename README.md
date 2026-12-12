# ClinicalOS Clinic Kit v2.0

English and తెలుగు reception, booking, claims follow-up and preliminary HemoScan reports. Pilot with fictional records only. No paid API is required. Public intake cannot dispatch help. Keep a staffed phone fallback.

## Three-minute Turso and Streamlit setup

Allow extra time for account creation, CLI installation and a cold rebuild. Keep credentials out of GitHub, chat and screenshots.

1. **Minute 1** · Sign in to [Turso](https://app.turso.tech) on the free plan. Create a separate **libSQL** database for this clinic. Copy the database URL and generate a database-specific read/write token. With the [Turso CLI](https://docs.turso.tech/quickstart) installed, the equivalent commands are below. Use a unique name. Omit the newer --tursodb engine flag.

   ~~~sh
   turso auth login
   turso db create clinic-demo01
   turso db show clinic-demo01 --url
   turso db tokens create clinic-demo01
   ~~~

2. **Minute 2** · Open [Streamlit My apps](https://share.streamlit.io/). For the existing ClinicalOS app choose **⋮ → Settings → Secrets**. For a new deployment select **Create app → GitHub → skillupdateupdate-ctrl/clinicalos-clinic-kit → main → app.py**, Python 3.12, Advanced settings → Secrets. Paste these as top-level TOML strings. Replace every placeholder, including the PIN. Use the app's own full HTTPS address, never the dashboard URL. For a new app omit CLINIC_PUBLIC_URL until its address is known.

   ~~~toml
   CLINIC_ID = "clinic-demo01"
   TURSO_DATABASE_URL = "libsql://REPLACE.turso.io"
   TURSO_AUTH_TOKEN = "REPLACE_WITH_DATABASE_TOKEN"
   STAFF_PIN = "REPLACE_WITH_12_RANDOM_DIGITS"
   CLINIC_PUBLIC_URL = "https://REPLACE.streamlit.app"
   ~~~

3. **Minute 3** · Save and reopen. Check the banner says **Turso**. Book a fictional appointment for tomorrow via the app address with `?view=intake`. Open `?view=staff` in another browser, enter the PIN and select tomorrow in Desk. Reload, sign in again and verify the same visit appears once. Reboot the app and repeat before relying on persistence. Test the downloaded QR from a second phone. Print only when it opens the public form. On Android turn off Chrome **Desktop site** for the phone layout.

If the banner says Demo or SQLite, stop and check the top-level secret names. Wrong PIN five times locks staff access for five minutes across this clinic. A connected desk checks expiry on refresh. Lock before stepping away. A token error or clinic mismatch should stop access. Never work around an outage by clearing secrets. Restore the original credentials, verify recent bookings and reconcile paper requests before resuming. Monitor [free limits](https://turso.tech/pricing), especially reads while the desk refreshes. Hosted persistence requires network access. No automatic local replica, recovery guarantee or uptime SLA is included.

[Streamlit secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) · [Python driver](https://docs.turso.tech/sdk/python/quickstart) · [Pilot and international readiness](PILOT.md)

## Local use and migration

Use Python 3.12 and run from the extracted repository root. Preserve backend, evals and tests folders. Never copy Python files individually into one directory.

~~~sh
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# Windows PowerShell instead uses .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
~~~

- **Isolated demo** · With no clinic settings, open [localhost](http://localhost:8501), choose Staff sign-in and enter **1234**. Three visits tomorrow and three claims are fictional. Refresh resets the demo. Use one ClinicalOS tab for intake and sign-in. Different sessions do not share demo records.
- **Persistent offline** · Set STAFF_PIN to 8–16 random digits in local Streamlit secrets or the environment and restart. Omit both Turso variables. Default storage is clinic.sqlite3. With CLINIC_ID set, each non-default slug has its own clinic-SLUG.sqlite3. CLINIC_DB can override with a protected absolute path. SQLite needs durable disk on a trusted host. Cloud local disk can disappear. A phone cannot reach a laptop's localhost. Use separately secured HTTPS hosting for QR access.
- **Isolation** · Deploy one app and database per clinic with distinct PIN, token, stable ID and optional FHIR base. A clinic ID is a lowercase slug of at most 48 letters, digits, underscores or hyphens. It is checked against database metadata and never selected by patient input. Changing a slug can select another local file. No shared-table tenancy.
- **Upgrade** · Stop writes, make and test a SQLite online backup with the SQLite backup API before first open. Retain the original CLINIC_DB path. Add STAFF_PIN even if using legacy CLINIC_TOKEN. First open adds the optional ABHA column, namespace and report tables transactionally. Verify counts and a known visit. On failure stop the app, restore the backup and previous source together. Switching to a new Turso database does not transfer local records or recover a cleared demo.

## Reception workflow

Public intake is available at the root. The explicit intake URL hides staff navigation. The QR contains only the intake address. Service names represent one bookable resource each. Configure actual hours, holidays and providers before operational use. Slots are 30 minutes, 09:00 through 17:30 IST. Staff can filter by date, provider or name and see overdue callback targets. Use English or Telugu WhatsApp drafts only with permission after verifying the number. A draft opens WhatsApp and staff must send it. Demo drafts omit the recipient. The link discloses destination and time to WhatsApp, and may remain in browser history. No delivery tracking.

Claims are manual. A claim becomes overdue on calendar day 46. No insurer portal is queried. ABHA can be attached in Desk after identity and consent checks. A unique 14-digit string is checked for format only. No national identity verification or automatic correction. Shared phones and identical names and dates of birth need manual reconciliation.

## HemoScan lab exchange

1. In Staff → Lab Reports verify the patient, date of birth and visit. Copy the confidential two-part code.
2. In [HemoScanQuantum v1.2](https://github.com/skillupdateupdate-ctrl/hemoscan-quantum-v1), open a synthetic field for the isolated demo. Expand **ClinicalOS handoff** and paste the code. Download DiagnosticReport JSON. No patient names or ABHA are needed there.
3. Return to the same visit. Upload the JSON or paste it, check provenance and confirm. Only record a practitioner who actually interpreted the field. The app accepts this specific preliminary format up to 64 KB. It rejects mismatched visit or patient codes, units, summary and demo mode. Persistent mode expects the non-demo format. Use only artificial, unidentifiable test images for testing. Report IDs deduplicate retries. The original PDF hash and size, if provided, stay with the first import. No PDF bytes or images are stored.
4. Open the visit in Desk and download **FHIR R4**. The JSON includes patient, caregiver, service, appointment and any linked preliminary reports and observations. No automated transfers or final clinical sign-off. Visit codes help match records but cannot authenticate a lab. Protect files and verify the source separately.

## Interoperability boundaries

The R4 collection uses stable clinic-scoped UUID URNs. To use HTTPS fullUrls set CLINIC_FHIR_BASE_URL to a unique URI such as https://your-domain.example/clinic-a/fhir. The URI identifies resources and does not host a server. The ABHA identifier system is https://healthid.abdm.gov.in. The patient, appointment and lab mapping targets [ABDM 6.5.0](https://nrces.in/ndhm/fhir/r4/6.5.0/). The [lab profile](https://nrces.in/ndhm/fhir/r4/6.5.0/StructureDefinition-DiagnosticReportLab.html) needs an interpreter. Unreviewed files cannot meet that requirement. Local codes and custom visit extensions need review and mapping. Validate against the receiving profiles before exchange. This collection is neither an ABDM document bundle nor a certification claim.

For the optional local REST export set CLINIC_TOKEN to a separate random secret of at least 32 characters. Supply the API process with the same database environment variables as the UI. The API does not load Streamlit secrets files. Bind only to a trusted loopback interface.

~~~sh
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
# Second shell, with the same token
curl -H "Authorization: Bearer $CLINIC_TOKEN" http://127.0.0.1:8000/fhir/Appointment/1
~~~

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

Before using real records obtain clinical and privacy review, implement individual staff accounts, stronger session controls, access auditing, TLS, rate limits, encryption, retention and deletion controls, tested recovery and monitored escalation with a staffed fallback. SQLite and the shared staff PIN alone do not provide those protections.
