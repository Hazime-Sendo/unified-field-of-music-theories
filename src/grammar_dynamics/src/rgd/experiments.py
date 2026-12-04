"""Experiments of D001: Model A, Model B (A->B and B->A), B0 / B1 / RGD comparison, residual ablations, granularity."""
from __future__ import annotations
import json, random, statistics, time
from typing import Dict

from . import model_a as MA
from .loop import b0, b1_run, candidate_pool, coverage, rgd_run, strip_residual
from .model_b import ModelB
from .residual import gen, residual_of, select
from .grammar import violates_H

T = "theta0"


def _chord(p):
    return tuple(s[0] for s in p)


def run_model_a() -> Dict:
    ga, gb = MA.grammars()
    res = rgd_run(gb, ga, MA.identity_translation(), "c0", "c0", MA.typ_identity, MA.pi_no_ret)
    L0, L1 = gb.language("c0"), res.grammar.language("c0")
    return {"L_source": sorted(ga.language("c0")), "L_target_before": sorted(L0), "L_target_after": sorted(L1),
            "new": sorted(L1 - L0), "stats": res.stats.as_dict(),
            "trace": [{k: (list(v) if isinstance(v, tuple) else v) for k, v in t.items()} for t in res.trace],
            "emergent_not_in_source": sorted(L1 - L0 - ga.language("c0"))}


