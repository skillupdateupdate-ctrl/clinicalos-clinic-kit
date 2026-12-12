"""Read only research columns. Never infer labels or join on patient names."""

import csv, io, json, math, re
import numpy as np

KEYS = ("diameter", "pallor", "asymmetry", "fatigue")
FIELDS = {"subject", "visit_index", "age_band", "tier", "circularity", *KEYS}
HEMO = "urn:uuid:37eff93a-f9e2-47ca-b216-7ce7a89ca719"
NEURO = "urn:uuid:ae6d15e8-f337-48a6-9a8d-d14761a780c9"


def extract(raw):
    if raw["resourceType"] == "DiagnosticReport":
        return [
            {
                o["id"]: o["valueQuantity"]["value"]
                for o in raw["contained"]
                if o["id"] in KEYS and o["code"]["coding"][0]["system"] == HEMO
            }
        ]
    if raw["resourceType"] != "Bundle":
        raise ValueError("Expected R4")
    rows = []
    neuro = {}
    for entry in raw.get("entry", []):
        r = entry["resource"]
        if r["resourceType"] == "Flag":
            continue
        if r["resourceType"] != "Observation":
            raise ValueError("Use research exports only")
        if r["code"].get("text") == "Research visit":
            rows.append(
                {
                    "subject": r["identifier"][0]["value"],
                    **{c["code"]["text"]: c["valueString"] for c in r["component"]},
                }
            )
        else:
            coding = r["code"]["coding"][0]
            if coding["system"] != NEURO:
                raise ValueError("Unknown source")
            k = coding["code"]
            if k in FIELDS:
                neuro[k] = r["valueQuantity"]["value"]
    return rows + ([neuro] if neuro else [])


def ingest(content):
    if len(content) > 8_000_000:
        raise ValueError("Maximum 8 MB")
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig")
    if content.lstrip().startswith("{"):
        rows = extract(json.loads(content))
    else:
        reader = csv.DictReader(io.StringIO(content))
        if (
            "diameter_um" in (reader.fieldnames or [])
            and "pallor_ratio" in reader.fieldnames
        ):
            cells = list(reader)
            if not cells:
                raise ValueError("Empty field")
            rows = [
                {
                    k: float(np.median([float(r[col]) for r in cells]))
                    for k, col in (
                        ("diameter", "diameter_um"),
                        ("pallor", "pallor_ratio"),
                    )
                }
            ]
        else:
            rows = list(reader)
    clean = []
    for row in rows:
        if not set(row) <= FIELDS or not set(row) & set(KEYS):
            raise ValueError("Unexpected columns")
        item = {}
        for k, v in row.items():
            if v == "":
                continue
            if k in ("subject", "age_band"):
                if not re.fullmatch(
                    "[0-9a-f]{64}" if k == "subject" else r"\d{1,3}-\d{1,3}", v
                ):
                    raise ValueError("Invalid research ID or age band")
                item[k] = v
            else:
                x = float(v)
                if not math.isfinite(x):
                    raise ValueError("Nonfinite data")
                item[k] = x
        clean.append(item)
    return clean


def cohort(n=96, seed=25):
    rng = np.random.default_rng(seed)
    z = rng.normal(size=(n, 4))
    x = np.clip(
        [7.45, 0.36, 0.11, 4] + z * [0.88, 0.12, 0.07, 2.4],
        [3, 0.01, 0, 0],
        [14, 0.95, 0.65, 10],
    )
    # Artificial binary response, unrelated to any diagnosis.
    y = (
        0.75 * z[:, 2] + 0.8 * z[:, 3] + 0.35 * z[:, 0] * z[:, 1] + rng.normal(size=n)
        > 0.1
    ).astype(int)
    return x, y
