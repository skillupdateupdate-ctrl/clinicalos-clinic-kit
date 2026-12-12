# Wound-Scan · exploratory colour tracking

Use Python 3.12 in a dedicated environment. Preserve the parent shared and backend folders. Run pip install -r requirements.txt, pytest and streamlit run app.py from this folder. Deploy wound-scan/app.py from main with Python 3.12. Use synthetic records on shared hosts.

White line in fixtures represents 10 mm over 100 pixels. The segmentation selects the centre contour by Lab distance from the border colour. Verify the outline, calibration, repeat lighting, lens, site and camera angle on every visit. Excludes curved surface geometry. Area is projected pixels times the squared reference ratio. Change is signed mm²/day across recorded dates, not a clinical healing rate. HSV bins are red, yellow, black and other. They do not identify tissue types. Skin tone, dressings, shadows, hair and glare can make all estimates wrong. Requires professional verification. No diagnostic or care decisions.

Clear the session series before changing targets. No photo database. Download a local PDF and preliminary Observation. For authenticated handoff see EMPIRE_BRAIN.md. Import synthetic examples only into explicitly isolated synthetic storage.
