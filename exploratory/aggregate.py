"""Check the post-event summary. Inputs are expected counts, not raw observations."""

import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import mean


def summarize(path):
    data = defaultdict(lambda: defaultdict(dict))
    sizes = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            panel, study, seed = row["panel"], row["study"], int(row["seed"])
            n = int(row["conditions"])
            expected = Decimal(row["expected_qualified_skips"])
            if n < 48 or not 0 <= expected <= n - 48:
                raise ValueError(f"Invalid counts for {study} {seed}")
            if sizes.setdefault(study, n) != n or seed in data[panel][study]:
                raise ValueError(f"Inconsistent size or duplicate start for {study}")
            data[panel][study][seed] = expected / n
    if set(data) != {"C3", "C4"} or len(sizes) != 24:
        raise ValueError("Expected two distinct panels with 24 studies in total")
    summaries = {}
    for panel, studies in data.items():
        if len(studies) != 12 or any(len(s) != 10 for s in studies.values()):
            raise ValueError(f"Expected 12 studies and 10 starts per study in {panel}")
        summaries[panel] = {k: mean(s.values()) for k, s in studies.items()}
    return summaries


def main():
    results = summarize(Path(__file__).with_name("starts.csv"))
    print("Post-hoc expected qualified skips / all conditions")
    for panel, studies in results.items():
        for study, value in studies.items():
            print(f"{panel}  {study:22}  {value:8.4%}")
        print(f"{panel} panel mean: {mean(studies.values()):.4%}")
    pooled = mean(x for p in results.values() for x in p.values())
    print(f"All 24 studies: {pooled:.4%} (exploratory, no new holdout)")
    if abs(pooled - Decimal("0.296227354687")) > Decimal("1e-11"):
        raise ValueError("The published pooled result has changed")


if __name__ == "__main__":
    main()
