"""S3 inheritance (Gate 1 definitions, unchanged): K_feasible, J1..J4, plan A lexmin (J2,|k|,k), plan B J1."""
from fractions import Fraction


def feasible_range(pitches, L, U):
    """K_feasible = Z ∩ [a,b], a = L - p_min, b = U - p_max. Returns (a, b) or None if empty (s > U-L)."""
    a, b = L - min(pitches), U - max(pitches)
    return (a, b) if a <= b else None


def J1(k, P, L, U): return abs(k)
def J2(k, P, L, U): return abs(Fraction(min(P) + max(P), 2) + k - Fraction(L + U, 2))
def J3(k, P, L, U): return -min(min(P) + k - L, U - max(P) - k)
def J4(k, P, L, U): return sum((Fraction(p + k) - Fraction(L + U, 2)) ** 2 for p in P)
OBJECTIVES = {"J1": J1, "J2": J2, "J3": J3, "J4": J4}


def argmin_set(name, P, L, U):
    r = feasible_range(P, L, U)
    if r is None:
        return None
    f = OBJECTIVES[name]
    ks = range(r[0], r[1] + 1)
    vals = [(f(k, P, L, U), k) for k in ks]
    m = min(v for v, _ in vals)
    return tuple(k for v, k in vals if v == m)


def plan_a(P, L, U):
    """Default: lexmin over K_feasible of (J2(k), |k|, k). Deterministic total order (unique minimiser)."""
    r = feasible_range(P, L, U)
    if r is None:
        return None
    return min(range(r[0], r[1] + 1), key=lambda k: (J2(k, P, L, U), abs(k), k))


def plan_b(P, L, U):
    """Comparison plan: J1 only (its minimiser is always unique)."""
    s = argmin_set("J1", P, L, U)
    if s is None:
        return None
    assert len(s) == 1
    return s[0]
