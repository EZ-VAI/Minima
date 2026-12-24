"""Exact, noiseless example of a resource frontier. No third-party packages."""

from itertools import product


def minimum_probes(bits, known, checks):
    """A trusted prefix, binary measurements and a separate final checking budget."""
    if not 0 <= known <= bits or checks < 1:
        raise ValueError("Invalid resource budget")
    return max(0, bits - known - (checks.bit_length() - 1))


def certify(bits, known, checks):
    """Check all targets for the construction, and the counting converse below it."""
    probes = minimum_probes(bits, known, checks)
    labels = 2**bits
    if probes and 2 ** (known + probes - 1) * checks >= labels:
        raise ArithmeticError("The lower bound did not rule out one fewer probe")
    block = 2 ** (bits - known - probes)
    for target in range(labels):
        prefix = target // block
        candidates = range(prefix * block, (prefix + 1) * block)
        if len(candidates) > checks or target not in candidates:
            raise ArithmeticError("The proposed strategy failed")
    return probes


if __name__ == "__main__":
    print("64 labels. Minimum binary measurements at each budget.")
    print("Known bits   Final checks   Measurements")
    for known, checks in product([0, 1, 3], [1, 4, 8]):
        print(f"{known:10} {checks:14} {certify(6, known, checks):14}")
