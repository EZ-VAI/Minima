"""One-shot finite population audit. Predictions must be locked before the draw."""

import hashlib
import math
import random
from fractions import Fraction


def _upper(M, m, x, alpha):
    """Largest plausible total error count K among M, including audited rows.

    Reject K if P_K(X <= x) <= alpha, for a hypergeometric sample of size m.
    The tail probability decreases in K. All comparisons use exact integers.
    """
    a = Fraction(str(alpha))
    if not (0 < a < 1 and 0 <= x <= m <= M):
        raise ValueError("invalid audit counts or alpha")
    limit = a.numerator * math.comb(M, m)
    lo, hi = x, M - m + x
    while lo < hi:
        k = (lo + hi + 1) // 2
        num = sum(
            math.comb(k, j) * math.comb(M - k, m - j)
            for j in range(max(0, m - M + k), min(x, k) + 1)
        )
        if num * a.denominator > limit:
            lo = k
        else:
            hi = k - 1
    return lo


def audit_subset(pool, m, key, p):
    from live_io import dump

    # Draw a random order of all indices, then restrict it to the frozen pool.
    seed = hashlib.sha256(
        (key + "|" + dump({k: p[k] for k in ("task", "seed", "scale")})).encode()
    ).digest()
    order = random.Random(seed).sample(range(p["n"]), p["n"])
    targets = set(pool)
    return [i for i in order if i in targets][:m]
