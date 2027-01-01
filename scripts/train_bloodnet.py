"""How much of BloodNet's accuracy survives new stains and a new photo session?

Two splits: 'official' (the dataset's own folders) and 'strict' (five folds;
the test stain groups are never seen in training). Training always uses the
internal session, so the external session is also new to the model.
Three inputs: the full photo, the stain only (divided by the background
colour, background removed), and a thin background frame with no stain.
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import GroupKFold
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed/bloodnet"
DEV = "cuda" if torch.cuda.is_available() else "cpu"
DAYS = np.array([1, 7, 14, 21, 28])
INPUTS = ("full", "stain", "background")
PER_CLASS, EVAL_MAX, EPOCHS, BATCH, FRAME = 1000, 2500, 4, 64, 5


def prepare(x, kind):
    x = x.to(DEV, non_blocking=True).float().permute(0, 3, 1, 2).contiguous()
    border = torch.cat([x[:, :, :4].flatten(2), x[:, :, -4:].flatten(2)], 2).median(2)[0][:, :, None, None]
    if kind == "background":
        x = x.clone()
        x[:, :, FRAME:-FRAME, FRAME:-FRAME] = 128
    elif kind == "stain":
        mask = (x.mean(1, keepdim=True) < 0.62 * border.mean(1, keepdim=True)).float()
        x = x / border.clamp(min=1) * 150 * mask
    return (x - 90) / 60


def net():
    def block(i, o):
        return nn.Sequential(nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True),
                             nn.Conv2d(o, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True),
                             nn.MaxPool2d(2))
    stem = nn.Sequential(nn.Conv2d(3, 32, 5, stride=2, padding=2, bias=False), nn.BatchNorm2d(32), nn.ReLU(True))
    return nn.Sequential(stem, block(32, 48), block(48, 96), block(96, 160),
                         nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(0.3), nn.Linear(160, 5)).to(DEV)


def sample(idx, y, rng):
    """Same number of photos per age, drawn evenly."""
    return np.concatenate([rng.choice(c, PER_CLASS, len(c) < PER_CLASS)
                           for c in (idx[y[idx] == k] for k in range(5))])


def fit(X, y, idx, kind, seed):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = net()
    steps = EPOCHS * (5 * PER_CLASS // BATCH)
    opt = torch.optim.AdamW(model.parameters(), 2e-3, weight_decay=1e-2)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, total_steps=steps)
    for _ in range(EPOCHS):
        order = rng.permutation(sample(idx, y, rng))
        for i in range(0, len(order) - BATCH + 1, BATCH):
            b = order[i:i + BATCH]
            x = prepare(X[b], kind)
            if rng.random() < 0.5:
                x = x.flip(3)
            x = torch.rot90(x, int(rng.integers(4)), (2, 3))
            loss = nn.functional.cross_entropy(model(x.contiguous()), torch.as_tensor(y[b], device=DEV),
                                               label_smoothing=0.05)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
    return model.eval()


@torch.no_grad()
def evaluate(model, X, y, idx, kind, seed=0):
    if len(idx) > EVAL_MAX:
        idx = np.random.default_rng(seed).choice(idx, EVAL_MAX, False)
    p = np.concatenate([model(prepare(X[idx[i:i + 500]], kind)).float().argmax(1).cpu().numpy()
                        for i in range(0, len(idx), 500)])
    return {"balanced_accuracy": round(float(balanced_accuracy_score(y[idx], p)), 4),
            "mae_days": round(float(np.mean([np.abs(DAYS[p[y[idx] == k]] - DAYS[k]).mean()
                                             for k in np.unique(y[idx])])), 2)}


def main():
    d = pd.read_csv(DATA / "index.csv")
    X = torch.from_numpy(np.load(DATA / "photos96.npy"))
    y = np.searchsorted(DAYS, d["day"].to_numpy())
    split, stain = d["split"].to_numpy(), d["stain"].to_numpy()
    external = split == "test"
    rows = []

    def record(**k):
        rows.append(k)
        print(k, flush=True)

    folds = list(GroupKFold(5).split(y, groups=stain))
    for kind in INPUTS:
        t = time.time()
        m = fit(X, y, np.where(split == "train")[0], kind, 0)
        for name, mask in (("same session", split == "dev"), ("new session", external)):
            record(input=kind, split="official", stains="seen", session=name, fold=0,
                   **evaluate(m, X, y, np.where(mask)[0], kind))
        for f, (tr, te) in enumerate(folds):
            m = fit(X, y, tr[~external[tr]], kind, f)
            for name, part in (("same session", te[~external[te]]), ("new session", te[external[te]])):
                record(input=kind, split="strict", stains="new", session=name, fold=f,
                       **evaluate(m, X, y, part, kind))
        print(kind, round(time.time() - t), "s", flush=True)
    r = pd.DataFrame(rows)
    r.to_csv(ROOT / "reports/bloodnet_runs.csv", index=False)
    s = r.groupby(["input", "stains", "session"])[["balanced_accuracy", "mae_days"]].agg(["mean", "min", "max"]).round(3)
    print(s.to_string())
    out = [{"input": i, "stains": a, "session": b, "balanced_accuracy": round(g.balanced_accuracy.mean(), 3),
            "accuracy_min": round(g.balanced_accuracy.min(), 3), "accuracy_max": round(g.balanced_accuracy.max(), 3),
            "mae_days": round(g.mae_days.mean(), 2), "runs": len(g)}
           for (i, a, b), g in r.groupby(["input", "stains", "session"])]
    (ROOT / "reports/bloodnet.json").write_text(json.dumps(
        {"photos": len(d), "stain_groups": int(d.stain.nunique()), "chance": 0.2, "results": out}, indent=2), encoding="utf8")


torch.backends.cudnn.benchmark = True

if __name__ == "__main__":
    main()
