"""S4 inheritance: per-note octave realization P'_i = p_i + nu + 12 m_i in [L,U]; D(m)=sum|m_{i+1}-m_i|;
R = feasible set; D* = min D defined ONLY when R != empty; B' lower bound (Gate 1). Exact DP (not a closed form: U1 stays open)."""
from dataclasses import dataclass
from typing import Optional, Tuple
from .states import OUT_OF_DOMAIN, EVALUATED


def options(P, nu, L, U):
    """m-values allowed for each note: ceil((L-p-nu)/12) .. floor((U-p-nu)/12)."""
    out = []
    for p in P:
        lo = -((p + nu - L) // 12)            # ceil((L-p-nu)/12)
        hi = (U - p - nu) // 12
        out.append(tuple(range(lo, hi + 1)))
    return out


def feasible(P, nu, L, U):
    return all(options(P, nu, L, U))


def b_prime(P, nu, L, U):
    """Gate 1 lower bound B'. Meaningful when R != empty."""
    s = max(P) - min(P)
    if s > U - L:
        return -((-(s - (U - L))) // 12)       # ceil
    a, b = L - min(P), U - max(P)
    return 0 if any((k - nu) % 12 == 0 for k in range(a, b + 1)) else 1


@dataclass(frozen=True)
class S4Result:
    status: str                   # Evaluated | OutOfDomain
    reason: Optional[str]
    d_star: Optional[int]         # None when R is empty (mathematically undefined; implementation returns null)
    b_prime: Optional[int]
    m: Optional[Tuple[int, ...]]  # canonical minimiser = lexicographically smallest m among minimisers (Gate 2 impl. choice)
    pitches: Optional[Tuple[int, ...]]

    @property
    def equality(self):
        return None if self.d_star is None else self.d_star == self.b_prime


def realize(P, nu, L, U) -> S4Result:
    opts = options(P, nu, L, U)
    if not all(opts):
        return S4Result(OUT_OF_DOMAIN, "NO_FEASIBLE_REALIZATION", None, None, None, None)
    n = len(P)
    cost = [dict() for _ in range(n)]          # cost[i][m] = min cost of the suffix starting at note i with m_i = m
    for m in opts[-1]:
        cost[-1][m] = 0
    for i in range(n - 2, -1, -1):
        for m in opts[i]:
            cost[i][m] = min(abs(m2 - m) + c2 for m2, c2 in cost[i + 1].items())
    best = min(cost[0].values())
    ms = [min(m for m, c in cost[0].items() if c == best)]
    for i in range(1, n):
        want = cost[i - 1][ms[-1]] - 0
        ms.append(min(m2 for m2, c2 in cost[i].items() if abs(m2 - ms[-1]) + c2 == want))
    out = tuple(p + nu + 12 * m for p, m in zip(P, ms))
    return S4Result(EVALUATED, None, best, b_prime(P, nu, L, U), tuple(ms), out)
