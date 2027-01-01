"""Local web app. Run: python -m uvicorn app.main:app --port 8321"""
import io
import json
from pathlib import Path
from threading import Lock

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from bloodage import own
from bloodage.color import lab_to_hex
from bloodage.photo import PhotoError, stain_lab

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"
SAMPLES = ROOT / "data/processed/hyperblood_rgb"
MAX_BYTES = 20 * 1024 * 1024

app = FastAPI(title="Taksiran usia noda darah")
own_lock = Lock()
models = joblib.load(ROOT / "models/age_model.joblib")
if (ROOT / "models/own_model.joblib").exists():
    models["own"] = joblib.load(ROOT / "models/own_model.joblib")
metrics = json.loads((ROOT / "reports/metrics.json").read_text(encoding="utf8"))


def load_colours():
    df = pd.read_csv(ROOT / "data/processed/marrone.csv").sort_values("age_h")
    ages = sorted(df["age_h"].unique())
    donors = [[lab_to_hex(v) for v in g[["L", "a", "b"]].to_numpy()] for _, g in df.groupby("donor")]
    return {"ages": ages, "donors": donors}


def load_validation():
    df = pd.read_csv(ROOT / "reports/lodo_predictions.csv")
    out = {}
    for mode, g in df.groupby("mode"):
        sd = metrics[mode]["colour_sd"]
        cols = g[["age_h", f"pred_{sd}", f"lo_{sd}", f"hi_{sd}"]].round(2)
        out[mode] = cols.to_numpy().tolist()
    return out


def load_readings():
    """Every measured colour with its held-out instrument prediction, plus the other laboratory."""
    sd = metrics["instrument"]["colour_sd"]
    pred = pd.read_csv(ROOT / "reports/lodo_predictions.csv").query("mode == 'instrument'")
    df = pd.read_csv(ROOT / "data/processed/marrone.csv").merge(
        pred[["donor", "age_h", f"pred_{sd}"]], on=["donor", "age_h"], validate="1:1").sort_values("age_h")
    hexes = lambda d: [lab_to_hex(v) for v in d[["L", "a", "b"]].to_numpy()]
    df = df.assign(hex=hexes(df), pred=df[f"pred_{sd}"].round(2))
    cols = ["donor", "age_h", "L", "a", "b", "hex", "pred"]
    path, other = ROOT / "data/processed/hyperblood_regions.csv", []
    if path.exists():
        ext = pd.read_csv(path)
        ext = ext.assign(hex=hexes(ext)).round(2)
        other = ext[["age_h", "L", "a", "b", "hex"]].to_numpy().tolist()
    return {"donors": [g[cols].to_numpy().tolist() for _, g in df.groupby("donor")], "other": other}


colours, validation, readings = load_colours(), load_validation(), load_readings()


class LabInput(BaseModel):
    L: float = Field(ge=0, le=100)
    a: float = Field(ge=-128, le=127)
    b: float = Field(ge=-128, le=127)


def estimate(mode, lab, warnings):
    model = models[mode]
    age, lo, hi, dist = (float(v[0]) for v in model.predict(lab))
    in_domain = dist <= model.domain_limit
    if not in_domain:
        warnings.insert(0, "Warna ini di luar rentang data latihan. Jangan gunakan taksiran ini.")
    return {"mode": mode, "age_h": age, "low_h": lo, "high_h": hi, "in_domain": in_domain,
            "distance": round(dist, 2), "distance_limit": round(model.domain_limit, 2),
            "lab": [round(float(v), 2) for v in lab], "hex": lab_to_hex(lab), "warnings": warnings}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/metrics")
def get_metrics():
    return metrics


@app.get("/api/colours")
def get_colours():
    """Measured stain colour of every donor at every age."""
    return colours


@app.get("/api/validation")
def get_validation():
    """Held-out predictions as [true, predicted, low, high] in hours."""
    return validation


@app.get("/api/readings")
def get_readings():
    """Donors: [donor, hours, L, a, b, hex, held-out prediction]. Other: [hours, L, a, b, hex]."""
    return readings


@app.get("/api/samples")
def samples():
    ages = {"F_1": "1 jam 20 menit", "F_2": "2 hari", "F_7": "7 hari", "F_21": "21 hari"}
    return [{"url": f"/samples/{k}.png", "label": v} for k, v in ages.items()
            if (SAMPLES / f"{k}.png").exists()]


@app.post("/api/estimate-lab")
def estimate_lab(values: LabInput):
    return estimate("instrument", np.array([values.L, values.a, values.b]), [])


def read_upload(image, blood, white):
    data = image.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Berkas melebihi 20 MB.")
    try:
        lab, warnings = stain_lab(data, blood, white)
    except PhotoError as e:
        raise HTTPException(e.status, str(e))
    return data, lab, warnings


@app.post("/api/estimate-photo")
def estimate_photo(image: UploadFile = File(), blood: str = Form(), white: str = Form("")):
    _, lab, warnings = read_upload(image, blood, white)
    return estimate("own" if "own" in models else "photo", lab, warnings)


@app.get("/api/own")
def own_summary():
    return {**own.summary(), "model": "own" in models}


@app.post("/api/own")
def own_add(request: Request, image: UploadFile = File(), blood: str = Form(), white: str = Form(),
            meta: str = Form()):
    origin = request.headers.get("origin")
    if origin and origin.split("://")[-1] != request.headers.get("host"):
        raise HTTPException(403, "Permintaan dari situs lain tidak diizinkan.")
    try:
        fields = json.loads(meta)
        if not isinstance(fields, dict):
            raise ValueError
    except ValueError:
        raise HTTPException(422, "Data foto tidak valid.")
    data, lab, warnings = read_upload(image, blood, white)
    kind = Image.open(io.BytesIO(data)).format
    suffix = {"JPEG": ".jpg", "MPO": ".jpg", "PNG": ".png", "WEBP": ".webp"}.get(kind)
    if not suffix:
        raise HTTPException(415, "Gunakan JPEG, PNG, atau WebP.")
    with own_lock:
        row, problems = own.add(data, suffix, fields, blood, white, lab)
    if problems:
        raise HTTPException(422, " ".join(problems))
    return {"row": row, "warnings": warnings, **own.summary()}




class FreshFiles(StaticFiles):
    """Browsers must revalidate, so an updated page never runs with old scripts."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/static", FreshFiles(directory=STATIC), name="static")
SAMPLES.mkdir(parents=True, exist_ok=True)
app.mount("/samples", StaticFiles(directory=SAMPLES), name="samples")
