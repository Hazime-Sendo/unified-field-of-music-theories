#!/usr/bin/env python3
"""UFMT-LW-003 Gate 1 verification (stdlib only; does not import Phase B code or LW-002 code).
Finite exhaustive / seeded random checks only. They do not prove the general theorems."""
import json, sys, os, random, hashlib, subprocess, tempfile
from fractions import Fraction
from math import gcd, ceil, floor
from itertools import product, combinations
from collections import Counter

SEED = 20261121
HERE = os.path.dirname(os.path.abspath(__file__))
LW002 = os.environ.get("LW002_DIR", os.path.join(HERE, "..", "lw002"))
R = {}; FAILS = []
def rec(sec, key, val, expect=None):
    R.setdefault(sec, {})[key] = val
    if expect is not None and val != expect: FAILS.append((sec, key, val, expect))

# ---------- tiny permutation-group toolkit ----------
def comp(p, q): return tuple(p[i] for i in q)
def inv(p):
    r = [0]*len(p)
    for i, v in enumerate(p): r[v] = i
    return tuple(r)
def closure(gens, n):
    e = tuple(range(n)); S = {e}; fr = [e]
    while fr:
        new = []
        for a in fr:
            for g in gens:
                b = comp(g, a)
                if b not in S: S.add(b); new.append(b)
        fr = new
    return S
class Grp:
    def __init__(s, name, gens, n):
        s.name = name; s.el = sorted(closure(gens, n)); s.n = len(s.el)
        idx = {g: i for i, g in enumerate(s.el)}
        s.e = idx[tuple(range(n))]
        s.mul = [[idx[comp(a, b)] for b in s.el] for a in s.el]
        s.inv = [idx[inv(a)] for a in s.el]
        s.subs = []
        for k in range(1, s.n+1):
            for c in combinations(range(s.n), k):
                S = set(c)
                if s.e in S and all(s.mul[a][b] in S for a in S for b in S): s.subs.append(frozenset(S))
def cyc(n): return tuple((i+1) % n for i in range(n))
GR = {g.name: g for g in [Grp("Z2", [cyc(2)], 2), Grp("Z3", [cyc(3)], 3), Grp("Z4", [cyc(4)], 4), Grp("Z6", [cyc(6)], 6),
      Grp("Z2xZ2", [(1,0,2,3),(0,1,3,2)], 4), Grp("S3", [(1,0,2),(1,2,0)], 3)]}

# ================= A. re-verification of LW-002 (three directions) =================
sec = "A_LW002_recheck"
sums = {}
try:
    for line in open(os.path.join(LW002, "SHA256SUMS.txt"), encoding="utf-8"):
        h, f = line.split(); sums[f] = h
    ok = {f: hashlib.sha256(open(os.path.join(LW002, f), "rb").read()).hexdigest() == h for f, h in sums.items()}
    rec(sec, "LW-002 file hashes match SHA256SUMS.txt", ok, {f: True for f in sums})
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "out.json")
        pr = subprocess.run([sys.executable, "-I", os.path.join(LW002, "lw002_stage1_check.py"), out], capture_output=True, text=True)
        a = json.load(open(out)); b = json.load(open(os.path.join(LW002, "lw002_stage1_results.json")))
        rec(sec, "LW-002 script exit code (0 = no failures)", pr.returncode, 0)
        rec(sec, "LW-002 rerun JSON identical to shipped results JSON", a == b, True)
    R0 = b["T4_pcset_stabilisers"]
except FileNotFoundError as ex:
    FAILS.append((sec, "LW-002 files missing", str(ex), "present")); R0 = {}
