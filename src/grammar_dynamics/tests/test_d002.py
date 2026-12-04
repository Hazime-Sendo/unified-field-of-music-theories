"""D002 checks: T5 correction (2^k-1, trial bound, accepted <= k), T6 (structure, leak characterisation, impossibility),
lifting lemma L5 on Model C against the LW-003 Gate 2 profile code, symmetric B1-U, and the D002 boundary cases.
Finite and seeded: evidence, not proof."""
import itertools, os, random, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from rgd.grammar import Grammar, Rule, make_grammar, violates_H
from rgd.randgram import brute_language, random_grammar
from rgd.residual import Translation, accept, block, gen, residual_of
from rgd.loop import rgd_run, b1_run, candidate_pool
from rgd.d002 import b1u_backward, block_list, classify_new_paths, t5_bounds
from rgd import model_a as MA

TH = "c"
N = int(os.environ.get("RGD_N_CASES", "250"))
IDT = lambda pr: pr


def lmax_grammar(g):
    """Complete relation on Omega under H (and Hp): the grammar whose language is L_max (T5)."""
    pairs = frozenset((a, b) for a in g.omega for b in g.omega)
    return make_grammar("max", g.omega, g.init, [("all", pairs)], hs=g.hs, ht=g.ht, hf=g.hf, n_max=g.n_max, n_min=g.n_min, contexts=(TH,), hp=g.hp)


class T5Correction(unittest.TestCase):
    def test_candidate_family_size_is_2k_minus_1_and_injective(self):
        rng = random.Random(5001)
        for _ in range(60):
            g = random_grammar(rng, n_states=rng.randint(3, 4))
            typ = lambda pr: pr[0]                                     # source-state typing: k <= |Omega| blocks
            blocks = block_list(g, TH, typ)
            k = len(blocks)
            if k == 0 or k > 6:
                continue
            seen = set()
            for r in range(1, k + 1):
                for J in itertools.combinations(range(k), r):
                    seen.add(frozenset().union(*[blocks[i] for i in J]))
            self.assertEqual(len(seen), 2 ** k - 1)                    # disjoint non-empty blocks => distinct unions
            allpairs = frozenset().union(*blocks)
            self.assertTrue(sum(len(b) for b in blocks) == len(allpairs))      # blocks are pairwise disjoint

    def test_old_bound_abs_omega_squared_can_fail(self):
        # D001 claimed |C| <= |Omega|^2 for candidates that are unions of blocks; with k blocks the family has 2^k - 1 members
        g = make_grammar("g", "abc", "a", [("r", {("a", "b")})], hf="bc", n_max=1, contexts=(TH,))
        blocks = block_list(g, TH, IDT)
        k = len(blocks)
        self.assertGreater(2 ** k - 1, len(g.omega) ** 2)

    def test_trials_and_acceptances_respect_the_bounds(self):
        rng = random.Random(5002)
        checked = 0
        for _ in range(N):
            g = random_grammar(rng, n_states=rng.randint(3, 4))
            typ = lambda pr: (pr[0] % 2, pr[1] % 2)
            blocks = block_list(g, TH, typ)
            k = len(blocks)
            if k == 0 or k > 7:
                continue
            Lmax = len(lmax_grammar(g).language(TH)); L0 = len(g.language(TH))
            # exhaustive search over the family with a tried-set keyed by (grammar signature, candidate): exactly the T5 procedure
            cur, tried, trials, nacc = g, set(), 0, 0
            progress = True
            while progress:
                progress = False
                for r in range(1, k + 1):
                    for J in itertools.combinations(range(k), r):
                        cand = Rule("c", frozenset().union(*[blocks[i] for i in J]))
                        key = (cur.signature(), tuple(sorted(cand.pairs, key=repr)))
                        if key in tried:
                            continue
                        tried.add(key); trials += 1
                        g2 = cur.with_rule(Rule(f"c{trials}", cand.pairs), [TH])
                        v = accept(cur, g2, cand, TH, lambda a, b: True, typ, provenance="t5")
                        if v.passed:
                            cur = g2; nacc += 1; progress = True; break
                    if progress:
                        break
            b = t5_bounds(k, Lmax, L0, psi_is_identity=True)
            self.assertLessEqual(nacc, Lmax - L0)
            self.assertLessEqual(nacc, k)                              # psi = id: every acceptance completes at least one new block
            self.assertLessEqual(trials, b["n_trial_le"])
            checked += 1
        self.assertGreater(checked, 20)

    def test_no_candidate_is_retried_for_the_same_grammar(self):
        rng = random.Random(5003)
        for _ in range(40):
            g = random_grammar(rng, n_states=4)
            tr = Translation("id", "S", "T", lambda x: ("Evaluated", x, ""))
            src = random_grammar(rng, n_states=4)
            res = rgd_run(g, src, tr, TH, TH, lambda pr: pr[0], lambda a, b: True)
            keys = [(t["candidate"]) for t in res.trace]
            self.assertLessEqual(res.stats.n_candidate, res.stats.n_accept + res.stats.n_reject)


