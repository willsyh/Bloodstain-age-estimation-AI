import numpy as np
import pytest
from bloodage.color import (lab_to_hex, linear_rgb_to_lab, reflectance_to_lab, srgb_to_linear,
                            white_correct)


def test_known_srgb_red():
    lab = linear_rgb_to_lab(srgb_to_linear([1.0, 0.0, 0.0]))
    assert np.allclose(lab, [53.24, 80.09, 67.20], atol=0.1)


def test_white_correction_removes_colour_cast():
    scene = np.array([0.20, 0.05, 0.04])
    cast = np.array([0.9, 0.7, 0.4])
    assert np.allclose(white_correct(scene * cast, 0.9 * cast), scene)


def test_dark_white_reference_is_rejected():
    with pytest.raises(ValueError):
        white_correct([0.1, 0.1, 0.1], [0.5, 0.0, 0.5])


def test_flat_reflectance_is_neutral_and_red_is_red():
    wl = np.linspace(380, 1040, 128)
    grey = reflectance_to_lab(wl, np.full(128, 0.184))
    assert abs(grey[0] - 50) < 0.1 and np.allclose(grey[1:], 0, atol=1e-6)
    assert reflectance_to_lab(wl, (wl > 600) * 0.5)[1] > 30


def test_lab_to_hex_round_trip():
    rgb = np.array([0x8A, 0x3C, 0x2F]) / 255
    assert lab_to_hex(linear_rgb_to_lab(srgb_to_linear(rgb))) == "#8a3c2f"
