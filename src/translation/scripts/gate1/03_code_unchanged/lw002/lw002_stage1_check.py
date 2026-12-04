#!/usr/bin/env python3
"""UFMT-LW-002 Stage 1 verification (stdlib only; independent of Phase B code).
Everything here is FINITE exhaustive checking. It does not prove general theorems."""
import json, sys, hashlib
from itertools import combinations_with_replacement, product, combinations
from collections import Counter

R = {}          # results
FAILS = []
def rec(sec, key, val, expect=None):
    R.setdefault(sec, {})[key] = val
    if expect is not None and val != expect:
        FAILS.append((sec, key, val, expect))

# ---------- small permutation-group toolkit ----------
def comp(p, q): return tuple(p[i] for i in q)          # (p o q)(i)=p[q[i]]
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
        s.name = name
        s.el = sorted(closure(gens, n)); s.n = len(s.el)
        idx = {g: i for i, g in enumerate(s.el)}
        s.e = idx[tuple(range(n))]
        s.mul = [[idx[comp(a, b)] for b in s.el] for a in s.el]
        s.inv = [idx[inv(a)] for a in s.el]
        s.subs = []
        for k in range(1, s.n+1):
            for c in combinations(range(s.n), k):
                S = set(c)
                if s.e in S and all(s.mul[a][b] in S for a in S for b in S):
                    s.subs.append(frozenset(S))
def cyc(n): return tuple((i+1) % n for i in range(n))
GROUPS = [Grp("Z2", [cyc(2)], 2), Grp("Z3", [cyc(3)], 3), Grp("Z4", [cyc(4)], 4),
          Grp("Z5", [cyc(5)], 5), Grp("Z6", [cyc(6)], 6),
          Grp("Z2xZ2", [(1,0,2,3),(0,1,3,2)], 4), Grp("S3", [(1,0,2),(1,2,0)], 3)]
for g in GROUPS: assert g.n == {"Z2":2,"Z3":3,"Z4":4,"Z5":5,"Z6":6,"Z2xZ2":4,"S3":6}[g.name]

def coset_space(G, H):
    cos = sorted({frozenset(G.mul[g][h] for h in H) for g in range(G.n)}, key=sorted)
    ci = {c: i for i, c in enumerate(cos)}
    act = [[ci[frozenset(G.mul[g][a] for a in c)] for c in cos] for g in range(G.n)]
    return len(cos), act
def gset(G, comps):
    """disjoint union of coset spaces G/H (every G-set is of this form up to iso)"""
    n = 0; act = [[] for _ in range(G.n)]
    for h in comps:
        k, a = coset_space(G, G.subs[h])
        for g in range(G.n): act[g] += [x+n for x in a[g]]
        n += k
    return n, act
