"""Write the small BloodNet tables that the notebook reads."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed"
FRAME = 5

d = pd.read_csv(OUT / "bloodnet/index.csv")
X = np.load(OUT / "bloodnet/photos96.npy", mmap_mode="r")
edge = np.ones(X.shape[1:3], bool)
edge[FRAME:-FRAME, FRAME:-FRAME] = False
parts = []
for i in range(0, len(X), 4000):
    f = np.asarray(X[i:i + 4000])[:, edge].astype(np.float32)
    grey = f.mean(2)
    dark = (grey < 0.62 * np.median(grey, 1, keepdims=True)).mean(1)
    parts.append(np.column_stack([f.mean(1), dark]))
v = np.concatenate(parts)
bg = d[["split", "day"]].assign(R=v[:, 0].round(2), G=v[:, 1].round(2), B=v[:, 2].round(2), dark=v[:, 3].round(5))
bg.to_csv(OUT / "bloodnet_background.csv", index=False)
d.groupby(["stain", "split", "day", "rabbit"]).size().rename("photos").reset_index().to_csv(
    OUT / "bloodnet_summary.csv", index=False)
print(len(bg), bg.dark.max())
