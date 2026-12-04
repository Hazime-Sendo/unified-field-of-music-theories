#!/usr/bin/env python3
"""Deterministic Gate 2 result run (stdlib only). Usage: python3 -I run_gate2_results.py [out.json] [phaseb.zip] [gate1_results.json]
No timestamps / hostnames are written into the result JSON (environment goes to a separate file by the caller)."""
import itertools, json, os, sys, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))
from gate2.states import *
from gate2.melody import melody_from_pitches
from gate2 import s3, s4, exchange
from gate2.transforms import *
from gate2.profile import *

out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results", "gate2_results.json")
pb_zip = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "baseline", "ufmt_stage1_phaseB.zip")
g1_json = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "baseline", "gate1_lw003_gate1_results.json")
R = {"module": "ufmt_lw003_gate2", "version": "0.1.0-candidate01", "kind_of_run": "author self-check (same environment); NOT independent verification"}

# 1. baselines (read-only)
g1 = exchange.check_gate1_results(g1_json)
rd = exchange.PhaseBReader(pb_zip)
R["baselines"] = {"phaseB_zip_sha256": exchange.sha256_file(pb_zip), "phaseB_results_json_sha256": exchange.PHASEB_RESULTS_SHA256,
                  "gate1_results_json_sha256": exchange.sha256_file(g1_json), "gate1_zip_sha256_pinned": exchange.GATE1_ZIP_SHA256,
                  "baseline_files_opened_read_only": True}

# 2. S4 full finite sweep with the Gate 2 DP implementation vs Gate 1 numbers
feas = infeas = eq = strict = viol = 0
region = {"A": [0, 0], "B": [0, 0], "C": [0, 0]}
for P in itertools.product(range(12), repeat=3):
    s = max(P) - min(P)
    for U in range(24):
        for nu in range(12):
            r = s4.realize(P, nu, 0, U)
            if r.status != EVALUATED:
                infeas += 1
                continue
            feas += 1
            if r.d_star < r.b_prime:
                viol += 1
            reg = "C" if s > U else ("A" if any((k - nu) % 12 == 0 for k in range(0 - min(P), U - max(P) + 1)) else "B")
            if r.d_star == r.b_prime:
                eq += 1; region[reg][0] += 1
            else:
                strict += 1; region[reg][1] += 1
t = g1["B4_S4"]["lower-bound tightness (information, not a claim)"]
R["S4_finite_sweep"] = {"domain": "len 3, pitch 0..11, L=0, U 0..23, nu 0..11", "cases": feas + infeas, "feasible_R_nonempty": feas, "R_empty": infeas,
                        "D_star_equals_Bprime": eq, "D_star_greater_than_Bprime": strict, "violations_of_D_star_ge_Bprime": viol,
                        "by_region_[equal,strict]": region,
                        "matches_gate1": {"feasible": feas == eq + strict == t["bound tight"] + t["bound strict (D*>bound)"],
                                          "equality": eq == t["bound tight"], "strict": strict == t["bound strict (D*>bound)"],
                                          "infeasible": infeas == t["infeasible(some pc has no representative)"]},
                        "scope_note": "finite check only; U1 (closed form of D*) and U2 (general equality at B'>=1) remain unproved"}

# 3. S3 sweep
tot = same = third = 0
for pmin in range(0, 8):
    for sp in range(0, 8):
        for L in range(-2, 6):
            for W in range(0, 16):
                P = [pmin, pmin + sp]; U = L + W
                a, b = s3.plan_a(P, L, U), s3.plan_b(P, L, U)
                if a is None:
                    assert b is None
                    continue
                tot += 1; same += (a == b)
                K = range(L - pmin, U - pmin - sp + 1)
                key = lambda k: (s3.J2(k, P, L, U), abs(k))
                m = min(key(k) for k in K)
                third += (sum(1 for k in K if key(k) == m) > 1)
