"""Route valuation from historical analogues and exact finite-population audits."""

from learn import batches, PILOT, FRACTIONS
import numpy as np
from functools import lru_cache
from scipy.stats import hypergeom
from math import comb


def cert(M, m, e):
    # Smallest unsafe number of misses conditional on observing e.
    K = e + (M - m) // 10 + 1
    return 20 * sum(
        comb(K, j) * comb(M - K, m - j) for j in range(max(0, m - M + K), e + 1)
    ) <= comb(M, m)


@lru_cache(None)
def prices(M):
    # Floating point search, integer certification. Released size is nonempty.
    if M < 35:
        return []
    mm = np.arange(12, min(200, M - 1) + 1)
    ee = np.array([0, 1, 2, 3, 5, 8])[:, None]
    prob = hypergeom.cdf(ee, M, ee + (M - mm) // 10 + 1, mm)
    out = []
    for e, valid in zip(ee.ravel().tolist(), prob <= 0.05):
        for m in mm[valid].tolist():
            if cert(M, m, e):
                out.append((m, e))
                break
    return out


def sizes(n):
    return np.array([[int(q * (n - PILOT - k)) for q in FRACTIONS] for k in batches(n)])


@lru_cache(160)
def menu(n):
    return np.array(
        [
            (a, b, int(M), m, e)
            for a, sz in enumerate(sizes(n))
            for b, M in enumerate(sz)
            for m, e in prices(int(M))
        ],
        dtype=int,
    )


@lru_cache(256)
def values(n):
    # Precompute a small lookup table for every possible population miss count.
    arms = menu(n)
    width = int(np.max(arms[:, 2])) // 10 + 11
    K = np.arange(width)[None, :]
    M, m, e = arms[:, 2:, None].transpose(1, 0, 2)
    need = K - (M - m) // 10
    keep = need <= e
    p = np.maximum(
        0.0,
        hypergeom.cdf(e, M, np.minimum(K, M), m)
        - hypergeom.cdf(np.maximum(need - 1, -1), M, np.minimum(K, M), m),
    )
    return np.where(keep, p * (M - m) / n, 0)
