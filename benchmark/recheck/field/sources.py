"""Reconstruct second field panel. Run from any working directory with Python 3.10+."""

import csv
import datetime as dt
import hashlib
import io
import math
import statistics
from collections import defaultdict
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
REV = "1dcc2bf5f955cc1224a3e1307256e1fe86b68dae"
BASE = f"https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/{REV}/csv/"
ORIGINALS = {
    "nlme/Earthquake": (
        182,
        "07e4a1c1ea3dbf64b0ce58f8de706d05fe6660c3607442b87aad0c6576651cba",
    ),
    "gt/gibraltar": (
        1431,
        "3b641b3f08a2d78f32a559f02ba11d198965f10fb35587c59128bc87fa20efb3",
    ),
    "folio/nydal1996": (
        620,
        "db436aac62b783d77d71731345550b859efe154cd379e8b957c67c1f3cbaed33",
    ),
}
TOLERANCES = {"quake_accel": 0.02, "gibraltar_pressure": 1.0, "norway_c14": 10.0}


def records(key):
    count, sha = ORIGINALS[key]
    path = ROOT / "raw" / (key.split("/")[-1] + ".csv")
    if path.exists():
        raw = path.read_bytes()
    else:
        with urlopen(BASE + key + ".csv", timeout=90) as source:
            raw = source.read()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(key + " source SHA-256 mismatch")
    if not path.exists():
        path.write_bytes(raw)
    data = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if len(data) != count:
        raise ValueError(key + " record count mismatch")
    return data


def quake_accel():
    for r in records("nlme/Earthquake"):
        yield (float(r["Richter"]), float(r["distance"]), int(r["soil"])), float(
            r["accel"]
        )


def gibraltar_pressure():
    origin = dt.datetime(2023, 5, 1)
    for r in records("gt/gibraltar"):
        when = dt.datetime.fromisoformat(r["date"] + "T" + r["time"])
        yield (int((when - origin).total_seconds() // 60),), float(r["pressure"])


def norway_c14():
    origin = dt.date(1962, 1, 1)
    sites = ["Fruholmen", "Gråkallen", "Kapp Linné", "Lindesnes", "Vassfjellet"]
    for r in records("folio/nydal1996"):
        site = sites.index(r["site"])
        times = tuple(
            (dt.date.fromisoformat(r[col]) - origin).days for col in ("start", "end")
        )
        flags = tuple(int(i == site) for i in range(1, len(sites)))
        yield times + flags, float(r["delta"])


TASKS = [
    (
        quake_accel,
        "richter,distance_km,soil,y",
        176,
        "0c14fd79995f3ccdc16220cc48d0417f99cc3323ae08a3a57ee51efe30bef2fa",
    ),
    (
        gibraltar_pressure,
        "elapsed_minutes,y",
        1431,
        "c09b5b923e6626d96dd5cdfc9d4bf5b073de4b2af743a13d863a99ecf9a792e9",
    ),
    (
        norway_c14,
        "start_day,end_day,grakallen,kapp_linne,lindesnes,vassfjellet,y",
        619,
        "3ece99b289b10666a73e27734f27931cd6e31223240c3979176f9d708df076b0",
    ),
]


def prepare():
    for directory in ("raw", "holdout"):
        (ROOT / directory).mkdir(parents=True, exist_ok=True)
    for parse, header, expected, sha in TASKS:
        name = parse.__name__
        groups = defaultdict(list)
        for key, y in parse():
            if len(key) != header.count(",") or not all(
                math.isfinite(x) for x in (*key, y)
            ):
                raise ValueError(name + " invalid record")
            groups[key].append(y)
        if len(groups) != expected:
            raise ValueError(name + " condition count mismatch")
        buf = io.StringIO(newline="")
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(header.split(","))
        for key, ys in sorted(groups.items()):
            writer.writerow((*key, statistics.mean(ys)))
        encoded = buf.getvalue().encode("utf-8")
        digest = hashlib.sha256(encoded).hexdigest()
        if digest != sha:
            raise ValueError(name + " prepared SHA-256 mismatch")
        (ROOT / "holdout" / (name + ".csv")).write_bytes(encoded)
        print(name, expected, digest)


if __name__ == "__main__":
    prepare()
