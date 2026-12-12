"""Experimental centre-seeded colour proxy for controlled images. Never classify tissue."""

import cv2, numpy as np, math, json, io
from uuid import UUID, uuid5
from PIL import Image
from fpdf import FPDF


def fixture(day):
    a = np.full((360, 520, 3), (212, 163, 134), np.uint8)
    r = {1: 105, 7: 84, 14: 62}[day]
    cv2.ellipse(a, (260, 180), (r, int(0.74 * r)), 12, 0, 360, (172, 37, 53), -1)
    cv2.circle(a, (252, 180), int(r * 0.38), (211, 169, 39), -1)
    cv2.circle(a, (280, 200), int(r * 0.13), (39, 36, 30), -1)
    cv2.line(a, (25, 310), (125, 310), (255, 255, 255), 3)
    return a


def measure(rgb, mm, px, threshold=28):
    scale = mm / px if px >= 5 else 0
    if not 0 < scale <= 10 or not math.isfinite(scale):
        raise ValueError("Verify scale")
    h, w = rgb.shape[:2]
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype("float32")
    edge = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    mask = (np.linalg.norm(lab - np.median(edge, axis=0), axis=2) > threshold).astype(
        "uint8"
    )
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), "uint8"))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    match = next(
        (c for c in contours if cv2.pointPolygonTest(c, (w / 2, h / 2), False) >= 0),
        None,
    )
    if match is None or cv2.contourArea(match) < 100:
        raise ValueError("Recenter the target and check contrast.")
    x, y, b, t = cv2.boundingRect(match)
    if x * y == 0 or x + b >= w or y + t >= h:
        raise ValueError("Incomplete boundary")
    region = cv2.drawContours(np.zeros_like(mask), [match], -1, 1, -1) > 0
    hue, s, v = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[region].T
    black = v < 65
    red = ((hue < 11) | (hue >= 170)) & (s > 75) & ~black
    yellow = (hue >= 11) & (hue < 40) & (s > 75) & ~black
    colors = [
        round(float(a.mean() * 100), 3)
        for a in [red, yellow, black, ~(black | red | yellow)]
    ]
    return (
        round(float(region.sum() * scale**2), 4),
        colors,
        cv2.drawContours(rgb.copy(), [match], -1, (40, 230, 220), 2),
    )


def observation(code, day, area, colors, demo):
    person, visit = [str(UUID(v)) for v in code.strip().split("/")]

    def q(v, u):
        return dict(value=v, code=u, system="http://unitsofmeasure.org")

    return dict(
        resourceType="Observation",
        status="preliminary",
        id=str(uuid5(UUID(visit), json.dumps([str(day), area, colors, demo]))),
        code={"text": "Wound area proxy"},
        effectiveDateTime=str(day),
        valueQuantity=q(area, "mm2"),
        component=[
            dict(code={"text": k}, valueQuantity=q(v, "%"))
            for k, v in zip(("Red", "Yellow", "Black", "Other"), colors)
        ],
        subject={
            "identifier": {"system": "urn:ietf:rfc:3986", "value": "urn:uuid:" + person}
        },
        extension=[
            {
                "url": "urn:uuid:f391149f-5ecb-47e0-998b-3a81eafc8813",
                "valueString": visit,
            }
        ],
        meta={
            "tag": [
                {
                    "system": "urn:uuid:e7f1b936-d7ec-41fe-ab18-45bb0553a086",
                    "code": "demo" if demo else "field",
                }
            ]
        },
    )


def pdf(rows, overlay, demo):
    doc = FPDF()
    doc.add_page()
    doc.set_font("Helvetica", "B", 18)
    doc.cell(
        0,
        14,
        "Wound-Scan  /  " + ("Synthetic" if demo else "Research"),
        new_y="NEXT",
        new_x="LMARGIN",
    )
    doc.set_font("Helvetica", size=11)
    doc.multi_cell(
        0,
        8,
        "Experimental colour and area proxies only. Not a diagnosis or a measure of tissue viability. Requires professional verification.",
        new_x="LMARGIN",
    )
    doc.image(Image.fromarray(overlay), w=135)
    for row in rows:
        doc.multi_cell(0, 7, str(row), new_x="LMARGIN")
    return bytes(doc.output())
