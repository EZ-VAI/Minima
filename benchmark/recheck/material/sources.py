"""Rebuild three independent experimental archives. Requires Python 3.10+ and h5py.

Run python3 -B sources.py, or --offline if pinned raw files exist.
All tables consist of actual observations, grouped by exact coordinates.
"""

import argparse
import csv
from collections import defaultdict
import hashlib
import io
import math
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
FILES = {
    "turning_ra": (
        "Matheuscp98/AISI12L14",
        "34a7fe3ce83eae0925cca33b854b765d161ded63",
        "data.csv",
        "a69ac3ce3e9cc85d2611e719051c00c89a90a4519e9c09310b0220f89cb9c423",
    ),
    "dilution": (
        "usnistgov/thermoML",
        "bfbc03ed7c9dfa144d11bc4925eca5ccf4723cfd",
        "ThermoML example files/legacy format/prior names/2005wanxu3.xml",
        "e9546e4bf182b78a77cbf043804b9cf57c5bc8f7abe68e31a51785a4ddd27606",
    ),
    "magnet_3e6": (
        "PrincetonUniversity/magnet",
        "8a6892e91ac622e42f8b9182a6dfe9094ceea97a",
        "src/magnet/data/3E6_database.h5",
        "7198d2cfddde46f50e85a9d2e320b402b6322677632ff3697f8916e497e47921",
    ),
}
# Number of distinct coordinates and assumed absolute error tolerance.
PANELS = {"dilution": (270, 0.005), "magnet_3e6": (503, 20.0), "turning_ra": (180, 0.1)}


def source(name, offline):
    repo, revision, path, sha = FILES[name]
    raw = HERE / "raw" / (name + Path(path).suffix)
    if offline or raw.exists():
        data = raw.read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/{repo}/{revision}/" + quote(path)
        with urlopen(url, timeout=60) as f:
            data = f.read()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"{name}: source changed")
    if not raw.exists():
        raw.parent.mkdir(exist_ok=True)
        raw.write_bytes(data)
    return data


def dilution(data):
    names = ("alanine", "serine", "KCl_mol_kg", "initial_mol_kg", "final_mol_kg", "y")
    rows = []
    for block in ET.fromstring(data).findall("{*}PureOrMixtureData"):
        if block.findtext(".//{*}ePropName") != "Enthalpy of dilution, kJ/mol":
            continue
        if [
            float(c.text) for c in block.findall("{*}Constraint/{*}nConstraintValue")
        ] != [298.15, 101.3]:
            continue  # The three other blocks vary temperature, with no KCl.
        solute = block.findtext("{*}Component/{*}RegNum/{*}nCASRNum")
        if solute not in ("56406", "56417", "56451"):
            raise ValueError("unexpected solute")
        for point in block.findall("{*}NumValues"):
            props = {
                v.findtext("{*}nVarNumber"): v.findtext("{*}nVarValue")
                for v in point.findall("{*}VariableValue")
            }
            rows.append(
                [
                    solute == "56417",
                    solute == "56451",
                    props["1"],
                    props["2"],
                    props["3"],
                    point.findtext("{*}PropertyValue/{*}nPropValue"),
                ]
            )
    return names, rows


def magnet(data):
    import h5py

    names = ("frequency_Hz", "flux_density_T", "temperature_C", "y")
    rows = []
    with h5py.File(io.BytesIO(data), "r") as h:
        g = h["dataframe"]
        if list(g["block0_items"][:]) != [
            b"Frequency",
            b"Flux_Density",
            b"DC_Bias",
            b"Duty_P",
            b"Duty_N",
            b"Temperature",
            b"Power_Loss",
        ]:
            raise ValueError("unexpected fields")
        for freq, flux, bias, p, n, temp, loss in g["block0_values"][:]:
            if p == n == -1 and bias == 0:
                rows.append([freq, flux, temp, float(loss) / 1000.0])
    return names, rows


def turning(data):
    names = (
        "speed_m_min",
        "feed_mm_rev",
        "depth_mm",
        "diameter_mm",
        "tool_worn",
        "position_middle",
        "position_live",
        "y",
    )
    table = csv.reader(io.StringIO(data.decode("utf-8")))
    header = next(table)
    if header[8] != "Ra":
        raise ValueError("missing roughness field")
    rows = []
    for r in table:
        if r[6] not in ("Chuck", "Middle", "Live centre"):
            raise ValueError("unexpected axial position")
        rows.append(
            [
                *r[1:4],
                {"D30": 30, "D50": 50}[r[4]],
                {"New": 0, "Worn": 1}[r[5]],
                r[6] == "Middle",
                r[6] == "Live centre",
                r[8],
            ]
        )
    return names, rows


def prepare(name, offline):
    decode = {"dilution": dilution, "magnet_3e6": magnet, "turning_ra": turning}[name]
    header, rows = decode(source(name, offline))
    distinct = defaultdict(list)
    for row in rows:
        nums = tuple(map(float, row))
        if len(nums) != len(header) or not all(map(math.isfinite, nums)):
            raise ValueError("invalid row")
        distinct[nums[:-1]].append(nums[-1])
    expected, tol = PANELS[name]
    if len(distinct) != expected or len(rows) != (
        2448 if name == "turning_ra" else expected
    ):
        raise ValueError("unexpected count")
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    for x, ys in sorted(distinct.items()):
        writer.writerow([*x, math.fsum(ys) / len(ys)])
    raw = buf.getvalue().encode("utf-8")
    path = HERE / "holdout" / (name + ".csv")
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(raw)
    print(name, expected, tol, hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    opts = parser.parse_args()
    for key in FILES:
        prepare(key, opts.offline)
