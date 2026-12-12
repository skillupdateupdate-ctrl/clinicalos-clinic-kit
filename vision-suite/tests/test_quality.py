from vision_quality import quality, calibrate
import numpy as np, pytest
from core.sample_generator import generate, CLASSES


def test_quality():
    assert quality(np.full((100, 100, 3), 255, np.uint8))["warnings"]
    assert calibrate((0, 0), (60, 80), 14) == 0.14
    with pytest.raises(ValueError):
        calibrate((0, 0), (0, 0), 14)
    for label in CLASSES:
        assert not quality(generate(label)[0])["warnings"]
