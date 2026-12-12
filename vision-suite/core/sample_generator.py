"""Procedural RGB microscopy phantoms. Ground truth never enters the analyzer."""

import cv2
import numpy as np

CLASSES = ("Normal", "Microcytic Hypochromic", "Macrocytic")
SCALE = 0.14


def generate(label="Normal", seed=42, *, scale=SCALE, count=52, spacing=0.96):
    """Return an RGB field and the actual number of fully drawn cells."""
    diameter, pallor = dict(
        zip(CLASSES, [(7.55, 0.36), (5.3, 0.64), (10.45, 0.37)], strict=True)
    )[label]
    rng = np.random.default_rng(seed)
    h, w = 544, 800
    y, x = np.mgrid[:h, :w].astype(np.float32)
    shade = (
        1
        - 0.043 * ((x / w - 0.45) ** 2 + (y / h - 0.55) ** 2)
        + rng.uniform(-0.025, 0.025) * x / w
    )
    img = shade[:, :, None] * np.array([249, 240, 237], np.float32)
    centers = []
    for _ in range(4500):
        if len(centers) >= count:
            break
        r = diameter * rng.uniform(0.925, 1.075) / (2 * scale)
        a, b = rng.uniform(1, 1.1), rng.uniform(0, np.pi)
        m = int(np.ceil(r * a)) + 4
        if 2 * m >= h:
            raise ValueError("Scale too small for synthetic field")
        cx, cy = rng.integers(m, w - m), rng.integers(m, h - m)
        if any(
            (cx - u) ** 2 + (cy - v) ** 2 < (spacing * (r + s)) ** 2 for u, v, s in centers
        ):
            continue
        centers.append((cx, cy, r))
        roi = np.s_[cy - m : cy + m + 1, cx - m : cx + m + 1]
        dx, dy = x[roi] - cx, y[roi] - cy
        X = (dx * np.cos(b) + dy * np.sin(b)) / (a * r)
        Y = (-dx * np.sin(b) + dy * np.cos(b)) * a / r
        theta = np.arctan2(Y, X)
        d = np.hypot(X, Y) * (
            1 + 0.018 * np.sin(3 * theta + b) + 0.009 * np.cos(5 * theta)
        )
        p = pallor + rng.normal(0, 0.028)
        hollow = np.hypot(X + 0.045, Y - 0.035)
        density = (0.19 + 0.81 / (1 + np.exp(np.clip((p - hollow) * 24, -60, 60)))) * (
            0.93 + 0.06 * X + 0.05 * np.cos(2 * theta)
        )
        density *= np.clip((1.025 - d) * 20, 0, 1)
        tint = np.array([32, 104, 81], np.float32) * rng.uniform(0.87, 1.12)
        img[roi] *= 1 - density[:, :, None] * tint / 250
    # Sparse violet platelet-like specks and camera blur.
    for _ in range(14):
        cx, cy = int(rng.integers(8, w - 8)), int(rng.integers(8, h - 8))
        if all((cx - u) ** 2 + (cy - v) ** 2 > (s + 9) ** 2 for u, v, s in centers):
            cv2.ellipse(
                img,
                (cx, cy),
                (4, 3),
                int(rng.integers(180)),
                0,
                360,
                (144, 101, 164),
                -1,
            )
    img = cv2.GaussianBlur(img, (7, 7), rng.uniform(0.75, 1.35))
    img += rng.normal(0, rng.uniform(1, 3), img.shape).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.uint8), len(centers)


if __name__ == "__main__":
    from pathlib import Path

    from PIL import Image

    folder = Path(__file__).resolve().parents[1] / "samples"
    folder.mkdir(exist_ok=True)
    for name in CLASSES:
        rgb, number = generate(name)
        path = folder / (name.lower().replace(" ", "_") + ".png")
        Image.fromarray(rgb).save(path)
        print(path.name, number, "cells")
