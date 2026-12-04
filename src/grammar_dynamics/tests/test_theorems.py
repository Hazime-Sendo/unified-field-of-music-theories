"""Finite checks of T1-T5, the state-extension lemma and the counterexamples (seeded; evidence, not proof)."""
import itertools, os, random, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from dataclasses import replace
from rgd.grammar import Grammar, Rule, make_grammar, violates_H
from rgd.randgram import brute_language, random_grammar, random_typing
from rgd.residual import block, classify, gen, residual_of, Translation, Residual
from rgd.loop import rgd_run

THETA = "c"
ID = Translation("id", "S", "T", lambda x: ("Evaluated", x, ""))
N_CASES = int(os.environ.get("RGD_N_CASES", "400"))


def missing_only_paths(g, rng, tries=60):
    om = sorted(g.omega)
    for _ in range(tries):
        n = rng.randint(g.n_min, g.n_max)
        q = tuple(rng.choice(om) for _ in range(n + 1))
        gaps = g.gaps(q, THETA)
        if gaps and all(x[0] == "step_missing" for x in gaps):
            yield q


class T1Generability(unittest.TestCase):
    def test_dfs_equals_brute_force_and_is_finite(self):
        rng = random.Random(1001)
        for i in range(N_CASES):
            g = random_grammar(rng, with_psi=(i % 2 == 0))
            L = g.language(THETA)
            self.assertEqual(L, brute_language(g, THETA))
            self.assertLessEqual(len(L), sum(len(g.omega) ** (n + 1) for n in range(g.n_min, g.n_max + 1)))
            for p in g.state_paths(THETA):
                self.assertFalse(violates_H(g, p))                       # no admissible path violates H
            self.assertTrue(g.reachable_end_states(THETA) <= g.hf)

    def test_language_differs_from_end_states(self):
        g = make_grammar("g", "abc", "a", [("r", {("a", "b"), ("b", "c"), ("a", "c")})], hf="c", n_max=2)
        self.assertEqual(g.reachable_end_states("c0"), frozenset("c"))
        self.assertEqual(g.language("c0"), frozenset({("a", "c"), ("a", "b", "c")}))     # same end, two observations


class T2Monotonicity(unittest.TestCase):
    def test_adding_a_rule_never_loses_paths_without_defaults(self):
        rng = random.Random(1002)
        for i in range(N_CASES):
            g = random_grammar(rng, with_psi=(i % 2 == 0))
            om = sorted(g.omega)
            extra = {(rng.choice(om), rng.choice(om)) for _ in range(rng.randint(1, 4))}
            g2 = g.with_rule(Rule("extra", frozenset(extra)), [THETA])
            self.assertTrue(g.language(THETA) <= g2.language(THETA))

    def test_counterexample_default_rule_loses_a_path(self):
        base = Rule("base", frozenset({("a", "b")}))
        dflt = Rule("dflt", frozenset({("a", "c")}))
        g = Grammar("g", frozenset("abc"), frozenset("a"), (base, dflt), (("base", frozenset({"c"})), ("dflt", frozenset({"c"}))),
                    frozenset("abc"), None, frozenset("bc"), 1, 1, None, tuple, frozenset({"dflt"}))
        g_less = Grammar("g", frozenset("abc"), frozenset("a"), (dflt,), (("dflt", frozenset({"c"})),),
                         frozenset("abc"), None, frozenset("bc"), 1, 1, None, tuple, frozenset({"dflt"}))
        self.assertIn(("a", "c"), g_less.language("c"))
        self.assertNotIn(("a", "c"), g.language("c"))           # adding 'base' removed the default path: non-monotone
        self.assertEqual(g.language("c"), frozenset({("a", "b")}))

    def test_activation_change_is_not_an_update(self):
        g = make_grammar("g", "abc", "a", [("r1", {("a", "b")}), ("r2", {("a", "c")})], hf="bc", n_max=1, contexts=("x", "y"))
        act = dict(g.active); act["r2"] = frozenset({"y"})
        g_x = replace(g, active=tuple(sorted(act.items())))
        self.assertEqual(g_x.language("x"), frozenset({("a", "b")}))
        self.assertEqual(g_x.language("y"), frozenset({("a", "b"), ("a", "c")}))
        self.assertEqual(g_x.rule_names(), g.rule_names())      # same Sigma: expression differs, grammar is the same