def run_model_b(budget_seeds_matched=10, curve_seeds=4, curve_budgets=(5, 20, 50, 100, 200, 400), verbose=False) -> Dict:
    M = ModelB()
    gA, gB = M.grammar_A(), M.grammar_B()
    trAB, trBA = M.translation_AB(), M.translation_BA()
    out: Dict = {"setup": {}}
    LA, LB = gA.language(T), gB.language(T)
    srcA = sorted(gA.state_paths(T), key=repr)
    targets = [trAB.translate(p)[1] for p in srcA]
    out["setup"] = {"window": list(__import__("rgd.model_b", fromlist=["x"]).WINDOW), "n_max": gA.n_max, "n_states_A": len(gA.omega),
                    "n_states_B": len(gB.omega), "chords_A": sorted({s[0] for s in gA.omega}), "chords_B": sorted({s[0] for s in gB.omega}),
                    "L_A": len(LA), "L_B": len(LB), "targets_phi_LA": len(set(targets)),
                    "coverage_before": coverage(gB, T, targets)}
    # ---- residual census (first scan, A->B)
    census: Dict[str, int] = {}
    gaps_by_chord: Dict[str, int] = {}
    for p in srcA:
        r = residual_of(p, trAB, gB, T)
        census[r.rclass] = census.get(r.rclass, 0) + 1
        for m in r.missing_steps():
            k = f"{m[0][0]}->{m[1][0]}"
            gaps_by_chord[k] = gaps_by_chord.get(k, 0) + 1
    out["residual_census_A_to_B"] = {"by_class": census, "missing_step_chord_pairs(count over residuals)": dict(sorted(gaps_by_chord.items()))}
    # ---- RGD A->B
    t0 = time.time()
    rg = rgd_run(gB, gA, trAB, T, T, M.typ, M.pi_no_retrogression)
    g2 = rg.grammar
    L2 = g2.language(T)
    new = L2 - LB
    tgt = set(targets)
    chordL = lambda g: g.language(T, _chord)
    cB, c2 = chordL(gB), chordL(g2)
    cT = {_chord(q) for q in targets}
    fnL = lambda g: g.language(T, M.obs_coarse_B)
    out["rgd_A_to_B"] = {
        "stats": rg.stats.as_dict(), "seconds": round(time.time() - t0, 2),
        "coverage_after": coverage(g2, T, targets), "targets_not_covered": len([q for q in tgt if q not in L2]),
        "new_fine": len(new), "new_fine_in_phi_LA": len(new & tgt), "new_fine_emergent": len(new - tgt),
        "chord_level": {"L_B": len(cB), "L_B_after": len(c2), "new": len(c2 - cB), "new_in_phi_LA": len((c2 - cB) & cT),
                        "emergent": len((c2 - cB) - cT), "phi_LA": len(cT), "emergent_examples": sorted(c2 - cB - cT)[:10]},
        "function_level": {"L_B": len(fnL(gB)), "L_B_after": len(fnL(g2)), "new": len(fnL(g2) - fnL(gB))},
        "conservative_L_B_subset": LB <= L2, "n_viol_independent_recheck": sum(1 for p in g2.state_paths(T) if violates_H(g2, p)),
        "pi_holds_on_all_paths": all(M.pi_no_retrogression(a, b) for p in g2.state_paths(T) for a, b in zip(p, p[1:])),
        "internal_paths_before": gB.internal_path_count(T), "internal_paths_after": g2.internal_path_count(T),
        "updates": [{"residual": t["residual"], "image_chords": [s[0] for s in t["image"]], "missing_chord_steps": [f"{g[2][0][0]}->{g[2][1][0]}" for g in t["gaps"] if g[0] == "step_missing"],
                     "rule_pairs": t["n_pairs"], "V": t["V"], "n_new": t["n_new"], "decision": t["decision"]} for t in rg.trace],
    }
    # ---- RGD B->A
    rba = rgd_run(gA, gB, trBA, T, T, M.typ, M.pi_no_retrogression_A, repair=M.revoice("A"))
    cls: Dict[str, int] = {}; sts: Dict[str, int] = {}; reasons: Dict[str, int] = {}
    for p in sorted(gB.state_paths(T), key=repr):
        r = residual_of(p, trBA, gA, T)
        cls[r.rclass] = cls.get(r.rclass, 0) + 1; sts[r.status] = sts.get(r.status, 0) + 1
        if r.reason:
            reasons[r.reason.split(": ", 1)[-1]] = reasons.get(r.reason.split(": ", 1)[-1], 0) + 1
    out["rgd_B_to_A"] = {"stats": rba.stats.as_dict(), "by_class": cls, "by_status": sts, "unsupported_reasons": reasons,
                         "L_A": len(LA), "L_B": len(LB)}
    # ---- B0 / B1 / RGD
    E, k = rg.stats.n_candidate, rg.stats.n_accept
    b0r = b0(gB, T)
    pool = candidate_pool(gB, T, M.typ, True)
    cmp: Dict = {"B0": {"coverage": coverage(gB, T, targets), "accepted": 0, "n_new": 0, "rules_added": 0},
                 "RGD": {"coverage": coverage(g2, T, targets), "accepted": k, "evaluated": E, "n_new": len(new), "rules_added": k},
                 "pool_size_H_aware": len(pool)}
    matched = []
    for seed in range(budget_seeds_matched):
        r = b1_run(gB, T, M.typ, M.pi_no_retrogression, E, k, seed)
        matched.append({"seed": seed, "accepted": r.stats.n_accept, "evaluated": r.stats.n_candidate, "coverage": coverage(r.grammar, T, targets),
                        "n_new": r.stats.n_new, "n_viol": r.stats.n_viol, "n_lost": r.stats.n_lost})
    cmp["B1_matched_budget"] = {"budget": E, "accept_cap": k, "runs": matched,
                                "coverage_mean": statistics.mean(m["coverage"] for m in matched), "coverage_max": max(m["coverage"] for m in matched),
                                "coverage_min": min(m["coverage"] for m in matched)}
    curve = []
    for b in curve_budgets:
        rs = [b1_run(gB, T, M.typ, M.pi_no_retrogression, b, 10 ** 6, s) for s in range(curve_seeds)]
        curve.append({"budget": b, "accepted_mean": statistics.mean(r.stats.n_accept for r in rs),
                      "coverage_mean": statistics.mean(coverage(r.grammar, T, targets) for r in rs),
                      "coverage_min": min(coverage(r.grammar, T, targets) for r in rs),
                      "N1_mean": statistics.mean(r.stats.n1 for r in rs), "n_viol_max": max(r.stats.n_viol for r in rs)})
    cmp["B1_budget_curve_accept_all_V"] = curve
    # pool diagnostics: how many residual-independent candidates pass V on the initial grammar
    from .residual import accept as _accept
    from .grammar import Rule as _Rule
    v3f = v4f = okc = 0
    for c in pool:
        g_ = gB.with_rule(_Rule("p", c.pairs), [T])
        v = _accept(gB, g_, c, T, M.pi_no_retrogression, provenance="pool")
        if not v.v3: v3f += 1
        elif not v.v4: v4f += 1
        else: okc += 1
    cmp["pool_diagnostics_initial_grammar"] = {"candidates": len(pool), "fail_V3_retrogression": v3f, "fail_V4_no_new_path": v4f, "pass_all": okc}
    # B1 variant without H-awareness: raw violations are produced by the generator itself
    r_u = b1_run(gB, T, M.typ, M.pi_no_retrogression, E, k, 0, h_aware=False)
    pool_u = candidate_pool(gB, T, M.typ, False)
    cmp["B1_unaware_of_H"] = {"pool_size": len(pool_u), "rawviol_in_run": r_u.stats.n_rawviol, "accepted": r_u.stats.n_accept,
                              "pool_candidates_with_raw_violation": sum(1 for c in pool_u if any(not gB.step_ok(*pr) for pr in c.pairs))}
    out["comparison"] = cmp
    # ---- residual dependence (D001 10.2)
    rows = []
    byid = {}
    for p, q in zip(srcA, targets):
        r = residual_of(p, trAB, gB, T)
        if r.rclass == "R1":
            sig = tuple(sorted({(m[0][0], m[1][0]) for m in r.missing_steps()}))
            byid.setdefault(sig, r)
    sigs = sorted(byid)
    fixes_own = 0; fixes_other = 0; pairs_other = 0; stripped = 0
    for si in sigs:
        ri = byid[si]
        own = gen(gB, ri, M.typ)
        if own and gB.with_rule(own[0], [T]).admissible(ri.image, T):
            fixes_own += 1
        if not gen(gB, strip_residual(ri), M.typ):
            stripped += 1
        for sj in sigs:
            if sj == si:
                continue
            c = gen(gB, byid[sj], M.typ)
            pairs_other += 1
            if c and gB.with_rule(c[0], [T]).admissible(ri.image, T):
                fixes_other += 1
    out["residual_dependence"] = {"distinct_gap_signatures": len(sigs), "own_residual_repairs_target": fixes_own, "stripped_residual_gives_no_candidate": stripped,
                                  "other_residual_swapped_in": pairs_other, "other_residual_repairs_target": fixes_other}
    return out


def main(path="results/experiments.json"):
    t0 = time.time()
    res = {"model_a": run_model_a(), "model_b": run_model_b()}
    res["seconds_total"] = round(time.time() - t0, 1)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, sort_keys=True, ensure_ascii=False, default=repr)
    return res


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "results/experiments.json")