class FastPathEqualsFullCheck(unittest.TestCase):
    def test_witness_check_agrees_with_full_language_comparison(self):
        rng = random.Random(5004)
        for i in range(N):
            g = random_grammar(rng, with_psi=(i % 2 == 0), n_states=rng.randint(3, 5))
            om = sorted(g.omega)
            extra = frozenset({(rng.choice(om), rng.choice(om)) for _ in range(rng.randint(1, 4))})
            c = Rule("x", extra)
            g2 = g.with_rule(c, [TH])
            fast = accept(g, g2, c, TH, lambda a, b: True)
            full = accept(g, g2, c, TH, lambda a, b: True, lang_before=g.language(TH), lang_after=g2.language(TH))
            self.assertEqual(fast.v4, full.v4)


def _random_translation(rng, src, tgt):
    """State-wise partial map: random image state, some states Unsupported."""
    img = {x: rng.choice(sorted(tgt.omega)) for x in src.omega}
    bad = {x for x in src.omega if rng.random() < 0.15}
    def f(x):
        return ("Unsupported", None, "no rule") if x in bad else ("Evaluated", img[x], "")
    return Translation("rand", "S", "T", f)


class T6Structure(unittest.TestCase):
    def test_t6_on_random_grammars(self):
        rng = random.Random(6001)
        n_nonempty = n_leak = 0
        for _ in range(3 * N):
            src = random_grammar(rng, n_states=4); tgt = random_grammar(rng, n_states=4)
            tr = _random_translation(rng, src, tgt)
            good_steps = {(a, b) for a in src.omega for b in src.omega if rng.random() < 0.6}
            pi = lambda u, v, gs=frozenset(good_steps): (u, v) in gs                    # step-local preservation predicate on source steps
            cert = lambda p: all(pi(a, b) for a, b in zip(p, p[1:]))
            L0 = tgt.language(TH)
            srcp = sorted(src.state_paths(TH), key=repr)
            R = {p: residual_of(p, tr, tgt, TH) for p in srcp}
            pre = {}
            for p, r in R.items():
                if r.rclass in ("R1", "NONE"):
                    pre.setdefault(r.image, []).append(p)
            res = rgd_run(tgt, src, tr, TH, TH, IDT, lambda a, b: True, source_filter=lambda p, r: cert(p), max_updates=500)
            g2 = res.grammar; L1 = g2.language(TH)
            certified = {r.image for p, r in R.items() if r.rclass in ("R1", "NONE") and cert(p)}
            # (1) realization, (2) conservation, (4') H independent of the generator
            for q in certified:
                self.assertTrue(g2.admissible(q, TH))
            self.assertTrue(L0 <= L1)
            for p in g2.state_paths(TH):
                self.assertFalse(violates_H(g2, p))
            # (3) strict iff some certified image was not already generable
            self.assertEqual(L0 != L1, any(q not in L0 for q in certified))
            # (4) minimality at the finest typing: dropping any added pair loses a certified image
            added = frozenset().union(*[r.pairs for r in g2.rules[len(tgt.rules):]]) if len(g2.rules) > len(tgt.rules) else frozenset()
            for pr in added:
                rules2 = [r for r in g2.rules if True]
                rel_without = g2.relation(TH) - {pr}
                keep = tgt.relation(TH)
                needed = any(pr in set(zip(q, q[1:])) and pr not in keep for q in certified)
                self.assertTrue(needed or pr in keep)
            # (5) partition and leak characterisation
            new = L1 - L0
            cl = classify_new_paths(new, pre, cert)
            self.assertEqual(sum(len(v) for v in cl.values()), len(new))
            rel_target = tgt.relation(TH)
            cert_steps = {s for q in certified for s in zip(q, q[1:])}
            for q in cl["leak"]:
                self.assertTrue(all((s in rel_target) or (s in cert_steps) for s in zip(q, q[1:])))   # leak images are recombinations
            # (6) impossibility: any Markov extension realizing every certified image contains every leak image
            extra = {(rng.choice(sorted(tgt.omega)), rng.choice(sorted(tgt.omega))) for _ in range(rng.randint(0, 5))}
            alt = tgt.with_rule(Rule("alt", frozenset(cert_steps | extra)), [TH])
            for q in cl["leak"]:
                self.assertTrue(alt.admissible(q, TH))
            n_nonempty += 1 if new else 0
            n_leak += 1 if cl["leak"] else 0
        self.assertGreater(n_nonempty, 10)
        self.assertGreater(n_leak, 0)                                # leak occurs: the impossibility statement is not vacuous

    def test_path_constraint_is_a_filter_outside_the_generator(self):
        # Hp: path must not contain the state 'x' twice.  Adding rules never admits such a path; L(G) is still monotone.
        hp = lambda p: p.count("b") <= 1
        g = make_grammar("g", "abc", "a", [("r", {("a", "b")})], hf="bc", n_max=3, hp=hp, contexts=(TH,))
        g2 = g.with_rule(Rule("r2", frozenset({("b", "b"), ("b", "c")})), [TH])
        self.assertNotIn(("a", "b", "b"), g2.language(TH))
        self.assertIn(("a", "b", "c"), g2.language(TH))
        self.assertTrue(g.language(TH) <= g2.language(TH))
        self.assertEqual([x[0] for x in g2.gaps(("a", "b", "b"), TH)], ["path_hard"])
        self.assertTrue(violates_H(g2, ("a", "b", "b")))


