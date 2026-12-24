"""Learn combinations of physical coordinates, then guard local interpolation."""

import numpy as np
from scipy.spatial import cKDTree
import laws


def inputs(X, center, span, positive):
    # Log coordinates are dimensionless ratios. Others are deviations.
    Z = (np.asarray(X) - center) / span
    for i in positive:
        Z[:, i] = np.log(np.asarray(X)[:, i] / center[i]) / span[i]
    return Z


def expression(meta, Z, y, log_target):
    # Exact affine or power-response representation with ridge shrinkage.
    c = np.mean(Z, axis=0)
    v = np.log(y) if log_target else y
    beta = np.linalg.solve(
        (Z - c).T @ (Z - c) + np.eye(Z.shape[1]) * 0.02, (Z - c).T @ (v - np.mean(v))
    )
    return dict(
        kind="power" if log_target else "affine",
        **meta,
        intercept=float(np.mean(v) - c @ beta),
        coefficients=beta.tolist(),
    )


def evaluate(law, X):
    if law["kind"] in ("power", "affine"):
        Z = inputs(X, law["center"], law["scale"], law["positive"])
        z = Z @ law["coefficients"] + law["intercept"]
        return np.exp(np.clip(z, -300, 300)) if law["kind"] == "power" else z
    if law["kind"] == "local":
        Z = (np.asarray(X) - law["min"]) / law["span"] * law["weight"]
        T = np.asarray(law["centers"])
        dist, nn = cKDTree(T).query(Z, k=law["k"])
        return interpolate(dist, nn, np.asarray(law["values"]))[law["rule"]]
    return laws.predict(law, X)


def factor(learner, obs, tol, base):
    X = learner.X
    ids = np.array(list(obs))
    labels = np.array(list(obs.values()))
    free = np.array(base["indices"])
    center = np.mean(X[ids], axis=0)
    positive = np.flatnonzero(X.min(axis=0) > 0).tolist()
    S = inputs(X, center, np.ones_like(center), positive)
    span = S[ids].std(axis=0)
    span[span < 1e-9] = 1
    S = S / span
    meta = dict(
        columns=learner.meta["columns"],
        center=center.tolist(),
        scale=span.tolist(),
        positive=positive,
    )
    for power in [False, True] if np.all(labels > 0) else [False]:
        err = np.zeros(len(ids))
        for fold in range(4):
            check = np.arange(len(ids)) % 4 == fold
            law = expression(meta, S[ids[~check]], labels[~check], power)
            err[check] = np.abs(evaluate(law, X[ids[check]]) - labels[check])
        score = float(
            np.mean(err > tol)
            + 0.25 * np.mean(np.minimum(err / max(1.0e-100, tol), 3) ** 2)
        )
        if score < min(base["cv_scores"].values()):
            law = expression(meta, S[ids], labels, power)
            dist, nn = cKDTree(S[ids]).query(S[free], k=4)
            risk = np.mean(np.minimum(err[nn] / max(tol, 1e-100), 4), axis=1)
            risk += 0.25 * dist[:, 0] / max(1e-8, np.median(dist[:, 0]))
            perm = np.argsort(risk, kind="stable")
            base.update(
                law=law,
                indices=free[perm].tolist(),
                cv_bad=float(np.mean(err > tol)),
                prediction=evaluate(law, X[free[perm]]).tolist(),
            )
        base["cv_scores"]["power" if power else "affine"] = score
    return base


def interpolate(dist, nn, y):
    v = y[nn]

    def blend(k, p):
        w = (dist[:, :k] + 1e-10) ** (-p)
        return (v[:, :k] * w).sum(axis=1) / w.sum(axis=1)

    return dict(
        closest=v[:, 0],
        near=blend(4, 2),
        smooth=blend(12, 1),
        median=np.median(v[:, :5], axis=1),
    )


def nearby(learner, obs, tol, first):
    """Fit a metric and local rule using leave-one-out on paid sites only."""
    ids = np.array(list(obs))
    y = np.array(list(obs.values()))
    free = np.array([j for j in range(len(learner.X)) if j not in obs])
    weight = (
        np.sqrt(first["law"]["metric"])
        if first["law"]["kind"] == "kernel"
        else np.ones(learner.Z.shape[1])
    )
    candidates = [np.ones_like(weight), weight]
    # Re-estimate sensitivity from a bounded prefix, avoiding a dense O(N^3) fit.
    prefix = min(110, len(y))
    fitted, _ = learner.fit(ids[:prefix], y[:prefix], ids[:1])
    candidates.append(np.sqrt(fitted["kernel"][0]["metric"]))
    best = 1.0e100
    for w in candidates:
        T = learner.Z[ids] * w
        dist, nn = cKDTree(T).query(T, k=13)
        for rule, mu in interpolate(dist[:, 1:], nn[:, 1:], y).items():
            err = np.abs(mu - y)
            score = float(
                np.mean(err > tol)
                + 0.25 * np.mean(np.minimum(err / max(tol, 1.0e-100), 3) ** 2)
            )
            if score < best:
                best = score
                law = dict(
                    **learner.meta,
                    kind="local",
                    k=12,
                    weight=w.tolist(),
                    centers=T.tolist(),
                    values=y.tolist(),
                    rule=rule,
                )
                errors = err
    dist, nn = cKDTree(law["centers"]).query(learner.Z[free] * law["weight"], k=12)
    preds = interpolate(dist, nn, y)
    pred = preds[law["rule"]]
    d = dist[:, 0] / np.maximum(dist[:, 5], 1.0e-10)
    spread = np.abs(preds["closest"] - preds["smooth"]) + np.std(y[nn[:, :4]], axis=1)
    cv = np.mean(np.minimum(errors[nn[:, :5]] / max(tol, 1e-100), 4), axis=1)
    risk = 0.5 * cv + 0.55 * np.minimum(spread / max(tol, 1e-100), 4) + 0.35 * d
    rank = np.argsort(risk, kind="stable")
    return dict(
        law=law,
        indices=free[rank].tolist(),
        prediction=pred[rank].tolist(),
        cv_bad=float(np.mean(errors > tol)),
        cv_scores=dict(local=best),
    )
