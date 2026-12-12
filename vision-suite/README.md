# HemoScanQuantum v1.2

**Research & Screening Support Only — Requires Pathologist Verification**

Explore red-cell shape, diameter and central pallor in one microscopy field. The app runs on CPU without a model, API key, CDN or external inference service. Synthetic fields are generated locally. The dashboard shows per-field size and central pallor distributions. Open the cell inspector to magnify a candidate and compare its original and annotated crops.

## Quick start on a laptop

Unzip and open a terminal inside the folder containing app.py. Install Python 3.12 first. On Windows open Command Prompt and run the following.

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

On Linux or macOS run the following.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open [localhost:8501](http://localhost:8501). After installation you can disconnect from the internet. On subsequent launches activate the environment and repeat only the Streamlit command. Stop with Ctrl+C.

For installation on a disconnected computer, use a connected machine with the same Python, operating system and CPU architecture. Run `python -m pip download --only-binary=:all: -r requirements.txt -d wheels`. Copy the wheels folder and project to the offline computer. Replace the pip install command with `python -m pip install --no-index --find-links=wheels -r requirements.txt`. Dependencies are not bundled in the ZIP.

## Use the app

1. Tap Normal, Microcytic Hypochromic or Macrocytic. Each generated field has a known scale of 0.140 µm/px. The Normal button names a synthetic target only.
2. Compare the input and overlay. Narrow displays stack the panels. Blue outlines indicate microcytic candidates, green normocytic and purple macrocytic. Amber dots indicate enlarged central pallor. Confirm outlines visually before interpreting any summary.
3. Download a PDF with the annotated field or a CSV with candidate IDs, centers, area and measurements. Choose Microcytic Hypochromic and download the report for a sample PDF.
4. Run `python -m core.sample_generator` to create three PNGs. Try Gallery with samples/macrocytic.png at 0.140 µm/px. Camera requires browser permission and usually HTTPS or localhost. Use an actual microscope field through a suitable adapter. Ordinary photos cannot resolve red cells.
5. In Eval Benchmark, run all 15 generated fields. Results are computed in memory. Download the report or reproduce it from the terminal.

## Calibration and limits

Use a stage micrometer captured with identical optics, camera resolution, zoom, crop and processing. Divide a known length in micrometers by the measured pixel span. For example, 70 µm across 500 original pixels gives 0.140 µm/px. Do not estimate scale from a presumed typical cell size. Verify the scale before enabling measurements. If zoom or resolution changes, repeat calibration.

JPEG and PNG only, up to 12 MB and 20 megapixels. Images are orientation-corrected and reduced to a maximum long edge of 1800 pixels. The analysis scale is the original scale times the original-to-analysis width ratio. The PDF reports analysis scale. CSV pixel coordinates refer to this resized field with the origin at top left. Crop a representative monolayer before uploading when fine details would be lost. Both scale values must be within 0.010–1.000 µm/px. Very small objects are filtered even within that range.

## How measurements work

- Gaussian smoothing of the green channel, CLAHE, Gaussian smoothing and inverse Otsu thresholding emphasize stained rims. Morphology suppresses specks and fills dim internal gaps. Distance peaks seed OpenCV watershed to split touching candidates.
- The filter excludes edge fragments, regions below 120 pixels, equivalent diameters outside 2.5–16 µm, low contrast and circularity below 0.58. These engineering choices may systematically omit abnormal cells.
- Equivalent diameter = 2 × sqrt(region pixels / π) × analysis scale. Circularity = 4π × contour area / perimeter², capped at one.
- Central pallor ratio = sqrt(central bright area / cell area), an equivalent diameter ratio. A connected bright region must reach the estimated center. Brightness must exceed 55% of the rim-to-background difference above the rim. The search excludes the outer fifth of the equivalent radius. Missing central brightness yields zero.
- Each accepted cell receives a size descriptor. Diameter below 6 µm is microcytic, above 9 µm macrocytic, and in between normocytic. Pallor ratio above 0.50 adds a hypochromic flag. The field uses the two medians independently. Below ten candidates the field label is withheld. These median rules and minimum sample size are software heuristics.
- Morphology reference: [Clinical Methods, Chapter 155, Peripheral Blood Smear](https://www.ncbi.nlm.nih.gov/books/NBK263/). The reference describes morphology. It does not validate this algorithm.

**Limitations.** A field count is not an RBC concentration. A diameter is not MCV. No hemoglobin is measured. Normal-looking morphology cannot establish or exclude anemia. Mixed populations may be hidden by medians. Clumps, poikilocytes, leukocytes, platelets, debris, glare, focus and stain variation can cause false detections or missed cells. The app has no validated quality or cell-type classifier. It has not been clinically validated. Do not use it for diagnosis, treatment or triage.

## Reproduce the benchmark

```sh
pytest
python evals/run_morphometry_eval.py
python -m core.sample_generator
```

The runner generates seeds 0 through 4 for each class and writes eval_report.md. Seed 42 is used for the three phone demos. Reference counts are cells actually rendered. Count agreement subtracts the sum of absolute per-field errors divided by total reference cells from one. Both checks must be perfect for the fixed regression run to exit successfully. Matching counts do not prove correct object matching. The fixtures informed development and are not an independent validation set. The generator varies cell size, ellipticity, stain, lighting, blur and noise. It does not capture full patient variability.

## Streamlit Community Cloud

Cloud hosting requires connectivity and transfers uploads to the remote server. Use only synthetic or properly de-identified examples. Use local mode for offline work. No authentication or protected clinical workflow is included. The app does not intentionally store uploaded files or cache their analysis between users. Reports contain the annotated field, including any identifying text visible in it.

1. Use the existing skillupdateupdate-ctrl/hemoscan-quantum-v1 repository. Keep core, evals and .streamlit intact. Exclude personal images and exports.
2. Sign in to [Community Cloud](https://share.streamlit.io/) and choose Create app. Select your repository, branch and app.py.
3. Select Python 3.12 in Advanced settings and deploy without secrets. See the [official deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

The pipeline uses one OpenCV thread, bounded image dimensions and sequential benchmark processing. Concurrent cloud users can increase memory use. Cloud availability and camera permissions depend on the host and browser.

## ClinicalOS v2 handoff

1. Open ClinicalOS staff → Lab Reports. Confirm the patient and visit and copy the code. It contains two pseudonymous identifiers. Keep it confidential.
2. In HemoScan choose the matching field. Confirm scale and inspect outlines. Below ten candidates no handoff is offered. Expand **ClinicalOS handoff** and paste the code.
3. Download the preliminary DiagnosticReport JSON. Use the same screen state to download its PDF if needed. Return to the same ClinicalOS visit, verify the source and link the JSON. Synthetic files only work with isolated demo visits. Use fictional data only.

This is manual file exchange. No shared database password, image, PDF bytes or demographics are embedded. The five contained observations describe count, median diameter (µm), circularity, central pallor diameter ratio and analysis scale (µm/px). A SHA-256 digest and byte length identify the generated PDF. Regenerating a PDF can change its timestamp and digest. A digest does not authenticate a sender. The file uses local codes and extensions, needs independent review and does not certify an ABDM record. Gallery and camera send images to the host. Keep identifiable material off this service.

## v3 shared suite

Deploy vision-suite/app.py with parent shared and backend folders. Inspect glare, Laplacian variance and grid illumination before segmentation. Two-point distances use original image pixels. These heuristic gates may reject usable fields or accept poor images. Run python evals/stress_benchmark.py for 12 degraded fields including additional overlap. It deliberately bypasses UI rejection to measure failures. See stress_report.md separately from the clean benchmark. The correction for broad illumination falloff was developed using these fixtures. Independent validation is still needed.