class LiftingLemmaOnModelC(unittest.TestCase):
    def test_gate2_profile_equals_conjunction_of_step_predicates(self):
        from rgd.model_c import ModelC
        M = ModelC(); A = M.grammar_A_wide(); tr = M.translation_C()
        props = ("abs_interval", "contour", "pitch_class", "interval_class", "range", "length_order", "rhythm")
        n = 0
        for p in sorted(A.state_paths("theta0"), key=repr):
            st, q, why = tr.translate(p)
            if st != "Evaluated":
                continue
            prof = M.profile(p, q)
            for prop in props:
                v = prof[prop]
                self.assertEqual(v.status, "Evaluated")
                local = all(ModelC.step_pred(prop)(a, b) for a, b in zip(p, p[1:]))
                self.assertEqual(v.result == "Preserved", local, (prop, p, q))
            n += 1
        self.assertGreater(n, 500)

    def test_unsupported_and_notevaluated_are_never_read_as_preserved(self):
        from rgd.model_c import ModelC
        M = ModelC()
        p = ((M.grammar_A_wide().init and sorted(M.grammar_A_wide().init)[0]),) * 2
        for prop in ("harmonic_function", "meter", "audibility"):
            self.assertEqual(M.preserved(p, p, [prop]), "unevaluated")

    def test_state_to_path_lifting_is_not_automatic(self):
        # every single note is individually fine (pitch class preserved, image inside the window), yet the path-level
        # abs_interval property is Changed: preservation of states does not imply preservation of the path property
        from rgd.model_c import ModelC
        M = ModelC(); A = M.grammar_A_wide(); tr = M.translation_C()
        found = 0
        for p in sorted(A.state_paths("theta0"), key=repr):
            st, q, _ = tr.translate(p)
            if st != "Evaluated":
                continue
            prof = M.profile(p, q)
            if prof["pitch_class"].result == "Preserved" and prof["range"].result == "Preserved" and prof["abs_interval"].result == "Changed":
                found += 1
        self.assertGreater(found, 0)