def all_gsets(G, cap):
    out = []
    sizes = [G.n // len(H) for H in G.subs]
    for k in range(1, cap+1):
        for c in combinations_with_replacement(range(len(G.subs)), k):
            if sum(sizes[i] for i in c) <= cap: out.append(c)
    return out
def stab(G, yact, nY, y): return frozenset(g for g in range(G.n) if yact[g][y] == y)

def count_maps(nX, Xact, nG, nY, Yact, phi):
    """exhaustive backtracking: all f:X->Y with f(g.x)=phi(g).f(x). returns (#equivariant,#injective)"""
    f = [-1]*nX; res = [0, 0]
    def ok(assigned):
        for x2 in assigned:
            for g in range(nG):
                t = Xact[g][x2]
                if f[t] != -1 and f[t] != Yact[phi[g]][f[x2]]: return False
        return True
    def rec_(x, assigned):
        if x == nX:
            res[0] += 1
            if len(set(f)) == nX: res[1] += 1
            return
        for y in range(nY):
            f[x] = y
            if ok(assigned+[x]): rec_(x+1, assigned+[x])
            f[x] = -1
    rec_(0, [])
    return tuple(res)

# ================= [T1] Theorem A / A' (torsor or G/K -> G-set) =================
sec = "T1_theoremA_Aprime"
tot = 0; bad = 0; noinj_examples = {}; counts = {}
for G in GROUPS:
    cap = 6; idg = list(range(G.n))
    for K in range(len(G.subs)):
        kX, Xact = coset_space(G, G.subs[K])
        for comps in all_gsets(G, cap):
            nY, Yact = gset(G, comps)
            neq, ninj = count_maps(kX, Xact, G.n, nY, Yact, idg)
            stabs = [stab(G, Yact, nY, y) for y in range(nY)]
            p_eq = sum(1 for s in stabs if G.subs[K] <= s)
            p_inj = sum(1 for s in stabs if s == G.subs[K])
            tot += 1
            if (neq, ninj) != (p_eq, p_inj): bad += 1
            if len(G.subs[K]) == 1:           # Theorem A (torsor)
                counts[G.name] = counts.get(G.name, [0, 0]); counts[G.name][0] += 1
                if ninj == 0:
                    counts[G.name][1] += 1
                    noinj_examples.setdefault(G.name, [])
                    if len(noinj_examples[G.name]) < 2: noinj_examples[G.name].append(
                        {"Y_components_G/H_orders_of_H": [len(G.subs[i]) for i in comps], "|Y|": nY})
rec(sec, "cases_checked(G,K,Y)", tot)
rec(sec, "mismatches_vs_prediction(#equiv=#{y:K<=Stab y}, #inj=#{y:Stab y=K})", bad, 0)
rec(sec, "TheoremA_cases_per_group[total,no_injection]", counts)
rec(sec, "no_injection_examples(torsor->Y has no equivariant injection)", noinj_examples)
rec(sec, "scope", "G in {Z2,Z3,Z4,Z5,Z6,Z2xZ2,S3}; every G-set with |Y|<=6 (as sums of G/H); exhaustive backtracking over ALL maps")

# ================= [T2] Theorem B (group homomorphism version) =================
sec = "T2_theoremB_homomorphism"
SRC = [g for g in GROUPS if g.name in ("Z2", "Z3", "Z4", "Z2xZ2")]
DST = [g for g in GROUPS if g.name in ("Z2", "Z3", "Z4", "Z2xZ2", "S3", "Z6")]
nchk = 0; bad = 0; inj_hom = 0; noninj = 0
for G in SRC:
    for H in DST:
        homs = []
        for tup in product(range(H.n), repeat=G.n):
            if all(tup[G.mul[a][b]] == H.mul[tup[a]][tup[b]] for a in range(G.n) for b in range(G.n)):
                homs.append(tup)
        Xact = [[G.mul[g][x] for x in range(G.n)] for g in range(G.n)]   # torsor G
        for phi in homs:
            for comps in all_gsets(H, 6):
                nY, Yact = gset(H, comps)
                neq, ninj = count_maps(G.n, Xact, G.n, nY, Yact, phi)
                p_inj = 0
                for y in range(nY):
                    Sy = stab(H, Yact, nY, y)
                    if all((phi[g] not in Sy) for g in range(G.n) if g != G.e): p_inj += 1
                nchk += 1
                if neq != nY or ninj != p_inj: bad += 1
                if ninj == 0: noninj += 1
rec(sec, "cases_checked(G,H,phi,Y)", nchk)
rec(sec, "mismatches(#equiv=|Y|, #inj=#{y: phi^-1(Stab y)=1})", bad, 0)
rec(sec, "cases_with_no_injective_equivariant_map", noninj)

# ================= [T3] GIS <-> torsor, direction convention =================
sec = "T3_GIS_torsor"
def gis_check(G, intf):
    X = range(G.n); a1 = a1r = a2 = 0
    for r in X:
        for s in X:
            for t in X:
                if G.mul[intf(r,s)][intf(s,t)] != intf(r,t): a1 += 1
                if G.mul[intf(s,t)][intf(r,s)] != intf(r,t): a1r += 1   # reversed-order axiom
    for s in X:
        for i in X:
            if sum(1 for t in X if intf(s,t) == i) != 1: a2 += 1
    return a1, a1r, a2
S3 = [g for g in GROUPS if g.name == "S3"][0]
intL = lambda x, y: S3.mul[S3.inv[x]][y]      # x^-1 y
intR = lambda x, y: S3.mul[y][S3.inv[x]]      # y x^-1
a = gis_check(S3, intL); b = gis_check(S3, intR)
rec(sec, "S3 int(x,y)=x^-1 y  -> (axiom1 viol, reversed-axiom viol, axiom2 viol)", list(a))
rec(sec, "S3 int(x,y)=y x^-1  -> (axiom1 viol, reversed-axiom viol, axiom2 viol)", list(b))
if a[0] != 0 or a[2] != 0: FAILS.append((sec, "S3 x^-1y must satisfy GIS axioms", a, "0,_,0"))
if not (b[0] > 0 and b[1] == 0 and b[2] == 0): FAILS.append((sec, "S3 y x^-1 must violate axiom1 only in stated order", b, ">0,0,0"))
# round trip: GIS -> action -> GIS (S3, int=x^-1 y)
act = {(s, g): [t for t in range(S3.n) if intL(s, t) == g][0] for s in range(S3.n) for g in range(S3.n)}
rightact = all(act[(act[(s, g)], h)] == act[(s, S3.mul[g][h])] for s in range(S3.n) for g in range(S3.n) for h in range(S3.n))
regular = all(len({act[(s, g)] for g in range(S3.n)}) == S3.n for s in range(S3.n))
back = all(([g for g in range(S3.n) if act[(x, g)] == y][0]) == intL(x, y) for x in range(S3.n) for y in range(S3.n))
rec(sec, "S3: s.g := unique t with int(s,t)=g is a RIGHT action", rightact, True)
rec(sec, "S3: that action is simply transitive", regular, True)
rec(sec, "S3: GIS->action->GIS round trip recovers int", back, True)
Z12 = Grp("Z12", [cyc(12)], 12)
rec(sec, "Z12 int=y-x axioms (a1,a1rev,a2 violations)", list(gis_check(Z12, lambda x, y: Z12.mul[Z12.inv[x]][y])))
if gis_check(Z12, lambda x, y: Z12.mul[Z12.inv[x]][y]) != (0, 0, 0): FAILS.append((sec, "Z12", "axioms", "(0,0,0)"))

# ================= [T4] stabilisers on P(Z12) =================
sec = "T4_pcset_stabilisers"
def rot(m, n): return ((m << n) | (m >> (12-n))) & 0xFFF
def inv_set(m, n):
    r = 0
    for i in range(12):
        if m >> i & 1: r |= 1 << ((n-i) % 12)
    return r
T = lambda m: [rot(m, n) for n in range(12)]
TI = lambda m: [rot(m, n) for n in range(12)] + [inv_set(m, n) for n in range(12)]
stT = {m: sum(1 for n in range(12) if rot(m, n) == m) for m in range(4096)}
stD = {m: sum(1 for x in TI(m) if x == m) for m in range(4096)}
freeT = [m for m in range(4096) if stT[m] == 1]
formula = 2**12 - 2**6 - 2**4 + 2**2
rec(sec, "T-free points (trivial stabiliser)", len(freeT), 4020)
rec(sec, "Moebius formula sum mu(k)2^(12/k), k|12 = 2^12-2^6-2^4+2^2", formula, 4020)
orbT = {min(T(m)) for m in range(4096)}
orbD = {min(TI(m)) for m in range(4096)}
rec(sec, "#T-orbits", len(orbT), 352); rec(sec, "#T/I-orbits", len(orbD), 224)
rec(sec, "#T-free orbits", sum(1 for m in orbT if stT[m] == 1), 335)
rec(sec, "#T-non-free orbits", sum(1 for m in orbT if stT[m] > 1), 17)
rec(sec, "T-stabiliser order -> #sets", dict(sorted(Counter(stT.values()).items())))
rec(sec, "T-non-free orbit reps (pc list, stab order)", [[[i for i in range(12) if m >> i & 1], stT[m]] for m in sorted(orbT) if stT[m] > 1])
freeD = [m for m in range(4096) if stD[m] == 1]
rec(sec, "T/I-free points", len(freeD)); rec(sec, "#T/I-free orbits", len({min(TI(m)) for m in freeD}))
rec(sec, "T/I-stabiliser order -> #sets", dict(sorted(Counter(stD.values()).items())))
rec(sec, "all singletons {x} are T-free (embedding image lies in free points)", all(stT[1 << x] == 1 for x in range(12)), True)
# Theorem A applied: injective equivariant Z12 -> P(Z12) exist exactly via free y; verify every y
okA = True
for y in range(4096):
    f = [rot(y, x) for x in range(12)]                       # f(x)=T_x y
    equiv = all(f[(x+n) % 12] == rot(f[x], n) for x in range(12) for n in range(12))
    inj = len(set(f)) == 12
    if not equiv or (inj != (stT[y] == 1)): okA = False
rec(sec, "for all 4096 y: f_y(x)=T_x y equivariant, injective iff y T-free", okA, True)

# ================= [T5] triads: T/I vs PLR =================
sec = "T5_TI_PLR"
def tmask(root, q): return sum(1 << ((root+d) % 12) for d in ((0, 4, 7) if q == "M" else (0, 3, 7)))
TRI = [(r, q) for q in "Mm" for r in range(12)]
tix = {tmask(r, q): i for i, (r, q) in enumerate(TRI)}
def perm_of(fn): return tuple(tix[fn(tmask(r, q))] for (r, q) in TRI)
Tn = [perm_of(lambda m, n=n: rot(m, n)) for n in range(12)]
In = [perm_of(lambda m, n=n: inv_set(m, n)) for n in range(12)]
def plr(kind):
    def f(i):
        r, q = TRI[i]
        if q == "M": r2, q2 = {"P": (r, "m"), "L": ((r+4) % 12, "m"), "R": ((r+9) % 12, "m")}[kind]
        else:        r2, q2 = {"P": (r, "M"), "L": ((r-4) % 12, "M"), "R": ((r+3) % 12, "M")}[kind]
        return tix[tmask(r2, q2)]
    return tuple(f(i) for i in range(24))
P, L, Rr = plr("P"), plr("L"), plr("R")
# voice-leading definition check: exactly one tone changes; by 1,1,2 semitones
def vl_ok(perm, step):
    for i in range(24):
        A = tmask(*TRI[i]); B = tmask(*TRI[perm[i]])
        da = [p for p in range(12) if A >> p & 1 and not B >> p & 1]
        db = [p for p in range(12) if B >> p & 1 and not A >> p & 1]
        if len(da) != 1 or len(db) != 1: return False
        d = (db[0]-da[0]) % 12; d = min(d, 12-d)
        if d != step: return False
    return True
rec(sec, "P,L,R each move exactly one tone by 1,1,2 semitones (independent of the table)", [vl_ok(P, 1), vl_ok(L, 1), vl_ok(Rr, 2)], [True, True, True])
rec(sec, "P,L,R are involutions", all(comp(x, x) == tuple(range(24)) for x in (P, L, Rr)), True)
GTI = closure(Tn + In, 24); GPLR = closure([P, L, Rr], 24)
rec(sec, "|T/I group on 24 triads|", len(GTI), 24); rec(sec, "|PLR group|", len(GPLR), 24)
def regular_on(Gset):
    ident = tuple(range(24))
    return all(sum(1 for i in range(24) if g[i] == i) == 0 for g in Gset if g != ident) and len({g[0] for g in Gset}) == 24
rec(sec, "T/I acts simply transitively (free + transitive)", regular_on(GTI), True)
rec(sec, "PLR acts simply transitively", regular_on(GPLR), True)
comm = sum(1 for a in GTI for b in GPLR if comp(a, b) != comp(b, a))
rec(sec, "non-commuting pairs (T/I element, PLR element)", comm, 0)
noncomm_TI = sum(1 for a in GTI for b in GTI if comp(a, b) != comp(b, a))
rec(sec, "T/I group is NON-abelian (ordered non-commuting pairs)", noncomm_TI > 0, True)
# centralizer of T/I in Sym(24): candidates determined by image of base point (C major=index 0)
x0 = 0; cent = set()
for y in range(24):
    c = [None]*24
    ok = True
    for g in GTI:
        if c[g[x0]] is not None and c[g[x0]] != g[y]: ok = False; break
        c[g[x0]] = g[y]
    if ok and None not in c and len(set(c)) == 24 and all(comp(tuple(c), g) == comp(g, tuple(c)) for g in GTI): cent.add(tuple(c))
rec(sec, "|centralizer of T/I in Sym(24)| (<=24 by base-point argument)", len(cent), 24)
rec(sec, "centralizer of T/I == PLR group (as sets of permutations)", cent == GPLR, True)
# anti-homomorphism: c_a with c_a(x0)=a(x0)
cmap = {a: [p for p in GPLR if p[x0] == a[x0]][0] for a in GTI}
anti = all(comp(cmap[a], cmap[b]) == cmap[comp(b, a)] for a in GTI for b in GTI)
homo = all(comp(cmap[a], cmap[b]) == cmap[comp(a, b)] for a in GTI for b in GTI)
rec(sec, "a -> c_a (c_a(x0)=a(x0)) is an anti-homomorphism", anti, True)
rec(sec, "a -> c_a is also a homomorphism (expected False: group non-abelian)", homo, False)
# dihedral order 24 as perms of 12 points
D12 = closure([cyc(12), tuple((-i) % 12 for i in range(12))], 12)
def ordr(p, n):
    e = tuple(range(n)); q = p; k = 1
    while q != e: q = comp(p, q); k += 1
    return k
hD = dict(sorted(Counter(ordr(p, 12) for p in D12).items()))
hT = dict(sorted(Counter(ordr(p, 24) for p in GTI).items()))
hP = dict(sorted(Counter(ordr(p, 24) for p in GPLR).items()))
rec(sec, "element-order histogram: dihedral(24) / T/I / PLR", [hD, hT, hP]); 
if not (hD == hT == hP): FAILS.append((sec, "histogram", [hD, hT, hP], "equal"))
rec(sec, "PLR group is NOT equal to T/I group as a set of permutations of the 24 triads", len(GTI & GPLR) < 24, True)
rec(sec, "|T/I ∩ PLR| (centre-like overlap)", len(GTI & GPLR))

# ================= [T6] counterexample search for invariants =================
sec = "T6_invariants"
def icv(m):
    ps = [i for i in range(12) if m >> i & 1]; c = [0]*6
    for a, b in combinations(ps, 2):
        d = (b-a) % 12; c[min(d, 12-d)-1] += 1
    return tuple(c)
inv_ok = all(icv(m) == icv(x) for m in range(4096) for x in TI(m))
rec(sec, "ICV invariant under all T_n and I_n, all 4096 sets", inv_ok, True)
rec(sec, "cardinality invariant under T,I (trivial)", all(bin(m).count('1') == bin(x).count('1') for m in range(4096) for x in TI(m)), True)
byicv = {}
for m in range(4096): byicv.setdefault(icv(m), set()).add(min(TI(m)))
zgroups = {k: v for k, v in byicv.items() if len(v) > 1}
card = lambda m: bin(m).count('1')
zpairs = Counter(); mixed = []
for k, v in zgroups.items():
    byc = {}
    for m in v: byc.setdefault(card(m), []).append(m)
    if len(byc) > 1: mixed.append([list(k), sorted(byc)])
    for c, lst in byc.items(): zpairs[c] += len(lst)*(len(lst)-1)//2
rec(sec, "ICV is NOT a complete T/I invariant: #ICV values shared by >1 T/I-class", len(zgroups))
rec(sec, "Z-related (same ICV, same cardinality, different T/I-class) pairs by cardinality", dict(sorted(zpairs.items())))
rec(sec, "ICV values shared by classes of DIFFERENT cardinality (ICV does not even determine size)", mixed)
if len(zgroups) == 0: FAILS.append((sec, "expected Z-relation counterexamples", 0, ">0"))
ex = next((k, sorted(m for m in v if card(m) == 4)) for k, v in zgroups.items() if len({card(m) for m in v}) == 1 and card(next(iter(v))) == 4)
rec(sec, "example 4-note Z-pair (ICV, T/I-class reps as pc lists)", [list(ex[0]), [[i for i in range(12) if m >> i & 1] for m in ex[1]]])
M = tmask(0, "M")
rec(sec, "I_n swaps major/minor quality; T_n preserves it (so 'quality' is T-invariant, not T/I-invariant)",
    [all(TRI[Tn[n][i]][1] == TRI[i][1] for n in range(12) for i in range(24)), all(TRI[In[n][i]][1] != TRI[i][1] for n in range(12) for i in range(24))], [True, True])
# singable-range lemma: #residues n mod 12 reachable by a single global shift t in [lo-min, hi-max]
bad = 0
for span in range(0, 30):
    for w in range(0, 40):
        Lw = w - span
        reach = {t % 12 for t in range(0, Lw+1)} if Lw >= 0 else set()
        pred = min(12, Lw+1) if Lw >= 0 else 0
        if len(reach) != pred: bad += 1
rec(sec, "range lemma: #reachable transposition residues = min(12, W-span+1) (or 0); violations", bad, 0)
# per-note folding breaks interval structure (counterexample)
mel = [60, 64, 67, 72]; hi = 76
shifted = [p+7 for p in mel]; folded = [p-12 if p > hi else p for p in shifted]
ints = lambda s: [b-a for a, b in zip(s, s[1:])]
rec(sec, "counterexample: +7 then per-note octave folding (hi=76) changes interval sequence",
    {"melody": mel, "shifted": shifted, "folded": folded, "ints_orig": ints(mel), "ints_folded": ints(folded), "ints_global_shift": ints(shifted)})
if ints(folded) == ints(mel): FAILS.append((sec, "folding counterexample", "no change", "change"))

R["_summary"] = {"failures": [list(map(str, f)) for f in FAILS], "n_failures": len(FAILS),
                 "note": "finite exhaustive checks only; hand proofs are in the document; Lewin original not consulted"}
out = sys.argv[1] if len(sys.argv) > 1 else "lw002_stage1_results.json"
with open(out, "w", encoding="utf-8") as fh: json.dump(R, fh, ensure_ascii=False, indent=1, sort_keys=True)
print(json.dumps(R["_summary"], ensure_ascii=False, indent=1))
for s in R:
    if s != "_summary": print("==", s, "keys:", len(R[s]))
sys.exit(1 if FAILS else 0)
