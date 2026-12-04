"""RGD cycle, baselines B0/B1, ablations, and the finite-termination guard."""
from __future__ import annotations
import random
from dataclasses import dataclass, field
from typing import Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple

from .grammar import Grammar, Pair, Rule, violates_H
from .residual import Residual, Translation, accept, block, gen, residual_of, select


@dataclass
class Stats:
    n0: int = 0; n1: int = 0; n_new: int = 0; n_lost: int = 0; n_viol: int = 0; n_rawviol: int = 0
    n_res: int = 0; n_res_by_class: Dict[str, int] = field(default_factory=dict)
    n_candidate: int = 0; n_accept: int = 0; n_reject: int = 0; n_defer: int = 0; n_repaired: int = 0; n_pdefer: int = 0; n_scan: int = 0
    stopped: str = ""

    def as_dict(self):
        return dict(self.__dict__)


@dataclass
class RunResult:
    grammar: Grammar
    stats: Stats
    trace: List[dict]


def _violations(g: Grammar, theta: str) -> int:
    return sum(1 for p in g.state_paths(theta) if violates_H(g, p))


def rgd_run(target: Grammar, source: Grammar, tr: Translation, theta_t: str, theta_s: str,
            typ: Callable[[Pair], object], pi: Callable, repair: Optional[Callable] = None,
            max_updates: int = 100, max_trials: int = 10000, sample: int = 3,
            source_filter: Optional[Callable] = None) -> RunResult:
    """Iterate: scan source language -> residual -> select -> Gen -> V -> update/keep.
    Termination (T5): every accepted update strictly enlarges L(target) inside a finite set; every rejected candidate is
    recorded as tried for that grammar signature; the number of trials is additionally capped."""
    st = Stats()
    g = target
    L0 = g.language(theta_t)
    st.n0 = len(L0)
    src_paths = sorted(source.state_paths(theta_s), key=repr)
    trace: List[dict] = []
    tried: set = set()
    first_scan = True
    trials = 0
    while True:
        accepted_this_scan = False
        st.n_scan += 1
        Lg = g.language(theta_t)
        counts: Dict[str, int] = {}
        for p in src_paths:
            res = residual_of(p, tr, g, theta_t)
            counts[res.rclass] = counts.get(res.rclass, 0) + 1
            if first_scan and res.rclass != "NONE":
                st.n_res += 1
                st.n_res_by_class[res.rclass] = st.n_res_by_class.get(res.rclass, 0) + 1
            if accepted_this_scan:
                continue
            if source_filter is not None and res.rclass == "R1" and not source_filter(p, res):
                if first_scan:
                    st.n_pdefer += 1                      # D002: preservation-uncertified residual is not used (DEFER, class R_P)
                continue
            dec, why = select(res, handlers_available=repair is not None)
            if dec == "NONE":
                continue
            if dec == "DEFER":
                continue
            if dec == "REPAIR" and repair is not None:
                q2 = repair(res.image, g, theta_t)
                if q2 is not None and g.admissible(q2, theta_t):
                    st.n_repaired += 1 if first_scan else 0
                continue
            if dec == "REJECT":
                continue
            for cand in gen(g, res, typ):
                key = (g.signature(), tuple(sorted(cand.pairs, key=repr)))
                if key in tried:
                    continue
                trials += 1
                if trials > max_trials:
                    st.stopped = "max_trials"; break
                st.n_candidate += 1
                g2 = g.with_rule(cand, [theta_t])
                lb, la = Lg, g2.language(theta_t)
                v = accept(g, g2, cand, theta_t, pi, typ, provenance=f"{res.rid}->{cand.name}", lang_before=lb, lang_after=la)  # full check (keeps n_new/n_lost exact)
                st.n_rawviol += v.nrawviol
                rec = dict(residual=res.rid, obj=res.obj, image=res.image, gaps=res.gaps, rclass=res.rclass,
                           candidate=cand.name, n_pairs=len(cand.pairs), V=[v.v1, v.v2, v.v3, v.v4, v.v5], **v.detail)
                if v.passed and not (lb - la):
                    st.n_accept += 1
                    new = sorted(la - lb, key=repr)
                    rec.update(decision="ACCEPT", new_sample=new[:sample])
                    trace.append(rec)
                    g = g2
                    accepted_this_scan = True
                    first_scan = first_scan  # residual statistics are taken from the first scan only
                    break
                else:
                    st.n_reject += 1
                    rec.update(decision="REJECT")
                    trace.append(rec)
                    tried.add(key)
            if st.stopped:
                break
        first_scan = False
        if st.stopped or not accepted_this_scan:
            break
        if st.n_accept >= max_updates:
            st.stopped = "max_updates"; break
    Lf = g.language(theta_t)
    st.n1 = len(Lf); st.n_new = len(Lf - L0); st.n_lost = len(L0 - Lf); st.n_viol = _violations(g, theta_t)
    st.n_defer = sum(1 for p in src_paths if residual_of(p, tr, target, theta_t).rclass in ("R6", "R2"))
    if not st.stopped:
        st.stopped = "fixpoint"
    return RunResult(g, st, trace)


