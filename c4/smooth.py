"""Candidate laws for repeated one-dimensional sweeps.

No table names, response summaries or unpurchased labels are inputs. Axis,
groups and the fill design depend on coordinates alone. Four-fold predictive
loss selects the pooling level and interpolation rule. Loss and local risk
are screening scores only. A separate randomized audit must certify release.
"""

import numpy as np

_RULES = ("line", "hermite", "mean5", "nearest")


def _grid(X):
    """Find a long coordinate varying repeatedly within identical slices."""
    n, d = X.shape
    if n < 24 or not d or d > 18:
        return None
    counts = [len(np.unique(x)) for x in X.T]
    j = int(np.argmax(counts))
    if counts[j] < 12:
        return None
    axes = [a for a in range(d) if a != j and counts[a] > 1]
    if axes:
        _, group, sizes = np.unique(
            X[:, axes], axis=0, return_inverse=True, return_counts=True
        )
        group = group.reshape(-1)
        if len(sizes) > 96 or sizes[sizes >= 8].sum() < 0.85 * n:
            return None
    else:
        group = np.zeros(n, dtype=int)
    x = X[:, j].copy()
    # Use log for geometric spacing only, identified from known inputs.
    u = np.unique(x)
    log = bool(
        u[0] > 0
        and u[-1] / u[0] > 4
        and np.std(np.diff(np.log(u))) / np.ptp(np.log(u))
        < 0.7 * np.std(np.diff(u)) / np.ptp(u)
    )
    if log:
        x = np.log(x)
    x = (x - np.min(x)) / np.ptp(x)
    return x, j, group, axes, log


def anchors(X, observed, k):
    """Greedy endpoints / largest unsampled gaps, in each actual slice."""
    X = np.asarray(X, float)
    grid = _grid(X)
    if grid is None:
        return None
    x, _, group, _, _ = grid
    used = np.zeros(len(X), bool)
    used[list(observed)] = True
    if not 0 <= k <= (~used).sum():
        raise ValueError("fill count outside remaining pool")
    # Offset slices to prevent an observation in another slice hiding a gap.
    z = x + 4 * group
    dist = np.full(len(x), 3.0)
    if used.any():
        known = np.r_[-10.0, np.sort(z[used]), z.max() + 10.0]
        p = np.searchsorted(known, z)
        dist = np.minimum(dist, np.minimum(z - known[p - 1], known[p] - z))
    dist[used] = -1
    out = []
    for _ in range(k):
        i = int(np.argmax(dist))
        out.append(i)
        dist = np.minimum(dist, np.abs(z - z[i]))
        dist[i] = -1
    return out


def _line(t, y, v):
    """Predict one slice and record gap, roughness and support weights."""
    u, inv, count = np.unique(t, return_inverse=True, return_counts=True)
    a = np.bincount(inv.reshape(-1), weights=y) / count
    if len(a) == 1:
        return np.full((4, len(v)), a[0]), np.full(len(v), 2.0), np.zeros(len(v))
    right = np.searchsorted(u, v).clip(1, len(a) - 1)
    left = right - 1
    width = u[right] - u[left]
    f = np.clip((v - u[left]) / width, 0.0, 1.0)
    nearest = np.where(f < 0.5, left, right)
    # Linear interpolation and a monotone cubic with limited derivatives.
    lin = a[left] * (1 - f) + a[right] * f
    du = np.diff(u)
    sec = np.diff(a) / du
    slopes = np.zeros(len(u))
    slopes[0], slopes[-1] = sec[0], sec[-1]
    good = np.flatnonzero(sec[1:] * sec[:-1] > 0)
    p = du[good + 1] + 2 * du[good]
    q = du[good] + 2 * du[good + 1]
    slopes[good + 1] = (p + q) / (q / sec[good] + p / sec[good + 1])
    cubic = lin + width * f * (1 - f) * (
        (1 - f) * (slopes[left] - sec[left]) - f * (slopes[right] - sec[left])
    )
    # A short symmetric window helps when individual readings are noisy.
    lo = np.maximum(0, nearest - 2)
    hi = np.minimum(len(a), nearest + 3)
    total = np.r_[0.0, np.cumsum(a)]
    mean = (total[hi] - total[lo]) / (hi - lo)
    outside = (v < u[0]) | (v > u[-1])
    gap = np.abs(v - u[nearest]) / max(np.median(du), 1.0e-12) + outside
    spread = np.abs(lin - a[nearest]) + np.abs(cubic - lin) + 0.25 * np.abs(lin - mean)
    return np.stack([lin, cubic, mean, a[nearest]]), gap, spread


