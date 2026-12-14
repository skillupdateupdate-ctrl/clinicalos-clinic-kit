# Micro Tool Empire

A Streamlit workspace and a standalone multilingual site. No API keys, analytics scripts, remote fonts or external JavaScript. For immediate offline use, extract the archive and open **docs/index.html**. Use **docs/index-te.html** for Telugu.

## Inside ClinicalOS

This is an independent project. From the repository root run `cd micro-tool-empire` before all commands below. For a hosted Streamlit app select `micro-tool-empire/app.py` on main. No clinical database, secrets or patient data are needed. Use a separate Streamlit app from the clinical dashboard.

The GitHub Pages copy lives in `docs/micro-tool-empire/` at the repository root. To refresh it after rebuilding, run `python -m core.tool_website_factory` from this directory followed by `python -c "from core.tool_website_factory import generate_static_tool_site as build; build('../docs/micro-tool-empire')"`. Leave the clinic homepage and its assets in place.

## Studio

Use Python 3.12. In a fresh virtual environment run

```bash
python -m pip install --only-binary=:all: -r requirements.txt
pytest -v
streamlit run app.py --server.headless true
```

Node 22+ enables the additional JavaScript regression suite. Python tests cover the exported files, app screens and business rules. The Node suite reads the generated HTML and exercises each embedded calculator with a minimal document fixture.

## Publishing

Run `python -m core.tool_website_factory` to rebuild all 55 HTML pages in docs. The generated URLs assume https://skillupdateupdate-ctrl.github.io/clinicalos-clinic-kit/micro-tool-empire. For a different root or language subset, use Site factory, download docs.zip and replace only the corresponding generated tool files. Do not merge a smaller export over old files. Publish main /docs in GitHub Pages if Pages is available for the repository. A project-level robots.txt is included, but crawlers normally read /robots.txt on the host. Put those rules at the host root if you control it. Submit the sitemap separately. FAQ markup does not guarantee rich results or ranking.

Site scores use user-supplied estimates, log-scaled demand capped at 100,000 searches, inverse difficulty and CPC weights of 0.6, 0.8 or 1. Country identifies the market for the inputs. Portfolio checks rely on declared links and redirects, with no DNS or backlink crawling.

## Data handling

* Static tools run in the browser. Generated keys use Web Crypto with a 64-character alphabet. Never paste real passwords. Clipboard history can persist. The token estimate uses four Unicode code points per token.
* The studio processes input on its server. Run locally for private work. Use de-identified records, restrict server access and export before ending the session. CRM and portfolio rows live in session memory. No external messages, calls, payments or model requests are sent.
* Verification expects date, name and amount. Use one currency per batch. Example input follows.

```csv
date,name,amount
2026-12-01,Anu,"₹1,200"
2026-12-02,Ravi,unknown
```

Completeness contributes 30%, type checks 40% and bounds 30%. Any failed required check caps the result at 0.74. Review the original source, correct the three fields and tick approve. Export the audit log before leaving. These are rule scores, not calibrated probabilities. Additional fields are excluded from the clean export. Formula-like CSV strings are prefixed with an apostrophe.

## Commercial assumptions

The 20% creator markup applies to the creator quote. The selected advance applies to the full client price. The proposal is a scope for future services. Voice JSON and n8n expressions are configuration drafts. Connect and authenticate your own endpoint, enforce consent and verify business rules before any calls.

Funnel orders equal ad spend divided by cost per purchase. Profit deducts ads, GST, gateway and per-order costs from sales. GST defaults to a surcharge on ads. Inclusive sales instead extracts tax from gross receipts. Break-even ROAS divides the ad cost multiplier by the remaining revenue fraction. These are simplified scenarios. Currency rates, investment returns and tax inputs are manual.

## Clinical scope and references

Educational adult estimates only. ABG uses pH 7.35–7.45, bicarbonate 22–26 and PaCO₂ 35–45. Winter's range applies only to the low-pH, low-bicarbonate pattern here. This brief screen cannot exclude mixed disorders. Kidney estimates assume stable creatinine and entered weight. Body composition, pregnancy or acute illness may make estimates unsuitable. Resting energy is an estimate, not a diet target. Obtain clinical and native-language review before public clinical use.

* [Merck Manual — metabolic acidosis](https://www.merckmanuals.com/professional/nephrology/acid-base-regulation-and-disorders/metabolic-acidosis)
* [NIDDK — adult CKD-EPI equations](https://www.niddk.nih.gov/research-funding/research-programs/kidney-clinical-research-epidemiology/laboratory/glomerular-filtration-rate-equations/adults)
* [Cockcroft–Gault](https://www.mdcalc.com/calc/43/creatinine-clearance-cockcroft-gault-equation)
* [Mifflin–St Jeor](https://pubmed.ncbi.nlm.nih.gov/2305711/)