# ---------------------------------------------------------------- baselines
def b0(target: Grammar, theta_t: str) -> RunResult:
    L = target.language(theta_t)
    s = Stats(n0=len(L), n1=len(L), stopped="no update")
    return RunResult(target, s, [])


def candidate_pool(g: Grammar, theta: str, typ: Callable, h_aware: bool = True) -> List[Rule]:
    """All typed blocks (not already contained in the relation), independent of any residual."""
    rel = g.relation(theta)
    seen: Dict[tuple, Rule] = {}
    states = sorted(g.omega, key=repr)
    for u in states:
        for v in states:
            if h_aware and not g.step_ok(u, v):
                continue
            if h_aware:
                pairs = block(g, (u, v), typ)
            else:
                t = typ((u, v))
                pairs = frozenset((a, b) for a in states for b in states if typ((a, b)) == t)
            if pairs <= rel:
                continue
            key = tuple(sorted(pairs, key=repr))
            if key not in seen:
                seen[key] = Rule(f"pool[{len(seen)}]", pairs, origin="template")
    return list(seen.values())


def b1_run(target: Grammar, theta_t: str, typ: Callable, pi: Callable, budget: int, max_accept: int, seed: int,
           h_aware: bool = True) -> RunResult:
    """B1: same templates, same V, same evaluation budget and acceptance cap, but candidates are NOT chosen from residuals.
    To avoid a deliberately weak baseline the pool is scanned repeatedly: a candidate rejected only for lack of a new path
    (V4) is re-evaluated after the grammar changes, exactly as RGD does through its tried-set keyed by grammar signature."""
    st = Stats()
    g = target
    L0 = g.language(theta_t); st.n0 = len(L0)
    pool = candidate_pool(g, theta_t, typ, h_aware)
    rng = random.Random(seed)
    rng.shuffle(pool)
    trace = []
    used = 0
    perm_rejected = set()            # failed V1-V3: independent of the grammar state
    sig_rejected = set()             # failed only V4 for the current grammar signature
    progress = True
    while progress and used < budget and st.n_accept < max_accept:
        progress = False
        for idx, cand in enumerate(pool):
            if used >= budget or st.n_accept >= max_accept:
                break
            if idx in perm_rejected or idx in sig_rejected:
                continue
            if all(pr in g.relation(theta_t) for pr in cand.pairs):
                continue
            used += 1
            st.n_candidate += 1
            c2 = Rule(f"b1[{used}]", cand.pairs, "template")
            g2 = g.with_rule(c2, [theta_t])
            v = accept(g, g2, c2, theta_t, pi, typ, provenance="b1-template")
            st.n_rawviol += v.nrawviol
            if v.passed:
                st.n_accept += 1; g = g2; sig_rejected = set(); progress = True
                trace.append(dict(candidate=c2.name, n_pairs=len(c2.pairs), decision="ACCEPT"))
            else:
                st.n_reject += 1
                if v.v1 and v.v2 and v.v3 and not v.v4:
                    sig_rejected.add(idx)
                else:
                    perm_rejected.add(idx)
    Lf = g.language(theta_t)
    st.n1 = len(Lf); st.n_new = len(Lf - L0); st.n_lost = len(L0 - Lf); st.n_viol = _violations(g, theta_t)
    st.stopped = "budget" if used >= budget else ("accept cap" if st.n_accept >= max_accept else "fixpoint")
    return RunResult(g, st, trace)


# ---------------------------------------------------------------- ablations (D001 10.2)
def strip_residual(res: Residual) -> Residual:
    from dataclasses import replace
    return replace(res, gaps=(), image=None)


def swap_residual(res_i: Residual, res_j: Residual) -> Residual:
    """Candidate for object i built from the residual of object j."""
    return res_j


def coverage(g: Grammar, theta: str, targets) -> float:
    L = g.language(theta)
    tg = list(targets)
    return sum(1 for q in tg if q in L) / len(tg) if tg else 1.0
