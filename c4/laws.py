"""Discover transferable functions from paid labels. No task names or units."""

from pathlib import Path
import subprocess, math
import numpy as np
from scipy.spatial.distance import cdist
from scipy.linalg import solve_triangular

HERE = Path(__file__).resolve().parent


def build(dest):
    subprocess.run(
        [
            "c++",
            "-O3",
            "-ffp-contract=off",
            "-std=c++17",
            str(HERE / "fit.cpp"),
            "-o",
            str(dest),
        ],
        check=True,
    )
    return str(dest)


def encode(columns, X):
    """Min-max scaled numeric columns. C4 uses no task-specific schema or priors."""
    lo = [min(z) for z in zip(*X)]
    span = [max(z) - a or 1.0 for z, a in zip(zip(*X), lo)]
    raw = [[(v - a) / s for v, a, s in zip(row, lo, span)] for row in X]
    header = f"{len(X)} {len(columns)} 0\n" + " ".join(["0"] * len(columns)) + "\n"
    return header + "".join(" ".join(map(str, x + [0.0])) + "\n" for x in raw)


def equation(law):
    expr = [format(law["intercept"], ".8g")]
    for (op, i, j, p), b in law["terms"]:
        a, c = f"z{i}", f"z{j}"
        t = [
            a,
            f"({a}*{c})",
            f"(({a}+0.08)/({a}+{c}+0.16))",
            f"log(0.1+{a})",
            f"((1-{a})*(1-{c}))",
        ][op]
        expr.append(f"{b:+.8g}*{t}" + (f"^{p}" if p > 1 else ""))
    return " ".join(expr)


def term(Z, t):
    op, i, j, p = t
    u = Z[:, i]
    v = Z[:, j]
    z = (
        u
        if op == 0
        else (
            u * v
            if op == 1
            else (
                (u + 0.08) / (u + v + 0.16)
                if op == 2
                else np.log(0.1 + u) if op == 3 else (1.0 - u) * (1.0 - v)
            )
        )
    )
    return z**p


def kernel(X, T, w):
    r = cdist(X * np.sqrt(w), T * np.sqrt(w))
    return 1 + (1 + r + r * r / 3) * np.exp(-r)


def predict(law, X):
    """Replay the equation without the learner or the response table."""
    Z = (np.asarray(X, dtype=float) - law["min"]) / law["span"]
    kind = law["kind"]
    if kind == "polynomial":
        return law["intercept"] + sum(
            (b * term(Z, t) for t, b in law["terms"]), np.zeros(len(Z))
        )
    if kind == "projection":
        return np.interp(term(Z, law["axis"]), law["knots"], law["values"])
    if kind == "kernel":
        K = kernel(Z, np.array(law["centers"]), np.asarray(law["metric"]))
        return law["intercept"] + K @ np.array(law["coef"])
    raise ValueError(kind)


