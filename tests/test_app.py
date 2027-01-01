import io

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import ROOT, app

client = TestClient(app)


def photo(blood, white=(230, 230, 230)):
    px = np.zeros((60, 120, 3), np.uint8)
    px[:, :60], px[:, 60:] = blood, white
    buf = io.BytesIO()
    Image.fromarray(px).save(buf, "PNG")
    return buf.getvalue()


def post(data, blood="5,5,40,40", white="70,5,40,40"):
    return client.post("/api/estimate-photo", files={"image": ("a.png", data)},
                       data={"blood": blood, "white": white})


def test_real_reading_gives_ordered_interval():
    row = pd.read_csv(ROOT / "data/processed/marrone.csv").query("donor == 6 and age_h == 24").iloc[0]
    r = client.post("/api/estimate-lab", json={k: row[k] for k in "Lab"}).json()
    assert r["in_domain"] and r["low_h"] <= r["age_h"] <= r["high_h"]
    assert 12 < r["age_h"] < 48


def test_photo_result_is_invariant_to_light_colour():
    from bloodage.color import srgb_to_linear
    enc = lambda l: np.round(255 * np.where(l <= .0031308, 12.92 * l, 1.055 * l ** (1 / 2.4) - .055))
    stain, white = np.array([.25, .11, .09]), np.array([.85] * 3)
    cast = np.array([1.0, .85, .6])
    a, b = (post(photo(enc(stain * c), enc(white * c))).json() for c in (np.ones(3), cast))
    assert np.allclose(a["lab"], b["lab"], atol=1.0)


def test_non_blood_colour_is_flagged():
    r = post(photo((30, 90, 200))).json()
    assert not r["in_domain"] and "di luar rentang" in r["warnings"][0]


def test_missing_white_reference_is_flagged():
    assert any("Tidak ada acuan putih" in w for w in post(photo((120, 60, 50)), white="").json()["warnings"])


@pytest.mark.parametrize("kw,code", [
    (dict(blood="0,0,1,1"), 422), (dict(blood="abc"), 422), (dict(blood="nan,0,9,9"), 422),
    (dict(blood="inf,0,9,9"), 422), (dict(blood="900,900,50,50"), 422), (dict(blood="-90,-90,20,20"), 422)])
def test_bad_boxes(kw, code):
    assert post(photo((120, 60, 50)), **kw).status_code == code


def test_non_image_is_rejected():
    assert post(b"not an image").status_code == 415


def test_page_data_endpoints():
    c = client.get("/api/colours").json()
    assert len(c["donors"]) == 8 and all(len(d) == len(c["ages"]) for d in c["donors"])
    v = client.get("/api/validation").json()
    assert len(v["instrument"]) == len(v["photo"]) == 496
    assert client.get("/").status_code == 200


def test_readings_match_the_data_and_heldout_predictions():
    r = client.get("/api/readings").json()
    assert sum(map(len, r["donors"])) == 496 and len(r["other"]) == 196
    donor, age, *_, pred = r["donors"][3][5]
    ref = pd.read_csv(ROOT / "reports/lodo_predictions.csv").query(
        "mode == 'instrument' and donor == @donor and age_h == @age").iloc[0]
    sd = client.get("/api/metrics").json()["instrument"]["colour_sd"]
    assert pred == pytest.approx(ref[f"pred_{sd}"], abs=.01)


def test_static_files_are_revalidated():
    for path in ("scene.js", "models/adegan.glb", "vendor/three/three.module.js"):
        r = client.get(f"/static/{path}")
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
