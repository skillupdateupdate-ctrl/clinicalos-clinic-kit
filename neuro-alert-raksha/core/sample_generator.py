import numpy as np
import cv2

CASES = (
    "Normal symmetric",
    "Mild unilateral ptosis",
    "Severe bilateral fatigability droop",
)


def field(openings=(32, 32)):
    frame = np.full((220, 680, 3), (205, 155, 130), np.uint8)
    for x, top in zip((172, 508), openings, strict=True):
        cv2.ellipse(frame, (x, 108), (125, 60), 0, 0, 360, (249, 244, 227), -1)
        cv2.circle(frame, (x, 108), 46, (73, 93, 90), -1)
        cv2.circle(frame, (x, 108), 16, (14, 20, 28), -1)
        cv2.circle(frame, (x + 6, 108), 3, (251, 252, 244), -1)
        for dx in range(-126, 127):
            y = 108 - top + round(24 * (dx / 125) ** 2)
            frame[:y, x + dx] = (205, 155, 130)
            frame[y : y + 2, x + dx] = (115, 74, 63)
            frame[141 - round(20 * (dx / 125) ** 2) :, x + dx] = (205, 155, 130)
    return cv2.GaussianBlur(frame, (3, 3), 0.65)


def pair(case):
    return field(), field(((32, 32), (17, 32), (7, 7))[CASES.index(case)])
