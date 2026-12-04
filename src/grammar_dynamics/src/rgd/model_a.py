r"""Model A: abstract minimal model (D001 9.1).  Hand-computable; no music-theory content.

States a..e.  Source grammar GA and target grammar GB share Omega, S = {a}, hard constraints and bound N = 4.
Hard constraints: Hs = Omega \ {z} (state z is forbidden), Ht forbids the step (c, e), Hf = {d, e}.
Translation Phi = identity on states (status Evaluated), so residuals are exactly the steps GB lacks.
"""
from __future__ import annotations
from .grammar import make_grammar
from .residual import Translation

OMEGA = ("a", "b", "c", "d", "e", "z")
N_MAX = 4


def ht(x, y):
    return (x, y) != ("c", "e")


def grammars():
    ga = make_grammar("GA", OMEGA, {"a"}, [("alpha", {("a", "b"), ("b", "c"), ("c", "d"), ("c", "z")})],
                      hs=set(OMEGA) - {"z"}, ht=ht, hf={"d", "e"}, n_max=N_MAX, contexts=("c0",))
    gb = make_grammar("GB", OMEGA, {"a"}, [("beta", {("a", "b"), ("c", "d"), ("d", "e")}), ("gamma", {("a", "d")})],
                      hs=set(OMEGA) - {"z"}, ht=ht, hf={"d", "e"}, n_max=N_MAX, contexts=("c0",))
    return ga, gb


def identity_translation(src="GA", tgt="GB"):
    return Translation("id", src, tgt, lambda x: ("Evaluated", x, ""))


def typ_identity(pair):          # finest typing: every ordered pair is its own type
    return pair


def pi_no_ret(x, y):             # designated preserved property (step-local): no step back to 'a'
    return y != "a"


# ---------------------------------------------------------------- D002: Model A2 (two blocks must be added together)
def grammars_a2():
    """Source A2: alpha = {(a,b),(b,c)}.  Target B2: beta = {(a,d)}.  S={a}, Hf={c,d}, N=2, typing = identity (each pair is a block).
    The image of the source path (a,b,c) misses TWO steps; neither single block creates a new admissible path (b is not final,
    (b,c) is unreachable alone), so single-block search (B1-S) cannot make progress while a union of both blocks can."""
    from .grammar import make_grammar
    omega = "abcd"
    ga = make_grammar("A2", omega, {"a"}, [("alpha", {("a", "b"), ("b", "c")})], hf={"c"}, n_max=2)
    gb = make_grammar("B2", omega, {"a"}, [("beta", {("a", "d")})], hf={"c", "d"}, n_max=2)
    return ga, gb
