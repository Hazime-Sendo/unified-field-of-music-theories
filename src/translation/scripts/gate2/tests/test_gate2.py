import itertools, os, random, sys, unittest, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from conftest_path import ROOT, PHASEB_ZIP, GATE1_JSON
from gate2.states import *
from gate2.melody import *
from gate2 import s3, s4
from gate2.transforms import *
from gate2.profile import *
from gate2 import exchange


class TestStates(unittest.TestCase):
    def test_invariants(self):
        evaluated("Preserved", "guarantee")
        for bad in (lambda: Verdict("Evaluated", result="Preserved"),            # no basis
                    lambda: Verdict("Unsupported", result="Preserved", reason="SPEC_UNDEFINED"),
                    lambda: Verdict("Unsupported", reason="MISSING_KEY"),         # reason of another state
                    lambda: Verdict("Maybe")):
            with self.assertRaises(StateError):
                bad()

    def test_display_never_preserved_for_non_evaluated(self):
        for st, rs in [(UNSUPPORTED, "SPEC_UNDEFINED"), (OUT_OF_DOMAIN, "POLYPHONIC_INPUT"),
                       (UNDEFINED, "MISSING_WINDOW"), (NOT_EVALUATED, "NOT_RUN")]:
            self.assertNotIn(non_eval(st, rs).display(), RESULTS)

    def test_legacy_mapping(self):
        self.assertEqual(legacy_five(non_eval(OUT_OF_DOMAIN, "POLYPHONIC_INPUT")), "Unsupported")
        self.assertEqual(legacy_five(non_eval(UNSUPPORTED, "SPEC_UNDEFINED")), "Unsupported")
        self.assertEqual(legacy_five(non_eval(UNDEFINED, "MISSING_KEY")), "Undefined")
        self.assertEqual(legacy_five(evaluated("Changed", "observed")), "Changed")
        self.assertEqual(combine_statuses({NOT_EVALUATED, UNSUPPORTED, OUT_OF_DOMAIN}), OUT_OF_DOMAIN)
        self.assertEqual(combine_statuses({NOT_EVALUATED, UNDEFINED}), UNDEFINED)


class TestFiveCaseKinds(unittest.TestCase):
    """G2-4: in-domain, out-of-domain, insufficient input, unsupported, not-evaluated."""
    def test_in_domain(self):
        P = melody_from_pitches([60, 64, 67], window=(55, 79))
        p, _ = evaluate_profile(P, Transpose(2).apply(P).output)
        self.assertEqual(p["abs_interval"].status, EVALUATED)

    def test_out_of_domain_polyphonic(self):
        P = Melody((Event(Fraction(0), Fraction(2), 60), Event(Fraction(1), Fraction(2), 64)))
        p, _ = evaluate_profile(P, P)
        self.assertEqual((p["abs_interval"].status, p["abs_interval"].reason), (OUT_OF_DOMAIN, "POLYPHONIC_INPUT"))
        self.assertEqual(p["meter"].status, UNSUPPORTED)           # spec-undefined stays Unsupported

    def test_out_of_domain_transform(self):
        r = profile_record(melody_from_pitches([0, 40]), FitWindowTranspose(0, 10))
        self.assertEqual(r["profile"]["abs_interval"]["reason"], "TRANSFORM_NOT_APPLICABLE")
        self.assertIsNone(r["output"])
        r = profile_record(melody_from_pitches([0, 6, 0]), OctaveRealize(0, 7, 8))
        self.assertEqual(r["map_reason"], "NO_FEASIBLE_REALIZATION")

    def test_insufficient_input(self):
        P = melody_from_pitches([60, 64])
        p, _ = evaluate_profile(P, P)
        self.assertEqual((p["range"].status, p["range"].reason), (UNDEFINED, "MISSING_WINDOW"))

    def test_unsupported_and_not_evaluated(self):
        P = melody_from_pitches([60, 64], window=(0, 127))
        p, _ = evaluate_profile(P, P)
        self.assertEqual((p["meter"].status, p["meter"].reason), (UNSUPPORTED, "SPEC_UNDEFINED"))
        self.assertEqual((p["harmonic_function"].status, p["harmonic_function"].reason), (UNSUPPORTED, "SPEC_UNDEFINED"))
        self.assertEqual((p["audibility"].status, p["audibility"].reason), (NOT_EVALUATED, "EXPERIMENT_REQUIRED"))
        for k in ("meter", "harmonic_function", "audibility"):
            self.assertIsNone(p[k].result)

    def test_input_validation_raises(self):
        with self.assertRaises(InputValidationError):
            melody_from_pitches([])
        with self.assertRaises(InputValidationError):
            melody_from_pitches([60.5])