class T3ResidualConstruction(unittest.TestCase):
    def test_gen_is_sufficient_conservative_and_proper(self):
        rng = random.Random(1003); n_checked = 0
        for i in range(N_CASES):
            g = random_grammar(rng, with_psi=(i % 2 == 0))
            kind, typ = random_typing(rng)
            for q in missing_only_paths(g, rng):
                res = residual_of(q, ID, g, THETA)
                self.assertEqual(res.rclass, "R1")
                cands = gen(g, res, typ)
                self.assertEqual(len(cands), 1)
                tau = cands[0]
                g2 = g.with_rule(tau, [THETA])
                self.assertTrue(g2.admissible(q, THETA))                              # (a) q becomes generable
                self.assertTrue(g.language(THETA) <= g2.language(THETA))              # (b) conservative
                self.assertIn(q, g2.language(THETA)); self.assertNotIn(q, g.language(THETA))   # (c) proper: q is new
                self.assertTrue(all(g.step_ok(*pr) for pr in tau.pairs))              # no raw violation
                n_checked += 1
        self.assertGreater(n_checked, 100)

    def test_necessity_and_minimality_without_schemas(self):
        rng = random.Random(1004); n_checked = 0
        for i in range(N_CASES):
            g = random_grammar(rng, with_psi=False)
            kind, typ = random_typing(rng)
            for q in missing_only_paths(g, rng):
                res = residual_of(q, ID, g, THETA)
                tau = gen(g, res, typ)[0]
                om = sorted(g.omega)
                for _ in range(8):
                    # an arbitrary typed rule: union of random blocks
                    pairs = set()
                    for _ in range(rng.randint(1, 4)):
                        pairs |= block(g, (rng.choice(om), rng.choice(om)), typ)
                    if not pairs:
                        continue
                    g2 = g.with_rule(Rule("alt", frozenset(pairs)), [THETA])
                    if g2.admissible(q, THETA):
                        self.assertTrue(tau.pairs <= pairs)          # every typed rule that repairs q contains Gen(rho)
                        n_checked += 1
        self.assertGreater(n_checked, 20)

    def test_necessity_fails_with_schemas(self):
        # psi derives (a,c) from (a,b),(b,c)... a different rule can repair q = (a, c, d) without containing the missing step
        def psi(rel):
            out = set(rel)
            for (x, y) in rel:
                for (y2, z) in rel:
                    if y == y2 == "b":
                        out.add((x, z))
            return frozenset(out)
        g = make_grammar("g", "abcd", "a", [("r", {("b", "c"), ("c", "d")})], hf="d", n_max=2, psi=psi, contexts=("c",))
        q = ("a", "c", "d")
        res = residual_of(q, ID, g, THETA)
        self.assertEqual(res.missing_steps(), (("a", "c"),))
        alt = g.with_rule(Rule("alt", frozenset({("a", "b")})), [THETA])         # does not contain ('a','c') ...
        self.assertTrue(alt.admissible(q, THETA))                                  # ... but psi derives it
        tau = gen(g, res, lambda pr: pr)[0]
        self.assertFalse(tau.pairs <= alt.rules[-1].pairs)

    def test_distinct_residuals_give_distinct_candidates_under_fine_typing(self):
        g = make_grammar("g", "abcd", "a", [("r", {("a", "b")})], hf="cd", n_max=2, contexts=("c",))
        r1 = residual_of(("a", "b", "c"), ID, g, THETA); r2 = residual_of(("a", "b", "d"), ID, g, THETA)
        c1, c2 = gen(g, r1, lambda p: p)[0], gen(g, r2, lambda p: p)[0]
        self.assertNotEqual(c1.pairs, c2.pairs)

    def test_swapped_or_stripped_residual_does_not_repair_the_target(self):
        g = make_grammar("g", "abcd", "a", [("r", {("a", "b")})], hf="cd", n_max=2, contexts=("c",))
        r1 = residual_of(("a", "b", "c"), ID, g, THETA); r2 = residual_of(("a", "b", "d"), ID, g, THETA)
        swapped = gen(g, r2, lambda p: p)[0]
        self.assertFalse(g.with_rule(swapped, [THETA]).admissible(r1.image, THETA))
        from dataclasses import replace
        self.assertEqual(gen(g, replace(r1, gaps=()), lambda p: p), [])


