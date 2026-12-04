"""D002: symmetric B1-U baseline, residual-information ablations, certification/leak analysis, T5 bounds."""
from __future__ import annotations
import random, time
from dataclasses import dataclass
from itertools import combinations
from typing import Callable, Dict, FrozenSet, Iterable, List, Optional, Sequence, Set, Tuple

from .grammar import Grammar, Pair, Rule
from .loop import candidate_pool
from .residual import Residual, accept, block, gen


# ---------------------------------------------------------------- common candidate family
def block_list(g: Grammar, theta: str, typ: Callable) -> List[FrozenSet[Pair]]:
    """The H-aware type blocks B_1..B_k that are not already contained in R_theta.  Blocks of distinct types are disjoint
    and non-empty, so a non-empty subset J of {1..k} gives a distinct candidate  C_J = union_{i in J} B_i  (|C| <= 2^k - 1)."""
    return [r.pairs for r in candidate_pool(g, theta, typ, True)]


def union_rule(blocks: Sequence[FrozenSet[Pair]], J: Iterable[int], name: str, origin: str) -> Rule:
    return Rule(name, frozenset().union(*[blocks[i] for i in J]), origin=origin)


@dataclass
class UResult:
    grammar: Grammar
    rule: Optional[Rule]
    n_blocks: int
    n_pairs: int
    evals: int            # coverage-objective evaluations
    v_evals: int          # acceptance (V1-V5) evaluations
    seconds: float
    accepted: bool
    coverage: float
    note: str = ""


def _coverage_count(targets_steps: List[Tuple[Pair, ...]], rel: FrozenSet[Pair], extra: Set[Pair]) -> int:
    return sum(1 for steps in targets_steps if all((s in rel) or (s in extra) for s in steps))


def coverage_objective(g: Grammar, theta: str, tsteps: List[Tuple[Pair, ...]]) -> Callable[[Set[Pair]], int]:
    """Number of target paths whose steps are all in the relation of g + (rule with pairs `extra`).
    Fast path (rel | extra) is exact only when psi is None and there are no default rules: with psi the new relation is
    psi(base | extra), which can contain more steps; with defaults a new non-default rule can suppress default pairs.
    In those cases the objective is computed on the actual updated grammar (D003 correction of the D002 psi branch)."""
    rel = g.relation(theta)
    if g.psi is None and not g.defaults:
        return lambda extra: _coverage_count(tsteps, rel, extra)
    def exact(extra: Set[Pair]) -> int:
        new_rel = g.with_rule(Rule("_cov_probe", frozenset(extra)), [theta]).relation(theta) if extra else rel
        return sum(1 for steps in tsteps if all(s in new_rel for s in steps))
    return exact


def _target_steps(targets: Sequence[tuple]) -> List[Tuple[Pair, ...]]:
    return [tuple(zip(q, q[1:])) for q in targets]


def b1u_backward(g: Grammar, theta: str, typ: Callable, pi: Callable, targets: Sequence[tuple], seed: int = 0, tie: str = "random") -> UResult:
    """B1-U (main): backward elimination over the union family.  Start from the union of ALL candidate blocks (maximal reachable
    coverage), drop blocks in random order whenever the target coverage does not decrease; the result is an irredundant union with
    maximal coverage.  Only the scalar objective 'number of targets admissible' is used; no residual structure is given."""
    t0 = time.time()
    blocks = block_list(g, theta, typ)
    rel = g.relation(theta)
    tsteps = _target_steps(targets)
    keep = list(range(len(blocks)))
    pairs_of = lambda J: set().union(*[blocks[i] for i in J]) if J else set()
    evals = 1
    cov_fn = coverage_objective(g, theta, tsteps)
    zero = cov_fn(set())
    best = cov_fn(pairs_of(keep))
    order = list(keep)
    if tie == "random":
        random.Random(seed).shuffle(order)
    for i in order:
        trial = [j for j in keep if j != i]
        evals += 1
        c = cov_fn(pairs_of(trial))
        if c >= best:
            keep = trial
    cov = best / len(tsteps) if tsteps else 1.0
    if not keep or best == zero:
        return UResult(g, None, 0, 0, evals, 0, time.time() - t0, False, zero / max(1, len(tsteps)), "no gain")
    rule = union_rule(blocks, keep, f"b1u[{seed}]", "b1-u")
    g2 = g.with_rule(rule, [theta])
    v = accept(g, g2, rule, theta, pi, typ, provenance="b1-u")
    return UResult(g2 if v.passed else g, rule, len(keep), len(rule.pairs), evals, 1, time.time() - t0, v.passed,
                   cov if v.passed else zero / max(1, len(tsteps)), "" if v.passed else f"V={[v.v1,v.v2,v.v3,v.v4]}")