class Learner:
    def __init__(self, exe, columns, X):
        self.X = np.asarray(X, dtype=float)
        lo = self.X.min(axis=0)
        span = self.X.max(axis=0) - lo
        span[span == 0] = 1.0
        self.Z = (self.X - lo) / span
        if any(c.startswith("cat_") for c in columns):
            raise ValueError("use explicit one-hot indicators in the compression study")
        self.meta = dict(columns=columns, min=lo.tolist(), span=span.tolist())
        self.child = subprocess.Popen(
            [exe], text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        )
        self.child.stdin.write(encode(columns, X))

    def close(self):
        self.child.stdin.close()
        self.child.stdout.close()
        if self.child.wait():
            raise RuntimeError("engine error")

    def fit(self, ids, y, idx=None):
        n = len(ids)
        self.child.stdin.write(
            str(n) + "\n" + "".join(f"{i} {v:.17g}\n" for i, v in zip(ids, y))
        )
        self.child.stdin.flush()
        raw, center, scale, nug = self.child.stdout.readline().split()
        w = np.fromstring(self.child.stdout.readline(), sep=" ")
        a = np.fromstring(self.child.stdout.readline(), sep=" ")
        axes = (
            []
            if raw == "-"
            else [tuple(map(int, v.split("."))) for v in raw.split(",")]
        )
        Z = self.Z[ids]
        A = self.X if idx is None else self.X[idx]
        law = dict(
            **self.meta,
            kind="kernel",
            intercept=float(center),
            centers=Z.tolist(),
            coef=(float(scale) * a).tolist(),
            metric=w.tolist(),
        )
        out = {"kernel": (law, predict(law, A))}
        if not axes:
            axes = [(0, 0, 0)]
        # Sparse nested polynomial reconstruction of the discovered directions.
        best = (math.inf, None)
        for k in range(1, len(axes) + 1):
            terms = []
            cols = [np.ones(n)]
            for p in range(1, 6):
                if 3 * (k * p + 1) > n:
                    break
                for axis in axes[:k]:
                    t = (*axis, p)
                    terms.append(t)
                    cols.append(term(Z, t))
                D = np.column_stack(cols)
                beta, _, rank, _ = np.linalg.lstsq(D, y, rcond=1e-7)
                cost = n * math.log(
                    max(
                        np.mean((y - D @ beta) ** 2), max(1.0e-280, np.var(y) * 1.0e-13)
                    )
                ) + rank * math.log(n)
                if cost < best[0]:
                    best = cost, dict(
                        **self.meta,
                        kind="polynomial",
                        intercept=float(beta[0]),
                        terms=list(zip(terms, beta[1:].tolist())),
                    )
        poly = best[1]
        poly["display"] = equation(poly)
        out["polynomial"] = (poly, predict(poly, A))
        # Collapse equivalent values on the strongest axis, then interpolate.
        axis = (*axes[0], 1)
        z, inv = np.unique(term(Z, axis), return_inverse=True)
        inv = inv.ravel()
        values = np.bincount(inv, weights=y) / np.bincount(inv)
        projected = dict(
            **self.meta,
            kind="projection",
            axis=axis,
            knots=z.tolist(),
            values=values.tolist(),
        )
        out["projection"] = (projected, predict(projected, A))
        return out, float(nug)

    def propose(self, observed, tol, mode):
        ids = np.array(list(observed))
        y = np.array(list(observed.values()), float)
        idx = np.array([i for i in range(len(self.Z)) if i not in observed])
        n = len(y)
        allfit, nug = self.fit(ids, y, idx)
        cv = {key: np.zeros(n) for key in allfit}
        # Cross-fit both variable discovery and coefficients. Nothing in the
        # independent audit enters model or pool selection.
        for fold in range(4):
            test = np.arange(n) % 4 == fold
            fits, _ = self.fit(ids[~test], y[~test], ids[test])
            for name, (_, mu) in fits.items():
                cv[name][test] = np.abs(y[test] - mu)

        # Prefer compact expressions on comparable predictive loss.
        def value(name):
            r = cv[name] / max(tol, 1.0e-100)
            return float(
                np.mean(r > 1)
                + 0.25 * np.mean(np.minimum(r, 3) ** 2)
                + {"kernel": 0.024, "polynomial": 0.0, "projection": 0.012}[name]
            )

        scores = {key: value(key) for key in cv}
        name = min(scores, key=scores.get) if mode == "discover" else mode
        law, mu = allfit[name]
        if not np.isfinite(mu).all():
            raise ArithmeticError("nonfinite output")
        errors = cv[name]
        bad = float(np.mean(errors > tol))
        T = self.Z[ids]
        U = self.Z[idx]
        metric = np.array(allfit["kernel"][0]["metric"])
        K = kernel(T, T, metric) + np.eye(n) * nug
        v = solve_triangular(
            np.linalg.cholesky(K), kernel(T, U, metric), lower=True, check_finite=False
        )
        sd = np.sqrt(np.maximum(2 - np.sum(v * v, axis=0), 0))

        # Bench-01 style guard in original coordinates and model coordinates.
        def local(D):
            near = np.argpartition(D, 2, axis=1)[:, :3]
            return np.mean(np.minimum(errors[near] / max(tol, 1.0e-100), 4), axis=1)

        raw = cdist(U, T)
        orig = local(raw)
        if name == "projection":
            mapped = np.abs(
                term(U, law["axis"])[:, None] - term(T, law["axis"])[None, :]
            )
        else:
            mapped = cdist(U * np.sqrt(metric), T * np.sqrt(metric))
        other = local(mapped)
        diff = np.abs(mu - allfit["kernel"][1]) / max(tol, 1.0e-100)
        risk = (
            0.35 * orig
            + 0.5 * other
            + 0.18 * np.minimum(diff, 4)
            + 0.42 * sd / max(np.median(sd), 1.0e-8)
        )
        if name == "projection":
            risk += 0.4 * np.minimum(
                4, mapped.min(axis=1) / max(1.0e-9, np.median(mapped.min(axis=1)))
            )
        order = np.argsort(risk, kind="stable")
        return dict(
            indices=idx[order].tolist(),
            prediction=mu[order].tolist(),
            law=law,
            cv_bad=bad,
            cv_scores=scores,
        )