# independent derivation (Burnside / inclusion-exclusion) of orbit counts, compared with the results file
rot_sum = sum(2**gcd(n, 12) for n in range(12))            # gcd(0,12)=12
refl_sum = sum(2**(7 if n % 2 == 0 else 6) for n in range(12))
rec(sec, "Burnside #T-orbits = (1/12) sum 2^gcd(n,12)", rot_sum // 12, 352)
rec(sec, "Burnside #T/I-orbits", (rot_sum + refl_sum) // 24, 224)
free = 2**12 - 2**6 - 2**4 + 2**2
rec(sec, "inclusion-exclusion T-free points", free, 4020)
rec(sec, "T-free orbits = free/12", free // 12, 335)
rec(sec, "T-non-free orbits = 352-335", 352 - 335, 17)
if R0:
    rec(sec, "results file agrees with the independent derivation",
        [R0["#T-orbits"], R0["#T/I-orbits"], R0["T-free points (trivial stabiliser)"], R0["#T-free orbits"], R0["#T-non-free orbits"]],
        [352, 224, 4020, 335, 17])
# Theorem B equivalence: phi^-1(S)={e}  <=>  ker phi={e} and im(phi) ∩ S={e}, for EVERY subgroup S of H
n_chk = 0; bad = 0
for gn in ("Z2", "Z3", "Z4", "Z2xZ2", "S3"):
    G = GR[gn]
    for hn in GR:
        H = GR[hn]
        for tup in product(range(H.n), repeat=G.n):
            if not all(tup[G.mul[a][b]] == H.mul[tup[a]][tup[b]] for a in range(G.n) for b in range(G.n)): continue
            ker = [g for g in range(G.n) if tup[g] == H.e]; im = {tup[g] for g in range(G.n)}
            for S in H.subs:
                lhs = [g for g in range(G.n) if tup[g] in S] == [G.e] if G.e == 0 else (set(g for g in range(G.n) if tup[g] in S) == {G.e})
                rhs = (set(ker) == {G.e}) and (im & set(S) == {H.e})
                n_chk += 1
                if lhs != rhs: bad += 1
rec(sec, "Theorem B equivalence checked on (G,H,phi,S) cases", n_chk)
rec(sec, "Theorem B equivalence violations", bad, 0)
# GIS conventions on non-abelian S3
S3 = GR["S3"]; X = range(S3.n)
intR = lambda x, y: S3.mul[S3.inv[x]][y]                      # (A) right torsor: x.g = y  <=>  int(x,y)=g,  x.g = xg
lact = lambda g, x: S3.mul[x][S3.inv[g]]                      # derived left action g.x := x g^-1
ax1 = lambda f: sum(1 for r in X for s in X for t in X if S3.mul[f(r, s)][f(s, t)] != f(r, t))
ax1r = lambda f: sum(1 for r in X for s in X for t in X if S3.mul[f(s, t)][f(r, s)] != f(r, t))
uniq = lambda pred: [g for g in X if pred(g)]
intB = lambda x, y: uniq(lambda g: lact(g, y) == x)[0]       # (B) left action: int(x,y)= the g with g.y = x
intC = lambda x, y: uniq(lambda g: lact(g, x) == y)[0]       # (C) left action: int(x,y)= the g with g.x = y
rec(sec, "(A) int=x^-1y satisfies axiom I (violations)", ax1(intR), 0)
rec(sec, "(B) int(x,y)=g with g.y=x equals (A) on all 36 pairs", all(intB(x, y) == intR(x, y) for x in X for y in X), True)
rec(sec, "(C) int(x,y)=g with g.x=y: axiom I violations (expected >0)", ax1(intC) > 0, True)
rec(sec, "(C) satisfies the reversed-order axiom int(s,t)int(r,s)=int(r,t)", ax1r(intC), 0)
rec(sec, "(C) equals (A)^-1 pointwise: int_C(x,y) = int_A(x,y)^-1", all(intC(x, y) == S3.inv[intR(x, y)] for x in X for y in X), True)

# ================= B. theorems S1-S4 =================
def Delta(P): return tuple(b-a for a, b in zip(P, P[1:]))
def T(P, k): return tuple(p+k for p in P)
def ic(d): d = abs(d) % 12; return min(d, 12-d)

sec = "B1_S1"
BOX = [P for n in range(1, 5) for P in product(range(6), repeat=n)]
ok1 = all(Delta(T(P, k)) == Delta(P) for P in BOX for k in range(-7, 8))
rec(sec, "S1 Delta(T_k P)=Delta(P): melodies (len1-4, pitch 0..5) x k in -7..7", ok1, True)
groups = {}
for P in BOX: groups.setdefault((len(P), Delta(P)), []).append(P)
conv = all(len({Q[0]-P0[0] for Q in g for P0 in [g[0]]}) == len(g) and all(T(P0, Q[0]-P0[0]) == Q for Q in g for P0 in [g[0]]) for g in groups.values())
rec(sec, "converse: same Delta => related by a unique T_k (all groups in the box)", conv, True)
rec(sec, "T_j T_k = T_{j+k}, T_0 = id, T_k injective in k (box)", all(T(T(P, j), k) == T(P, j+k) and T(P, 0) == P for P in BOX for j in range(-3, 4) for k in range(-3, 4)) and all(T(P, j) != T(P, k) for P in BOX[:200] for j in range(-3, 4) for k in range(-3, 4) if j != k), True)
pcs = lambda P: tuple(p % 12 for p in P)
two = list(product(range(24), repeat=2))
same_pc_diff_int = sum(1 for P in two for Q in two if P < Q and pcs(P) == pcs(Q) and Delta(P) != Delta(Q))
rec(sec, "pitch-class sequence does NOT determine absolute intervals: #pairs (len2, pitch 0..23)", same_pc_diff_int > 0, True)
rec(sec, "counterexample", {"P": [60, 64], "Q": [60, 76], "pc": [pcs((60, 64)), pcs((60, 76))], "Delta": [Delta((60, 64)), Delta((60, 76))]})
rec(sec, "pc sequence determines Delta mod 12", all(tuple(d % 12 for d in Delta(P)) == tuple(d % 12 for d in Delta(Q)) for P in two for Q in two if pcs(P) == pcs(Q)), True)
rec(sec, "absolute T_k vs pc-level: T_k and T_{k+12} give same pcs but different melodies", T((60, 64), 7) != T((60, 64), 19) and pcs(T((60, 64), 7)) == pcs(T((60, 64), 19)), True)

sec = "B2_S2"
cases = 0; bad = 0; badK = 0; badres = 0
for L in range(8):
    for U in range(8):
        for P in [P for n in range(1, 4) for P in product(range(8), repeat=n)]:
            feas = [k for k in range(-20, 21) if all(L <= p+k <= U for p in P)]
            a, b = L-min(P), U-max(P); s = max(P)-min(P)
            cases += 1
            if bool(feas) != (s <= U-L): bad += 1
            if feas != list(range(a, b+1)): badK += 1
            if feas and len(feas) != U-L-s+1: bad += 1
rec(sec, "S2 cases (L,U in 0..7, melodies len1-3, pitch 0..7)", cases)
rec(sec, "feasible <=> span <= U-L (violations)", bad, 0)
rec(sec, "feasible set == [L-pmin, U-pmax] exactly (violations)", badK, 0)
badres = 0
for s in range(30):
    for w in range(40):
        K = range(0 - 0, w-s+1) if w >= s else range(0)
        if len({k % 12 for k in K}) != min(12, max(0, w-s+1)): badres += 1
rec(sec, "residues mod 12 reachable = min(12,U-L-s+1) (violations)", badres, 0)
fr = [k for k in range(-5, 6) if all(Fraction(1, 2) <= p+k <= Fraction(3, 2) for p in (0, 1))]
rec(sec, "real endpoints: span<=U-L is NOT sufficient (L=1/2,U=3/2, P=(0,1)): span, width, feasible k", [1, 1, fr])

sec = "B3_S3"
def argmin(vals): m = min(vals.values()); return sorted(k for k, v in vals.items() if v == m)
def nearest_in_K(kr, a, b):
    if kr <= a: return [a]
    if kr >= b: return [b]
    lo, hi = floor(kr), ceil(kr)
    if lo == hi: return [lo]
    dl, dh = kr-lo, hi-kr
    return [lo] if dl < dh else [hi] if dh < dl else [lo, hi]
n_c = 0; v = Counter()
for L in range(0, 9):
    for U in range(L, 12):
        for P in [P for n in range(1, 4) for P in product(range(10), repeat=n)]:
            a, b = L-min(P), U-max(P)
            if a > b: continue
            K = range(a, b+1); n_c += 1
            J1 = {k: abs(k) for k in K}
            J2 = {k: abs(min(P)+max(P)+2*k-(L+U)) for k in K}
            J3 = {k: -min(min(P)+k-L, U-max(P)-k) for k in K}
            J4 = {k: sum((2*(p+k)-(L+U))**2 for p in P) for k in K}
            f1 = [0] if a <= 0 <= b else [b] if b < 0 else [a]
            f2 = [(a+b)//2] if (a+b) % 2 == 0 else [(a+b-1)//2, (a+b+1)//2]
            f4 = nearest_in_K(Fraction(L+U, 2)-Fraction(sum(P), len(P)), a, b)
            if argmin(J1) != f1: v["J1_formula"] += 1
            if len(argmin(J1)) != 1: v["J1_not_unique"] += 1
            if argmin(J2) != f2: v["J2_formula"] += 1
            if argmin(J3) != f2: v["J3_formula_or_J2!=J3"] += 1
            if argmin(J4) != f4: v["J4_formula"] += 1
            m4 = argmin(J4)
            if not (len(m4) == 1 or (len(m4) == 2 and m4[1] == m4[0]+1)): v["J4_not_unique_or_adjacent_pair"] += 1
            if (len(argmin(J2)) == 2) != ((b-a+1) % 2 == 0): v["tie_iff_|K|_even"] += 1
rec(sec, "S3 feasible cases checked", n_c)
rec(sec, "violations by claim (all must be absent)", dict(v), {})

sec = "B4_S4"
BX = [P for n in range(2, 5) for P in product(range(6), repeat=n)]
bad = 0; contour_changed_ic_kept = 0; iff_bad = 0
for P in BX:
    for m in product((-1, 0, 1), repeat=len(P)):
        for k in (0, 5):
            Q = tuple(p+k+12*mi for p, mi in zip(P, m))
            dP, dQ = Delta(P), Delta(Q)
            if any(dQ[i]-dP[i] != 12*(m[i+1]-m[i]) for i in range(len(dP))): bad += 1
            if (dQ == dP) != (len(set(m)) == 1): iff_bad += 1
            if tuple(ic(d) for d in dQ) != tuple(ic(d) for d in dP): bad += 1
            sg = lambda d: (d > 0)-(d < 0)
            if tuple(map(sg, dQ)) != tuple(map(sg, dP)): contour_changed_ic_kept += 1
rec(sec, "interval change formula Delta'_i-Delta_i = 12(m_{i+1}-m_i); ic sequence kept (violations)", bad, 0)
rec(sec, "Delta preserved <=> m constant (violations)", iff_bad, 0)
rec(sec, "cases where per-note octave change keeps ic and pc but CHANGES contour", contour_changed_ic_kept > 0, True)
def dstar(P, n, L, U):
    ch = []
    for p in P:
        c = [m for m in range(-12, 13) if L <= p+n+12*m <= U]
        if not c: return None
        ch.append(c)
    cost = {m: 0 for m in ch[0]}
    for c in ch[1:]:
        cost = {m: min(v+abs(m-m0) for m0, v in cost.items()) for m in c}
    return min(cost.values())
def dstar_bf(P, n, L, U):
    ch = [[m for m in range(-4, 5) if L <= p+n+12*m <= U] for p in P]
    if any(not c for c in ch): return None
    return min(sum(abs(m[i+1]-m[i]) for i in range(len(m)-1)) for m in product(*ch))
bf_bad = 0; bf_n = 0
for P in product(range(12), repeat=3):
    for U in (7, 11, 13, 17, 23):
        for n in (0, 5, 7):
            bf_n += 1
            if dstar(P, n, 0, U) != dstar_bf(P, n, 0, U): bf_bad += 1
rec(sec, "DP min-distortion vs brute force (cases)", bf_n); rec(sec, "DP vs brute force mismatches", bf_bad, 0)
viol = Counter(); tight = Counter(); tot = 0
for P in product(range(12), repeat=3):
    s = max(P)-min(P)
    for U in range(0, 24):
        for n in range(12):
            d = dstar(P, n, 0, U); tot += 1
            K = range(0-min(P), U-max(P)+1)
            uni = any((k-n) % 12 == 0 for k in K)
            if d is None:
                if U >= 11: viol["infinite_with_U-L>=11"] += 1
                tight["infeasible(some pc has no representative)"] += 1; continue
            if (d == 0) != uni: viol["D=0 <=> uniform residue feasible"] += 1
            bound = ceil((s-U)/12) if s > U else (0 if uni else 1)
            if d < bound: viol["lower bound"] += 1
            tight["bound tight" if d == bound else "bound strict (D*>bound)"] += 1
rec(sec, "S4 optimisation cases (len3, pitch 0..11, L=0, U 0..23, n 0..11)", tot)
rec(sec, "violations (must be empty)", dict(viol), {})
rec(sec, "lower-bound tightness (information, not a claim)", dict(tight))
rec(sec, "if U-L>=11 every melody has a pc-preserving in-range realization", all(dstar(P, n, 0, 11) is not None for P in product(range(12), repeat=2) for n in range(12)), True)

# ================= C. preservation profile: reference semantics + composition =================
sec = "C_profile"
sg = lambda d: (d > 0)-(d < 0)
PROPS = {"pitch_class": lambda P, Q: pcs(P) == pcs(Q), "abs_interval": lambda P, Q: Delta(P) == Delta(Q),
         "interval_class": lambda P, Q: tuple(map(ic, Delta(P))) == tuple(map(ic, Delta(Q))),
         "contour": lambda P, Q: tuple(map(sg, Delta(P))) == tuple(map(sg, Delta(Q)))}
def Tk(k): return lambda P: T(P, k)
def Ic(c): return lambda P: tuple(c-p for p in P)
rnd = random.Random(SEED)
def rmel(): return tuple(rnd.randint(36, 84) for _ in range(rnd.randint(2, 9)))
viol = Counter(); seen = Counter()
for _ in range(3000):
    P = rmel(); k = rnd.randint(-14, 14); c = rnd.randint(0, 127)
    Q = Tk(k)(P)
    for nm in ("abs_interval", "interval_class", "contour"):
        if not PROPS[nm](P, Q): viol["T_"+nm] += 1
    if PROPS["pitch_class"](P, Q) != (k % 12 == 0): viol["T_pc"] += 1
    Q = Ic(c)(P); const = len(set(P)) == 1
    if not PROPS["interval_class"](P, Q): viol["I_ic"] += 1
    if PROPS["abs_interval"](P, Q) != all(d == 0 for d in Delta(P)): viol["I_abs"] += 1
    if PROPS["contour"](P, Q) != all(d == 0 for d in Delta(P)): viol["I_contour"] += 1
    if all(d == 0 for d in Delta(P)): seen["constant_melody_edge"] += 1
rec(sec, "seeded random check (3000 melodies, seed=%d) of the property table for T_k and I_c; violations" % SEED, dict(viol), {})
rec(sec, "edge: constant melodies make I_c 'Preserved' for abs_interval/contour (status depends on the input pair)", seen["constant_melody_edge"] > 0, True)
# transitivity of equality-type properties and non-functoriality of the profile
trans_bad = 0; nonfunc = 0; tested = 0
Fs = [Tk(3), Tk(-5), Ic(60), Ic(71), Tk(12)]
for _ in range(2000):
    P = rmel(); F1, F2 = rnd.choice(Fs), rnd.choice(Fs)
    Q, W = F1(P), F2(F1(P))
    for nm, f in PROPS.items():
        if f(P, Q) and f(Q, W) and not f(P, W): trans_bad += 1
        if (not f(P, Q)) and (not f(Q, W)) and f(P, W): nonfunc += 1
        tested += 1
rec(sec, "Preserved at both steps => Preserved for composite (violations; equality-type properties)", trans_bad, 0)
rec(sec, "Changed at both steps yet composite Preserved occurs (profile is NOT determined by step profiles)", nonfunc > 0, True)
ex = (60, 64, 67); I1 = Ic(127)
rec(sec, "counterexample: I_127 twice on (60,64,67): contour step1/step2/composite",
    [PROPS["contour"](ex, I1(ex)), PROPS["contour"](I1(ex), I1(I1(ex))), PROPS["contour"](ex, I1(I1(ex)))], [False, False, True])

# path comparison example: fold-then-transpose vs transpose-then-fold (non-commuting)
def fold(P, lo=60): return tuple(lo + (p-lo) % 12 for p in P)
ex = (60, 64, 67, 72)
w1 = Tk(7)(fold(ex)); w2 = fold(Tk(7)(ex))
rec(sec, "path example: T7 after fold / fold after T7 (window [60,71])", [list(w1), list(w2)], [[67, 71, 74, 67], [67, 71, 62, 67]])
rec(sec, "same endpoints compared: exact -> differ ; pc-sequence -> agree ; Delta -> differ", [w1 == w2, pcs(w1) == pcs(w2), Delta(w1) == Delta(w2)], [False, True, False])

# ================= D. harmony: set-valued interpretation (toy diatonic model) =================
sec = "D_harmony_toy"
ROOTS = (0, 2, 4, 5, 7, 9, 11); QUAL = ("M", "m", "m", "M", "M", "m", "d")
DEG = {"M": (0, 4, 7), "m": (0, 3, 7), "d": (0, 3, 6)}
def mask(root, q): return frozenset((root+d) % 12 for d in DEG[q])
def interp(S, K): return frozenset(i for i in range(7) if mask((K+ROOTS[i]) % 12, QUAL[i]) == S)
ALL = [frozenset(i for i in range(12) if m >> i & 1) for m in range(4096)]
inv_ok = all(interp(frozenset((x+n) % 12 for x in S), (K+n) % 12) == interp(S, K) for S in ALL for K in range(12) for n in range(12))
rec(sec, "key-relative interpretation is transposition-INVARIANT: I(S+n,K+n)=I(S,K) (all 4096 x 12 x 12)", inv_ok, True)
fib = Counter(sum(len(interp(S, K)) for K in range(12)) for S in ALL)
rec(sec, "forgetting the key: #(key,degree) readings per pc-set -> #sets", dict(sorted(fib.items())), {0: 4060, 1: 12, 3: 24})
rec(sec, "interpretation never empty-then-unique-forced: max readings in one key", max(len(interp(S, K)) for S in ALL for K in range(12)), 1)
rec(sec, "scope", "toy major-key diatonic-triad model for checking the SET-VALUED / key-forgetting design; NOT a UFMT harmony rule")

R["_summary"] = {"failures": [list(map(str, f)) for f in FAILS], "n_failures": len(FAILS), "seed": SEED, "python": sys.version.split()[0],
                 "note": "finite exhaustive and seeded random checks only; hand proofs are in the document; Lewin original not consulted"}
out = sys.argv[1] if len(sys.argv) > 1 else "lw003_gate1_results.json"
json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
print(json.dumps(R["_summary"], ensure_ascii=False, indent=1))
sys.exit(1 if FAILS else 0)