def b1u_greedy(g: Grammar, theta: str, typ: Callable, pi: Callable, targets: Sequence[tuple], eval_budget: int = 200000, lookahead: int = 2) -> UResult:
    """B1-U (variant): forward greedy with marginal coverage gain; when no single block has positive gain, tries pairs (lookahead 2),
    then stops (a documented plateau).  Shows how a reasonable forward search behaves when several blocks must be added at once."""
    t0 = time.time()
    blocks = block_list(g, theta, typ)
    rel = g.relation(theta)
    tsteps = _target_steps(targets)
    chosen: List[int] = []
    cur = set()
    evals = 0
    cov_fn = coverage_objective(g, theta, tsteps)
    base = cov_fn(cur); evals += 1
    note = ""
    while evals < eval_budget:
        best, bj = base, None
        for i in range(len(blocks)):
            if i in chosen:
                continue
            c = cov_fn(cur | blocks[i]); evals += 1
            if c > best:
                best, bj = c, (i,)
        if bj is None and lookahead >= 2:
            rest = [i for i in range(len(blocks)) if i not in chosen]
            for a, b in combinations(rest, 2):
                if evals >= eval_budget:
                    break
                c = cov_fn(cur | blocks[a] | blocks[b]); evals += 1
                if c > best:
                    best, bj = c, (a, b)
        if bj is None:
            note = "plateau (no gain within lookahead)" if base < len(tsteps) else ""
            break
        chosen.extend(bj)
        for i in bj:
            cur |= blocks[i]
        base = best
    if not chosen:
        return UResult(g, None, 0, 0, evals, 0, time.time() - t0, False, base / max(1, len(tsteps)), note or "no gain")
    rule = union_rule(blocks, chosen, "b1ug", "b1-u-greedy")
    g2 = g.with_rule(rule, [theta])
    v = accept(g, g2, rule, theta, pi, typ, provenance="b1-u-greedy")
    return UResult(g2 if v.passed else g, rule, len(chosen), len(rule.pairs), evals, 1, time.time() - t0, v.passed, base / max(1, len(tsteps)), note)


# ---------------------------------------------------------------- residual-information variants for RGD's Gen
def gen_variant(g: Grammar, res: Residual, typ: Callable, mode: str) -> List[Rule]:
    """mode: 'full' (all missing steps, as RGD), 'first' (only the first missing step), 'types_coarse' (only the first coordinate
    of each missing chord pair: blocks of the same SOURCE chord), 'stripped' (no gaps)."""
    ms = list(res.missing_steps())
    if res.rclass != "R1" or not ms or mode == "stripped":
        return []
    if mode == "first":
        ms = ms[:1]
    if mode == "types_coarse":
        # information loss: keep only the type of the first coordinate; the candidate is the union of all H-admissible pairs
        # whose source state has the same chord as one of the missing steps' source chord
        src_types = {typ((m[0], m[0]))[0] for m in ms}
        pairs = frozenset((u, v) for u in g.hs for v in g.hs if g.step_ok(u, v) and typ((u, v))[0] in src_types)
        return [Rule("coarse", pairs, origin="coarse-residual")]
    pairs = frozenset().union(*[block(g, m, typ) for m in ms])
    return [Rule(f"rgd-{mode}", pairs, origin=f"residual:{res.rid}")]


# ---------------------------------------------------------------- certification / leak analysis (T6)
def classify_new_paths(new_paths: Iterable[tuple], preimage: Dict[tuple, List[tuple]], cert: Callable[[tuple], bool]) -> Dict[str, List[tuple]]:
    """Partition the new target paths: 'certified_image' (some preimage p has P(p)=1 and is an R1/NONE source),
    'leak' (it is an image, but every preimage has P(p)=0), 'emergent' (not the image of any source path)."""
    out = {"certified_image": [], "leak": [], "emergent": []}
    for q in new_paths:
        pre = preimage.get(q)
        if not pre:
            out["emergent"].append(q)
        elif any(cert(p) for p in pre):
            out["certified_image"].append(q)
        else:
            out["leak"].append(q)
    return out


# ---------------------------------------------------------------- T5 bounds
def t5_bounds(k: int, l_max: int, l0: int, psi_is_identity: bool) -> Dict[str, int]:
    nacc = l_max - l0
    out = {"candidates_max": 2 ** k - 1, "n_accept_le_Lmax_minus_L0": nacc}
    if psi_is_identity:
        nacc = min(nacc, k)
        out["n_accept_le_k_if_psi_identity"] = k
    out["n_trial_le"] = (nacc + 1) * (2 ** k - 1)
    return out
