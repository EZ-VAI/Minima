"""Recompute the Minima C4 results from count-only receipts. Python 3.10+."""

import csv
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from math import comb
from pathlib import Path
from statistics import mean

SOURCE = Path(__file__).with_name("receipts.csv")
PILOT = 48
ROUTES = ("immediate", "small", "dense")
STUDIES = {
    "dilution": 270,
    "magnet_3e6": 503,
    "turning_ra": 180,
    "methane_cv": 283,
    "co2_water": 2169,
    "carbonate_vle": 188,
    "quake_accel": 176,
    "gibraltar_pressure": 1431,
    "norway_c14": 619,
    "mcpeak_al": 297,
    "resonator36": 401,
    "selenate_xas": 469,
}


@dataclass(frozen=True)
class Receipt:
    version: str
    study: str
    seed: int
    route: str
    forecast: float
    extra: int
    pool: int
    audit: int
    allowed: int
    pool_errors: int
    audit_errors: int
    paid: int


@dataclass(frozen=True)
class Result:
    observed: Fraction
    expected: Fraction
    unsafe: bool
    passed: bool


def probability(pool, audit, errors, low, high):
    """Probability of low to high errors in a uniform sample without replacement."""
    lower = max(low, 0, audit - (pool - errors))
    upper = min(high, errors, audit)
    count = sum(
        comb(errors, h) * comb(pool - errors, audit - h)
        for h in range(lower, upper + 1)
    )
    return Fraction(count, comb(pool, audit))


def worst_risk(pool, audit, allowed):
    """Largest joint probability of acceptance and >10% errors among skipped values."""
    # The event increases up to the first population with an unsafe remainder
    # even at the acceptance boundary. Beyond that, passing becomes less likely.
    boundary = allowed + (pool - audit) // 10 + 1
    return probability(pool, audit, boundary, 0, allowed)


def score(r):
    n = STUDIES[r.study]
    remaining = n - PILOT
    batches = (0, min(round(0.10 * remaining), 128), min(round(0.32 * remaining), 1200))
    rest = r.pool - r.audit
    misses = r.pool_errors - r.audit_errors
    if not (
        r.extra == batches[ROUTES.index(r.route)]
        and 0 <= r.forecast <= 1
        and 0 <= r.allowed <= r.audit < r.pool <= remaining - r.extra
        and r.audit > 0
        and 0 <= r.audit_errors <= r.audit
        and 0 <= misses <= rest
    ):
        raise ValueError(f"Inconsistent measurement counts or forecast in {r}")
    if worst_risk(r.pool, r.audit, r.allowed) > Fraction(1, 20):
        raise ValueError(f"Audit exceeds the 5% risk budget in {r}")
    passed = r.audit_errors <= r.allowed
    if r.paid != n - (rest if passed else 0):
        raise ValueError(f"Readings charged do not reconcile in {r}")
    unsafe = passed and 10 * misses > rest
    observed = Fraction(n - r.paid if not unsafe else 0, n)
    # A qualified acceptance must catch enough errors to leave at most 10%
    # behind, but must not exceed the preselected audit error limit.
    qualifying = probability(
        r.pool, r.audit, r.pool_errors, r.pool_errors - rest // 10, r.allowed
    )
    return Result(observed, qualifying * Fraction(rest, n), unsafe, passed)


def choose(version, forecasts):
    """Use only pilot forecasts. The lower-cost route wins a close C4 decision."""
    pick = max(range(3), key=forecasts.__getitem__)
    if version == "C4":
        if pick == 2 and forecasts[1] + 0.012 >= forecasts[2]:
            pick = 1
        if forecasts[0] + 0.006 >= forecasts[pick] or max(forecasts) < 0.012:
            pick = 0
    return ROUTES[pick]


