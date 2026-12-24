"""C4. Spend likely completion reads early, choosing high-leverage settings."""

import math
import numpy as np
from scipy.spatial import cKDTree
import smooth
from learn import model, batches
from scipy.spatial.distance import cdist
import expanded


def fit(learner, obs, tol, first=None):
    baseline = model(learner, obs, tol, first)
    aux = expanded.propose(learner.X, obs, tol)
    chosen = aux if aux["cv_loss"] + 0.008 < baseline["cv_loss"] else baseline
    other = baseline if chosen is aux else aux
    n = len(learner.X)
    ids = np.array(chosen["indices"])
    mu = np.array(chosen["prediction"])
    compare = np.empty(n)
    compare[other["indices"]] = other["prediction"]
    dis = np.minimum(abs(mu - compare[ids]) / tol, 4)
    close = other["cv_loss"] < 1.75 * chosen["cv_loss"] + 0.04
    rank = np.arange(len(ids)) / len(ids)
    if close:
        idx = np.argsort(rank + 0.22 * dis, kind="stable")
        ids, mu, dis = ids[idx], mu[idx], dis[idx]
    training = np.array(list(obs))
    X = learner.Z
    y = np.array(list(obs.values()))
    d, nn = cKDTree(X[training]).query(X[ids], k=4)
    cv = chosen["cv_loss"]
    variation = np.std(y[nn], axis=1) / tol
    span = np.std(y) / tol
    risk = rank + 0.16 * dis
    result = dict(
        kind=chosen["kind"],
        law=baseline["law"],
        indices=ids.tolist(),
        prediction=mu.tolist(),
        cv_bad=chosen["cv_bad"],
        cv_loss=cv,
        features=[
            chosen["cv_bad"],
            cv,
            math.sqrt(max(0, cv - chosen["cv_bad"])),
            math.log1p(span),
            n,
            X.shape[1],
            float(smooth._grid(learner.X) is not None),
            len(obs),
            float(np.median(variation)),
            float(np.mean(variation > 1)),
            float(np.median(dis)),
            float(np.mean(dis > 1)),
            float(np.mean(dis[: len(dis) // 3] > 0.5)),
            float(np.median(d[:, 0])),
            float(np.mean(d[:, 0] < 0.01)),
            float(np.std(mu) / tol),
            float(np.mean(d[:, 0] / np.maximum(d[:, 3], 1.0e-9))),
            aux["cv_loss"],
            baseline["cv_loss"],
        ],
        risk=risk,
    )
    return result


def challenge(learner, obs, first):
    # Conditional precision update in the input metric, with a premium on
    # settings likely to cost a completion measurement anyway.
    n = len(learner.X)
    size = batches(n)[-1]
    grid = smooth._grid(learner.X)
    if grid:
        x, _, g, _, _ = grid
        z = (x + 4 * g)[:, None]
    else:
        w = np.array(first["law"].get("metric", np.ones(learner.Z.shape[1])))
        z = learner.Z * np.sqrt(w / np.maximum(w.mean(), 1e-9) + 0.15)
    dist = cKDTree(z[list(obs)]).query(z, k=1)[0] ** 2
    weight = np.ones(n)
    weight[first["indices"]] = (1.0 + 2.2 * first["risk"] ** 2) ** 2
    dist[list(obs)] = -1
    out = []
    for i in range(size):
        j = int(np.argmax(dist * weight))
        out.append(j)
        dist = np.minimum(dist, cdist(z, z[j : j + 1], metric="sqeuclidean").ravel())
        dist[j] = -1
    return out
