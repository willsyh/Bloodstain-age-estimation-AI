"""Storage and checks for photos collected by the project team."""
import csv
import hashlib
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OWN = ROOT / "data/own"
FIELDS = ["image", "donor_id", "stain_id", "species", "substrate", "temperature_c", "humidity_pct",
          "device", "deposited_at", "captured_at", "age_h", "blood", "white", "L", "a", "b"]
CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}")
MAX_AGE_H = 1440


def check(meta):
    """Return (clean metadata, list of problems)."""
    m, bad = {k: str(v or "").strip() for k, v in meta.items()}, []
    for k, name in (("donor_id", "Kode donor"), ("stain_id", "Kode noda darah")):
        if not CODE.fullmatch(m.get(k, "")):
            bad.append(f"{name} hanya boleh berisi huruf, angka, - dan _ (1-32 karakter).")
    for k, name in (("species", "Spesies"), ("substrate", "Permukaan"), ("device", "Perangkat")):
        if not 0 < len(m.get(k, "")) <= 60:
            bad.append(f"{name} harus diisi (maksimal 60 karakter).")
    for k, name, lo, hi in (("temperature_c", "Suhu", -30, 60), ("humidity_pct", "Kelembapan", 0, 100)):
        try:
            if not lo <= float(m.get(k, "")) <= hi:
                raise ValueError
        except ValueError:
            bad.append(f"{name} harus antara {lo} dan {hi}.")
    try:
        start, end = (datetime.fromisoformat(m.get(k, "")) for k in ("deposited_at", "captured_at"))
        age = (end - start).total_seconds() / 3600
        if not 0 <= age <= MAX_AGE_H:
            bad.append("Waktu foto harus setelah darah diteteskan, dan tidak lebih dari 60 hari.")
        m["age_h"] = round(age, 4)
    except (ValueError, TypeError):
        bad.append("Waktu darah diteteskan dan waktu foto harus diisi dengan format yang sama.")
    return m, bad


def rows(folder=OWN):
    path = folder / "photos.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf8") as f:
        return list(csv.DictReader(f))


def conflicts(m, existing, digest):
    """Mistakes that would corrupt a donor-separated evaluation."""
    bad = []
    for r in existing:
        if r["image"].startswith(digest):
            return ["Foto ini sudah ada di dataset."]
        if r["stain_id"] == m["stain_id"]:
            for k, name in (("donor_id", "donor"), ("deposited_at", "waktu diteteskan"),
                            ("substrate", "permukaan"), ("species", "spesies")):
                if r[k] != m[k]:
                    bad.append(f"Noda {m['stain_id']} sudah tercatat dengan {name} \"{r[k]}\".")
            break
    donor = next((r for r in existing if r["donor_id"] == m["donor_id"]), None)
    if donor and donor["species"] != m["species"]:
        bad.append(f"Donor {m['donor_id']} sudah tercatat sebagai \"{donor['species']}\".")
    return bad


def add(data, suffix, meta, blood, white, lab, folder=OWN):
    """Save the original photo and its row. Returns (row, problems)."""
    m, bad = check(meta)
    digest = hashlib.sha256(data).hexdigest()[:16]
    if not bad:
        bad = conflicts(m, rows(folder), digest)
    if bad:
        return None, bad
    (folder / "photos").mkdir(parents=True, exist_ok=True)
    name = f"{digest}{suffix}"
    (folder / "photos" / name).write_bytes(data)
    row = {**{k: m.get(k, "") for k in FIELDS}, "image": name, "blood": blood, "white": white,
           **{k: round(float(v), 3) for k, v in zip("Lab", lab)}}
    path, new = folder / "photos.csv", not (folder / "photos.csv").exists()
    with open(path, "a", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return row, []


def summary(folder=OWN):
    r = rows(folder)
    return {"photos": len(r), "stains": len({x["stain_id"] for x in r}),
            "donors": len({x["donor_id"] for x in r}), "species": sorted({x["species"] for x in r})}
