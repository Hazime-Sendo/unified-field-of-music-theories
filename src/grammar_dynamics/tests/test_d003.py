"""D003 tests: S4 correspondence of the Model C octave fold (limited statement), and the S4/Hp scope distinctions."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from rgd.model_c import ModelC, fold, WINDOW, SPAN_MAX
from rgd.lw003_bridge import load_gate2

L, U = WINDOW


class S4Correspondence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.M = ModelC()
        cls.s4 = load_gate2()[0]["s4"]
        cls.paths = cls.M.grammar_A_wide().state_paths("theta0")

    def test_window_width_below_12_gives_unique_representative(self):
        self.assertLess(U - L, 12)
        for p in range(20, 101):   # fold searches m in -4..4, which covers this range
            n = sum(1 for m in range(-12, 13) if L <= p + 12 * m <= U)
            self.assertLessEqual(n, 1)
            self.assertEqual(n == 1, fold(p) is not None)

    def test_fold_equals_S4_realization_nu0_on_every_source_melody(self):
        """For nu=0 and U-L<12: S4 is feasible iff every note has a representative; then its (unique) realization is the fold."""
        n_eval = n_ood = 0
        for path in self.paths:
            P = tuple(s[1] for s in path)
            r = self.s4.realize(P, 0, L, U)
            folds = [fold(p) for p in P]
            if all(f is not None for f in folds):
                self.assertEqual(r.status, "Evaluated")
                self.assertEqual(tuple(r.pitches), tuple(folds))
                n_eval += 1
            else:
                self.assertEqual(r.status, "OutOfDomain")
                self.assertEqual(r.reason, "NO_FEASIBLE_REALIZATION")
                n_ood += 1
        self.assertGreater(n_eval, 0); self.assertGreater(n_ood, 0)

    def test_S4_optimisation_is_trivial_in_this_setting(self):
        """Feasible set is a singleton, so D* is the displacement of that single realization; no minimisation is exercised."""
        for path in self.paths[:400]:
            P = tuple(s[1] for s in path)
            opts = self.s4.options(P, 0, L, U)
            self.assertTrue(all(len(o) <= 1 for o in opts))

    def test_correspondence_fails_for_wide_window(self):
        """Witness: window [62,75] (U-L=13 >= 12): two representatives; S4 minimises D and keeps (74,63); the first-match fold does not."""
        P = (74, 63)
        r = self.s4.realize(P, 0, 62, 75)
        self.assertEqual(r.status, "Evaluated")
        self.assertEqual(tuple(r.pitches), (74, 63))
        self.assertNotEqual(tuple(fold(p, (62, 75)) for p in P), tuple(r.pitches))

    def test_hp_width_is_not_the_hs_window_width(self):
        """Hp uses width 7, the window has width 9: Hp is an independent S2-style constraint, not S4 feasibility of the window."""
        self.assertNotEqual(SPAN_MAX, U - L)


if __name__ == "__main__":
    unittest.main()
