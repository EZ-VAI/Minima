"""C4 budget selection and pool pricing."""

from functools import lru_cache
from active import fit, challenge
from learn import PILOT, batches
from value import Oracle


@lru_cache(None)
def agent():
    return Oracle()


def decide4(L, obs, tol):
    assert len(obs) == 48
    first = fit(L, obs, tol)
    x = first["features"]
    extra = challenge(L, obs, first)
    estimates, pick = agent().pilot_values(x)
    now = agent().price.quote(x, 0)
    f = estimates[pick]
    return dict(
        n=len(L.X),
        tol=tol,
        pilot=list(obs),
        order=first["indices"],
        mu=first["prediction"],
        kind=first["kind"],
        features=x,
        extra=extra,
        immediate=now,
        estimates=estimates,
        pick=pick,
        lo=max(0.0, f - 0.18),
        hi=min(1.0, f + 0.18),
    )


def stage4(L, obs, p, i, first):
    assert len(obs) == PILOT + batches(p["n"])[i]
    current = fit(L, obs, p["tol"], first) if i else first
    terms = agent().price.quote(current["features"], i)
    terms["forecast"] = p["estimates"][i]
    M = terms["M"]
    result = dict(
        pool=current["indices"][:M],
        pred=current["prediction"][:M],
        kind=current["kind"],
    )
    assert not set(result["pool"]) & obs.keys()
    return terms, result
