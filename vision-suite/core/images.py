from io import BytesIO

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


def decode(raw):
    """Apply EXIF orientation, bound decoded size, preserve physical field width."""
    if len(raw) > 12 * 1024 * 1024:
        raise ValueError("Choose a JPEG or PNG up to 12 MB.")
    try:
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG"]) as im:
            if (
                im.width * im.height > 20_000_000
                or min(im.size) < 64
                or getattr(im, "is_animated", False)
            ):
                raise ValueError("Use one 64 px minimum field up to 20 megapixels.")
            im = ImageOps.exif_transpose(im)
            original = im.width
            im.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
            if min(im.size) < 64:
                raise ValueError("Crop to a less elongated field.")
            return np.asarray(im.convert("RGB")), original / im.width
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        SyntaxError,
    ) as exc:
        raise ValueError("Cannot read this field. Choose a valid JPEG or PNG.") from exc
