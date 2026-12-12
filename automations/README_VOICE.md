# Telugu and English scheduling bridge

Use synthetic callers only. Telephony, WhatsApp business access, hosted automation and voice models can incur fees. All are optional. The JSON is a portable prompt and function specification, not a provisioned phone number or provider-specific agent import.

1. In the Retell or Bolna agent editor select a Telugu and English capable voice and transcription model. Paste the prompt from telugu_voice_agent_spec.json. Set caller consent, recording and data retention controls per local review. Ask a Telugu-speaking clinician to check the scripts. Keep a staffed fallback. Turn off autonomous bookings and tool selection beyond calendar_request.
2. Configure a custom HTTP function named calendar_request with the supplied parameters schema, fixed description field “Request clinic callback”, provider call ID as event_id, authenticated POST to the published n8n webhook. Normalize Indian mobile numbers to ten digits or +91. For WhatsApp, use a verified inbound gateway with signature verification and consent, map message ID, text and source number into the same body, name clinic_intake. This webhook cannot accept native Meta webhooks directly.
3. Run the separate FastAPI process from the project root with the clinic database settings and a random AUTOMATION_TOKEN of at least 32 characters. Use python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000 behind an authenticated TLS gateway. Limit body size, traffic and log retention. Community Cloud serves Streamlit only.
4. Import n8n_clinic_intake_workflow.json. Set Header Auth on the webhook with a separate random inbound credential. On both HTTP nodes set the clinic HTTPS host and Header Auth with Authorization set to Bearer followed by a space and AUTOMATION_TOKEN. Set SMTP credentials and both email addresses. Review workflow data retention and disable workflow execution storage. Test before publishing. Keep legacy_owner_alert.json separate, for outbound event-only notifications.
5. Post this example twice. Expect the same receipt and one inquiry. Change message without changing event_id and expect 422. Daily totals run at 18:00 IST and contain no patient details. Check daily open urgent counts against Desk. Never use a digest for emergency response.

~~~json
{"name":"calendar_request","description":"Request clinic callback","event_id":"test-001","mobile":"9000000000","message":"Please book a visit"}
~~~

A successful response records a request for staff. It never reserves a slot. On timeout retry with the same ID, then route failures to a staffed queue. No automatic emergency dispatch. The India emergency script needs replacement before any international use.