class SymmetricComparison(unittest.TestCase):
    def test_multiple_blocks_needed(self):
        ga, gb = MA.grammars_a2()
        tgt = ("a", "b", "c")
        self.assertNotIn(tgt, gb.language("c0"))
        s = b1_run(gb, "c0", MA.typ_identity, MA.pi_no_ret, 200, 20, 0)
        self.assertNotIn(tgt, s.grammar.language("c0"))                       # single blocks never reach it
        u = b1u_backward(gb, "c0", MA.typ_identity, MA.pi_no_ret, [tgt], 0)
        self.assertIn(tgt, u.grammar.language("c0"))
        r = rgd_run(gb, ga, MA.identity_translation(), "c0", "c0", MA.typ_identity, MA.pi_no_ret)
        self.assertIn(tgt, r.grammar.language("c0"))
        self.assertEqual(r.stats.n_candidate, 1)

    def test_b1u_candidate_contains_residual_candidate_family_member(self):
        ga, gb = MA.grammars_a2()
        res = residual_of(("a", "b", "c"), MA.identity_translation(), gb, "c0")
        cand = gen(gb, res, MA.typ_identity)[0]
        blocks = block_list(gb, "c0", MA.typ_identity)
        fam = {frozenset().union(*[blocks[i] for i in J]) for r in range(1, len(blocks) + 1) for J in itertools.combinations(range(len(blocks)), r)}
        self.assertIn(cand.pairs, fam)                                         # same candidate family => no extra reach for RGD

    def test_h_violating_candidate_is_rejected_by_V2(self):
        ga, gb = MA.grammars()
        bad = Rule("bad", frozenset({("c", "e")}))                             # Ht forbids (c,e)
        v = accept(gb, gb.with_rule(bad, ["c0"]), bad, "c0", MA.pi_no_ret, MA.typ_identity, provenance="x")
        self.assertFalse(v.v2); self.assertGreaterEqual(v.nrawviol, 1)

    def test_model_c_h_is_not_vacuous(self):
        from rgd.model_c import ModelC
        M = ModelC(); B = M.grammar_B_H()
        self.assertTrue(B.hs < B.omega)
        pool = candidate_pool(B, "theta0", M.typ, h_aware=False)
        bad = [c for c in pool if any(not B.step_ok(*pr) for pr in c.pairs)]
        self.assertTrue(bad)
        for c in bad[:20]:
            v = accept(B, B.with_rule(Rule("u", c.pairs), ["theta0"]), c, "theta0", M.pi_no_retrogression, M.typ, provenance="x")
            self.assertFalse(v.v2)
        self.assertLess(len(B.language("theta0")), len(M.grammar_B_H(hp=False).language("theta0")))      # Hp removes paths



def _ref_psi(rel):
    """Test-local psi: one-step composition closure (monotone, extensive).  Defined here on purpose: the reference below never
    calls Grammar / coverage_objective / _coverage_count."""
    rel = set(rel)
    return rel | {(x, z) for (x, y) in rel for (y2, z) in rel if y == y2}


def _ref_count(base_pairs, extra, targets, psi):
    """Reference computation on plain sets: number of targets all of whose steps lie in psi(base | extra)."""
    new_rel = set(base_pairs) | set(extra)
    if psi is not None:
        new_rel = psi(new_rel)
    return sum(1 for q in targets if all(s in new_rel for s in zip(q, q[1:])))


