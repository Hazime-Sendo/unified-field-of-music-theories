"""Translation, typed residual records, selection S, candidate construction Gen, update and acceptance V1-V5."""
from __future__ import annotations
import hashlib
from dataclasses import dataclass
from typing import Callable, Dict, FrozenSet, Iterable, List, Optional, Sequence, Tuple

from .grammar import Grammar, Pair, Rule, State, violates_H

# LW-003 evaluation states, in the LW-003 decision order (most severe first).
STATUS_ORDER = ("OutOfDomain", "Unsupported", "Undefined", "NotEvaluated", "Evaluated")
HARD_GAPS = ("state_hard", "step_hard", "final", "length", "path_hard")


@dataclass(frozen=True)
class Translation:
    """A path translation lifted from a state-level partial map f: state -> (status, value, reason)."""
    name: str
    source: str
    target: str
    state_map: Callable[[State], Tuple[str, Optional[State], str]]

    def translate(self, p: Tuple[State, ...]):
        """Returns (status, image or None, reason, preserved, not_preserved).  The path status is the most severe state status."""
        sts, vals, why = [], [], []
        for x in p:
            s, v, r = self.state_map(x)
            if s not in STATUS_ORDER:
                raise ValueError(f"unknown status {s!r}")
            sts.append(s); vals.append(v); why.append(r)
        worst = min(sts, key=STATUS_ORDER.index)
        if worst != "Evaluated":
            i = sts.index(worst)
            return worst, None, f"position {i}: {why[i]}"
        return "Evaluated", tuple(vals), ""


@dataclass(frozen=True)
class Residual:
    rid: str
    source: str
    target: str
    obj: tuple
    image: Optional[tuple]
    status: str
    reason: str
    gaps: tuple
    rclass: str                      # NONE | R1..R7
    preserved: Tuple[str, ...] = ()
    not_preserved: Tuple[str, ...] = ()
    provenance: str = ""

    def missing_steps(self) -> Tuple[Pair, ...]:
        return tuple(g[2] for g in self.gaps if g[0] == "step_missing")


def _rid(*parts) -> str:
    return hashlib.sha256(repr(parts).encode("utf-8")).hexdigest()[:12]


def classify(gaps: Sequence[tuple]) -> str:
    kinds = {g[0] for g in gaps}
    if not kinds:
        return "NONE"
    if kinds & set(HARD_GAPS):
        return "R5"
    if "unrepresentable" in kinds:
        return "R4"
    if "init" in kinds:
        return "R2"
    return "R1"          # only step_missing gaps


def residual_of(p: tuple, tr: Translation, target: Grammar, theta: str, preserved=(), not_preserved=()) -> Residual:
    """rho = E(Phi, p).  A non-Evaluated translation status gives R6 and no gaps: unsupported/undefined/out-of-domain
    is never converted into a musical residual (LW-003 rule carried over, D001 5.2)."""
    try:
        status, q, reason = tr.translate(p)
    except Exception as e:                                      # R7: an implementation error is not a residual resource
        return Residual(_rid(tr.name, p, "err"), tr.source, tr.target, p, None, "NotEvaluated", f"R7 implementation error: {e!r}", (), "R7")
    rid = _rid(tr.name, p)
    if status != "Evaluated":
        return Residual(rid, tr.source, tr.target, p, None, status, reason, (), "R6", provenance=f"{tr.name}")
    gaps = tuple(target.gaps(q, theta))
    return Residual(rid, tr.source, tr.target, p, q, "Evaluated", "", gaps, classify(gaps), preserved, not_preserved, provenance=f"{tr.name}")


# ---------------------------------------------------------------- selection S and handlers
def select(res: Residual, handlers_available: bool = False) -> Tuple[str, str]:
    c = res.rclass
    if c == "NONE":
        return "NONE", "no residual: image already generable"
    if c == "R6":
        return "DEFER", f"translation status {res.status}: not a generative resource"
    if c == "R7":
        return "REJECT", "implementation error: fix, do not generate"
    if c == "R5":
        return ("REPAIR" if handlers_available else "REJECT"), "hard-constraint violation: never relaxed"
    if c == "R4":
        return ("REPAIR" if handlers_available else "DEFER"), "image uses a state the target cannot represent"
    if c == "R2":
        return "DEFER", "initial-condition mismatch: not repairable by a rule update"
    if c in ("R1", "R3"):
        return "ACCEPT", "only missing steps: candidate generation allowed (not a final approval)"
    return "DEFER", "unclassified"


# ---------------------------------------------------------------- step types, blocks, Gen
def block(g: Grammar, pair: Pair, typ: Callable[[Pair], object]) -> FrozenSet[Pair]:
    """All H-admissible state pairs of the same step type as `pair` (typed rule block)."""
    t = typ(pair)
    return frozenset((u, v) for u in sorted(g.hs, key=repr) for v in sorted(g.hs, key=repr)
                     if (u in g.omega and v in g.omega) and g.step_ok(u, v) and typ((u, v)) == t)


def gen(g: Grammar, res: Residual, typ: Callable[[Pair], object]) -> List[Rule]:
    """B = Gen(G, rho, theta): the minimal typed rule containing every missing step of the residual.
    The residual content (its missing steps) determines the rule; without gaps nothing is produced."""
    ms = res.missing_steps()
    if res.rclass != "R1" or not ms:
        return []
    pairs = frozenset().union(*[block(g, m, typ) for m in ms])
    return [Rule(f"rgd[{_rid(sorted(pairs, key=repr))}]", pairs, origin=f"residual:{res.rid}")]


# ---------------------------------------------------------------- acceptance V1-V5
@dataclass
class Verdict:
    v1: bool; v2: bool; v3: bool; v4: bool; v5: bool
    nrawviol: int
    detail: Dict[str, object]

    @property
    def passed(self) -> bool:
        return self.v1 and self.v2 and self.v3 and self.v4 and self.v5


def accept(g: Grammar, g2: Grammar, cand: Rule, theta: str, pi: Callable[[State, State], bool],
           typ: Optional[Callable] = None, provenance: str = "", lang_before=None, lang_after=None) -> Verdict:
    omega2 = {a for pr in cand.pairs for a in pr}
    v1 = bool(cand.pairs) and omega2 <= g.omega and cand.name not in g.rule_names() and all(isinstance(pr, tuple) and len(pr) == 2 for pr in cand.pairs)
    raw = [pr for pr in cand.pairs if not g.step_ok(*pr)]
    v2 = not raw
    admissible_pairs = [pr for pr in cand.pairs if g.step_ok(*pr)]
    v3 = all(pi(*pr) for pr in admissible_pairs)
    fast = lang_before is None and lang_after is None and g.obs is tuple and g2.obs is tuple and not g.defaults and not g2.defaults
    if fast:
        # g2 extends g by a rule and neither has default rules: by T2 nothing is lost; the extension is proper iff a new path exists.
        v4 = g2.first_path_not_in(g, theta) is not None
        detail = {"n_lost": 0, "n_new": (0 if not v4 else None), "n_before": None, "n_after": None, "checked": "witness"}
    else:
        lb = lang_before if lang_before is not None else g.language(theta)
        la = lang_after if lang_after is not None else g2.language(theta)
        v4 = lb < la                                  # proper extension at the fixed observation grain
        detail = {"n_lost": len(lb - la), "n_new": len(la - lb), "n_before": len(lb), "n_after": len(la), "checked": "full"}
    v5 = bool(provenance)
    return Verdict(v1, v2, v3, v4, v5, len(raw), detail)
