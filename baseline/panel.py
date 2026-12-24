"""One retrospective control across the C4 panel. Uses only standard Python."""

import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
from pathlib import Path
from random import Random
from statistics import mean
import argparse

from interpolate import audit_size, predict, select

ROOT = Path(__file__).resolve().parents[1]


def normalize(x):
    ranges = [(min(col), max(col) - min(col)) for col in zip(*x)]
    return [[(v - a) / (d or 1) for v, (a, d) in zip(row, ranges)] for row in x]


def distance(a, b):
    return sum((u - v) ** 2 for u, v in zip(a, b))


def spread(x, pilot, extra):
    closest = [min(distance(row, x[i]) for i in pilot) for row in x]
    added = []
    for _ in range(extra):
        j = max(range(len(x)), key=closest.__getitem__)
        added.append(j)
        closest = [min(d, distance(row, x[j])) for row, d in zip(x, closest)]
    return pilot + added


def inverse_distance(x, measured):
    estimates = {}
    for i in range(len(x)):
        if i in measured:
            continue
        weights = [(1 / distance(x[i], x[j]), v) for j, v in measured.items()]
        estimates[i] = sum(w * y for w, y in weights) / sum(w for w, _ in weights)
    return estimates


def propose(x, seed, read):
    n = len(x)
    pilot = Random(seed).sample(range(n), 48)
    extra = min(round(0.10 * (n - 48)), 128)
    if len(x[0]) == 1:
        axis = [row[0] for row in x]
        if axis != sorted(axis):
            raise ValueError("Expected sorted scalar coordinates")
        ids = select(axis, pilot, extra)
        return predict(axis, {i: read(i) for i in ids})
    z = normalize([list(map(float, row)) for row in x])
    ids = spread(z, pilot, extra)
    return inverse_distance(z, {i: float(read(i)) for i in ids})


def evaluate(x, y, seed, tolerance):
    paid = set()

    def read(i):
        if i in paid:
            raise ValueError("Duplicate measurement")
        paid.add(i)
        return y[i]

    predictions = propose(x, seed, read)
    n, pool = len(x), len(predictions)
    if set(predictions) != set(range(n)) - paid:
        raise ValueError("A candidate was lost or counted twice")
    sample = audit_size(pool)
    # Retrospective scorer only. Compute the exact expectation over all audit draws.
    k = sum(
        abs(Decimal(str(pred)) - y[i]) > tolerance for i, pred in predictions.items()
    )
    if 10 * k > pool - sample:
        return Fraction(0)
    return Fraction((pool - sample) * comb(pool - k, sample), n * comb(pool, sample))


def compute(data_root):
    panel = json.loads((ROOT / "benchmark/recheck/panel.json").read_text())
    for index, meta in enumerate(panel):
        task = meta["task"]
        path = data_root / meta["group"] / "holdout" / (task + ".csv")
        if task == "mcpeak_al" and not path.exists():
            path = ROOT / "baseline/mcpeak_al.csv"
        if sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
            raise ValueError(f"Unexpected input for {task}")
        with path.open(newline="") as f:
            rows = csv.reader(f)
            next(rows)
            xy = [list(map(Decimal, row)) for row in rows]
        x, y = [a[:-1] for a in xy], [a[-1] for a in xy]
        scores = [
            evaluate(x, y, 870100 + 100 * index + j, Decimal(str(meta["tol"])))
            for j in range(10)
        ]
        yield task, mean(scores)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=ROOT / "benchmark")
    args = parser.parse_args()
    scores = []
    for name, value in compute(args.data_root):
        print(f"{name:20} {float(value):9.4%}", flush=True)
        scores.append(value)
    print(f"Mean expected savings: {float(mean(scores)):.4%}")