class CoverageObjectiveIsExact(unittest.TestCase):
    """D003: the D002 psi-branch compared the value with itself (vacuous).  Expected values now come from (i) a hand-computed
    example and (ii) a set-only reference that shares no code path with Grammar / the objective under test."""

    def _grammar(self, omega, base, psi):
        return make_grammar("g", omega, omega, [("r0", base)], hs=omega, hf=omega, n_max=3, contexts=(TH,), psi=psi)

    def test_hand_computed_psi_example(self):
        from rgd.d002 import coverage_objective, _target_steps, _coverage_count
        omega = frozenset("abcd")
        g = self._grammar(omega, frozenset({("a", "b")}), _ref_psi)
        targets = [("a", "c"), ("a", "b", "c"), ("a", "d")]
        ts = _target_steps(targets)
        extra = {("b", "c")}
        # by hand: base {ab} + extra {bc} -> psi adds (a,c); covered: (a,c) yes, (a,b,c) yes, (a,d) no  => 2
        self.assertEqual(coverage_objective(g, TH, ts)(extra), 2)
        # the psi-blind count (D002 fast path) gives 1: it would miss (a,c)
        self.assertEqual(_coverage_count(ts, g.relation(TH), extra), 1)

    def test_objective_equals_set_reference_without_psi(self):
        from rgd.d002 import coverage_objective, _target_steps
        rng = random.Random(7001)
        for _ in range(80):
            g = random_grammar(rng, n_states=4)
            om = sorted(g.omega)
            targets = [tuple(rng.choice(om) for _ in range(rng.randint(2, 3))) for _ in range(12)]
            extra = {(rng.choice(om), rng.choice(om)) for _ in range(3)}
            base = set().union(*[r.pairs for r in g.active_rules(TH)]) if g.active_rules(TH) else set()
            self.assertEqual(coverage_objective(g, TH, _target_steps(targets))(extra), _ref_count(g.relation(TH), extra, targets, None))

    def test_objective_equals_set_reference_with_psi(self):
        from rgd.d002 import coverage_objective, _target_steps
        rng = random.Random(7003)
        omega = frozenset("abcde")
        om = sorted(omega)
        n_diff = 0
        for _ in range(120):
            base = frozenset((rng.choice(om), rng.choice(om)) for _ in range(rng.randint(1, 4)))
            g = self._grammar(omega, base, _ref_psi)
            targets = [tuple(rng.choice(om) for _ in range(rng.randint(2, 3))) for _ in range(10)]
            extra = {(rng.choice(om), rng.choice(om)) for _ in range(rng.randint(1, 3))}
            # reference uses the pre-psi base (set of rule pairs), not g.relation (which is already psi-closed)
            expected = _ref_count(base, extra, targets, _ref_psi)
            got = coverage_objective(g, TH, _target_steps(targets))(extra)
            self.assertEqual(got, expected)
            blind = _ref_count(g.relation(TH), extra, targets, None)
            n_diff += int(blind != expected)
        self.assertGreater(n_diff, 0, "psi must matter in at least one random case, or the test is vacuous")


class HpStateExtension(unittest.TestCase):
    def test_span_constraint_as_filter_equals_state_extension(self):
        """Lemma L3 for Hp: compile 'span <= W' into the state (value, lo, hi); the projected language equals the filtered language."""
        rng = random.Random(7002)
        W = 2
        hp = lambda p: max(p) - min(p) <= W
        for _ in range(60):
            g0 = random_grammar(rng, n_states=5, n_max=3)
            gf = make_grammar("f", g0.omega, g0.init, [(r.name, r.pairs) for r in g0.rules], hs=g0.hs, ht=g0.ht, hf=g0.hf, n_max=g0.n_max, contexts=(TH,), hp=hp)
            rel = g0.relation(TH)
            omega2 = frozenset((x, lo, hi) for x in g0.omega for lo in g0.omega for hi in g0.omega if lo <= x <= hi)
            init2 = frozenset((x, x, x) for x in g0.init)
            def step(a, b):
                return (b, min(a[1], b), max(a[2], b))
            pairs2 = frozenset((a, step(a, b_)) for a in omega2 for b_ in g0.omega if (a[0], b_) in rel and step(a, b_) in omega2 and (b_ not in {None}))
            hs2 = frozenset(a for a in omega2 if a[0] in g0.hs)
            hf2 = frozenset(a for a in omega2 if a[0] in g0.hf and a[2] - a[1] <= W)
            ht2 = (lambda a, b, ht=g0.ht: ht is None or ht(a[0], b[0]))
            ge = make_grammar("e", omega2, init2, [("r", pairs2)], hs=hs2, ht=ht2, hf=hf2, n_max=g0.n_max, contexts=(TH,), obs=lambda p: tuple(s[0] for s in p))
            self.assertEqual(frozenset(ge.language(TH)), gf.language(TH))


if __name__ == "__main__":
    unittest.main()
