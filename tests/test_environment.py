import cv2
import numpy as np
from PIL import Image


def test_pixel_interop() -> None:
    rgb = np.asarray(Image.new("RGB", (2, 1), (12, 34, 56)))
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    assert bgr.dtype == np.uint8
    assert bgr.shape == (1, 2, 3)
    assert bgr[0, 0].tolist() == [56, 34, 12]
