"""D003: common measurement units for B1-U / RGD (and B1-S).  Counts are taken by wrapping the real functions (no re-implementation),
so every metric counts calls of the same code that produced the result.  Timings are reported twice: uninstrumented wall time
(median of repeats) and the instrumented decomposition (wrapper overhead included)."""
from __future__ import annotations
import statistics, time
from contextlib import contextmanager
from typing import Dict

from . import d002 as D2
from . import loop as LP
from . import residual as RS
from .grammar import Grammar

METRICS = {
    "1b_pool_construction_seconds": "time to build the candidate-family blocks (block_list); B1-U needs the whole pool, RGD builds only the blocks named by residuals",
    "1_candidates_generated": "candidate rule objects materialised (RGD: rules returned by Gen; B1-U: type blocks in the pool + the final union rule)",
    "2_distinct_candidates": "distinct candidate pair sets that were scored or accepted",
    "3_candidate_evaluations": "distinct candidates evaluated by ANY procedure (coverage score or acceptance)",
    "4_coverage_calls": "calls of the target-coverage objective (each call checks every target path)",
    "5_acceptance_calls": "calls of accept() (V1-V5)",
    "6_reachability_computations": "calls of Grammar.state_paths (enumeration of admissible paths) inside the run",
    "7_residual_constructions": "calls of residual_of (count) and seconds spent in them",
    "8_rules_adopted": "rules added to the grammar", "9_blocks_added": "type blocks contained in the added pair set",
    "10_pairs_added": "transition pairs added", "11_wall_seconds": "total run time",
}


class Ctr(dict):
    def inc(self, k, n=1):
        self[k] = self.get(k, 0) + n


@contextmanager
def instrument(c: Ctr):
    saved = {}
    def patch(obj, name, new):
        saved[(id(obj), name)] = (obj, name, getattr(obj, name)); setattr(obj, name, new)

    o_sp = Grammar.state_paths
    def sp(self, theta):
        t = time.perf_counter(); out = o_sp(self, theta); c.inc("reach_calls"); c.inc("reach_s", time.perf_counter() - t); return out
    patch(Grammar, "state_paths", sp)

    o_res = LP.residual_of
    def res(*a, **k):
        t = time.perf_counter(); out = o_res(*a, **k); c.inc("residual_calls"); c.inc("residual_s", time.perf_counter() - t); return out
    patch(LP, "residual_of", res)

    o_gen = LP.gen
    def gen_(*a, **k):
        out = o_gen(*a, **k); c.inc("gen_calls"); c.inc("cand_generated", len(out)); return out
    patch(LP, "gen", gen_)

    def make_acc(orig):
        def acc(g, g2, cand, *a, **k):
            c.inc("accept_calls"); c.setdefault("cand_keys", set()).add(frozenset(cand.pairs))
            t = time.perf_counter(); out = orig(g, g2, cand, *a, **k); c.inc("accept_s", time.perf_counter() - t); return out
        return acc
    patch(LP, "accept", make_acc(LP.accept)); patch(D2, "accept", make_acc(D2.accept))

    o_cov = D2.coverage_objective
    def cov(g, theta, ts):
        f = o_cov(g, theta, ts)
        def f2(extra):
            c.inc("cov_calls"); c.setdefault("cand_keys", set()).add(frozenset(extra)); return f(extra)
        return f2
    patch(D2, "coverage_objective", cov)

    o_bl = D2.block_list
    def bl(*a, **k):
        t = time.perf_counter(); out = o_bl(*a, **k); c.inc("pool_s", time.perf_counter() - t)
        c.inc("cand_generated", len(out)); c.inc("pool_blocks", len(out)); return out
    patch(D2, "block_list", bl)
    try:
        yield c
    finally:
        for (_, _), (obj, name, orig) in saved.items():
            setattr(obj, name, orig)


def summarize(c: Ctr, wall: float, g_before: Grammar, g_after: Grammar, blocks) -> Dict:
    added = g_after.rules[len(g_before.rules):]
    pairs = frozenset().union(*[r.pairs for r in added]) if added else frozenset()
    keys = c.get("cand_keys", set())
    return {
        "1_candidates_generated": c.get("cand_generated", 0) + (1 if c.get("cov_calls") else 0),
        "1b_pool_construction_seconds": round(c.get("pool_s", 0.0), 3),
        "2_distinct_candidates": len(keys),
        "3_candidate_evaluations": len(keys),
        "4_coverage_calls": c.get("cov_calls", 0),
        "5_acceptance_calls": c.get("accept_calls", 0),
        "5b_acceptance_seconds": round(c.get("accept_s", 0.0), 3),
        "6_reachability_computations": c.get("reach_calls", 0),
        "6b_reachability_seconds": round(c.get("reach_s", 0.0), 3),
        "7_residual_constructions": c.get("residual_calls", 0),
        "7b_residual_seconds": round(c.get("residual_s", 0.0), 3),
        "8_rules_adopted": len(added),
        "9_blocks_added": sum(1 for b in blocks if b <= pairs),
        "10_pairs_added": len(pairs),
        "11_wall_seconds_instrumented": round(wall, 3),
        "update_only_seconds_instrumented": round(wall - c.get("residual_s", 0.0), 3),
        "other_seconds_instrumented": round(wall - c.get("residual_s", 0.0) - c.get("pool_s", 0.0) - c.get("accept_s", 0.0), 3),
    }


def timed(fn, repeats: int):
    ts = []; out = None
    for _ in range(repeats):
        t = time.perf_counter(); out = fn(); ts.append(time.perf_counter() - t)
    return out, ts