def _predict(x, group, train, y, test):
    if group.max() == 0:
        return _line(x[train], y, x[test])
    mu = np.empty((4, len(test)))
    gap, spread = np.empty(len(test)), np.empty(len(test))
    for g in np.unique(group[test]):
        mask = group[test] == g
        keep = group[train] == g
        if keep.sum() < 2:
            mu[:, mask], _, spread[mask] = _line(x[train], y, x[test[mask]])
            gap[mask] = 3.0
        else:
            mu[:, mask], gap[mask], spread[mask] = _line(
                x[train[keep]], y[keep], x[test[mask]]
            )
    return mu, gap, spread


def propose(X, observed, tol):
    X = np.asarray(X, float)
    grid = _grid(X)
    if grid is None or not 12 <= len(observed) < len(X):
        return None
    x, j, group, axes, log = grid
    train = np.array(list(observed))
    y = np.array(list(observed.values()), float)
    free = np.setdiff1d(np.arange(len(X)), train)
    # Compare separate slices with pooling across all or some coordinates.
    partitions = [(axes, group)]
    if group.max():
        partitions.append(([], np.zeros(len(x), dtype=int)))
    if 1 < len(axes) <= 5:
        for a in axes:
            _, g = np.unique(X[:, a], return_inverse=True)
            if g.max() < group.max():
                partitions.append(([a], g.reshape(-1)))
    best = float("inf")
    scale = max(float(tol), 1.0e-100)
    for cols, labels in partitions:
        cv = np.empty((len(_RULES), len(train)))
        for fold in range(4):
            test = np.arange(len(train)) % 4 == fold
            cv[:, test] = _predict(x, labels, train[~test], y[~test], train[test])[0]
        errors = np.abs(cv - y)
        bad = (errors > tol).mean(axis=1)
        losses = bad + 0.25 * np.mean(np.minimum(errors / scale, 3.0) ** 2, axis=1)
        i = int(np.argmin(losses))
        if losses[i] < best:
            best = float(losses[i])
            winner = cols, labels, i, errors[i], float(bad[i])
    cols, labels, i, errors, miss = winner
    mu, gap, spread = _predict(x, labels, train, y, free)
    # Leave-fold residuals on neighboring paid sites distinguish a local
    # resonance from a smooth baseline. Never interpret this score as a bound.
    from scipy.spatial import cKDTree

    z = x + 4 * labels
    dist, nn = cKDTree(z[train, None]).query(z[free, None], k=5)
    weights = (dist < 1.5) / (dist + 1.0e-4) ** 0.6
    local = np.minimum(errors[nn] / scale, 3.0)
    est = np.sum(weights * local, axis=1) / np.maximum(weights.sum(axis=1), 1.0e-12)
    risk = (
        0.7 * est + 0.38 * np.minimum(spread / scale, 4.0) + 0.32 * np.minimum(gap, 4.0)
    )
    order = np.argsort(risk, kind="stable")
    return dict(
        indices=free[order].tolist(),
        prediction=mu[i, order].tolist(),
        cv_bad=miss,
        cv_loss=best,
        kind="sweep_" + _RULES[i],
        axis=j,
        groups=int(labels.max()) + 1,
        curve=cols,
        log=log,
        risk=risk[order].tolist(),
    )
