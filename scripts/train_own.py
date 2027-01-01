"""Train on photos collected with the web app, always holding out whole donors."""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from bloodage.own import OWN  # noqa: E402
from train import RANGES, select, summarise  # noqa: E402

MIN_DONORS, MIN_PHOTOS = 5, 100


def evaluate(lab, age, donor):
    out = []
    for d in np.unique(donor):
        test = donor == d
        model, _ = select(lab[~test], age[~test], donor[~test], 0.0)
        p, lo, hi, _ = model.predict(lab[test])
        out.append(pd.DataFrame({"donor": d, "age_h": age[test], "pred_0": p, "lo_0": lo, "hi_0": hi}))
    return pd.concat(out)


def main(folder=OWN, model_path=ROOT / "models/own_model.joblib", report_path=ROOT / "reports/own_metrics.json"):
    path = Path(folder) / "photos.csv"
    if not path.exists():
        sys.exit("Belum ada data. Simpan foto dari website dulu.")
    df = pd.read_csv(path, dtype={"donor_id": str, "stain_id": str})
    if df["species"].nunique() > 1:
        sys.exit(f"Spesies bercampur: {sorted(df['species'].unique())}. Latih setiap spesies secara terpisah.")
    donors = df["donor_id"].nunique()
    if donors < MIN_DONORS or len(df) < MIN_PHOTOS:
        sys.exit(f"Data belum cukup: {donors} donor dan {len(df)} foto. "
                 f"Butuh minimal {MIN_DONORS} donor dan {MIN_PHOTOS} foto.")
    lab, age, donor = df[["L", "a", "b"]].to_numpy(float), df["age_h"].to_numpy(float), df["donor_id"].to_numpy()
    res = evaluate(lab, age, donor)
    report = {"photos": len(df), "stains": int(df["stain_id"].nunique()), "donors": donors,
              "overall": summarise(res), "by_age": {}}
    for lo, hi, name in RANGES:
        part = res[((res.age_h >= lo) if lo == 0 else (res.age_h > lo)) & (res.age_h <= hi)]
        if len(part):
            report["by_age"][name] = summarise(part)
    model, _ = select(lab, age, donor, 0.0)
    joblib.dump(model, model_path)
    Path(report_path).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return report


if __name__ == "__main__":
    main()