class TestGuaranteesAgainstBruteForce(unittest.TestCase):
    def test_guarantees_hold(self):
        rnd = random.Random(20261121)
        n = 0
        for _ in range(3000):
            P = melody_from_pitches([rnd.randint(30, 90) for _ in range(rnd.randint(1, 6))], window=(36, 84))
            ts = [Transpose(rnd.randint(-30, 30)), Invert(rnd.randint(0, 127)), FitWindowTranspose(36, 84, rnd.choice("AB")),
                  OctaveRealize(rnd.randint(-12, 12), 30, 95), Compose(Transpose(5), Transpose(-5)),
                  Compose(Transpose(3), Transpose(4))]
            for t in ts:
                o = t.apply(P)
                if o.status != EVALUATED:
                    continue
                evaluate_profile(P, o.output, t)       # raises AssertionError if a guarantee is violated
                n += 1
        self.assertGreater(n, 5000)

    def test_composition_counterexample(self):
        P = melody_from_pitches([60, 64, 67])
        c = Compose(Invert(127), Invert(127))
        st = c.stepwise(P)
        first, _ = evaluate_profile(P, st[0].output)
        second, _ = evaluate_profile(st[0].output, st[1].output)
        total, _ = evaluate_profile(P, c.apply(P).output, c)
        self.assertEqual((first["contour"].result, second["contour"].result, total["contour"].result),
                         ("Changed", "Changed", "Preserved"))
        self.assertEqual(total["contour"].basis, "observed")       # no guarantee is claimed here

    def test_residual_not_additive(self):
        P = melody_from_pitches([60, 64, 67])
        c = Compose(Transpose(7), Transpose(-7))
        mid = c.stepwise(P)[0].output
        r1 = evaluate_profile(P, mid)[1]
        rt = evaluate_profile(P, c.apply(P).output, c)[1]
        self.assertTrue(any(i["property"] == "pitch_class" for i in r1))
        self.assertFalse(any(i["property"] == "pitch_class" for i in rt))

    def test_transitivity_equal_properties(self):
        rnd = random.Random(7)
        for _ in range(500):
            P = melody_from_pitches([rnd.randint(40, 80) for _ in range(rnd.randint(1, 5))])
            Q = Transpose(rnd.randint(-5, 5)).apply(P).output
            R = Transpose(rnd.randint(-5, 5)).apply(Q).output
            for prop in ("abs_interval", "interval_class", "contour", "rhythm", "length_order"):
                a, b = evaluate_property(prop, P, Q), evaluate_property(prop, Q, R)
                c = evaluate_property(prop, P, R)
                if a.result == b.result == "Preserved":
                    self.assertEqual(c.result, "Preserved")

    def test_profile_depends_only_on_endpoints(self):
        P = melody_from_pitches([60, 64, 67], window=(40, 90))
        A = Compose(Transpose(5), Transpose(7))
        B = Transpose(12)
        self.assertEqual(A.apply(P).output.pitches, B.apply(P).output.pitches)
        pa = {k: v.display() for k, v in evaluate_profile(P, A.apply(P).output)[0].items()}
        pb = {k: v.display() for k, v in evaluate_profile(P, B.apply(P).output)[0].items()}
        self.assertEqual(pa, pb)

    def test_composition_associative(self):
        P = melody_from_pitches([50, 60, 70], window=(40, 90))
        a, b, c = Transpose(3), Invert(100), FitWindowTranspose(40, 90)
        l = Compose(Compose(a, b), c).apply(P)
        r = Compose(a, Compose(b, c)).apply(P)
        self.assertEqual((l.status, l.output.pitches if l.output else None), (r.status, r.output.pitches if r.output else None))
        bad = Compose(Transpose(0), FitWindowTranspose(0, 3))
        o = bad.apply(melody_from_pitches([0, 40]))
        self.assertEqual((o.status, o.reason, o.detail["failed_step"]), (OUT_OF_DOMAIN, "TRANSFORM_NOT_APPLICABLE", 1))


class TestS3(unittest.TestCase):
    def test_plan_a_lexmin_and_unused_third_component(self):
        for pmin in range(0, 6):
            for s in range(0, 7):
                for L in range(-2, 4):
                    for W in range(0, 14):
                        P = [pmin, pmin + s]; U = L + W
                        ka = s3.plan_a(P, L, U)
                        r = s3.feasible_range(P, L, U)
                        self.assertEqual(ka is None, r is None)
                        if ka is None:
                            continue
                        K = range(r[0], r[1] + 1)
                        key = lambda k: (s3.J2(k, P, L, U), abs(k))
                        best = min(key(k) for k in K)
                        self.assertEqual([k for k in K if key(k) == best], [ka])      # (J2,|k|) alone already unique
                        self.assertIn(ka, s3.argmin_set("J2", P, L, U))
                        self.assertEqual(len(s3.argmin_set("J1", P, L, U)), 1)       # J1 minimiser unique
                        self.assertEqual(s3.plan_b(P, L, U), s3.argmin_set("J1", P, L, U)[0])

    def test_plan_b_differs_from_plan_a_sometimes(self):
        self.assertNotEqual(s3.plan_a([60, 64], 40, 100), s3.plan_b([60, 64], 40, 100))
        self.assertEqual(s3.plan_b([60, 64], 40, 100), 0)