class T4RecursiveConsistency(unittest.TestCase):
    def test_local_property_preserved_over_update_sequences(self):
        rng = random.Random(1005)
        for i in range(N_CASES // 2):
            g = random_grammar(rng, with_psi=False)
            om = sorted(g.omega)
            pi_bad = {(rng.choice(om), rng.choice(om)) for _ in range(3)}
            pi = lambda x, y, b=frozenset(pi_bad): (x, y) not in b
            # make the base grammar satisfy pi: remove violating pairs from base rules
            base_rules = tuple(Rule(r.name, frozenset(p for p in r.pairs if pi(*p))) for r in g.rules)
            g = replace(g, rules=base_rules)
            L0 = g.language(THETA)
            for step in range(4):
                pairs = {(rng.choice(om), rng.choice(om)) for _ in range(rng.randint(1, 3))}
                admissible = [p for p in pairs if g.step_ok(*p)]
                if not all(pi(*p) for p in admissible):
                    continue                                      # rejected by V3
                g = g.with_rule(Rule(f"u{step}", frozenset(pairs)), [THETA])
            for p in g.state_paths(THETA):
                self.assertTrue(all(pi(a, b) for a, b in zip(p, p[1:])))   # P holds for every path of the final language
                self.assertFalse(violates_H(g, p))
            self.assertTrue(L0 <= g.language(THETA))

    def test_counterexample_nonlocal_property_individually_ok_jointly_violated(self):
        # P = "no path contains both step (a,b) and step (b,c)"-type global property: each update alone is fine
        g = make_grammar("g", "abcd", "a", [("r", {("a", "d")})], hf="cd", n_max=2, contexts=("c",))
        P = lambda path: not (("a", "b") in list(zip(path, path[1:])) and ("b", "c") in list(zip(path, path[1:])))
        g1 = g.with_rule(Rule("u1", frozenset({("a", "b")})), ["c"])
        g2 = g.with_rule(Rule("u2", frozenset({("b", "c")})), ["c"])
        g12 = g1.with_rule(Rule("u2", frozenset({("b", "c")})), ["c"])
        self.assertTrue(all(P(p) for p in g1.state_paths("c")))
        self.assertTrue(all(P(p) for p in g2.state_paths("c")))
        self.assertFalse(all(P(p) for p in g12.state_paths("c")))      # (a,b,c) now exists and violates P


class T5FiniteStopping(unittest.TestCase):
    def test_accept_count_bounded_by_pmax_minus_n0_and_loop_stops(self):
        rng = random.Random(1006)
        for i in range(N_CASES // 4):
            tgt = random_grammar(rng, with_psi=False)
            src = random_grammar(rng, with_psi=False, n_states=len(tgt.omega))
            src = replace(src, omega=tgt.omega, hs=tgt.hs, init=tgt.init, hf=tgt.hf, ht=tgt.ht, n_max=tgt.n_max)
            kind, typ = random_typing(rng)
            res = rgd_run(tgt, src, ID, THETA, THETA, typ, lambda x, y: True)
            # P_max: all H-admissible observation sequences (independent of Sigma)
            full = replace(tgt, rules=(Rule("all", frozenset((a, b) for a in tgt.omega for b in tgt.omega)),),
                           active=(("all", frozenset({THETA})),), psi=None)
            pmax = len(full.language(THETA))
            self.assertLessEqual(res.stats.n_accept, pmax - res.stats.n0)
            self.assertIn(res.stats.stopped, ("fixpoint", "max_updates"))
            self.assertEqual(res.stats.n_lost, 0); self.assertEqual(res.stats.n_viol, 0)

    def test_without_proper_extension_requirement_updates_can_cycle(self):
        # a 'renaming' update (same pairs, new name) never changes L; if acceptance ignored V4, the loop would never reach a fixpoint
        g = make_grammar("g", "ab", "a", [("r", {("a", "b")})], hf="b", n_max=1, contexts=("c",))
        seen, cur = set(), g
        for i in range(5):
            cur = cur.with_rule(Rule(f"rename{i}", frozenset({("a", "b")})), ["c"])
            seen.add(cur.language("c"))
        self.assertEqual(len(seen), 1)                      # language never changes: acceptance without V4 admits an endless sequence
        self.assertGreater(cur.internal_path_count("c"), g.internal_path_count("c"))   # internal paths grow; observed language does not


class StateExtensionLemma(unittest.TestCase):
    def test_product_with_automaton_equals_filtered_language(self):
        rng = random.Random(1007)
        for i in range(N_CASES // 2):
            g = random_grammar(rng, with_psi=(i % 2 == 0))
            om = sorted(g.omega)
            forbidden = rng.choice(om); limit = rng.randint(0, 2)
            # automaton: count visits to `forbidden`, accept iff count <= limit
            def delta(c, x, f=forbidden, lim=limit):
                return min(c + (1 if x == f else 0), lim + 1)
            accept = lambda c, lim=limit: c <= lim
            filt = frozenset(p for p in g.language(THETA) if accept(_run(delta, p)))
            prod = _product(g, delta, accept)
            self.assertEqual(prod.language(THETA, obs=lambda p: tuple(s[0] for s in p)), filt)


def _run(delta, p, c0=0):
    c = c0
    for x in p:
        c = delta(c, x)
    return c


def _product(g, delta, accept, qs=range(0, 5)):
    omega = frozenset((x, c) for x in g.omega for c in qs)
    def lift_rel(rel):
        return frozenset(((x, c), (y, delta(c, y))) for (x, y) in rel for c in qs)
    rules = tuple(Rule(r.name, lift_rel(r.pairs)) for r in g.rules)
    psi = None
    if g.psi is not None:
        def psi(rel, g=g):
            proj = frozenset((a[0], b[0]) for (a, b) in rel)
            out = g.psi(proj)
            return frozenset(rel | lift_rel(out))
    init = frozenset((x, delta(0, x)) for x in g.init)
    ht = None if g.ht is None else (lambda a, b, h=g.ht: h(a[0], b[0]))
    return Grammar(g.name + "x", omega, init, rules, g.active, frozenset((x, c) for x in g.hs for c in qs), ht,
                   frozenset((x, c) for x in g.hf for c in qs if accept(c)), g.n_max, g.n_min, psi, tuple, g.defaults)


if __name__ == "__main__":
    unittest.main(verbosity=2)
