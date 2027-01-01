"""Merge the Marrone et al. (2021) tables into one file with age in hours."""
import io
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "molecules-1408359-supplementary/to_release/"


def read(z, name):
    df = pd.read_csv(io.BytesIO(z.read(PREFIX + name)), encoding="utf-8-sig")
    return df.rename(columns={"Sample_ID": "donor"})


with zipfile.ZipFile(ROOT / "data/raw/marrone/s001.zip") as z:
    short, long = read(z, "Dataset_24h.csv"), read(z, "Dataset_60d.csv").dropna()

short["age_h"] = short["Time"].astype(float)
# Days 0 and 1 repeat the start and end of the hourly series.
long = long[long["Time"] >= 2].copy()
long["age_h"] = long["Time"] * 24.0
df = pd.concat([short, long])[["donor", "age_h", "L", "a", "b"]]
df = df.sort_values(["donor", "age_h"]).reset_index(drop=True)
df.to_csv(ROOT / "data/processed/marrone.csv", index=False)
print(df.shape, df.groupby("donor").size().to_dict())
