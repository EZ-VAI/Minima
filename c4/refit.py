"""Refit C4 with the original pilot and audit seeds. Default: the bundled spectrum."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
import tempfile

from learn import pilot
import audit
import laws
import live
import policy

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmark"
ROUTES = ("immediate", "small", "dense")


def fit_one(exe, columns, x, read, seed, task, tolerance, draw_seed):
    """The predictor only receives requested outcomes, through the read callback."""
    measured = {i: read(i) for i in pilot(len(x), seed)}
    state = dict(phase="pilot", tol=tolerance, seed=seed, request=task)
    learner = laws.Learner(exe, columns, x)
    try:
        pool = live.fit4(state, learner, measured)
        if pool is None:
            for i in state["next"]:
                measured[i] = read(i)
            pool = live.fit4(state, learner, measured)
    finally:
        learner.close()

    route = ROUTES[state["plan"]["pick"]]
    terms = state["terms"]
    M, m, e = (terms[k] for k in ("M", "m", "e"))
    frozen = dict(zip(pool["pool"], pool["pred"], strict=True))
    if set(frozen) & measured.keys() or len(frozen) != M or not policy.cert(M, m, e):
        raise RuntimeError("Invalid pool or audit design")

    # Reuse a published draw only to reconstruct the historical experiment.
    checked = audit.audit_subset(pool["pool"], m, draw_seed, state["plan"])
    hits = sum(abs(read(i) - frozen[i]) > tolerance for i in checked)
    kept = set(frozen).difference(checked) if hits <= e else set()
    for i in sorted(set(range(len(x))) - set(measured) - set(checked) - kept):
        read(i)
    return route, frozen, kept, (M, m, e, hits)


def evaluate(exe, meta, path, index, draw_seed, archive):
    task, tol = meta["task"], meta["tol"]
    if not path.is_file():
        raise FileNotFoundError(f"{path} missing. See benchmark/recheck/README.md")
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError(f"Unexpected contents for {task}")
    with path.open(encoding="utf-8", newline="") as data:
        rows = csv.reader(data)
        columns = next(rows)[:-1]
        xy = [tuple(map(float, row)) for row in rows]
    x = [row[:-1] for row in xy]
    y = [row[-1] for row in xy]
    if len(x) != meta["n"] or len(set(x)) != len(x):
        raise ValueError(f"Invalid design in {path}")
    total = matches = 0
    for j in range(10):
        seed = 870100 + 100 * index + j
        visits = set()

        def read(i):
            if i in visits or i not in range(len(y)):
                raise ValueError("Invalid reading")
            visits.add(i)
            return y[i]

        route, predictions, kept, terms = fit_one(
            exe, columns, x, read, seed, task, tol, draw_seed
        )
        if kept != set(range(len(x))) - visits:
            raise RuntimeError("Incomplete billing")
        # Full labels and reference receipts enter only after acquisition has finished.
        errors = {i for i, pred in predictions.items() if abs(pred - y[i]) > tol}
        if 10 * len(errors & kept) <= len(kept):
            total += len(kept)
        ref = archive[task, seed]
        expected = tuple(
            int(ref[k])
            for k in ("pool", "audit", "allowed", "audit_errors", "pool_errors", "paid")
        )
        actual = terms + (len(errors), len(visits))
        if route == ref["route"] and actual == expected:
            matches += 1
        else:
            print(
                f"  {seed} computed {route} {actual}, archived {ref['route']} {expected}"
            )
    return total / (10 * len(x)), matches


def reference():
    """Recover the archived route using the pilot forecasts, separately from refitting."""
    with (BENCH / "receipts.csv").open() as records:
        archive = {}
        for r in csv.DictReader(records):
            if r["version"] == "C4":
                archive.setdefault((r["study"], int(r["seed"])), {})[r["route"]] = r
    selected = {}
    for case, routes in archive.items():
        f = [float(routes[r]["forecast"]) for r in ROUTES]
        pick = max(range(3), key=f.__getitem__)
        if pick == 2 and f[1] + 0.012 >= f[2]:
            pick = 1
        if f[0] + 0.006 >= f[pick] or max(f) < 0.012:
            pick = 0
        selected[case] = routes[ROUTES[pick]]
    return selected


def main():
    panel = json.loads((BENCH / "recheck/panel.json").read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--study", choices=["all"] + [m["task"] for m in panel], default="mcpeak_al"
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=BENCH,
        help="Directory containing recheck/GROUP/holdout/*.csv",
    )
    parser.add_argument(
        "--strict", action="store_true", help="Fail on any receipt mismatch"
    )
    args = parser.parse_args()
    draw_seed = (BENCH / "recheck/audit_seed.txt").read_text().strip()
    receipts = reference()
    savings, matched = [], 0
    print("Study                 Saved    Matched starts")
    with tempfile.TemporaryDirectory() as work:
        exe = laws.build(Path(work) / "fit")
        for i, meta in enumerate(panel):
            task = meta["task"]
            if args.study not in ("all", task):
                continue
            path = args.data_root / meta["group"] / "holdout" / (task + ".csv")
            if task == "mcpeak_al" and not path.exists():
                path = ROOT / "baseline/mcpeak_al.csv"
            rate, count = evaluate(exe, meta, path, i, draw_seed, receipts)
            matched += count
            savings.append(rate)
            print(f"{task:20} {rate:7.2%}       {count}/10", flush=True)
    print(f"Mean qualified savings: {mean(savings):.2%}")
    print(f"Starts matching archived choices and counts: {matched}/{10 * len(savings)}")
    if matched != 10 * len(savings):
        print("Review differences in the fitting environment before comparing.")
        if args.strict:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
