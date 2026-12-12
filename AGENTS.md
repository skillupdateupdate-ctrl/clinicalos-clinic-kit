# ClinicalOS Clinic Kit v3.0

Use Python 3.12. Run from the repository root.

- Keep Streamlit presentation in app.py, persistence in backend/database.py, R4 mapping in backend/fhir.py, account controls in backend/auth.py and links in backend/access.py, HTTP in backend/api.py and routing in backend/triage_agent.py.
- Apply emergency rules before network calls. Only fixed response templates may reach users. Unknown questions require staff. Add regression cases for missed phrases.
- Canonicalize IST slots and caregiver mobiles. Keep both unique slot and unique request guarantees. Parameterize SQL. Commit booking, inquiry resolution and audit in one transaction.
- Use one database per clinic. Never fall back from failed remote storage. Use isolated synthetic data in tests. Never commit records, tokens, logs or downloaded exports. Never send patient text to the automation.
- Review the individual emergency cases even when the aggregate score is high. Keep the fixed benchmark separate from regression tests.

```sh
python -m pip install -r requirements.txt
pytest
python evals/run_evals.py
python -m streamlit run app.py
```

The benchmark overwrites eval_report.md in the project root. For the optional REST process use the same CLINIC_DB and CLINIC_TOKEN as Streamlit and run `python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000`.

- Recheck roles at protected operations. Keep demo opt-in, clinical storage isolated, backup staging non-destructive and research fields allowlisted.
- Run each sibling app from its own directory and environment. Do not combine app dependency files.

Use EMPIRE_BRAIN.md for directory-specific commands and deployment. Root integration checks require wound-scan/requirements.txt as well. Keep shared/spine.py the only cross-module writer. Review changes to schema and backup tables together. Protect clinical approvals and keep synthetic and field data separate. Never alter expected labels to make benchmarks pass. Test offline and report degraded results honestly.
