"""Exploratory McPeak control. Run with Python 3.10+ and no external packages."""

from bisect import bisect_left
import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from math import comb
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent
TOL = Decimal("0.20")
SPECTRUM = "a9fe574f7861b9d40f21f8fabc81cf016e8563f5fd2fc35cec107fade26e51c9"
PILOTS = "74559f672c3b6121052e7f70cc1dfcfc04ad4d3c48d446ad4ba3ea6ba0bd2102"


def load(name, digest):
    text = (HERE / name).read_text(encoding="utf-8")
    if sha256(text.encode()).hexdigest() != digest:
        raise ValueError(f"Unexpected contents of {name}")
    return list(csv.reader(text.splitlines()))[1:]


def select(x, pilot, extra):
    """Ignore responses. For ties choose the smallest zero-based row index."""
    chosen = set(pilot)
    if len(chosen) != len(pilot) or not chosen.issubset(range(len(x))):
        raise ValueError("Invalid pilot")
    distance = [min(abs(a - x[i]) for i in chosen) for a in x]
    for _ in range(extra):
        j = max((i for i in range(len(x)) if i not in chosen), key=distance.__getitem__)
        chosen.add(j)
        distance = [min(d, abs(a - x[j])) for d, a in zip(distance, x)]
    return sorted(chosen)


def predict(x, measured):
    """Interpolate between neighbors, extending endpoint values if necessary."""
    order = sorted(measured)
    predictions = {}
    for i, xi in enumerate(x):
        if i in measured:
            continue
        j = bisect_left(order, i)
        if j == 0 or j == len(order):
            predictions[i] = measured[order[0 if j == 0 else -1]]
        else:
            a, b = order[j - 1], order[j]
            w = (xi - x[a]) / (x[b] - x[a])
            predictions[i] = measured[a] + w * (measured[b] - measured[a])
    return predictions


def bad_release_bound(pool_size, m):
    """Maximum joint probability of accepting and missing >10% of the remainder."""
    first_bad = (pool_size - m) // 10 + 1
    return Fraction(comb(pool_size - first_bad, m), comb(pool_size, m))


def audit_size(pool_size):
    return next(
        m
        for m in range(1, pool_size)
        if bad_release_bound(pool_size, m) <= Fraction(1, 20)
    )


def replay(x, pilot, seed, read):
    selected = select(x, pilot, 25)
    measured = {i: read(i) for i in selected}
    fixed = predict(x, measured)
    m = audit_size(len(fixed))
    # A separate, reproducible audit stream. All predictions are already frozen.
    rng = random.Random(f"mcpeak-control-{seed}")
    checked = {i: read(i) for i in rng.sample(sorted(fixed), m)}
    passed = all(abs(y - fixed[i]) <= TOL for i, y in checked.items())
    remainder = {i: y for i, y in fixed.items() if i not in checked}
    if not passed:
        for i in remainder:
            read(i)
        remainder = {}
    return fixed, checked, remainder


def main():
    x, y = zip(*((Decimal(a), Decimal(b)) for a, b in load("mcpeak_al.csv", SPECTRUM)))
    starts = load("pilots.csv", PILOTS)
    if len(x) != 297 or tuple(sorted(set(x))) != x or len(starts) != 10:
        raise ValueError("Expected ten starts on 297 ordered wavelengths")
    print("seed    paid  audit  skipped  pool_misses  max_abs_error")
    for row in starts:
        seed, *pilot = map(int, row)
        paid = set()

        def read(i):
            if i in paid:
                raise RuntimeError("Duplicate measurement")
            paid.add(i)
            return y[i]

        fixed, checked, skipped = replay(x, pilot, seed, read)
        # Only the offline evaluator can see every response after release.
        errors = [abs(y[i] - p) for i, p in fixed.items()]
        misses = sum(e > TOL for e in errors)
        if set(skipped) != set(range(len(x))) - paid or len(pilot) != 48:
            raise RuntimeError("Budget mismatch")
        print(
            f"{seed}  {len(paid):4}  {len(checked):5}  {len(skipped):7}"
            f"  {misses:11}  {max(errors):.8f}"
        )
        if (len(fixed), len(checked), len(skipped), misses) != (224, 30, 194, 0):
            raise RuntimeError(f"Reference replay changed for {seed}")
        # Fault injection after the pilot must trigger complete measurement.
        fault = next(iter(checked))
        paid.clear()
        _, _, fallback = replay(
            x, pilot, seed, lambda i: read(i) + (1 if i == fault else 0)
        )
        if fallback or len(paid) != len(x):
            raise RuntimeError("Failed audit did not trigger full measurement")
    print(
        f"Joint risk bound under uniform sampling: {float(bad_release_bound(224,30)):.6%}"
    )
    print("10 replays and 10 separate fallback checks passed.")


if __name__ == "__main__":
    main()
