"""Shrink BloodNet photos to one array file plus an index. Photos stay in the zip."""
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / "data/raw/bloodnet/data.zip"
OUT = ROOT / "data/processed/bloodnet"
SIZE = 96
WORKERS = 6


def read_part(names):
    out = np.empty((len(names), SIZE, SIZE, 3), np.uint8)
    with zipfile.ZipFile(ZIP) as z:
        for i, n in enumerate(names):
            im = Image.open(io.BytesIO(z.read(n))).convert("RGB")
            out[i] = np.asarray(im.resize((SIZE, SIZE), Image.BILINEAR))
    return out


def main():
    info = pd.read_csv(ROOT / "data/raw/bloodnet/bloodstain_information.csv")
    info.columns = [c.replace(" ", "") for c in info.columns]
    with zipfile.ZipFile(ZIP) as z:
        paths = {Path(n).stem: n for n in z.namelist() if n.endswith(".jpg")}
    info["path"] = info["Name"].map(paths)
    if info["path"].isna().any() or info["Name"].duplicated().any():
        raise ValueError("photo list and information table disagree")
    days = info["TSD"].str.rstrip("d").str.split("-", expand=True).astype(float)
    idx = pd.DataFrame({"name": info["Name"], "path": info["path"], "rabbit": info["rabbit_ID"],
                        "split": info["group"].str.replace("_data", ""),
                        "day_lo": days[0], "day_hi": days[1]})
    folder_day = idx["path"].str.extract(r"/(\d+)d_")[0].astype(int)
    idx["day"] = folder_day
    OUT.mkdir(parents=True, exist_ok=True)
    parts = np.array_split(idx["path"].to_numpy(), WORKERS * 4)
    with ThreadPoolExecutor(WORKERS) as ex:
        np.save(OUT / "photos96.npy", np.concatenate(list(ex.map(read_part, parts))))
    idx.to_csv(OUT / "index.csv", index=False)
    print(len(idx), idx.groupby(["split", "day"]).agg(
        n=("name", "size"), lo=("day_lo", "min"), hi=("day_hi", "max")).to_string())


if __name__ == "__main__":
    main()