class TestS4(unittest.TestCase):
    def brute(self, P, nu, L, U):
        opts = s4.options(P, nu, L, U)
        if not all(opts):
            return None
        return min(sum(abs(m[i + 1] - m[i]) for i in range(len(m) - 1)) for m in itertools.product(*opts))

    def test_dp_equals_bruteforce_and_bound(self):
        rnd = random.Random(11)
        for _ in range(3000):
            n = rnd.randint(1, 5)
            P = [rnd.randint(0, 30) for _ in range(n)]; nu = rnd.randint(-12, 12); L = rnd.randint(-5, 10); U = L + rnd.randint(0, 40)
            r = s4.realize(P, nu, L, U); b = self.brute(P, nu, L, U)
            if b is None:
                self.assertEqual((r.status, r.reason, r.d_star, r.b_prime), (OUT_OF_DOMAIN, "NO_FEASIBLE_REALIZATION", None, None))
            else:
                self.assertEqual(r.d_star, b)
                self.assertGreaterEqual(r.d_star, r.b_prime)
                self.assertTrue(all(L <= x <= U for x in r.pitches))
                self.assertEqual(sum(abs(r.m[i + 1] - r.m[i]) for i in range(n - 1)), r.d_star)

    def test_strict_examples_from_gate1(self):
        r = s4.realize([0, 6, 0], 6, 0, 6); self.assertEqual((r.d_star, r.b_prime), (2, 1))
        r = s4.realize([0, 11, 0], 1, 0, 1); self.assertEqual((r.d_star, r.b_prime), (2, 1))

    def test_r_empty_is_not_a_number(self):
        r = s4.realize([0, 6, 0], 0, 7, 8)
        self.assertIsNone(r.d_star); self.assertIsNone(r.equality)


class TestExchange(unittest.TestCase):
    def test_pins_and_readonly(self):
        before = exchange.sha256_file(PHASEB_ZIP)
        self.assertEqual(before, exchange.PHASEB_ZIP_SHA256)
        mt = os.stat(PHASEB_ZIP).st_mtime_ns
        r = exchange.PhaseBReader(PHASEB_ZIP); recs = r.import_tables(); r.close()
        self.assertEqual(exchange.sha256_file(PHASEB_ZIP), before)
        self.assertEqual(os.stat(PHASEB_ZIP).st_mtime_ns, mt)
        self.assertNotIn("ufmt", sys.modules)                    # Phase B code is never imported
        self.assertEqual({m["status"] for m in recs["maps"]} <= {EVALUATED, UNSUPPORTED, OUT_OF_DOMAIN}, True)
        self.assertEqual(exchange.check_gate1_results(GATE1_JSON)["B4_S4"]["S4 optimisation cases (len3, pitch 0..11, L=0, U 0..23, n 0..11)"], 497664)

    def test_wrong_hash_is_refused(self):
        import tempfile
        d = tempfile.mkdtemp(); p = os.path.join(d, "x.zip")
        with open(p, "wb") as f:
            f.write(b"not the baseline")
        with self.assertRaises(Exception):
            exchange.PhaseBReader(p)

    def test_translation_tables(self):
        self.assertEqual(exchange.translate_map_status("Defined")["status"], EVALUATED)
        self.assertEqual(exchange.translate_map_status("OutOfDomain")["status"], OUT_OF_DOMAIN)
        self.assertIsNone(exchange.translate_comparison("overlap")["profile_view"])
        self.assertEqual(exchange.translate_comparison("incomparable")["profile_view"]["reason"], "INCOMPARABLE_REPRESENTATIONS")
        with self.assertRaises(exchange.BaselineMismatch):
            exchange.translate_comparison("surprise")

    def test_phaseb_melody_enters_profile(self):
        r = exchange.PhaseBReader(PHASEB_ZIP); m = r.melody(1); r.close()
        rec = profile_record(m, Transpose(2), window=(40, 90))
        self.assertEqual(rec["profile"]["rhythm"]["status"], EVALUATED)


if __name__ == "__main__":
    unittest.main(verbosity=1)
