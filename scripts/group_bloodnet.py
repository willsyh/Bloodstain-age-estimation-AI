"""Recover which photos show the same physical stain.

The rabbit IDs in BloodNet cannot be used for splitting: near-identical photos
of one stain carry different IDs. Photos are grouped by outline and crack
pattern instead. First photos that are near-duplicates are linked, then the
groups' mean fingerprints are linked across days.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed/bloodnet"
DEV = "cuda" if torch.cuda.is_available() else "cpu"
ANGLES, INNER = 90, 32
LINK = 0.97
MERGE = 0.30


def fingerprint(batch):
    """Outline radius by angle, plus high-passed interior, each unit length."""
    x = torch.tensor(np.asarray(batch), device=DEV).float().mean(-1)
    n, s = x.shape[0], x.shape[1]
    edge = torch.cat([x[:, :4].flatten(1), x[:, -4:].flatten(1)], 1).median(1)[0]
    mask = (x < 0.62 * edge[:, None, None]).float()
    yy, xx = torch.meshgrid(torch.arange(s, device=DEV), torch.arange(s, device=DEV), indexing="ij")
    area = mask.sum((1, 2)).clamp(min=1)
    cy, cx = (mask * yy).sum((1, 2)) / area, (mask * xx).sum((1, 2)) / area
    th = torch.arange(ANGLES, device=DEV) * 2 * np.pi / ANGLES
    rad = torch.linspace(0, 1.45, 64, device=DEV) * s / 2
    gy = cy[:, None, None] + rad[None, None] * torch.sin(th)[None, :, None]
    gx = cx[:, None, None] + rad[None, None] * torch.cos(th)[None, :, None]
    grid = torch.stack([gx, gy], -1) / (s - 1) * 2 - 1
    polar = torch.nn.functional.grid_sample(mask[:, None], grid, align_corners=True)[:, 0]
    r = polar.sum(-1)
    r = r / r.mean(1, keepdim=True).clamp(min=1e-3) - 1
    scale = (area / np.pi).sqrt()[:, None, None] * 0.8
    u = torch.linspace(-1, 1, INNER, device=DEV)
    vy, vx = torch.meshgrid(u, u, indexing="ij")
    grid = torch.stack([cx[:, None, None] + scale * vx, cy[:, None, None] + scale * vy], -1) / (s - 1) * 2 - 1
    inner = torch.nn.functional.grid_sample(x[:, None], grid, align_corners=True)
    inner = inner - torch.nn.functional.avg_pool2d(inner, 9, 1, 4, count_include_pad=False)
    inner = inner.flatten(1)
    unit = lambda v: v / v.norm(dim=1, keepdim=True).clamp(min=1e-6)
    return torch.cat([unit(r), unit(inner)], 1) / np.sqrt(2)


def near_duplicates(F):
    rows, cols = [], []
    for i in range(0, len(F), 2000):
        v, j = (F[i:i + 2000] @ F.T).topk(12, dim=1)
        keep = v > LINK
        rows.append((torch.arange(i, i + len(v), device=DEV)[:, None].expand_as(j)[keep]).cpu())
        cols.append(j[keep].cpu())
    r, c = torch.cat(rows).numpy(), torch.cat(cols).numpy()
    return connected_components(coo_matrix((np.ones(len(r)), (r, c)), (len(F),) * 2), directed=False)[1]


def main():
    X = np.load(DATA / "photos96.npy", mmap_mode="r")
    idx = pd.read_csv(DATA / "index.csv")
    F = torch.cat([fingerprint(X[i:i + 1000]) for i in range(0, len(X), 1000)])
    part = near_duplicates(F)
    k = part.max() + 1
    p = torch.tensor(part, device=DEV, dtype=torch.long)
    C = torch.zeros(k, F.shape[1], device=DEV).index_add_(0, p, F)
    C = (C / C.norm(dim=1, keepdim=True)).cpu().numpy()
    size = np.bincount(part)
    print("near-duplicate groups:", k, "| covering 20+ photos:", (size >= 20).sum(), size[size >= 20].sum())
    big = np.where(size >= 20)[0]
    Z = linkage(C[big], "average", metric="cosine")
    for t in (0.1, 0.2, 0.3, 0.4, 0.5):
        print("  merge", t, "->", fcluster(Z, t, "distance").max(), "stains")
    lab = fcluster(Z, MERGE, "distance") - 1
    centre = np.stack([np.average(C[big][lab == g], axis=0, weights=size[big][lab == g]) for g in range(lab.max() + 1)])
    centre /= np.linalg.norm(centre, axis=1, keepdims=True)
    sim = F.cpu().numpy() @ centre.T
    own = np.full(k, -1)
    own[big] = lab
    stain = np.where(own[part] >= 0, own[part], sim.argmax(1))
    idx["stain"] = stain
    idx["stain_sim"] = sim[np.arange(len(sim)), stain].round(3)
    idx.to_csv(DATA / "index.csv", index=False)
    g = idx.groupby("stain").agg(n=("name", "size"), days=("day", "nunique"), rabbits=("rabbit", "nunique"),
                                 splits=("split", "nunique"), sim=("stain_sim", "median"))
    print(g.describe().round(2).to_string())


if __name__ == "__main__":
    sys.exit(main())
