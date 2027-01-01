"""Colour conversion shared by training, external validation and the web app.

All CIELAB values are relative to the reference white of the source, so a photo
corrected with a white patch is comparable to an instrument reading.
"""
import numpy as np

D65 = np.array([0.95047, 1.0, 1.08883])
RGB2XYZ = np.array([
    [0.4124564, 0.3575761, 0.1804375],
    [0.2126729, 0.7151522, 0.0721750],
    [0.0193339, 0.1191920, 0.9503041],
])


def srgb_to_linear(rgb):
    """sRGB in 0..1 to linear light."""
    rgb = np.asarray(rgb, float)
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def xyz_to_lab(xyz, white):
    t = np.asarray(xyz, float) / white
    eps, kappa = 216 / 24389, 24389 / 27
    f = np.where(t > eps, np.cbrt(t), (kappa * t + 16) / 116)
    return np.stack([
        116 * f[..., 1] - 16,
        500 * (f[..., 0] - f[..., 1]),
        200 * (f[..., 1] - f[..., 2]),
    ], axis=-1)


def linear_rgb_to_lab(rgb):
    return xyz_to_lab(np.asarray(rgb, float) @ RGB2XYZ.T, D65)


def white_correct(linear, white_linear, white_reflectance=0.9):
    """Scale each channel so the white patch has the given neutral reflectance."""
    white_linear = np.asarray(white_linear, float)
    if np.any(white_linear <= 0.01):
        raise ValueError("white reference is too dark")
    return np.asarray(linear, float) * (white_reflectance / white_linear)


def _lobe(wl, mu, s1, s2):
    return np.exp(-0.5 * ((wl - mu) / np.where(wl < mu, s1, s2)) ** 2)


def cie_cmf(wl):
    """CIE 1931 observer, multi-lobe fit of Wyman, Sloan and Shirley (2013)."""
    wl = np.asarray(wl, float)
    x = (1.056 * _lobe(wl, 599.8, 37.9, 31.0) + 0.362 * _lobe(wl, 442.0, 16.0, 26.7)
         - 0.065 * _lobe(wl, 501.1, 20.4, 26.2))
    y = 0.821 * _lobe(wl, 568.8, 46.9, 40.5) + 0.286 * _lobe(wl, 530.9, 16.3, 31.1)
    z = 1.217 * _lobe(wl, 437.0, 11.8, 36.0) + 0.681 * _lobe(wl, 459.0, 26.0, 13.8)
    return np.stack([x, y, z], axis=-1)


def reflectance_to_lab(wl, reflectance):
    """Reflectance (..., bands) to CIELAB under an equal-energy illuminant."""
    wl = np.asarray(wl, float)
    weights = cie_cmf(wl) * np.gradient(wl)[:, None]
    weights = weights / weights[:, 1].sum()
    return xyz_to_lab(np.asarray(reflectance, float) @ weights, weights.sum(axis=0))


def lab_to_hex(lab):
    """CIELAB (D65) to the nearest displayable sRGB hex colour."""
    L, a, b = np.asarray(lab, float)
    fy = (L + 16) / 116
    f = np.array([fy + a / 500, fy, fy - b / 200])
    xyz = np.where(f ** 3 > 216 / 24389, f ** 3, (116 * f - 16) * 27 / 24389) * D65
    rgb = np.clip(np.linalg.inv(RGB2XYZ) @ xyz, 0, 1)
    rgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)
    return "#" + "".join(f"{int(round(v * 255)):02x}" for v in np.clip(rgb, 0, 1))
