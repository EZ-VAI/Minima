"""Run a live C4 session on a synthetic sensor and inspect the completed table."""

import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

DRIVER = Path(__file__).resolve().with_name("live.py")


def run(root, fault=False, driver=DRIVER):
    """The separate driver sees the design, then only the requested responses."""
    root.mkdir(exist_ok=True, parents=True)
    session = root / "session"
    design = root / "design.json"
    reply = root / "readings.csv"
    if session.exists() or design.exists() or reply.exists():
        raise FileExistsError("Choose a fresh demo folder")
    design.write_text(
        json.dumps(
            {
                "columns": ["x"],
                "candidates": [[i / 419] for i in range(420)],
                "tolerance": 0.1,
            }
        )
    )

    def command(action, *args):
        return json.loads(
            subprocess.check_output(
                [sys.executable, "-B", str(driver), action, str(session), *args],
                text=True,
            )
        )

    r = command("init", str(design), "--seed", "6")
    while r["phase"] != "done":
        phase = r["phase"]
        if phase == "locked":
            t = r["audit_terms"]
            print(
                f"Locked     {t['M']} predictions, audit {t['m']}, allow {t['e']} misses",
                flush=True,
            )
            r = command("draw", "--expect", r["hash"])
            continue
        print(f"{phase.title():<11}{r['requested']} measurements", flush=True)
        with (
            (Path(r["snapshot"]) / "next.csv").open(newline="") as inp,
            reply.open("w", newline="") as out,
        ):
            reader, writer = csv.reader(inp), csv.writer(out)
            writer.writerow(next(reader))
            for i, x, _ in reader:
                y = float(x) ** 2
                if fault and phase == "audit":
                    y += 10  # Deliberate fault injection to exercise fallback.
                writer.writerow([i, x, y])
        r = command("submit", str(reply), "--expect", r["hash"])

    with (Path(r["snapshot"]) / "completed.csv").open(newline="") as inp:
        rows = list(csv.DictReader(inp))
    predicted = [row for row in rows if row["source"] == "predicted"]
    missed = sum(
        abs(float(row["value"]) - float(row["x"]) ** 2) > r["tolerance"]
        for row in predicted
    )
    outcome = "passed" if r["passed"] else "failed"
    print(
        f"Audit {outcome}. {r['paid']} measured, {len(predicted)} predicted, {missed} predictions outside tolerance."
    )
    return r, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fault",
        action="store_true",
        help="inject bad audit values to exercise fallback",
    )
    parser.add_argument("--keep", type=Path, help="keep the demo files in a new folder")
    args = parser.parse_args()
    if args.keep:
        result, _ = run(args.keep, args.fault)
        print(f"Results in {result['snapshot']}")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp), args.fault)
