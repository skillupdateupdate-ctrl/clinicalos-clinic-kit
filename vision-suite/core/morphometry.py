"""Deterministic RGB to candidate measurements. No network or patient state."""

from dataclasses import dataclass
from math import pi, sqrt

import cv2
import numpy as np

cv2.setNumThreads(1)
MIN_CELLS = 10
COLORS = {
    "Microcytic": (18, 96, 209),
    "Normocytic": (0, 121, 104),
    "Macrocytic": (130, 54, 173),
}
GOLD = (185, 91, 0)


def size_flag(d):
    return "Microcytic" if d < 6 else "Macrocytic" if d > 9 else "Normocytic"


@dataclass
class Result:
    cells: list
    overlay: np.ndarray
    scale: float

    @property
    def medians(self):
        return (
            {
                k: float(np.median([c[k] for c in self.cells]))
                for k in ("diameter_um", "circularity", "pallor_ratio")
            }
            if self.cells
            else {}
        )

    @property
    def flag(self):
        if len(self.cells) < MIN_CELLS:
            return "Insufficient cells"
        m = self.medians
        return size_flag(m["diameter_um"]) + (
            " Hypochromic" if m["pallor_ratio"] > 0.5 else ""
        )


def _markers(mask):
    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    smooth = cv2.GaussianBlur(dist, (9, 9), 1.6)
    peaks = (
        (smooth == cv2.dilate(smooth, np.ones((11, 11), np.uint8))) & (dist >= 5)
    ).astype(np.uint8)
    n, markers = cv2.connectedComponents(peaks)
    if n > 4500:
        raise ValueError("Too many candidates. Crop a clear monolayer field.")
    markers[markers > 0] += 1
    markers[mask == 0] = 1
    # The binary edge is a high barrier. Internal seed fronts split touching disks.
    return cv2.watershed(cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR), markers)


def analyze(rgb, scale):
    if not np.isfinite(scale) or not 0.01 <= scale <= 1:
        raise ValueError("Use a calibrated scale between 0.01 and 1.00 µm/px.")
    if (
        rgb.dtype != np.uint8
        or rgb.ndim != 3
        or rgb.shape[2] != 3
        or min(rgb.shape[:2]) < 64
        or rgb.size > 3 * 4_000_000
    ):
        raise ValueError("Expected a 64 px minimum RGB field up to 4 megapixels.")
    cells = []
    overlay = rgb.copy()
    result = Result(cells, overlay, float(scale))
    green = cv2.GaussianBlur(rgb[:, :, 1], (5, 5), 1.1)
    if np.percentile(green, 99) - np.percentile(green, 1) < 15:
        return result
    # Estimate broad light falloff independently of the segmentation labels.
    tiles = cv2.resize(green, (8, 8), interpolation=cv2.INTER_AREA)
    if np.ptp(tiles) > 50:
        radius = min(151, max(31, int(17 / scale) | 1))
        background = cv2.morphologyEx(
            green, cv2.MORPH_CLOSE, np.ones((radius, radius), np.uint8)
        )
        green = cv2.divide(green, np.maximum(background, 1), scale=235)
    norm = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8)).apply(green)
    _, mask = cv2.threshold(
        cv2.GaussianBlur(norm, (5, 5), 1),
        0,
        255,
        cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU,
    )
    disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(
        mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    )
    # Remove small stain specks before closing can bridge them to a cell.
    _, components, stats, _ = cv2.connectedComponentsWithStats(mask)
    mask[stats[components, cv2.CC_STAT_AREA] < 80] = 0
    del components
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, disk)
    bg = float(np.percentile(green, 90))
    # Only fill dim, round internal pallor. Bright gaps between neighbors
    # must stay background even when a ring of cells surrounds them.
    _, holes, boxes, _ = cv2.connectedComponentsWithStats(255 - mask)
    for i, (x0, y0, bw, bh, pixels) in enumerate(boxes[1:], 1):
        if x0 == 0 or y0 == 0 or x0 + bw >= mask.shape[1] or y0 + bh >= mask.shape[0]:
            continue
        region = np.s_[y0 : y0 + bh, x0 : x0 + bw]
        inside = holes[region] == i
        if pixels / (int(bw) * bh) > 0.42 and np.mean(green[region][inside]) < bg - 7:
            mask[region][inside] = 255
    labels = _markers(mask)
    # Single pass over foreground coordinates avoids a full image scan per cell.
    ys, xs = np.nonzero(labels > 1)
    ids = labels[ys, xs]
    order = np.argsort(ids, kind="stable")
    h, w = green.shape
    for idx in np.split(order, np.flatnonzero(np.diff(ids[order])) + 1):
        area = len(idx)
        if area < 120:
            continue
        d = 2 * sqrt(area / pi) * scale
        if not 2.5 <= d <= 16:
            continue
        x, y = xs[idx], ys[idx]
        x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
        if x0 <= 1 or y0 <= 1 or x1 >= w - 2 or y1 >= h - 2:
            continue
        patch = np.zeros((y1 - y0 + 1, x1 - x0 + 1), np.uint8)
        patch[y - y0, x - x0] = 255
        contour = max(
            cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0],
            key=cv2.contourArea,
        )
        perimeter = cv2.arcLength(contour, True)
        circ = min(1.0, 4 * pi * cv2.contourArea(contour) / max(perimeter**2, 1))
        if circ < 0.58:
            continue
        cx, cy = float(x.mean()), float(y.mean())
        radial = np.hypot(x - cx, y - cy) / sqrt(area / pi)
        intensity = green[y, x]
        rim = intensity[(radial > 0.68) & (radial < 0.88)]
        if not len(rim):
            continue
        outer = float(np.median(rim))
        if bg - outer < 15:
            continue
        bright = (intensity > outer + 0.55 * (bg - outer)) & (radial < 0.8)
        pale = np.zeros_like(patch)
        pale[y[bright] - y0, x[bright] - x0] = 1
        _, parts, stats, _ = cv2.connectedComponentsWithStats(pale)
        center = parts[round(cy) - y0, round(cx) - x0]
        ratio = sqrt(stats[center, cv2.CC_STAT_AREA] / area) if center else 0.0
        size = size_flag(d)
        cells.append(
            {
                "id": len(cells) + 1,
                "x_px": round(cx),
                "y_px": round(cy),
                "area_px": area,
                "diameter_um": d,
                "circularity": circ,
                "pallor_ratio": ratio,
                "size": size,
                "hypochromic": bool(ratio > 0.5),
            }
        )
        cv2.drawContours(
            overlay,
            [contour],
            -1,
            COLORS[size],
            2,
            cv2.LINE_AA,
            offset=(int(x0), int(y0)),
        )
        if ratio > 0.5:
            cv2.circle(overlay, (round(cx), round(cy)), 3, GOLD, -1, cv2.LINE_AA)
    return result
