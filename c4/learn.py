"""Paid-prefix representation and counterfactual designs. No task names."""

from pathlib import Path
import os

for k in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ[k] = "1"
ROOT = Path(__file__).resolve().parent
import local, smooth
import numpy as np
from scipy.spatial import cKDTree
import random, math

PILOT = 48
FRACTIONS = (0.30, 0.42, 0.54, 0.66, 0.78, 0.88, 0.95, 1.0)
ACTIONS = ("audit", "fill", "dense")


def batches(n):
    if n < 160:
        raise ValueError("at least 160 candidate conditions required")
    return (
        0,
        min(round(0.10 * (n - PILOT)), 128),
        min(round(0.32 * (n - PILOT)), 1200),
    )


def pilot(n, seed):
    return random.Random(seed).sample(range(n), PILOT)


def loss(r):
    return float(np.mean(r > 1) + 0.25 * np.mean(np.minimum(r, 3.0) ** 2))


def bases(learner):
    # Separable response and candidate cyclic coordinates. All knots use X only.
    Z = learner.Z
    cols = [Z, Z**2, Z**3]
    if Z.shape[1] <= 12:
        for j in range(Z.shape[1]):
            u = np.unique(Z[:, j])
            if 4 <= len(u) <= 36 and np.ptp(np.diff(u)) < 1.0e-6:
                a = 2 * np.pi * Z[:, j] * (len(u) - 1) / len(u)
                for h in range(1, min(4, len(u) // 2 + 1)):
                    cols.extend([np.cos(h * a)[:, None], np.sin(h * a)[:, None]])
    return np.column_stack(cols)


def ridge_fit(learner, obs, tol):
    if learner.Z.shape[1] > 30:
        return None
    ids = np.array(list(obs))
    y = np.array(list(obs.values()))
    U = bases(learner)
    U = U - U[ids].mean(0)
    T = U[ids]
    free = np.setdiff1d(np.arange(len(U)), ids)
    L, s, V = np.linalg.svd(T, full_matrices=False)
    b = L.T @ (y - y.mean())
    best = math.inf
    for reg in (0.001, 0.08, 1.0):
        h = s * s / (s * s + reg)
        err = np.abs(y - y.mean() - L @ (h * b)) / np.maximum(
            1.0 - 1 / len(y) - (L * L) @ h, 1e-9
        )
        r = err / tol
        score = loss(r)
        if score < best:
            best = score
            pred = y.mean() + U[free] @ (V.T @ (b * s / (s * s + reg)))
            lev = np.sum(((U[free] @ V.T) ** 2) / (s * s + reg), axis=1)
            d, nn = cKDTree(learner.Z[ids]).query(learner.Z[free], k=5)
            risk = (
                np.mean(np.minimum(r[nn], 4), axis=1)
                + 0.6 * np.log1p(lev)
                + 0.2 * d[:, 0]
            )
            rank = np.argsort(risk, kind="stable")
            out = dict(
                kind="separable",
                cv_bad=float(np.mean(err > tol)),
                cv_loss=score,
                indices=free[rank].tolist(),
                prediction=pred[rank].tolist(),
            )
    return out


def model(learner, obs, tol, first=None):
    if tol <= 0 or not math.isfinite(tol):
        raise ValueError("require positive tolerance")
    X = learner.X
    candidates = []
    if len(obs) <= 136:
        base = local.factor(learner, obs, tol, learner.propose(obs, tol, "discover"))
    else:
        base = local.nearby(learner, obs, tol, first)
    base.update(kind=base["law"]["kind"], cv_loss=min(base["cv_scores"].values()))
    candidates.append(base)
    curve = smooth.propose(X, obs, tol)
    if curve is not None:
        candidates.append(curve)
    ridge = ridge_fit(learner, obs, tol)
    if ridge is not None:
        candidates.append(ridge)
    if len(obs) <= 136 and len(obs) > PILOT:
        near = local.nearby(learner, obs, tol, first)
        near.update(kind="local", cv_loss=near["cv_scores"]["local"])
        candidates.append(near)
    out = min(
        candidates,
        key=lambda c: c["cv_loss"] + (0.012 if c["kind"] == "separable" else 0),
    )
    assert len(out["indices"]) == len(out["prediction"]) == len(X) - len(obs)
    assert (
        set(out["indices"]) == set(range(len(X))) - set(obs)
        and np.isfinite(out["prediction"]).all()
    )
    # Only a geometry hint to challenge() and local.nearby(). For deployment,
    # use the selected kind and point predictions, not this fallback metric.
    out["law"] = out.get("law", base["law"])
    if first is None:
        y = np.array(list(obs.values()))
        T = learner.Z[list(obs)]
        d, nn = cKDTree(T).query(T, k=5)
        jumps = np.abs(y[:, None] - y[nn[:, 1:]]) / tol
        preds = np.array(
            [np.asarray(c["prediction"])[np.argsort(c["indices"])] for c in candidates]
        )
        spread = preds.std(0) / tol
        obs_scale = np.std(y) / tol
        cv = out["cv_loss"]
        # Analog search sees degradation / scale, candidate agreement, and geometry.
        out["features"] = [
            out["cv_bad"],
            cv,
            math.sqrt(max(cv - out["cv_bad"], 0)),
            float(np.mean(jumps[:, 0] > 0.5)),
            float(np.mean(jumps[:, 0] > 1)),
            float(np.median(jumps[:, 0])),
            float(np.median(jumps)),
            float(np.median(spread)),
            obs_scale,
            len(X),
            X.shape[1],
            float(curve is not None),
            float(curve["cv_loss"] if curve else 4),
            float(base["cv_loss"]),
            float(np.mean(np.asarray(d[:, 1]) < 0.01)),
            float(np.mean(spread > 1)),
            float(np.std(out["prediction"]) / tol),
            float(np.ptp(y) / tol),
        ]
        assert np.isfinite(out["features"]).all()
    return out