R["S3_finite_sweep"] = {"cases_with_nonempty_K": tot, "plan_A_equals_plan_B": same, "plan_A_differs_from_plan_B": tot - same,
                        "cases_needing_third_key_component": third}

# 4. guarantee sweep (assertion inside evaluate_profile)
rnd = random.Random(20261121)
n_checked = n_guar = 0
for _ in range(3000):
    P = melody_from_pitches([rnd.randint(30, 90) for _ in range(rnd.randint(1, 6))], window=(36, 84))
    for t_ in (Transpose(rnd.randint(-30, 30)), Invert(rnd.randint(0, 127)), FitWindowTranspose(36, 84, rnd.choice("AB")),
               OctaveRealize(rnd.randint(-12, 12), 30, 95), Compose(Transpose(3), Transpose(4))):
        o = t_.apply(P)
        if o.status != EVALUATED:
            continue
        prof, _ = evaluate_profile(P, o.output, t_)
        n_checked += 1; n_guar += sum(1 for v in prof.values() if v.status == EVALUATED and v.basis == "guarantee")
R["guarantee_sweep"] = {"seed": 20261121, "applications_checked": n_checked, "guaranteed_verdicts_confirmed": n_guar, "violations": 0}

# 5. case studies (record format = Gate 1 4.6)
P4 = melody_from_pitches([60, 64, 67, 72], window=(60, 76))
cases = {
 "in_domain_transpose7_window_violation": profile_record(P4, Transpose(7)),
 "in_domain_fit_window_planA": profile_record(melody_from_pitches([60, 64, 67, 72], window=(40, 70)), FitWindowTranspose(40, 70, "A")),
 "in_domain_fit_window_planB": profile_record(melody_from_pitches([60, 64, 67, 72], window=(40, 70)), FitWindowTranspose(40, 70, "B")),
 "composition_counterexample_I127_twice": profile_record(melody_from_pitches([60, 64, 67]), Compose(Invert(127), Invert(127))),
 "out_of_domain_K_feasible_empty": profile_record(melody_from_pitches([0, 40]), FitWindowTranspose(0, 10)),
 "out_of_domain_R_empty": profile_record(melody_from_pitches([0, 6, 0]), OctaveRealize(0, 7, 8)),
 "octave_realize_strict_example": profile_record(melody_from_pitches([0, 6, 0]), OctaveRealize(6, 0, 6)),
}
from gate2.melody import Melody, Event
from fractions import Fraction
poly = Melody((Event(Fraction(0), Fraction(2), 60), Event(Fraction(1), Fraction(2), 64)))
pp, pr = evaluate_profile(poly, poly)
cases["out_of_domain_polyphonic"] = {"profile": {k: v.to_dict() for k, v in pp.items()}, "residual": pr}
pi, pir = evaluate_profile(melody_from_pitches([60, 64]), melody_from_pitches([62, 66]))
cases["undefined_missing_window"] = {"profile": {k: v.to_dict() for k, v in pi.items()}, "residual": pir}
pm = rd.melody(1)
cases["phaseB_example_01_transpose2"] = profile_record(pm, Transpose(2), window=(40, 90))
R["cases"] = cases

# 6. Phase B exchange summary (read-only import)
recs = rd.import_tables(); rd.close()
from collections import Counter
R["phaseB_exchange"] = {"maps": dict(Counter((m["table"], m["phaseb_status"], m["status"]) .__repr__() for m in recs["maps"])),
                        "comparisons": dict(Counter((c["table"], c["phaseb_state"], (c["profile_view"] or {}).get("result") or (c["profile_view"] or {}).get("status")).__repr__() for c in recs["comparisons"])),
                        "records": recs}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(R, f, ensure_ascii=False, indent=1, sort_keys=True)
print("wrote", out_path)
print(json.dumps({k: R[k] for k in ("S4_finite_sweep", "S3_finite_sweep", "guarantee_sweep")}, ensure_ascii=False, indent=1))
