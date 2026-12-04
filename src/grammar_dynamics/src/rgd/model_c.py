"""Model C (D002 task B): Model B with a *substantive* hard-constraint family H, built from LW-003 objects.

Ground set: melody pitches 58..75 (wider than the singing window), so Omega contains states that violate H.
Target grammar B_H (fixed H, never updated):
  Hs : pitch in the window [62,71]            -- LW-003 property 8 (range) used as a state constraint
  Ht : none (LW-003 has no step constraint; none is invented)
  Hp : span(P) = max-min <= SPAN_MAX = 7      -- an independent range constraint INSPIRED BY LW-003 S2 (S2: span <= U-L iff P can be transposed
                                                into a window of width U-L).  Here the width 7 is NOT the width of the Hs window (62..71 has U-L = 9),
                                                and the S2 transposition theorem is not used.  A path constraint (depends on the whole sequence),
                                                applied as a filter on admissible paths
  Hf : last chord = tonic or dominant (as in D001)
Source grammar A_W: classical grammar over the wide ground set with its own, wider H (all states allowed, no Hp).
Translation Phi_C: chord by the LW-003 f_AB (canonical forms), pitch by the unique octave representative inside the window.
S4 relation (D003, limited statement): for nu = 0 and window width U-L < 12 every note has at most one octave representative, so the S4
feasible set is a singleton or empty and the S4 realization of a whole melody equals the per-note fold (tests/test_d003.py, checked on every
source melody against the Gate 2 code).  S4's optimisation (minimal D, lower bound B') is therefore NOT exercised, and no S4 optimisation or
bound is used by the update.  For U-L >= 12 the correspondence fails (witness in tests/test_d003.py).  Undefined (OutOfDomain/
NO_FEASIBLE_REALIZATION) for pitch classes 0, 1 which have no representative in [62,71].  Phi_C is a state-wise partial map, so its path lift is the D001 lift.
The numbers of this model are NOT comparable with D001's N0 = 1476 / N1 = 11916 (different model, new baseline).
"""
from __future__ import annotations
from typing import Callable, Dict, Tuple

from .grammar import Grammar, make_grammar
from .lw003_bridge import load_gate2
from .model_b import ModelB, N_MAX, _map_status
from .residual import Translation

WIDE = (58, 75)          # ground set of the target (B): wider than its window, so Omega_B contains H-violating states
A_RANGE = (66, 80)       # melody range of the source (A): partly above the window, so some translations need an octave fold
WINDOW = (62, 71)
SPAN_MAX = 7


def fold(p: int, window=WINDOW):
    """Unique octave representative of p inside the window (window width < 12 => at most one); None if there is none."""
    for m in range(-4, 5):
        q = p + 12 * m
        if window[0] <= q <= window[1]:
            return q
    return None


def span_hp(path) -> bool:
    ps = [s[1] for s in path]
    return max(ps) - min(ps) <= SPAN_MAX


class ModelC(ModelB):
    def __init__(self):
        super().__init__(pitch_range=WIDE, a_range=A_RANGE)
        mods, h = load_gate2()
        self.g2 = mods
        self.gate2_sha = h
        self._mel = mods["melody"].melody_from_pitches

    # ---- grammars
    def grammar_A_wide(self) -> Grammar:
        return make_grammar("A_W", self.a_states, self.init("A"), [("A5+A4", self.lift(self.rel_A_chord(), "A"))],
                            hs=self.a_states, hf=self.hf("A"), n_max=N_MAX, contexts=("theta0",))

    def grammar_B_H(self, hp=True, window=WINDOW) -> Grammar:
        hs = {s for s in self.b_states if window[0] <= s[1] <= window[1]}
        return make_grammar("B_H", self.b_states, self.init("B"), [("B6+B8", self.lift(self.base_B_chord(), "B"))],
                            hs=hs, hf=self.hf("B"), n_max=N_MAX, contexts=("theta0",), psi=self.psi_B,
                            hp=span_hp if hp else None)

    # ---- translation Phi_C
    def translation_C(self) -> Translation:
        base = self.translation_AB()

        def f(x):
            st, y, why = base.state_map(x)
            if st != "Evaluated":
                return (st, y, why)
            m = fold(y[1])
            if m is None:
                return ("OutOfDomain", None, "NO_FEASIBLE_REALIZATION")
            return ("Evaluated", (y[0], m), "")
        return Translation("Phi_C = f_AB (chord) x octave fold (pitch)", "A_W", "B_H", f)

    # ---- LW-003 preservation profile on a source path / image pair (uses the Gate 2 code, read-only)
    def profile(self, p, q, window=WINDOW):
        P = self._mel([s[1] for s in p]); Q = self._mel([s[1] for s in q])
        prof, _ = self.g2["profile"].evaluate_profile(P, Q, None, window)
        return prof

    def preserved(self, p, q, props) -> str:
        """'yes' if every property in props is Evaluated/Preserved; 'no' if some is Evaluated/Changed; 'unevaluated' if some
        property is not Evaluated (Unsupported, NotEvaluated, ... are never read as Preserved)."""
        prof = self.profile(p, q)
        worst = "yes"
        for k in props:
            v = prof[k]
            if v.status != "Evaluated":
                return "unevaluated"
            if v.result == "Changed":
                worst = "no"
        return worst

    # ---- step-wise lifting predicates (checked against the whole-path profile by the tests: Lemma L5)
    @staticmethod
    def step_pred(prop: str) -> Callable:
        """Local predicate on a source step (u,v) whose path-level conjunction equals the LW-003 property on (P, Phi(P))."""
        def disp(x):
            f = fold(x[1]); return None if f is None else f - x[1]
        if prop == "abs_interval":
            return lambda u, v: disp(u) == disp(v)
        if prop == "contour":
            def c(u, v):
                fu, fv = fold(u[1]), fold(v[1])
                s = lambda d: (d > 0) - (d < 0)
                return s(v[1] - u[1]) == s(fv - fu)
            return c
        if prop in ("pitch_class", "interval_class", "range", "length_order", "rhythm"):
            return lambda u, v: True
        raise KeyError(prop)
