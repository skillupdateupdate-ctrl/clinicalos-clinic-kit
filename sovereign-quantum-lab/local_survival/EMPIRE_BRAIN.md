# ClinicalOS workspace · independent handoff

The five projects use two source repositories. Start at https://github.com/skillupdateupdate-ctrl/clinicalos-clinic-kit and https://github.com/skillupdateupdate-ctrl/hemoscan-quantum-v1 . The four new or updated packages can also be extracted separately.

| Project | Directory | Local command |
|---|---|---|
| clinicalos-empire-hub | docs | python -m http.server 8080 --bind 127.0.0.1 |
| ClinicalOS v2.5 | repository root | python -m streamlit run app.py --server.port 8501 |
| HemoScanQuantum v1.2 | separate repository | python -m streamlit run app.py --server.port 8502 |
| neuro-alert-raksha | neuro-alert-raksha | python -m streamlit run app.py --server.port 8503 |
| sovereign-quantum-lab | sovereign-quantum-lab | python -m streamlit run app.py --server.port 8504 |

## Keep a local copy

Download both repositories as ZIPs. Preserve directories. From each Python project use python -m venv .venv then source .venv/bin/activate on Linux or .venv\Scripts\activate.bat on Windows CMD. Install with python -m pip install -r requirements.txt. For offline recovery on the same OS and Python version use python -m pip download -r requirements.txt -d wheels while online, then python -m pip install --no-index --find-links wheels -r requirements.txt. Store wheel caches outside public git. Run one service at a time if RAM is tight. Bind private apps to loopback. For an isolated ClinicalOS example set CLINICALOS_DEMO_MODE=true before launch. Do not lose recovery passphrases.

## Contract and rehearsal

1. Use a fictional booking. Copy the confidential patient UUID / appointment UUID code from Lab Reports. These are clinic-scoped identifiers.
2. Generate a synthetic HemoScan field. Its preliminary DiagnosticReport carries referenced observations for candidate count, median diameter in µm, circularity, pallor ratio and µm/pixel. No image or PDF bytes.
3. Open RAKSHA Demo. A collection carries respiratory Flag plus preliminary observations for tier (0–2), fatigue, optional mrd-left/right, delta-left/right and asymmetry. The VISIT extension and subject identifier must match ClinicalOS. Import both files at that visit and confirm urgent acknowledgement if applicable. A file is not an emergency channel.
4. Download research CSV and FHIR. The research Observation represents one visit with a keyed pseudonym, visit index, age band and numerical features. Verify CSV and FHIR agree. These data remain sensitive. Model comparisons use separate artificial labels.
5. Run pytest separately in each Python project. Then run python evals/run_evals.py, python evals/run_morphometry_eval.py, python evals/run_neuro_eval.py and python notebooks/quick_demo.py in their respective directories. Never lower a threshold to hide test failures.

## Agent handoff

Give Gemini, Claude, Codex or an offline model this instruction with synthetic code only.

> Read AGENTS.md and the relevant README. Identify entry points, destination branch and tests. Keep demo isolation, role checks, strict file matching, migration safety and fixed emergency guidance. Never send records, identifiers, facial images, model credentials or backups. Show failing tests first, change the smallest responsible module, run its suite and check the adjacent file handoff. Report unresolved issues and rollback steps. Do not publish without authorization.

Ollama is optional. With Ollama installed locally, download a small model once using ollama pull gemma3:1b. Set AI_PROVIDER=ollama and AI_MODEL=gemma3:1b for the optional ClinicalOS adapter. Its isolated demo always uses rules. Check memory use locally. ollama_bridge.py is a separate synthetic smoke helper. Keep the default rules when offline. Modal is a separate optional synthetic example requiring an account, modal package and explicit cost opt-in. It may consume credits or incur charges. CPU-only local workflows require no subscription, excluding equipment, power and connectivity.

## Decision checks

Measure unanswered requests and staff minutes before proposing pricing. Ask reception which step is confusing. Reject wrong-visit links and test outage response. Compare saved time with actual support costs. Try a manual call list as a baseline. Stop a pilot for privacy or safety failures. Require real review before marketing clinical capability.
