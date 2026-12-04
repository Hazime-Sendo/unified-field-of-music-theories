#!/usr/bin/env python3
"""Shows that the public fixture keeps the checking power of correct01_text_checks.py (stdlib only).
The checker must PASS on the fixture and FAIL on each of 13 deliberately damaged copies:
9 required terms removed one by one, 3 numbers (321840, 305252, 16588) altered, and the old symbol repeated 10 times.
Run:  python3 -I -B scripts/test_fixture_sensitivity.py   (about 1 minute; runs the checker 14 times)"""
import os, subprocess, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CHK = os.path.join(ROOT, "scripts", "gate1", "03b_code_new", "correct01_text_checks.py")
FIX = os.path.join(ROOT, "data", "gate1_text", "UFMT-LW-003_Gate1_public_fixture.md")
TERMS = ["321840", "305252", "16588", "Undefined", "Unsupported", "OutOfDomain", "NotEvaluated", "K_feasible", "lexmin"]
text = open(FIX, encoding="utf-8").read()
def run(body):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.md"); open(p, "w", encoding="utf-8").write(body)
        return subprocess.run([sys.executable, "-X", "utf8", "-I", "-B", CHK, p], stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode
bad = []
if run(text) != 0: bad.append("fixture itself does not pass")
for t in TERMS:
    if t not in text: bad.append("term absent from fixture: " + t); continue
    if run(text.replace(t, "XXXX")) == 0: bad.append("removal not detected: " + t)
    else: print("detected: removal of", t)
for a, b in [("321840", "321841"), ("305252", "305253"), ("16588", "16589")]:
    alt = text.replace(a, b)
    alt = alt.replace("321,840", "321,841").replace("305,252", "305,253").replace("16,588", "16,589") if a != "x" else alt
    # numbers must also be absent in their original form for the TEXT check to fail
    if run(alt) == 0: bad.append("number change not detected: " + a)
    else: print("detected: change of", a)
if run(text + "\n" + "n̂ " * 10) == 0: bad.append("old-symbol overuse not detected")
else: print("detected: old symbol repeated")
print("RESULT:", "ALL DETECTED" if not bad else "PROBLEMS: " + "; ".join(bad)); sys.exit(1 if bad else 0)
