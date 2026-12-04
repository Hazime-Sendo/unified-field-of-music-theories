"""D003 detection-power check for CoverageObjectiveIsExact.
Mutant: coverage_objective ignores psi (always the fast path rel | extra).  The corrected tests must FAIL under the mutant;
the D002 psi-branch (value compared with itself) is replayed to show that it would have passed (vacuous)."""
import json, os, sys, unittest, random
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src")); sys.path.insert(0, HERE)
import rgd.d002 as d2
import test_d002 as T

orig = d2.coverage_objective
def mutant(g, theta, tsteps):
    rel = g.relation(theta)
    return lambda extra: d2._coverage_count(tsteps, rel, extra)      # psi omitted

def run(label):
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(T.CoverageObjectiveIsExact)
    res = unittest.TextTestRunner(stream=open(os.devnull, "w")).run(suite)
    return {"label": label, "tests": res.testsRun, "failures": len(res.failures), "errors": len(res.errors)}

d2.coverage_objective = orig; correct = run("correct implementation")
d2.coverage_objective = mutant; mut = run("mutant: psi omitted")
d2.coverage_objective = orig

# replay of the D002 branch: with psi, compare the value with itself
rng = random.Random(1); omega = frozenset("abcde"); om = sorted(omega); old_pass = True
d2.coverage_objective = mutant
for _ in range(50):
    g = T.CoverageObjectiveIsExact._grammar(None, omega, frozenset({(rng.choice(om), rng.choice(om))}), T._ref_psi)
    ts = d2._target_steps([tuple(rng.choice(om) for _ in range(3)) for _ in range(8)])
    v = d2.coverage_objective(g, T.TH, ts)({("a", "b")})
    old_pass &= (v == v)          # D002 psi-branch: steps_ok == steps_ok
d2.coverage_objective = orig
out = {"correct": correct, "mutant_psi_omitted": mut, "d002_vacuous_branch_passes_under_mutant": old_pass,
       "detected": mut["failures"] + mut["errors"] > 0 and correct["failures"] + correct["errors"] == 0}
print(json.dumps(out, ensure_ascii=False, indent=1))
os.makedirs(os.path.join(HERE, "..", "results"), exist_ok=True)
json.dump(out, open(os.path.join(HERE, "..", "results", "mutation_check_d003.json"), "w"), ensure_ascii=False, indent=1)
sys.exit(0 if out["detected"] else 1)
