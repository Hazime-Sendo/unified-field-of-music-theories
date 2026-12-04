#!/usr/bin/env python3
"""Brute-force recomputation of the S4 and related numbers (independent of the DP code).
Stdlib only, deterministic. Does NOT modify the Gate 1 script/results.
Usage: python3 lw003_audit_recompute.py <dir containing lw003_gate1_check.py + results> <dir of lw002> <out.json>
"""
import sys, os, json, subprocess, hashlib, platform, tempfile
from itertools import product
from math import ceil
G1 = os.path.abspath(sys.argv[1]); LW2 = os.path.abspath(sys.argv[2]); OUT = sys.argv[3]
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
R = {}; FAILS = []
def rec(k, v, expect=None):
    R[k] = v
    if expect is not None and v != expect: FAILS.append(k)

# 1. rerun the ORIGINAL Gate 1 script in a temp dir (same environment) and compare with the shipped results
tmp = tempfile.mkdtemp()
out1 = os.path.join(tmp, "rerun.json")
env = dict(os.environ, LW002_DIR=LW2)
p = subprocess.run([sys.executable, "-I", os.path.join(G1, "lw003_gate1_check.py"), out1], capture_output=True, text=True, env=env)
rec("original script exit code", p.returncode, 0)
shipped = os.path.join(G1, "lw003_gate1_results.json")
rec("rerun JSON byte-identical to shipped results", open(out1, "rb").read() == open(shipped, "rb").read(), True)
rec("sha256 shipped results", sha(shipped)); rec("sha256 rerun results", sha(out1))
d = json.load(open(out1, encoding="utf-8"))
rec("n_failures in rerun", d["_summary"]["n_failures"], 0)

# 2. S1-S3 numbers taken from the rerun file
rec("S2 cases", d["B2_S2"]["S2 cases (L,U in 0..7, melodies len1-3, pitch 0..7)"], 37376)
rec("S3 feasible cases", d["B3_S3"]["S3 feasible cases checked"], 35648)
rec("S1 checks all True", [v for k, v in d["B1_S1"].items() if isinstance(v, bool)] == [True]*len([1 for v in d["B1_S1"].values() if isinstance(v, bool)]), True)
rec("S2 violation entries", {k: v for k, v in d["B2_S2"].items() if "violations" in k}, {k: 0 for k in d["B2_S2"] if "violations" in k})
rec("S3 violations", d["B3_S3"]["violations by claim (all must be absent)"], {})

# 3. LW-002 inheritance (from rerun + direct hash check)
A = d["A_LW002_recheck"]
rec("LW-002 inheritance [orbits, T/I orbits, T-free points, free orbits, non-free]", A["results file agrees with the independent derivation"], [352, 224, 4020, 335, 17])
rec("LW-002 hashes", A["LW-002 file hashes match SHA256SUMS.txt"], {"README.md": True, "lw002_stage1_check.py": True, "lw002_stage1_results.json": True})

# 4. S4: independent recomputation (brute force over per-note octave choices, NOT the DP of the original script)
def dstar_bf(P, n, U):
    ch = []
    for q in P:
        c = [m for m in range(-3, 4) if 0 <= q+n+12*m <= U]
        if not c: return None
        ch.append(c)
    return min(sum(abs(m[i+1]-m[i]) for i in range(len(m)-1)) for m in product(*ch))
tot = feas = tight = strict = 0
reg = {"A: s<=U and uniform residue exists (D*=0, bound 0)": [0, 0],
       "B: s<=U and no uniform residue (bound 1)": [0, 0],
       "C: s>U (bound ceil((s-U)/12))": [0, 0]}
