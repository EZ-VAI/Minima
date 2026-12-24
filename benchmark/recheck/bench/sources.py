"""Rebuild three measurement archives. Use --offline with the existing raw cache.

AquaSolDB v2.1 by Abd and Abushaikha (2026), CC BY 4.0, doi:10.5281/zenodo.23470595.
Binary carbonate experiments by Goldberg, Herdegen & Braeuer (2026),
J. Chem. Eng. Data, doi:10.1021/acs.jced.6c00429. Scientific research only.
Methane calorimetry from doi:10.6028/jres.078A.023 via doi:10.5281/zenodo.15170798.
See README.md for transformations, reference links and limitations.
"""

import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
BASE = "https://raw.githubusercontent.com/"
SOURCES = {
    "converted_cv.csv": (
        "Quimica-Teorica-IME/Thermophysical-of-Methane-cutared-with-machine-learning/"
        "3b4ba74840d1d0239cd115900d28005f57474d8f/Experimental-data/with-doi/Cv/converted_cv.csv",
        "e383ff3948e0b2e11cce15447b4ad2ca5c298db05d0754d25b4a565fdde46575",
    ),
    "solubility.csv": (
        "abdul-salam94/AquaSolDB/2a2baede2f5bb228d68dfcc796c29907d2b2dd8d/csv/solubility.csv",
        "4cf49a9344fef9379c013e60b7731db4833b5680fabc57c5585ffe7d143a308b",
    ),
    "VLE_DATA_binary.json": (
        "Profbraeuer/Vapor-Liquid-equilibrium-modelling/"
        "f9bea3bdce8c18fb1b07349c689212c0866e2b86/database/VLE_DATA_binary.json",
        "90d0f294e743d4682c2725f388d907f47577fdf486cb9beb40005fdc88361638",
    ),
}
EXPECTED = {
    "methane_cv": "722241d9592665d96c350f17133a98f87f94974e64cff8d8a0fc8514745e4d10",
    "co2_water": "75c9d5554519e615b5dce877db3cd8e22cd9f68ce32ed9900b2b3079639e238f",
    "carbonate_vle": "d6f52b1488fd8db204ba7a3e8ff92ffd28eb8eb7d57cc186989583ac9f47ffca",
}


def get(name, offline):
    path = ROOT / "raw" / name
    url, digest = SOURCES[name]
    if not path.is_file() and not offline:
        b = urlopen(BASE + url, timeout=60).read()
        if hashlib.sha256(b).hexdigest() != digest:
            raise ValueError("source hash mismatch " + name)
        path.write_bytes(b)
    b = path.read_bytes()
    if hashlib.sha256(b).hexdigest() != digest:
        raise ValueError("cache hash mismatch " + name)
    return io.StringIO(b.decode("utf-8-sig"), newline="")


def emit(key, cols, points, n_raw, n, tol):
    groups = defaultdict(list)
    for row in points:
        assert len(row) == len(cols) + 1 and all(map(math.isfinite, row))
        groups[tuple(row[:-1])].append(row[-1])
    assert sum(map(len, groups.values())) == n_raw and len(groups) == n
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(cols + ["y"])
    for x, ys in sorted(groups.items()):
        writer.writerow([format(v, ".17g") for v in (*x, statistics.mean(ys))])
    b = out.getvalue().encode("ascii")
    digest = hashlib.sha256(b).hexdigest()
    if EXPECTED[key] != digest:
        raise ValueError("table hash mismatch " + key)
    (ROOT / "holdout" / (key + ".csv")).write_bytes(b)
    print(key, n, len(cols), tol, digest)


def main(offline):
    for d in ["raw", "holdout"]:
        (ROOT / d).mkdir(exist_ok=True)
    points = []
    for t, p, cv, doi in csv.reader(get("converted_cv.csv", offline)):
        if doi.strip() == "10.6028/jres.078A.023":
            points.append((float(t), float(p), float(cv)))
    emit("methane_cv", ["T_K", "p_MPa"], points, 283, 283, 2.0)

    points = []
    for r in csv.DictReader(get("solubility.csv", offline)):
        if (r["gas"], r["salt"], r["pressure_basis"]) != ("CO2", "none", "total"):
            continue
        if not r["pressure_MPa"]:
            continue
        assert r["status"] == "measured"
        points.append(
            (
                float(r["temperature_K"]),
                float(r["pressure_MPa"]),
                float(r["solubility_mol_per_kgw"]),
            )
        )
    emit("co2_water", ["T_K", "p_total_MPa"], points, 2508, 2169, 0.05)

    points = []
    chemicals = ["DMC", "EMC", "DEC", "PC", "EC"]
    for system, series in json.load(get("VLE_DATA_binary.json", offline))[
        "Experiments"
    ].items():
        left, right = system.split("_")
        for block in series.values():
            for actual, x, t in zip(block["p"], block["x"], block["T"], strict=True):
                nominal = min((5.0, 25.0, 101.3), key=lambda p: abs(actual - p))
                assert abs(actual - nominal) < 0.5 and 0 <= x <= 1
                fractions = [
                    x if species == left else 1 - x if species == right else 0.0
                    for species in chemicals
                ]
                points.append([nominal, *fractions, t])
    emit("carbonate_vle", ["p_kPa"] + chemicals, points, 214, 188, 1.0)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--offline", action="store_true")
    main(p.parse_args().offline)
