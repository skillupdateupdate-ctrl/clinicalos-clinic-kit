"""Illustrative priorities only. No validated probability or clinical clearance."""

from math import isfinite

TIERS = ("Routine", "Clinical Review Needed", "Urgent Nocturnal Red Flag")
EMERGENCY = "Seek immediate emergency care. Call 112 in India or local emergency services now. Do not wait for this app or a wearable."


def evaluate(
    fatigue, breathing, cough, spo2, drift, travel=False, infection=False, swallow=False
):
    urgent = []
    if breathing:
        urgent.append("Breathlessness or difficulty lying flat")
    if swallow:
        urgent.append("Severe swallowing difficulty")
    if cough == "Ineffective":
        urgent.append("Cannot clear secretions")
    if type(spo2) in (float, int) and 0 <= spo2 <= 92:
        urgent.append("Low oxygen reading")
    if urgent:
        return dict(tier=2, score=None, reasons=urgent)
    reasons = []
    points = 0
    for v, lo, hi in [(fatigue, 0, 10), (spo2, 1, 100), (drift, -150, 150)]:
        if type(v) not in (float, int) or not isfinite(v) or not lo <= v <= hi:
            return dict(tier=1, score=None, reasons=["Missing or invalid measurements"])
    for cond, n, label in [
        (fatigue >= 6, 2, "Fatigue"),
        (cough != "Usual", 2, "Weak or uncertain cough"),
        (spo2 < 95, 2, "Oxygen reading"),
        (abs(drift) >= 15, 2, "Heart rate change"),
        (travel, 1, "Travel"),
        (infection, 2, "Recent illness"),
    ]:
        if cond:
            points += n
            reasons.append(f"{label} +{n}")
    return dict(
        tier=int(points >= 2),
        score=points,
        reasons=reasons or ["No configured trigger"],
    )