bad = 0
for P in product(range(12), repeat=3):
    s = max(P)-min(P)
    for U in range(24):
        for n in range(12):
            tot += 1
            d_ = dstar_bf(P, n, U)
            if d_ is None: continue
            feas += 1
            uni = any((k-n) % 12 == 0 for k in range(-min(P), U-max(P)+1))
            if s > U: b = ceil((s-U)/12); key = "C: s>U (bound ceil((s-U)/12))"
            elif uni: b = 0; key = "A: s<=U and uniform residue exists (D*=0, bound 0)"
            else: b = 1; key = "B: s<=U and no uniform residue (bound 1)"
            if d_ < b or (d_ == 0) != uni: bad += 1
            t = d_ == b
            tight += t; strict += (not t); reg[key][0 if t else 1] += 1
rec("S4 total cases", tot, 497664)
rec("S4 feasible (in-range realisation exists)", feas, 321840)
rec("S4 bound tight", tight, 305252)
rec("S4 bound strict (D* > bound)", strict, 16588)
rec("S4 claim violations (D*=0 <=> uniform; D*>=bound)", bad, 0)
rec("S4 breakdown by regime [tight, strict]", reg)
o = d["B4_S4"]["lower-bound tightness (information, not a claim)"]
rec("original results agree with independent recomputation", [o["bound tight"], o["bound strict (D*>bound)"]] == [tight, strict], True)

# 5. composition counterexample (I_127 twice on (60,64,67)) recomputed from scratch
sg = lambda x: (x > 0)-(x < 0)
Dl = lambda P: tuple(b-a for a, b in zip(P, P[1:]))
cont = lambda P: tuple(map(sg, Dl(P)))
I = lambda P: tuple(127-p for p in P)
P0 = (60, 64, 67); P1 = I(P0); P2 = I(P1)
rec("composition counterexample: contour preserved step1, step2, composite", [cont(P0) == cont(P1), cont(P1) == cont(P2), cont(P0) == cont(P2)], [False, False, True])
rec("path example fold/transpose", None)
fold = lambda P: tuple(60+(p-60) % 12 for p in P); T = lambda P, k: tuple(p+k for p in P)
w1 = T(fold((60, 64, 67, 72)), 7); w2 = fold(T((60, 64, 67, 72), 7))
rec("path example fold/transpose", [list(w1), list(w2)], [[67, 71, 74, 67], [67, 71, 62, 67]])

# 6. S3: lexicographic key (J, |k|, k) is a total order -> always exactly one output (checked on all S3 feasible cases of the original box)
cnt = 0; nonuniq = 0
for L in range(0, 9):
    for U in range(L, 12):
        for n in (1, 2, 3):
            for P in product(range(10), repeat=n):
                a, b = L-min(P), U-max(P)
                if a > b: continue
                K = range(a, b+1); m2 = L+U
                J2 = lambda k: abs(min(P)+max(P)+2*k-m2)   # 2*J2
                best = sorted(K, key=lambda k: (J2(k), abs(k), k))
                cnt += 1
                ties = [k for k in K if (J2(k), abs(k)) == (J2(best[0]), abs(best[0]))]
                if len(ties) > 1 and sorted(ties)[0] != best[0]: nonuniq += 1
rec("S3 lexicographic (J2,|k|,k): cases", cnt, 35648); rec("S3 lexicographic: cases with ambiguous output", nonuniq, 0)
# J1 is always unique, so the lexicographic key (J1, J2, ...) collapses to J1 -> checked
u = 0
for a in range(-6, 7):
    for b in range(a, 7):
        sols = [k for k in range(a, b+1) if abs(k) == min(abs(x) for x in range(a, b+1))]
        u += len(sols) > 1
rec("J1 minimiser non-unique intervals (must be 0)", u, 0)

R["_env"] = {"python": sys.version.split()[0], "platform": platform.platform(), "machine": platform.machine(),
             "this_script_sha256": sha(__file__), "gate1_script_sha256": sha(os.path.join(G1, "lw003_gate1_check.py")),
             "kind_of_rerun": "same environment as the original run; NOT an independent rerun"}
R["_summary"] = {"n_failures": len(FAILS), "failures": FAILS}
json.dump(R, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
print(json.dumps(R["_summary"], ensure_ascii=False)); sys.exit(1 if FAILS else 0)
