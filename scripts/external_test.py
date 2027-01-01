"""Test the trained models on HyperBlood, which was never used in training."""
import json
import sys
from pathlib import Path

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

df = pd.read_csv(ROOT / "data/processed/hyperblood_regions.csv")
models = joblib.load(ROOT / "models/age_model.joblib")
report = {}
for mode, model in models.items():
    p, lo, hi, dist = model.predict(df[["L", "a", "b"]].to_numpy())
    df[f"{mode}_pred"], df[f"{mode}_lo"], df[f"{mode}_hi"] = p, lo, hi
    df[f"{mode}_in"] = dist <= model.domain_limit
    df[f"{mode}_covered"] = (df.age_h >= lo) & (df.age_h <= hi)
    df[f"{mode}_err"] = (df[f"{mode}_pred"] - df.age_h).abs()
    groups = {"all": df, "accepted": df[df[f"{mode}_in"]]}
    report[mode] = {k: {"regions": len(g), "median_abs_err_h": round(float(g[f"{mode}_err"].median()), 1),
                        "coverage": round(float(g[f"{mode}_covered"].mean()), 3)}
                    for k, g in groups.items() if len(g)}
    report[mode]["spearman_all"] = round(float(df.age_h.corr(df[f"{mode}_pred"], method="spearman")), 3)
    per_image = df.groupby("image")[f"{mode}_covered"].mean()
    report[mode]["coverage_image_mean"] = round(float(per_image.mean()), 3)
    report[mode]["rejected"] = f"{int((~df[f'{mode}_in']).sum())}/{len(df)}"
frame = df[df.scene == "F"].sort_values("age_h")
report["frame_scene_spearman_a_vs_age"] = round(float(frame.a.corr(frame.age_h, method="spearman")), 3)
df.to_csv(ROOT / "reports/hyperblood_predictions.csv", index=False)
(ROOT / "reports/external.json").write_text(json.dumps(report, indent=2), encoding="utf8")
print(json.dumps(report, indent=1))
print(df.groupby(["image", "age_h"])[["L", "a", "b", "instrument_pred", "photo_pred", "instrument_in", "photo_in",
      "photo_covered"]].mean().round(2).sort_values("age_h").to_string())
