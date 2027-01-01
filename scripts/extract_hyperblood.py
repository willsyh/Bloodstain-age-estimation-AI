"""Reduce HyperBlood to per-region blood spectra and sRGB previews.

Cubes are read straight from the zip, one at a time, because the extracted
archive needs about 2.6 GB of disk.
"""
import io
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bloodage.color import RGB2XYZ, cie_cmf, reflectance_to_lab  # noqa: E402

# Image ages from Table 1 of arXiv:2008.10254. F_2k is skipped: other camera.
AGE_H = {
    "F_1": 1 + 20 / 60, "D_1": 3, "A_1": 3.5, "F_1s": 3 + 50 / 60, "C_1": 4,
    "B_1": 4 + 20 / 60, "E_1": 4 + 40 / 60, "F_1a": 5 + 50 / 60,
    "F_2": 48, "E_7": 168, "F_7": 168, "E_21": 504, "F_21": 504,
}
BLOOD = 1
BAD_LINE = 445
GOOD = np.delete(np.arange(5, 121), [43, 44, 45])
MIN_PIXELS = 60


def parse_header(text):
    wl = re.search(r"wavelength\s*=\s*\{([^}]*)\}", text).group(1)
    field = lambda k: re.search(rf"^{k}\s*=\s*(\S+)", text, re.M).group(1)
    if field("interleave") != "bil" or field("data type") != "4":
        raise ValueError("unexpected ENVI layout")
    shape = int(field("lines")), int(field("bands")), int(field("samples"))
    return shape, np.array([float(v) for v in wl.split(",")])


def load(z, name):
    shape, wl = parse_header(z.read(f"HyperBlood/data/{name}.hdr").decode("utf8"))
    cube = np.frombuffer(z.read(f"HyperBlood/data/{name}.float"), "<f4").reshape(shape)
    cube = np.delete(cube.transpose(0, 2, 1), BAD_LINE, 0)[:, :, GOOD]
    anno = np.load(io.BytesIO(z.read(f"HyperBlood/anno/{name}.npz")))["gt"]
    return cube, wl[GOOD], np.delete(anno, BAD_LINE, 0)


def to_srgb(cube, wl):
    weights = cie_cmf(wl) * np.gradient(wl)[:, None]
    weights /= weights.sum(axis=0)
    # Equal-energy white mapped to sRGB white by scaling linear RGB.
    inv = np.linalg.inv(RGB2XYZ)
    rgb = (cube @ weights) @ inv.T / inv.sum(axis=1)
    rgb = np.clip(rgb, 0, 1)
    rgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)
    return (rgb * 255).round().astype(np.uint8)


def main():
    out = ROOT / "data" / "processed"
    previews = out / "hyperblood_rgb"
    previews.mkdir(parents=True, exist_ok=True)
    rows, spectra = [], []
    with zipfile.ZipFile(ROOT / "data/raw/hyperblood/HyperBlood.zip") as z:
        for name, age in AGE_H.items():
            cube, wl, anno = load(z, name)
            Image.fromarray(to_srgb(cube, wl)).save(previews / f"{name}.png")
            labels, n = ndimage.label(anno == BLOOD)
            for k in range(1, n + 1):
                mask = labels == k
                if mask.sum() < MIN_PIXELS:
                    continue
                spec = np.median(cube[mask], axis=0)
                cy, cx = ndimage.center_of_mass(mask)
                L, a, b = reflectance_to_lab(wl, spec)
                rows.append(dict(image=name, scene=name[0], region=k, age_h=age,
                                 pixels=int(mask.sum()), cx=round(cx), cy=round(cy),
                                 L=L, a=a, b=b))
                spectra.append(spec)
            print(name, "regions:", sum(r["image"] == name for r in rows), flush=True)
    pd.DataFrame(rows).to_csv(out / "hyperblood_regions.csv", index=False)
    np.savez_compressed(out / "hyperblood_spectra.npz", wl=wl, spectra=np.array(spectra))


if __name__ == "__main__":
    main()
