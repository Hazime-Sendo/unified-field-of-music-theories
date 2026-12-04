"""D001 11.3: the twelve required boundary / counterexample tests, plus residual-class coverage on Model A."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from dataclasses import replace
from rgd.grammar import Grammar, Rule, make_grammar
from rgd.residual import Translation, accept, classify, gen, residual_of, select
from rgd.loop import candidate_pool, rgd_run, b1_run
from rgd import model_a as MA

T = "c0"
ID = MA.identity_translation()
fine = MA.typ_identity


class Boundary(unittest.TestCase):
    def setUp(self):
        self.ga, self.gb = MA.grammars()

    # 1
    def test01_no_residual(self):
        res = rgd_run(self.ga, self.ga, ID, T, T, fine, MA.pi_no_ret)          # source = target: every image already generable
        self.assertEqual((res.stats.n_res, res.stats.n_candidate, res.stats.n_accept), (0, 0, 0))
        self.assertEqual(res.stats.n_new, 0)

    # 2
    def test02_unusable_residual_is_deferred(self):
        tr = Translation("unsup", "GA", "GB", lambda x: ("Unsupported", None, "no rule") if x == "c" else ("Evaluated", x, ""))
        r = residual_of(("a", "b", "c", "d"), tr, self.gb, T)
        self.assertEqual((r.rclass, r.status, r.gaps), ("R6", "Unsupported", ()))
        self.assertEqual(select(r)[0], "DEFER"); self.assertEqual(gen(self.gb, r, fine), [])

    # 3 and 4
    def test03_duplicate_rule_is_not_an_extension(self):
        dup = Rule("dup", frozenset({("a", "b")}))                             # already in GB
        g2 = self.gb.with_rule(dup, [T])
        v = accept(self.gb, g2, dup, T, MA.pi_no_ret, provenance="x")
        self.assertFalse(v.v4); self.assertEqual(v.detail["n_new"], 0)

    def test04_rename_only_is_not_an_extension(self):
        ren = Rule("beta_renamed", dict(self.gb.rules and [(r.name, r.pairs) for r in self.gb.rules])["beta"])
        g2 = self.gb.with_rule(ren, [T])
        self.assertEqual(g2.language(T), self.gb.language(T))
        self.assertFalse(accept(self.gb, g2, ren, T, MA.pi_no_ret, provenance="x").v4)

    # 5
    def test05_constraint_breaking_candidate_is_recorded_and_rejected(self):
        bad = Rule("bad", frozenset({("c", "e"), ("c", "z")}))                 # (c,e) forbidden step, z forbidden state
        g2 = self.gb.with_rule(bad, [T])
        v = accept(self.gb, g2, bad, T, MA.pi_no_ret, provenance="x")
        self.assertFalse(v.v2); self.assertEqual(v.nrawviol, 2)
        self.assertEqual(sum(1 for p in g2.state_paths(T) if any(x == "z" for x in p)), 0)   # the filtered language is clean, the raw generator was not
        pool = candidate_pool(self.gb, T, fine, h_aware=False)
        self.assertTrue(any(any(not self.gb.step_ok(*pr) for pr in r.pairs) for r in pool))

    def test05b_hard_gap_residual_is_never_a_rule(self):
        src = make_grammar("S", MA.OMEGA, {"a"}, [("s", {("a", "b"), ("b", "c"), ("c", "e")})], hs=MA.OMEGA, ht=None, hf={"e"}, n_max=4)
        (p,) = src.state_paths(T)
        r = residual_of(p, ID, self.gb, T)
        self.assertEqual(r.rclass, "R5"); self.assertIn("step_hard", {g[0] for g in r.gaps})
        self.assertEqual(select(r)[0], "REJECT"); self.assertEqual(gen(self.gb, r, fine), [])

    # 6
    def test06_update_that_loses_capacity_is_rejected(self):
        base = Rule("base", frozenset({("a", "b")})); dflt = Rule("dflt", frozenset({("a", "c")}))
        g = Grammar("g", frozenset("abc"), frozenset("a"), (dflt,), (("dflt", frozenset({T})),), frozenset("abc"), None, frozenset("bc"),
                    1, 1, None, tuple, frozenset({"dflt"}))
        g2 = g.with_rule(base, [T])
        v = accept(g, g2, base, T, lambda x, y: True, provenance="x")
        self.assertEqual(v.detail["n_lost"], 1); self.assertFalse(v.v4)       # not a conservative extension -> not accepted

    # 7 and 8
    def test07_08_domain_and_evaluation_states_are_not_residuals(self):
        for st in ("OutOfDomain", "NotEvaluated", "Undefined"):
            tr = Translation(st, "GA", "GB", lambda x, st=st: (st, None, "r") if x == "b" else ("Evaluated", x, ""))
            r = residual_of(("a", "b", "c", "d"), tr, self.gb, T)
            self.assertEqual(r.rclass, "R6"); self.assertEqual(r.gaps, ()); self.assertEqual(r.missing_steps(), ())
            res = rgd_run(self.gb, self.ga, tr, T, T, fine, MA.pi_no_ret)
            self.assertEqual((res.stats.n_candidate, res.stats.n_accept), (0, 0))

    # 9
    def test09_expression_is_not_update(self):
        g = make_grammar("g", "abc", "a", [("r1", {("a", "b")}), ("r2", {("a", "c")})], hf="bc", n_max=1, contexts=("x", "y"))
        act = dict(g.active); act["r2"] = frozenset({"y"})
        g = replace(g, active=tuple(sorted(act.items())))
        self.assertNotEqual(g.language("x"), g.language("y"))
        self.assertEqual(g.rule_names(), ("r1", "r2"))                         # Sigma identical in both contexts: only expression differs
        n_before = len(g.rules)
        # an RGD run in context x that would need r2's step adds a NEW rule (update), activation untouched elsewhere
        src = make_grammar("s", "abc", "a", [("s", {("a", "c")})], hf="c", n_max=1, contexts=("x",))
        res = rgd_run(g, src, ID, "x", "x", fine, lambda a, b: True)
        self.assertEqual(len(res.grammar.rules), n_before + 1)
        self.assertEqual(res.grammar.language("y"), g.language("y"))           # other context unchanged

    # 10
    def test10_rejected_candidates_are_not_retried(self):
        res = rgd_run(self.gb, self.ga, ID, T, T, fine, lambda x, y: False, max_trials=1000)   # V3 rejects everything
        self.assertEqual(res.stats.n_accept, 0)
        self.assertEqual(res.stats.n_candidate, res.stats.n_reject)
        self.assertLessEqual(res.stats.n_candidate, 3); self.assertEqual(res.stats.stopped, "fixpoint")

    # 11
    def test11_path_length_bound_changes_the_verdict(self):
        cand = Rule("c", frozenset({("c", "d")}))
        for n, expect in ((3, False), (4, True)):
            g = make_grammar("g", "abcde", "a", [("r", {("a", "b"), ("b", "c"), ("d", "e")})], hf="e", n_max=n)
            v = accept(g, g.with_rule(cand, [T]), cand, T, lambda x, y: True, provenance="x")
            self.assertEqual(v.v4, expect)                                      # the new path a b c d e has 4 steps

    # 12
    def test12_internal_paths_up_observed_language_unchanged(self):
        g = make_grammar("g", "ab", "a", [("r", {("a", "b")})], hf="b", n_max=1)
        g2 = g.with_rule(Rule("r2", frozenset({("a", "b")})), [T])
        self.assertGreater(g2.internal_path_count(T), g.internal_path_count(T)); self.assertEqual(g2.language(T), g.language(T))
        # coarse observation: fine-grained novelty without coarse novelty
        cls = {"a1": "A", "a2": "A", "b": "B"}
        gc = make_grammar("g", cls, {"a1", "a2"}, [("r", {("a1", "b")})], hf={"b"}, n_max=1, obs=lambda p: tuple(cls[x] for x in p))
        gc2 = gc.with_rule(Rule("n", frozenset({("a2", "b")})), [T])
        gf = replace(gc, obs=tuple); gf2 = replace(gc2, obs=tuple)
        self.assertGreater(len(gf2.language(T)), len(gf.language(T))); self.assertEqual(gc2.language(T), gc.language(T))


class ResidualClasses(unittest.TestCase):
    def test_classes_R1_R2_R4_R5_R6_R7(self):
        ga, gb = MA.grammars()
        r1 = residual_of(("a", "b", "c", "d"), ID, gb, T); self.assertEqual(r1.rclass, "R1")
        gb_init = replace(gb, init=frozenset({"b"}))
        self.assertEqual(residual_of(("a", "d"), ID, gb_init, T).rclass, "R2")
        gb_small = replace(gb, omega=gb.omega - {"d"}, hs=gb.hs - {"d"}, hf=gb.hf - {"d"})
        self.assertEqual(residual_of(("a", "b", "c", "d"), ID, gb_small, T).rclass, "R4")
        self.assertEqual(residual_of(("a", "b", "c", "e"), ID, gb, T).rclass, "R5")        # step (c,e) forbidden
        self.assertEqual(residual_of(("a", "b"), ID, gb, T).rclass, "R5")                  # final state b not in Hf
        bad = Translation("boom", "GA", "GB", lambda x: 1 / 0)
        r7 = residual_of(("a", "b"), bad, gb, T); self.assertEqual(r7.rclass, "R7"); self.assertEqual(select(r7)[0], "REJECT")
        self.assertEqual(classify([]), "NONE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
