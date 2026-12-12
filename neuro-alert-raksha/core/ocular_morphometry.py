"""Image sides only. Proxy uses pupil centroid, not a corneal light reflex."""

from io import BytesIO
from PIL import Image, ImageOps
import cv2
import numpy as np

cv2.setNumThreads(1)


def decode(raw):
    if len(raw) > 8_388_608:
        raise ValueError("Maximum 8 MB")
    with Image.open(BytesIO(raw)) as im:
        if im.format not in ("JPEG", "PNG") or im.width * im.height > 16000000:
            raise ValueError("Use a JPEG or PNG up to 16 MP")
        im = ImageOps.exif_transpose(im)
        im.thumbnail((1400, 1200))
        return np.array(im.convert("RGB"))


def measure(rgb):
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    h, w = g.shape
    if min(h, w) < 64 or g.std() < 8:
        raise ValueError("Insufficient contrast or resolution")
    if w < 2 * h:
        cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        faces = (
            []
            if cascade.empty()
            else cascade.detectMultiScale(g, 1.12, 5, minSize=(150, 150))
        )
        if len(faces) != 1:
            raise ValueError("Crop one level strip around both eyes")
        x, y, a, b = faces[0]
        rgb = rgb[
            y + int(0.25 * b) : y + int(0.51 * b), x + int(0.08 * a) : x + int(0.92 * a)
        ]
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        h, w = g.shape
    overlay = rgb.copy()
    results = []
    for offset in (0, w // 2):
        region = g[:, offset : offset + w // 2]
        cut = np.percentile(region, 0.5)
        mask = (region <= cut).astype("uint8")
        blobs = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
        valid = [
            cv2.boundingRect(b)
            for b in blobs
            if cv2.contourArea(b) > region.size * 0.001
        ]
        valid = [
            (x, y, a, b)
            for x, y, a, b in valid
            if 0.22 < x / (w / 2) < 0.73
            and 0.2 < y / h < 0.72
            and 0.5 < a / b < 2
            and 0.035 < a / (w / 2) < 0.21
        ]
        if len(valid) != 1:
            raise ValueError("Ambiguous pupil. Try a sharper, evenly lit eye crop.")
        x, y, a, b = valid[0]
        cx, cy = x + a // 2, y + b // 2
        mid = (float(region[cy, cx - a // 4]) + float(np.percentile(region, 80))) / 2
        dark = (region < max(mid, cut + 4)).astype("uint8")
        dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))

        def span(v, c):
            if not v[c]:
                raise ValueError("No clear iris centre")
            bg = np.where(v == 0)[0]
            if not np.any(bg < c) or not np.any(bg > c):
                raise ValueError("Unclear lid or iris edges")
            return int(bg[bg < c][-1] + 1), int(bg[bg > c][0])

        left, right = span(dark[cy], cx)
        top, bottom = span(dark[:, cx], cy)
        d = right - left
        if not 0.12 < d / (w / 2) < 0.46 or not 0.18 < (bottom - top) / d < 1.35:
            raise ValueError("Check iris edges and framing")
        results.append(((cy - top) / d, (bottom - top) / d, d))
        cv2.line(overlay, (left + offset, cy), (right + offset, cy), (10, 222, 235), 2)
        cv2.line(overlay, (cx + offset, top), (cx + offset, bottom), (255, 210, 23), 2)
        cv2.circle(overlay, (cx + offset, cy), 4, (255, 35, 89), -1)
    if max(z[2] for z in results) / min(z[2] for z in results) > 1.28:
        raise ValueError("Unequal iris scales")
    return dict(
        mrd=[v[0] for v in results],
        gap=[v[1] for v in results],
        asymmetry=abs(results[0][1] - results[1][1]),
        overlay=overlay,
    )


def compare(before, after):
    a, b = measure(before), measure(after)
    return a, b, [x - y for x, y in zip(a["mrd"], b["mrd"])]
