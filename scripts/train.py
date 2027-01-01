"""Nested leave-one-donor-out evaluation, then fit the final model."""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bloodage.model import AgeModel, candidates, donor_oof, to_log  # noqa: E402

RANGES = [(0, 6, "0-6 jam"), (6, 24, "7-24 jam"), (24, 168, "2-7 hari"),
          (168, 720, "8-30 hari"), (720, 1440, "31-60 hari")]
NOISE = (0, 1, 3, 5)
# Assumed per-channel CIELAB error of a phone photo after white correction.
# Replace with the value measured on your own colour card.
PHOTO_SD = 3.0
COPIES = 4
MODES = {"instrument": 0.0, "photo": PHOTO_SD}


def augment(lab, age, donor, sd, seed=0):
    if sd == 0:
        return lab, age, donor
    rng = np.random.default_rng(seed)
    rep = np.repeat(lab, COPIES, axis=0)
    return rep + rng.normal(0, sd, rep.shape), np.repeat(age, COPIES), np.repeat(donor, COPIES)


def select(lab, age, donor, sd):
    lab, age, donor = augment(lab, age, donor, sd)
    y = to_log(age)
    runs = [(c, donor_oof(c[2], c[1], lab, y, donor)) for c in candidates()]
    scores = {c[0]: float(np.abs(y - p).mean()) for c, p in runs}
    best, oof = min(runs, key=lambda r: scores[r[0][0]])
    return AgeModel(*best).fit(lab, age, donor, oof=oof), scores


def outer_fold(lab, age, donor, d, mode):
    test = donor == d
    model, _ = select(lab[~test], age[~test], donor[~test], MODES[mode])
    rng = np.random.default_rng(1000 + int(d))
    out = pd.DataFrame({"mode": mode, "donor": d, "age_h": age[test], "model": model.name})
    for sd in NOISE:
        p, lo, hi, _ = model.predict(lab[test] + rng.normal(0, sd, lab[test].shape))
        out[f"pred_{sd}"], out[f"lo_{sd}"], out[f"hi_{sd}"] = p, lo, hi
    return out


def summarise(r, sd=0):
    p, lo, hi, t = (r[f"pred_{sd}"], r[f"lo_{sd}"], r[f"hi_{sd}"], r["age_h"])
    err = (p - t).abs()
    return dict(n=len(r), median_abs_err_h=round(float(err.median()), 2),
                mae_h=round(float(err.mean()), 2),
                coverage=round(float(((t >= lo) & (t <= hi)).mean()), 3))


def report_mode(res, mode, model, scores):
    main_sd = int(MODES[mode])
    masks = {n: ((res.age_h >= lo) if lo == 0 else (res.age_h > lo)) & (res.age_h <= hi)
             for lo, hi, n in RANGES}
    return {
        "final_model": model.name, "colour_sd": main_sd,
        "selection_mae_log": {k: round(v, 4) for k, v in scores.items()},
        "chosen_per_fold": {int(d): g["model"].iloc[0] for d, g in res.groupby("donor")},
        "overall": summarise(res, main_sd),
        "by_age": {n: summarise(res[m], main_sd) for n, m in masks.items()},
        "coverage_per_donor": {int(d): summarise(g, main_sd)["coverage"]
                               for d, g in res.groupby("donor")},
        "coverage_by_colour_sd": {s: summarise(res, s)["coverage"] for s in NOISE},
        "halfwidth_log": model.halfwidth.round(3).tolist(),
        "domain_limit": round(model.domain_limit, 2),
    }


def main():
    df = pd.read_csv(ROOT / "data/processed/marrone.csv")
    lab, age, donor = df[["L", "a", "b"]].to_numpy(), df["age_h"].to_numpy(), df["donor"].to_numpy()
    pool = joblib.Parallel(n_jobs=6)
    res = pd.concat(pool(joblib.delayed(outer_fold)(lab, age, donor, d, m)
                         for m in MODES for d in np.unique(donor)))
    finals = dict(zip(MODES, pool(joblib.delayed(select)(lab, age, donor, sd)
                                  for sd in MODES.values())))
    for folder in ("reports", "models"):
        (ROOT / folder).mkdir(exist_ok=True)
    res.to_csv(ROOT / "reports/lodo_predictions.csv", index=False)
    report = {"samples": len(df), "donors": int(len(np.unique(donor))), "interval_target": 0.9}
    for mode, (model, scores) in finals.items():
        report[mode] = report_mode(res[res["mode"] == mode], mode, model, scores)
    (ROOT / "reports/metrics.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf8")
    joblib.dump({m: f[0] for m, f in finals.items()}, ROOT / "models/age_model.joblib")
    for m in MODES:
        r = report[m]
        print(m, r["final_model"], r["overall"], r["coverage_by_colour_sd"], r["halfwidth_log"], r["domain_limit"])
        for n, v in r["by_age"].items():
            print("   ", n, v)
        print("   ", r["coverage_per_donor"], r["selection_mae_log"])


if __name__ == "__main__":
    main()
