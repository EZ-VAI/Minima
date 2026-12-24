"""Paid-only covariance selection with outer cross-fitting.

Candidates include a calendar model (year/month grid), damped oscillations
(including an 11-unit cycle), regularized second-order interactions, a
log-coordinate kernel and two spatial scales. These are installed priors.
No hidden labels, task names, or external histories are used. Internal
leave-one-out errors choose the law, four *outer* folds assess that choice.
Only an independent downstream audit can authorize omission.
"""

import numpy as np
from scipy.linalg import cho_factor, cho_solve, solve_triangular
from scipy.spatial.distance import cdist


def _models(X):
    d = X.shape[1]
    z = (X - X.mean(0)) / np.maximum(X.std(0), 1.0e-10)
    bases = [
        ("order2", z, "poly", 0.1),
        ("rough", z, "matern", 0.03),
        ("smooth", z, "gauss", 0.005),
        ("linear", z, "linear", 0.05),
    ]
    if d > 1:
        x = X - X.min(0)
        l = np.log(0.015 + x / np.maximum(np.ptp(x, axis=0), 1.0e-10))
        l = (l - l.mean(0)) / np.maximum(l.std(0), 1.0e-10)
        bases.append(("log", l, "matern", 0.02))
    if d == 2 and np.all(X == np.round(X)):
        for j in range(2):
            if np.array_equal(np.unique(X[:, j]), np.arange(1, 13)):
                t = X[:, 1 - j] + (X[:, j] - 1) / 12
                a = np.column_stack((t, (t - t.mean()) / max(t.std(), 1.0e-8)))
                bases += [
                    ("calendar", a, "annual", 0.018),
                    ("cycles", a, "annual", 0.065),
                ]
    if d == 1 and np.all(X == np.round(X)):
        u = np.unique(X)
        if len(u) > 1 and np.median(np.diff(u)) == 1:
            for period in (7, 11, 12, 24):
                bases.append(("osc%d" % period, X, period, 0.08))
    return bases


def _kernel(spec, a, b):
    _, _, kind, _ = spec
    d = a.shape[1]
    if kind == "poly":
        return (1 + a @ b.T / d) ** 2
    if kind == "linear":
        return a @ b.T
    if kind == "matern":
        r = cdist(a, b) * 2 / np.sqrt(d)
        return (1 + r) * np.exp(-r)
    if kind == "gauss":
        return np.exp(-0.5 * cdist(a, b, "sqeuclidean") / d)
    delta = a[:, 0, None] - b[None, :, 0]
    if kind == "annual":
        # A slow trend, local year-scale drift and three seasonal harmonics.
        g = a[:, 1, None] * b[None, :, 1]
        r = np.abs(delta) * 1.1
        w = 2 * np.pi * delta
        return (
            75 * g
            + 4 * g * g
            + 0.21 * (1 + r) * np.exp(-r)
            + np.cos(w)
            + 0.19 * np.cos(2 * w)
            + 0.025 * np.cos(3 * w)
        )
    phase = 2 * np.pi * delta / kind
    return (0.74 * np.cos(phase) + 0.14 + 0.12 * np.cos(2 * phase)) * np.exp(
        -0.5 * (delta / kind) ** 2
    )


def _fit(K, y, eye):
    # Integrate out the common intercept. Leave-one-out residuals are
    # (P y)_i/P_ii for the precision P projected off constants.
    factor = cho_factor(K, lower=True, check_finite=False)
    A = cho_solve(factor, eye, check_finite=False)
    w = A.sum(1)
    total = w.sum()
    center = w @ y / total
    coef = A @ (y - center)
    return center, coef, coef / (A.diagonal() - w * w / total), factor, w, total


def _loss(residual, tol):
    z = np.minimum(np.abs(residual) / max(tol, 1.0e-100), 3.0)
    return float((np.abs(residual) > tol).mean() + 0.25 * (z * z).mean())


def propose(X, obs, tol):
    X = np.asarray(X, dtype=float)
    if len(obs) < 12 or len(obs) >= len(X):
        return None
    train = np.array(list(obs))
    free = np.setdiff1d(np.arange(len(X)), train)
    # Cap cubic work. Randomize independently of values to mix discovery
    # and supplementary designs in the outer folds.
    train = np.random.default_rng(6021).permutation(train)[:196]
    y = np.array([obs[i] for i in train], float)
    eye = np.eye(len(y))
    specs = _models(X)
    kernels = [_kernel(s, s[1][train], s[1][train]) + s[-1] * eye for s in specs]

    def best(ids):
        ident = np.eye(len(ids))
        costs = []
        fits = []
        for K in kernels:
            fit = _fit(K[np.ix_(ids, ids)], y[ids], ident)
            costs.append(_loss(fit[2], tol))
            fits.append(fit)
        i = int(np.argmin(costs))
        return i, fits[i]

    ids = np.arange(len(train))
    err = np.empty(len(ids))
    for f in range(4):
        keep, test = ids[ids % 4 != f], ids[ids % 4 == f]
        i, (b, c, *_) = best(keep)
        err[test] = np.abs(kernels[i][np.ix_(test, keep)] @ c + b - y[test])
    i, (center, coef, _, factor, w, total) = best(ids)
    spec = specs[i]
    Z = spec[1]
    K = _kernel(spec, Z[free], Z[train])
    mu = center + K @ coef
    # Conditional variance and local outer-fold errors guide the ordering.
    if spec[2] in ("poly", "linear", "annual"):
        diag = np.concatenate(
            [
                np.diag(_kernel(spec, Z[g], Z[g]))
                for g in np.array_split(free, (len(free) + 127) // 128)
            ]
        )
    else:
        diag = np.ones(len(free))
    v = solve_triangular(factor[0], K.T, lower=True, check_finite=False)
    sd = np.sqrt(np.maximum(0, diag - (v * v).sum(0) + (1 - K @ w) ** 2 / total))
    dist = np.maximum(
        0, diag[:, None] + (np.diag(kernels[i]) - spec[-1])[None, :] - 2 * K
    )
    nn = np.argpartition(dist, 4, axis=1)[:, :5]
    local = np.minimum(err[nn] / max(tol, 1.0e-100), 3.0).mean(1)
    risk = 0.65 * local + 0.5 * np.minimum(sd / max(np.median(sd), 1.0e-9), 4.0)
    order = np.argsort(risk, kind="stable")
    return dict(
        indices=free[order].tolist(),
        prediction=mu[order].tolist(),
        cv_bad=float((err > tol).mean()),
        cv_loss=_loss(err, tol),
        kind="expanded_" + spec[0],
        risk=risk[order].tolist(),
    )
