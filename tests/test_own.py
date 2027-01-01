import io
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.main as web
from bloodage import own

META = dict(donor_id="D01", stain_id="D01-kapas-1", species="manusia", substrate="kapas", temperature_c="25",
            humidity_pct="60", device="Telefon A", deposited_at="2027-01-01T08:00", captured_at="2027-01-01T14:30")


def png(seed=0):
    px = np.full((60, 120, 3), 225, np.uint8)
    px[:, :60] = (130 - seed, 80, 70)
    buf = io.BytesIO()
    Image.fromarray(px).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def post(tmp_path, monkeypatch):
    for f in ("add", "summary"):
        orig = getattr(own, f)
        monkeypatch.setattr(own, f, lambda *a, _o=orig, **k: _o(*a, **k, folder=tmp_path))
    client = TestClient(web.app)

    def send(seed=0, headers=None, **changes):
        return client.post("/api/own", files={"image": ("x.png", png(seed))}, headers=headers,
                           data={"blood": "5,5,40,40", "white": "70,5,40,40", "meta": json.dumps({**META, **changes})})
    send.folder = tmp_path
    return send


def test_photo_is_saved_with_age(post):
    r = post()
    assert r.status_code == 200 and r.json()["row"]["age_h"] == 6.5 and r.json()["photos"] == 1
    saved = pd.read_csv(post.folder / "photos.csv")
    assert (post.folder / "photos" / saved.image[0]).read_bytes() == png()


@pytest.mark.parametrize("change,text", [
    (dict(captured_at="2026-12-31T08:00"), "setelah"), (dict(donor_id="../x"), "Kode donor"),
    (dict(temperature_c="nan"), "Suhu"), (dict(deposited_at=""), "Waktu"), (dict(substrate=""), "Permukaan")])
def test_bad_metadata_is_rejected(post, change, text):
    r = post(**change)
    assert r.status_code == 422 and text in r.json()["detail"]
    assert not (post.folder / "photos.csv").exists()


def test_leaky_or_duplicate_entries_are_rejected(post):
    assert post().status_code == 200
    assert "sudah ada" in post().json()["detail"]
    assert "donor" in post(1, donor_id="D02").json()["detail"]
    assert post(1, captured_at="2027-01-02T08:00").status_code == 200


def test_other_sites_cannot_write(post):
    assert post(headers={"Origin": "https://evil.example"}).status_code == 403


def test_training_needs_enough_donors_then_works(tmp_path):
    import sys
    sys.path.insert(0, str(web.ROOT / "scripts"))
    import train_own
    d = pd.read_csv(web.ROOT / "data/processed/marrone.csv")
    d = d.assign(donor_id="D" + d.donor.astype(str), stain_id="S" + d.donor.astype(str), species="manusia")
    d = d.iloc[::3]
    args = dict(folder=tmp_path, model_path=tmp_path / "m.joblib", report_path=tmp_path / "r.json")
    d[d.donor <= 3].to_csv(tmp_path / "photos.csv", index=False)
    with pytest.raises(SystemExit, match="belum cukup"):
        train_own.main(**args)
    d[d.donor <= 5].to_csv(tmp_path / "photos.csv", index=False)
    assert train_own.main(**args)["donors"] == 5 and (tmp_path / "m.joblib").exists()