def cases():
    """Require all three routes, both versions and all 120 matched starts."""
    groups = {}
    with SOURCE.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        if next(reader) != list(Receipt.__annotations__):
            raise ValueError("Unexpected receipt schema")
        for version, study, seed, route, forecast, *counts in reader:
            item = Receipt(
                version, study, int(seed), route, float(forecast), *map(int, counts)
            )
            routes = groups.setdefault((version, study, item.seed), {})
            if route in routes:
                raise ValueError(f"Duplicate receipt for {item}")
            routes[route] = item
    keys = [
        (version, study, 870100 + 100 * index + start)
        for version in ("C4", "C3")
        for index, study in enumerate(STUDIES)
        for start in range(10)
    ]
    if groups.keys() != set(keys) or any(
        set(g) != set(ROUTES) for g in groups.values()
    ):
        raise ValueError("Unexpected study, start, version or route")
    for version, study, seed in keys:
        group = groups[version, study, seed]
        selected = choose(version, [group[route].forecast for route in ROUTES])
        outcomes = {route: score(item) for route, item in group.items()}
        yield group[selected], outcomes


def summary():
    studies = {study: [] for study in STUDIES}
    previous = []
    for receipt, outcomes in cases():
        picked = outcomes[receipt.route]
        if receipt.version == "C3":
            previous.append(picked.observed)
        else:
            studies[receipt.study].append((receipt, picked, outcomes))
    per_study = {}
    for study, starts in studies.items():
        per_study[study] = {
            "observed": mean(r.observed for _, r, _ in starts),
            "expected": mean(r.expected for _, r, _ in starts),
            **{
                route: mean(o[route].expected for _, _, o in starts) for route in ROUTES
            },
        }
    overall = {
        k: mean(values[k] for values in per_study.values())
        for k in ("observed", "expected", *ROUTES)
    }
    # Sensitivity of the expected advantage when each study is removed in turn.
    deltas = []
    for excluded in studies:
        others = [values for name, values in per_study.items() if name != excluded]
        fixed = max(mean(v[route] for v in others) for route in ROUTES)
        deltas.append(mean(v["expected"] for v in others) - fixed)
    chosen = [x for starts in studies.values() for x in starts]
    overall.update(
        c3=mean(previous),
        unsafe=sum(r.unsafe for _, r, _ in chosen),
        passed=sum(r.passed for _, r, _ in chosen),
        covered=sum(abs(p.forecast - float(r.expected)) <= 0.18 for p, r, _ in chosen),
        routes=Counter(p.route for p, _, _ in chosen),
        low=min(deltas),
        high=max(deltas),
    )
    return per_study, overall


def main():
    if sha256(SOURCE.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != (
        "4e34dafb7e353fae373d543c61606affc64c76406f0d08c9b422509165d97ec6"
    ):
        raise SystemExit(
            "The archived receipts changed. Check file version and line endings."
        )
    studies, s = summary()
    print("C4 • fixed absolute tolerances • 10 starts per study")
    print(f"{'Study':<20} {'Settings':>8} {'Observed':>10} {'Expected':>10}")
    for name, values in studies.items():
        print(
            f"{name:<20} {STUDIES[name]:>8} {float(values['observed']):>10.2%}"
            f" {float(values['expected']):>10.2%}"
        )
    print(
        f"{'Equal-study mean':<29} {float(s['observed']):>10.2%} {float(s['expected']):>10.2%}"
    )
    print(f"C3 on matched starts, observed: {float(s['c3']):.2%}")
    print(f"C4 accepted: {s['passed']}/120. Unsafe releases: {s['unsafe']}/120.")
    print(f"Forecast coverage: {s['covered']}/120 ({s['covered']/120:.2%})")
    for route in ROUTES:
        print(
            f"Always {route}: {float(s[route]):.2%} expected. Chosen {s['routes'][route]} times."
        )
    best = max(s[r] for r in ROUTES)
    print(
        f"Expected gain vs best fixed route: {float(s['expected'] - best)*100:+.2f} pp"
    )
    print(
        f"Leave-one-study-out range: {float(s['low'])*100:+.2f} to {float(s['high'])*100:+.2f} pp"
    )


if __name__ == "__main__":
    main()
