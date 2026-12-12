import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.morphometry import analyze
from core.sample_generator import CLASSES, generate, SCALE
from vision_quality import quality
import numpy as np


def stress():
    rows = []
    for label, expected in zip(
        CLASSES, ["Normocytic", "Microcytic Hypochromic", "Macrocytic"]
    ):
        for seed, condition in enumerate(
            ["Vignette", "Stain", "Sensor noise", "Overlap"]
        ):
            x, n = generate(label, 100 + seed, spacing=0.55 if seed == 3 else 0.96)
            y, w = np.mgrid[-1:1:544j, -1:1:800j]
            field = x.astype(float)
            if seed == 0:
                field *= 1 - 0.23 * (w * w + y * y)[:, :, None]
            if seed == 1:
                field *= [0.85, 1.04, 0.94]
            if seed == 2:
                field += np.random.default_rng(102).normal(0, 12, x.shape)
            field = np.clip(field, 0, 255).astype("uint8")
            r = analyze(field, SCALE)
            rows.append(
                (
                    label,
                    condition,
                    n,
                    len(r.cells),
                    r.flag,
                    expected == r.flag,
                    ",".join(quality(field)["warnings"]) or "pass",
                )
            )
    return rows


def report():
    rows = stress()
    error = sum(abs(r[2] - r[3]) for r in rows)
    score = 1 - error / sum(r[2] for r in rows)
    return "\n".join(
        [
            "# Degraded synthetic fields",
            "",
            f"Class matches {sum(r[5] for r in rows)}/12 · count agreement {score:.2%} · absolute error {error}",
            "Forced analysis includes fields rejected by the UI. See eval_report.md for clean controls. No clinical validation.",
            "",
            "|Field|Condition|Drawn|Detected|Flag|Match|Gate|",
            "|---|---|---|---|---|---|---|",
            *["|" + "|".join(map(str, r)) + "|" for r in rows],
        ]
    )


if __name__ == "__main__":
    text = report()
    print(text)
    (ROOT / "stress_report.md").write_text(text)
