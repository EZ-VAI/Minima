"""Offline release checks. Add --full for C4 integration tests and the optical refit."""

import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def run(*args):
    print("\n$ python", *args, flush=True)
    subprocess.run([sys.executable, "-B", *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    run("benchmark/reproduce.py")
    run("-m", "unittest", "discover", "-s", "benchmark", "-v")
    run("-m", "unittest", "discover", "-s", "tests", "-v")
    run("examples/frontier.py")
    run("baseline/interpolate.py")
    run("exploratory/aggregate.py")
    if args.full:
        run("c4/test_c4.py", "-v")
        run("c4/refit.py", "--strict")
    print("\nAll requested checks passed.")


if __name__ == "__main__":
    main()
