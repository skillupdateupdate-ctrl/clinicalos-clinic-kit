# HemoScanQuantum v1.2

Python 3.12. Run commands at the project root.

- app.py handles Streamlit controls. Cache only deterministic demo images. Never log, persist or share uploaded fields.
- core/images.py checks JPEG/PNG inputs and returns RGB plus the resize factor. Multiply the original µm/px by that factor exactly once.
- core/morphometry.py operates on uint8 RGB. Keep segmentation independent of labels, seeds and ground truth. Maintain the low-count abstention, and test thresholds, region geometry and calibration.
- core/sample_generator.py supplies procedural phantoms. evals/run_morphometry_eval.py compares flags and field counts. Keep fixed seeds and document any changes to test conditions.
- core/exchange.py generates preliminary reports only. Preserve the ClinicalOS visit code, units and synthetic boundary.
- core/report_generator.py uses only local PDF resources. Keep the verification notice visible. Never turn morphology into a patient diagnosis.

```sh
python -m pip install -r requirements.txt
pytest
python evals/run_morphometry_eval.py
python -m core.sample_generator
python -m streamlit run app.py --server.address 127.0.0.1
```

The evaluation writes eval_report.md and fails on any class or count mismatch. The generator refreshes only the three demo PNGs in samples/.
