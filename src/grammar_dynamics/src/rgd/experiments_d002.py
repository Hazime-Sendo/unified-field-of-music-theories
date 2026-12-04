"""D002 experiments, split into independently runnable units.  Every unit writes results/units/<unit>.json, prints progress,
and records start/end time, python version, seeds, budgets and the stop state."""
from __future__ import annotations
import json, os, platform, random, statistics, sys, time
from collections import Counter, defaultdict
from typing import Callable, Dict, List

from . import model_a as MA
from .d002 import (b1u_backward, b1u_greedy, block_list, classify_new_paths, gen_variant, t5_bounds, union_rule)
from .grammar import Rule, violates_H
from .loop import b0, b1_run, candidate_pool, coverage, rgd_run
from .model_c import ModelC, SPAN_MAX, WINDOW, A_RANGE, WIDE
from .residual import accept, block, gen, residual_of

T = "theta0"
HERE = os.path.dirname(os.path.abspath(__file__))
UNIT_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "results", "units"))
_ctx: Dict = {}


def ctx():
    if not _ctx:
        M = ModelC()
        A, B = M.grammar_A_wide(), M.grammar_B_H()
        tr = M.translation_C()
        src = sorted(A.state_paths(T), key=repr)
        pre: Dict[tuple, list] = defaultdict(list)
        res_cache = {}
        for p in src:
            r = residual_of(p, tr, B, T)
            res_cache[p] = r
            if r.rclass in ("R1", "NONE"):
                pre[r.image].append(p)
        _ctx.update(M=M, A=A, B=B, tr=tr, src=src, pre=dict(pre), res=res_cache, L0=B.language(T), targets=sorted(pre, key=repr))
    return _ctx


