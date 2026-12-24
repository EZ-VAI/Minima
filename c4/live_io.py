"""Input validation and canonical session record encoding."""

import hashlib
import json
import math


def dump(v):
    return json.dumps(v, separators=(",", ":"), sort_keys=True, allow_nan=False)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


def number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("expected a finite number")
    return float(x)


def request(path):
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict) or set(obj) != {"columns", "candidates", "tolerance"}:
        raise ValueError("supply only columns, candidates, tolerance")
    cols = obj["columns"]
    if (
        not isinstance(cols, list)
        or not cols
        or not all(
            isinstance(c, str)
            and c.strip()
            and not c.startswith("cat_")
            and c.strip().lower() not in {"y", "index", "source", "value"}
            for c in cols
        )
    ):
        raise ValueError("need numeric feature names without index, y, value or source")
    if len(set(cols)) != len(cols):
        raise ValueError("duplicate column")
    rows = obj["candidates"]
    if (
        not isinstance(rows, list)
        or len(rows) < 48
        or any(not isinstance(r, list) or len(r) != len(cols) for r in rows)
    ):
        raise ValueError("need at least 48 complete candidate rows")
    X = [tuple(map(number, row)) for row in rows]
    if len(set(X)) != len(X):
        raise ValueError("duplicate condition")
    tol = number(obj["tolerance"])
    if tol < 0:
        raise ValueError("negative tolerance")
    return cols, X, tol, digest(obj)
