"""Statistical utilities for VolatiAI graphs."""

import math


def pearson(a, b):
    if len(a) != len(b) or len(a) < 3:
        return None

    n = len(a)
    ma = math.fsum(a) / n
    mb = math.fsum(b) / n

    da = [x - ma for x in a]
    db = [x - mb for x in b]

    va = math.fsum(x*x for x in da)
    vb = math.fsum(x*x for x in db)

    if va <= 0 or vb <= 0:
        return None

    cov = math.fsum(x*y for x, y in zip(da, db))

    return max(-1.0, min(1.0, cov / math.sqrt(va*vb)))


def benjamini_hochberg(pvalues):
    m = len(pvalues)
    result = [1.0] * m
    ordered = sorted(range(m), key=lambda i: pvalues[i])

    previous = 1.0

    for rank in range(m, 0, -1):
        i = ordered[rank-1]
        q = min(previous, pvalues[i] * m / rank)
        result[i] = q
        previous = q

    return result


def fisher_z(r):
    return math.atanh(r) if -1 < r < 1 else None

def correlation_pvalue(r,n):
    if n <= 3 or not -1 <= r <= 1: return None
    if abs(r) == 1: return 0.0
    return math.erfc(abs(math.atanh(r))*math.sqrt(n-3)/math.sqrt(2))

def correlation_ci(r,n):
    if n <= 3 or not -1 < r < 1: return None
    z=math.atanh(r); m=1.959963984540054/math.sqrt(n-3)
    return (math.tanh(z-m),math.tanh(z+m))
