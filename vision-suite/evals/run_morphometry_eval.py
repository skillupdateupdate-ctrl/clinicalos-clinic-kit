"""Run the fixed synthetic benchmark in memory. No fixture metadata goes to OpenCV."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from core.morphometry import analyze
from core.sample_generator import CLASSES, SCALE, generate


def benchmark():
    rows = []
    for label, expected in zip(
        CLASSES, ("Normocytic", "Microcytic Hypochromic", "Macrocytic"), strict=True
    ):
        for seed in range(5):
            image, n = generate(label, seed)
            r = analyze(image, SCALE)
            rows.append((label, seed, expected, r.flag, n, len(r.cells)))
    hits = sum(a == b for _, _, a, b, _, _ in rows)
    total = sum(n for *_, n, _ in rows)
    absolute = sum(abs(n - k) for *_, n, k in rows)
    exact = sum(n == k for *_, n, k in rows)
    score = 1 - absolute / total
    lines = [
        "# HemoScanQuantum v1.2 | Synthetic benchmark",
        "",
        f"**Classification** {hits}/15 ({hits / 15:.2%}) · **Cell-count agreement** {score:.2%}",
        "",
        f"Exact counts in {exact}/15 fields. Total drawn {total}. Total counted {sum(r[-1] for r in rows)}. Absolute error {absolute}. Mean absolute error {absolute / 15:.2f} cells per field.",
        "",
        "Count agreement = 1 − sum of absolute field count errors / sum of drawn counts. Equal counts can hide mismatched objects. This is not object-level precision or recall.",
        "",
        "| Field | Seed | Expected | Observed | Drawn | Counted | Absolute error |",
        "|---|---:|---|---|---:|---:|---:|",
    ]
    for label, seed, a, b, n, k in rows:
        lines.append(f"| {label} | {seed} | {a} | {b} | {n} | {k} | {abs(n - k)} |")
    lines += [
        "",
        f"Five deterministic fields per class at {SCALE} µm/px. Normal denotes a normocytic synthetic target without an enlarged pallor flag. Each target uses the actual number of rendered cells.",
        "",
        "Development fixtures share one generator. No clinical images, diagnoses, independent cohort or evidence of clinical accuracy.",
        "",
    ]
    return "\n".join(lines), hits, score


if __name__ == "__main__":
    report, hits, score = benchmark()
    print(report)
    (ROOT / "eval_report.md").write_text(report, encoding="utf-8")
    sys.exit(int(hits != 15 or score < 1.0))