def _record(unit: str, body: Dict, t0: float):
    body["_run"] = {"unit": unit, "python": platform.python_version(), "started_epoch": round(t0, 1), "seconds": round(time.time() - t0, 2),
                    "finished_epoch": round(time.time(), 1)}
    os.makedirs(UNIT_DIR, exist_ok=True)
    with open(os.path.join(UNIT_DIR, f"{unit}.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(body, f, indent=1, sort_keys=True, ensure_ascii=False, default=repr)
    print(f"[{unit}] done in {body['_run']['seconds']} s", flush=True)
    return body


# ---------------------------------------------------------------- unit: abstract models
def unit_model_a():
    t0 = time.time()
    ga, gb = MA.grammars()
    r = rgd_run(gb, ga, MA.identity_translation(), "c0", "c0", MA.typ_identity, MA.pi_no_ret)
    out = {"A": {"stats": r.stats.as_dict(), "L_before": sorted(gb.language("c0")), "L_after": sorted(r.grammar.language("c0"))}}
    ga2, gb2 = MA.grammars_a2()
    tr = MA.identity_translation()
    pool = candidate_pool(gb2, "c0", MA.typ_identity)
    singles = []
    for c in pool:
        g2 = gb2.with_rule(Rule("s", c.pairs), ["c0"])
        v = accept(gb2, g2, c, "c0", MA.pi_no_ret, MA.typ_identity, provenance="x")
        singles.append({"pairs": sorted(c.pairs), "V4_new_path": v.v4})
    s = b1_run(gb2, "c0", MA.typ_identity, MA.pi_no_ret, 100, 10, 0)
    u = b1u_backward(gb2, "c0", MA.typ_identity, MA.pi_no_ret, [("a", "b", "c")], 0)
    rg = rgd_run(gb2, ga2, tr, "c0", "c0", MA.typ_identity, MA.pi_no_ret)
    tgt = ("a", "b", "c")
    out["A2_two_blocks_needed"] = {"target_path": list(tgt), "single_block_candidates_with_new_path": [x["pairs"] for x in singles if x["V4_new_path"]],
                                   "B1_S": {"accepted": s.stats.n_accept, "new": s.stats.n_new, "target_reached": tgt in s.grammar.language("c0")},
                                   "B1_U": {"accepted": u.accepted, "blocks": u.n_blocks, "evals": u.evals, "target_reached": tgt in u.grammar.language("c0")},
                                   "RGD": {"accepted": rg.stats.n_accept, "new": rg.stats.n_new, "candidates_evaluated": rg.stats.n_candidate, "target_reached": tgt in rg.grammar.language("c0")}}
    return _record("model_a", out, t0)


# ---------------------------------------------------------------- unit: Model C census and H non-vacuity
def unit_model_c():
    t0 = time.time()
    c = ctx(); M, A, B, tr = c["M"], c["A"], c["B"], c["tr"]
    cen = Counter(r.rclass for r in c["res"].values())
    gaps = Counter(g[0] for r in c["res"].values() for g in r.gaps)
    reasons = Counter(r.reason.split(": ", 1)[-1] for r in c["res"].values() if r.rclass == "R6")
    B_nohp = M.grammar_B_H(hp=False)
    pool_aware = candidate_pool(B, T, M.typ, True)
    pool_unaware = candidate_pool(B, T, M.typ, False)
    viol = [x for x in pool_unaware if any(not B.step_ok(*pr) for pr in x.pairs)]
    rej = []
    for x in viol[:200]:
        g2 = B.with_rule(Rule("u", x.pairs), [T])
        v = accept(B, g2, x, T, M.pi_no_retrogression, M.typ, provenance="h-unaware")
        rej.append((v.v1, v.v2, v.nrawviol))
    first = next(iter(viol))
    n_out_state = sum(1 for pr in first.pairs if not B.step_ok(*pr))
    # path constraint: raw (Hp off) vs enforced
    L_hp, L_nohp = B.language(T), B_nohp.language(T)
    out = {"setup": {"window": list(WINDOW), "target_ground_range": list(WIDE), "source_range": list(A_RANGE), "span_max": SPAN_MAX, "n_max": B.n_max,
                     "n_states_A": len(A.omega), "n_states_B": len(B.omega), "n_states_B_in_Hs": len(B.hs), "n_states_B_outside_Hs": len(B.omega - B.hs),
                     "L_A": len(A.language(T)), "L_B_H": len(L_hp), "L_B_without_Hp": len(L_nohp), "paths_removed_by_Hp": len(L_nohp - L_hp),
                     "hs_is_vacuous": B.hs == B.omega, "note": "numbers are for the new model and are not comparable with D001 N0=1476/N1=11916"},
           "residual_census": dict(cen), "gap_kinds": dict(gaps), "R6_reasons": dict(reasons),
           "H_non_vacuity": {
               "1_admissible_candidate_accepted": "see unit_compare / unit_t6 (RGD candidates pass V2 with 0 raw violations)",
               "2_violating_candidates_presented": {"h_unaware_pool_size": len(pool_unaware), "h_aware_pool_size": len(pool_aware),
                                                    "unaware_candidates_containing_pairs_outside_Hs": len(viol), "example_outside_pairs_in_first": n_out_state},
               "3_rejected_by_H": {"tested": len(rej), "all_fail_V2": all(not v2 for _, v2, _ in rej), "min_rawviol": min(r for _, _, r in rej) if rej else None},
               "path_constraint_Hp": {"R5_residuals_path_hard": cen.get("R5", 0), "paths_that_Hp_removes_from_L_B": len(L_nohp - L_hp)}}}
    return _record("model_c", out, t0)


# ---------------------------------------------------------------- unit: B0 / B1-S / B1-U / RGD comparison
def _eval_run(name, g2, extra=None):
    c = ctx()
    L = g2.language(T); L0 = c["L0"]
    tg = set(c["targets"]); new = L - L0
    r = {"method": name, "coverage": round(len(tg & L) / len(tg), 4), "n_covered": len(tg & L), "N0": len(L0), "N1": len(L), "Nnew": len(new), "Nlost": len(L0 - L),
         "Nviol": sum(1 for p in g2.state_paths(T) if violates_H(g2, p)), "Nnew_not_target": len(new - tg),
         "rules_added": len(g2.rules) - len(c["B"].rules), "pairs_added": sum(len(r_.pairs) for r_ in g2.rules[len(c["B"].rules):])}
    if extra:
        r.update(extra)
    return r


def unit_compare(n_seeds=None, s_budgets=None, s_seeds=3):
    quick = bool(os.environ.get("RGD_QUICK"))
    n_seeds = n_seeds or (3 if quick else 10)
    s_budgets = s_budgets or ((5, 20) if quick else (5, 20, 100))
    t0 = time.time()
    c = ctx(); M, A, B, tr = c["M"], c["A"], c["B"], c["tr"]
    out: Dict = {"conditions": {"initial_grammar": "B_H", "H": "Hs window, Hp span<=7, Hf; fixed", "targets": len(c["targets"]),
                                "observation": "identity (state sequence)", "n_max": B.n_max, "typing": "chord pair", "acceptance": "V1-V5 (pi: no D->S)",
                                "candidate_family": "unions of H-aware type blocks, |family| <= 2^k - 1"}}
    blocks = block_list(B, T, M.typ)
    out["conditions"]["k_blocks"] = len(blocks)
    out["B0"] = _eval_run("B0", B)
    # RGD
    t = time.time(); r = rgd_run(B, A, tr, T, T, M.typ, M.pi_no_retrogression); dt = time.time() - t
    out["RGD"] = _eval_run("RGD", r.grammar, {"seconds": round(dt, 2), "candidate_evals": r.stats.n_candidate, "accepted": r.stats.n_accept, "scans": r.stats.n_scan,
                                               "source_paths_scanned": r.stats.n_scan * len(c["src"])})
    rgd_pairs = frozenset().union(*[x.pairs for x in r.grammar.rules[len(B.rules):]])
    out["RGD"]["added_pair_set_size"] = len(rgd_pairs)
    out["RGD"]["blocks_added"] = sum(1 for b in blocks if b <= rgd_pairs)
    out["RGD"]["rules_with_residual_provenance"] = sum(1 for x in r.grammar.rules[len(B.rules):] if x.origin.startswith("residual:"))
    print("[compare] RGD done", flush=True)
    # B1-S (single block candidates) - inherited method, recomputed only on the new model with small budgets
    ss = []
    for b in s_budgets:
        runs = []
        for sd in range(s_seeds):
            t = time.time(); rr = b1_run(B, T, M.typ, M.pi_no_retrogression, b, 10 ** 6, sd); dt = time.time() - t
            runs.append(_eval_run("B1-S", rr.grammar, {"budget": b, "seed": sd, "evals": rr.stats.n_candidate, "accepted": rr.stats.n_accept, "seconds": round(dt, 2)}))
        ss.append({"budget": b, "coverage_mean": round(statistics.mean(x["coverage"] for x in runs), 4), "coverage_min": min(x["coverage"] for x in runs),
                   "rules_mean": statistics.mean(x["rules_added"] for x in runs), "N1_mean": statistics.mean(x["N1"] for x in runs),
                   "seconds_mean": round(statistics.mean(x["seconds"] for x in runs), 2), "runs": runs})
        print(f"[compare] B1-S budget {b} done", flush=True)
    out["B1_S"] = ss
    # B1-U (main: backward elimination), distribution over seeds
    us = []
    for sd in range(n_seeds):
        u = b1u_backward(B, T, M.typ, M.pi_no_retrogression, c["targets"], sd)
        us.append(_eval_run("B1-U", u.grammar, {"seed": sd, "accepted": u.accepted, "coverage_evals": u.evals, "v_evals": u.v_evals, "blocks_added": u.n_blocks,
                                                  "seconds": round(u.seconds, 2), "same_pair_set_as_RGD": (frozenset(u.rule.pairs) == rgd_pairs) if u.rule else None}))
    out["B1_U_backward"] = {"runs": us, "coverage_min": min(x["coverage"] for x in us), "coverage_max": max(x["coverage"] for x in us),
                            "blocks_added_set": sorted({x["blocks_added"] for x in us}), "rules_added_set": sorted({x["rules_added"] for x in us}),
                            "evals_mean": statistics.mean(x["coverage_evals"] for x in us), "seconds_mean": round(statistics.mean(x["seconds"] for x in us), 2),
                            "all_same_pair_set_as_RGD": all(x["same_pair_set_as_RGD"] for x in us)}
    print("[compare] B1-U backward done", flush=True)
    g = b1u_greedy(B, T, M.typ, M.pi_no_retrogression, c["targets"])
    out["B1_U_greedy_lookahead2"] = _eval_run("B1-U-greedy", g.grammar, {"accepted": g.accepted, "coverage_evals": g.evals, "blocks_added": g.n_blocks, "seconds": round(g.seconds, 2), "note": g.note})
    # fine typing (secondary): smaller rules, more of them
    fine = lambda pr: pr
    t = time.time(); rf = rgd_run(B, A, tr, T, T, fine, M.pi_no_retrogression, max_updates=1000); dt = time.time() - t
    out["RGD_fine_typing"] = _eval_run("RGD-fine", rf.grammar, {"seconds": round(dt, 2), "candidate_evals": rf.stats.n_candidate, "accepted": rf.stats.n_accept})
    out["notes"] = {"reachability": "Gen(rho) is a member of the common candidate family (a union of H-aware type blocks), so B1-U can in principle select the same rule; "
                                    "a difference can only be search effort, not reach.",
                    "cost_units": "D003: the counts reported here use DIFFERENT units (RGD: candidate acceptance evaluations; B1-U: target-coverage objective calls). They must not be divided to obtain a reduction rate. Common-unit metrics are in unit metrics."}
    return _record("compare", out, t0)


# ---------------------------------------------------------------- unit: residual dependence
def unit_residual_dependence():
    t0 = time.time()
    c = ctx(); M, A, B, tr = c["M"], c["A"], c["B"], c["tr"]
    byid: Dict[tuple, object] = {}
    for p, r in c["res"].items():
        if r.rclass == "R1":
            sig = tuple(sorted({(m[0][0], m[1][0]) for m in r.missing_steps()}))
            byid.setdefault(sig, r)
    sigs = sorted(byid)
    rows = {}
    for mode in ("full", "first", "types_coarse", "stripped"):
        repaired = empty = 0; sizes = []; viol = 0
        for s in sigs:
            r = byid[s]
            cands = gen_variant(B, r, M.typ, mode)
            if not cands:
                empty += 1; continue
            g2 = B.with_rule(Rule(f"v-{mode}", cands[0].pairs), [T])
            sizes.append(len(cands[0].pairs))
            if g2.admissible(r.image, T):
                repaired += 1
            v = accept(B, g2, cands[0], T, M.pi_no_retrogression, M.typ, provenance=mode)
            viol += (0 if v.v2 else 1)
        rows[mode] = {"signatures": len(sigs), "repairs_own_image": repaired, "no_candidate": empty, "mean_rule_pairs": round(statistics.mean(sizes), 1) if sizes else None, "V2_failures": viol}
    swapped = repaired_other = 0
    for si in sigs:
        for sj in sigs:
            if si == sj:
                continue
            cands = gen_variant(B, byid[sj], M.typ, "full"); swapped += 1
            if cands and B.with_rule(Rule("sw", cands[0].pairs), [T]).admissible(byid[si].image, T):
                repaired_other += 1
    rows["swapped_other_residual"] = {"trials": swapped, "repairs_target": repaired_other}
    # does an unguided search reach the same rule?  B1-U backward result vs union of all RGD candidates
    allpairs = frozenset().union(*[gen_variant(B, byid[s], M.typ, "full")[0].pairs for s in sigs])
    u = [b1u_backward(B, T, M.typ, M.pi_no_retrogression, c["targets"], sd) for sd in range(10)]
    rows["B1_U_reaches_same_rule"] = {"seeds": 10, "same_pair_set_as_union_of_residual_candidates": sum(1 for x in u if x.rule and frozenset(x.rule.pairs) == allpairs),
                                      "blocks_B1U": sorted({x.n_blocks for x in u}), "blocks_residual_union": len({typ for s in sigs for typ in [tuple(m) for m in s]})}
    body = {"signatures": [list(map(list, s)) for s in sigs], "modes": rows,
            "caveat": "Gen returning nothing for a stripped residual is an implementation property, not a proof of necessity; the proved statements are T3(f),(g)."}
    return _record("residual_dependence", body, t0)


# ---------------------------------------------------------------- unit: T6 construction
def unit_t6():
    t0 = time.time()
    c = ctx(); M, A, B, tr = c["M"], c["A"], c["B"], c["tr"]
    out: Dict = {"cases": []}
    L0 = c["L0"]; pre = c["pre"]; tg = set(c["targets"])
    profiles = {"abs_interval": ["abs_interval"], "contour": ["contour"], "always_preserved_group": ["pitch_class", "interval_class", "range", "length_order"],
                "includes_unsupported_harmonic_function": ["harmonic_function"]}
    typings = {"chord_pair": M.typ, "finest(identity)": (lambda pr: pr)}
    # unconstrained references
    refs = {}
    for tn, typ in typings.items():
        r = rgd_run(B, A, tr, T, T, typ, M.pi_no_retrogression, max_updates=1000)
        refs[tn] = (r, r.grammar.language(T))
    for tn, typ in typings.items():
        for pn, props in profiles.items():
            flt = lambda p, res, props=props: M.preserved(p, res.image, props) == "yes"
            cert_p = lambda p, props=props: M.preserved(p, tr.translate(p)[1], props) == "yes"
            t = time.time(); r = rgd_run(B, A, tr, T, T, typ, M.pi_no_retrogression, source_filter=flt, max_updates=1000); dt = time.time() - t
            L1 = r.grammar.language(T); new = L1 - L0
            cl = classify_new_paths(new, pre, cert_p)
            cert_imgs = {q for q, ps in pre.items() if any(cert_p(p) for p in ps)}
            unc_only = set(pre) - cert_imgs
            status_counts = Counter(M.preserved(p, res.image, props) for p, res in c["res"].items() if res.rclass == "R1")
            ref, Lref = refs[tn]
            out["cases"].append({"typing": tn, "profile": pn, "properties": props,
                                 "R1_sources_by_status": dict(status_counts), "certified_images": len(cert_imgs), "uncertified_only_images": len(unc_only),
                                 "accepted": r.stats.n_accept, "Nnew": len(new), "Nlost": len(L0 - L1), "Nviol": r.stats.n_viol, "Nrawviol": r.stats.n_rawviol,
                                 "new_partition": {k: len(v) for k, v in cl.items()},
                                 "certified_images_realized": sum(1 for q in cert_imgs if q in L1), "uncertified_only_images_generated(leak)": len(unc_only & L1),
                                 "uncertified_only_images_not_generated": len(unc_only - L1), "conservative": L0 <= L1,
                                 "unconstrained_Nnew": len(Lref - L0), "unconstrained_accepted": ref.stats.n_accept, "seconds": round(dt, 1)})
            print(f"[t6] {tn} {pn} acc={r.stats.n_accept} new={len(new)}", flush=True)
    return _record("t6", out, t0)


# ---------------------------------------------------------------- unit: direction asymmetry (B -> A) in Model C
def unit_direction():
    t0 = time.time()
    c = ctx(); M, A, B = c["M"], c["A"], c["B"]
    trBA = M.translation_BA()
    r = rgd_run(A, B, trBA, T, T, M.typ, M.pi_no_retrogression_A, repair=M.revoice("A"))
    cls = Counter(residual_of(p, trBA, A, T).rclass for p in sorted(B.state_paths(T), key=repr))
    body = {"stats": r.stats.as_dict(), "by_class": dict(cls), "L_A": len(A.language(T)), "L_B": len(B.language(T)),
            "note": "same direction asymmetry as D001: Unsupported (secondary dominant / tritone substitution) is not used as a resource"}
    return _record("direction", body, t0)


# ---------------------------------------------------------------- unit: common-unit metrics (D003)
def unit_metrics(repeats=None):
    from . import measure_d003 as MD
    quick = bool(os.environ.get("RGD_QUICK"))
    repeats = repeats or (2 if quick else 5)
    t0 = time.time()
    c = ctx(); M, A, B, tr = c["M"], c["A"], c["B"], c["tr"]
    blocks = block_list(B, T, M.typ)
    out: Dict = {"conditions": {"candidate_family": "unions of H-aware type blocks (k=%d)" % len(blocks), "targets": len(c["targets"]),
                                "H": "fixed", "n_max": B.n_max, "observation": "identity", "initial_grammar": "B_H", "repeats_wall": repeats},
                 "metric_definitions": MD.METRICS}
    # information budget: cost of building what each method is given
    t = time.perf_counter()
    for p in c["src"]:
        residual_of(p, tr, B, T)
    scan_s = time.perf_counter() - t
    out["information_budget"] = {"one_residual_scan_seconds": round(scan_s, 3), "source_paths": len(c["src"]),
        "note": "RGD builds residuals itself (counted in 7). B1-U is GIVEN the target path list; the target list c['targets'] = images of the R1/NONE sources, "
                "which was built here with one residual scan over all source paths (cost above). 'with residual/target construction' = run + one scan."}
    runners = {
        "RGD": lambda: rgd_run(B, A, tr, T, T, M.typ, M.pi_no_retrogression).grammar,
        "B1-U backward (seed 0)": lambda: b1u_backward(B, T, M.typ, M.pi_no_retrogression, c["targets"], 0).grammar,
        "B1-U greedy (lookahead 2)": lambda: b1u_greedy(B, T, M.typ, M.pi_no_retrogression, c["targets"]).grammar,
    }
    res = {}
    for name, fn in runners.items():
        g_last, ts = MD.timed(fn, repeats)                # uninstrumented wall times
        ctr = MD.Ctr()
        with MD.instrument(ctr):
            t = time.perf_counter(); g_i = fn(); w = time.perf_counter() - t
        row = MD.summarize(ctr, w, B, g_i, blocks)
        row["11_wall_seconds_median_uninstrumented"] = round(statistics.median(ts), 3)
        row["11_wall_seconds_all"] = [round(x, 3) for x in ts]
        pairs = frozenset().union(*[r.pairs for r in g_i.rules[len(B.rules):]])
        row["added_pair_set_size"] = len(pairs); row["_pairs_key"] = len(pairs)
        row["same_language_as_RGD"] = None
        row["with_target_or_residual_construction_seconds"] = round(statistics.median(ts) + (scan_s if name.startswith("B1-U") else 0.0), 3)
        res[name] = row
        print(f"[metrics] {name} done", flush=True)
    # same added pair sets?
    gr = {n: fn() for n, fn in list(runners.items())[:2]}
    pr = {n: frozenset().union(*[r.pairs for r in g.rules[len(B.rules):]]) for n, g in gr.items()}
    out["same_added_pair_set_RGD_vs_B1U_backward"] = pr["RGD"] == pr["B1-U backward (seed 0)"]
    for r in res.values():
        r.pop("_pairs_key", None); r.pop("same_language_as_RGD", None)
    out["methods"] = res
    out["reading_rules"] = ["Metrics 3,4,5 are different units; their ratio is NOT an 'evaluation reduction rate'.",
                            "Only metrics defined identically for both methods (6 reachability, 8-10 result size, 11 wall time) may be compared directly; "
                            "even then they are finite-model observations, not performance guarantees."]
    return _record("metrics", out, t0)


UNITS = {"model_a": unit_model_a, "model_c": unit_model_c, "compare": unit_compare, "metrics": unit_metrics, "residual_dependence": unit_residual_dependence, "t6": unit_t6, "direction": unit_direction}


def main(which=None):
    t0 = time.time()
    names = [which] if which else list(UNITS)
    for n in names:
        if os.environ.get("RESUME") == "1" and os.path.exists(os.path.join(UNIT_DIR, f"{n}.json")):
            print(f"[run] {n}: skipped (RESUME=1 and result exists)", flush=True)
            continue
        print(f"[run] {n}", flush=True)
        UNITS[n]()
    print(f"[run] total {round(time.time() - t0, 1)} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
