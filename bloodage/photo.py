"""Read a stain colour from a photo. Used by the web app and by own-data training."""
import io

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from .color import linear_rgb_to_lab, srgb_to_linear, white_correct

MAX_PIXELS = 50_000_000
MIN_SIDE = 4


class PhotoError(ValueError):
    def __init__(self, text, status=422):
        super().__init__(text)
        self.status = status


def open_pixels(data):
    try:
        img = Image.open(io.BytesIO(data))
        if img.width * img.height > MAX_PIXELS:
            raise PhotoError("Gambar melebihi 50 megapiksel.", 413)
        return np.asarray(ImageOps.exif_transpose(img).convert("RGB"))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise PhotoError("Berkas ini bukan gambar yang bisa dibaca. Gunakan JPEG atau PNG.", 415)


def crop(pixels, box, label):
    try:
        x, y, w, h = (int(round(float(v))) for v in box.split(","))
    except (ValueError, OverflowError):
        raise PhotoError(f"Kotak {label} tidak valid.")
    x0, y0 = max(x, 0), max(y, 0)
    part = pixels[y0:max(y + h, 0), x0:max(x + w, 0)]
    if min(part.shape[:2]) < MIN_SIDE:
        raise PhotoError(f"Kotak {label} terlalu kecil.")
    return part.reshape(-1, 3) / 255


def stain_lab(data, blood, white=""):
    """Return the median CIELAB of the blood box and a list of quality warnings."""
    pixels = open_pixels(data)
    warnings = []
    stain = srgb_to_linear(crop(pixels, blood, "noda darah"))
    if white:
        patch = crop(pixels, white, "acuan putih")
        if (patch.max(axis=1) >= 0.99).mean() > 0.05:
            warnings.append("Acuan putih terlalu terang. Ambil ulang foto dengan pencahayaan lebih rendah.")
        try:
            stain = white_correct(stain, np.median(srgb_to_linear(patch), axis=0))
        except ValueError:
            raise PhotoError("Acuan putih terlalu gelap.")
    else:
        warnings.append("Tidak ada acuan putih. Warna lampu dan kamera tidak dikoreksi.")
    labs = linear_rgb_to_lab(stain)
    if np.linalg.norm(labs.std(axis=0)) > 12:
        warnings.append("Warna dalam kotak tidak merata. Pilih bagian darah saja, tanpa pantulan.")
    return np.median(labs, axis=0), warnings
