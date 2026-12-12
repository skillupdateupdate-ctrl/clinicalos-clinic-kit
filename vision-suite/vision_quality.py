"""Engineering heuristics for the resized analysis image. Scores are camera-dependent."""

import cv2, numpy as np, math


def quality(rgb):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    focus = float(cv2.Laplacian(cv2.GaussianBlur(gray, (3, 3), 0), cv2.CV_64F).var())
    glare = float(np.mean(np.min(rgb, axis=2) >= 250) * 100)
    grid = cv2.resize(gray, (6, 6), interpolation=cv2.INTER_AREA)
    uniform = float(grid.min()) / max(1, int(grid.max()))
    warnings = [
        msg
        for test, msg in [
            (focus < 7, "Image too blurry"),
            (glare > 4, "Glare detected"),
            (uniform < 0.65, "Uneven illumination"),
        ]
        if test
    ]
    return dict(
        focus=round(focus, 2),
        glare_pct=round(glare, 2),
        uniformity=round(uniform, 3),
        warnings=warnings,
    )


def calibrate(a, b, um):
    length = math.dist(a, b)
    if length < 5 or not 0.01 <= um / length <= 1:
        raise ValueError("Check reference distance and points.")
    return um / length
