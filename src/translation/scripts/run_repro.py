#!/usr/bin/env python3
"""UFMT translation stage: reproduction driver (stdlib only, Python >= 3.8).
Usage:  python3 -I -B scripts/run_repro.py [OUTPUT_DIR]   (Windows: py -3 -I -B scripts\\run_repro.py OUT)
It RE-RUNS the approved Gate 1 / Gate 2 code unchanged and compares the new results with the archived
original results and with data/approved_numbers.json.

Result classes (kept separate in the report):
  MATH   mathematical content: counts, verdicts, states, numeric results.   REQUIRED.
  BYTES  byte-level facts (identical / line-ending-only / formatting).      INFORMATIONAL, never decides the exit code.
  ENV    environment metadata (Python version, platform, ...).              INFORMATIONAL, never decides the exit code.
Environment fields excluded from the mathematical comparison are listed explicitly in ENV_FIELDS below.
Exit code: 0 all required checks passed; 1 mathematical mismatch; 2 required file missing; 3 runtime error
(highest applicable value wins). All file I/O is explicit UTF-8; console output is ASCII-safe and separate from data."""
import json, os, subprocess, sys, hashlib, platform, re
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "repro_output"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from compare_results import compare  # noqa: E402

# Environment-only fields that are excluded from the mathematical comparison (and reported when they differ).
ENV_FIELDS = {"gate1_lw003_gate1_results.json": ["_summary/python"]}

def say(msg):
    try:
        sys.stdout.write(msg + "\n")
    except UnicodeEncodeError:
        sys.stdout.write(msg.encode("ascii", "replace").decode("ascii") + "\n")

def sha(path, lf=False):
    with open(path, "rb") as f:
        b = f.read()
    if lf:
        b = b.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(b).hexdigest()

def load_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)

PY = [sys.executable, "-X", "utf8", "-I", "-B"]
G2 = os.path.join(ROOT, "scripts", "gate2"); G1 = os.path.join(ROOT, "scripts", "gate1")
D = os.path.join(ROOT, "data", "original_results")

def run(cmd, cwd, env=None):
    e = dict(os.environ); e.update(env or {}); e["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e)

def text(r):
    return (r.stdout + r.stderr).decode("utf-8", "replace")

items, status = [], {"math_fail": False, "missing": False, "runtime": False}
def item(id_, claim, cls, ok, detail=""):
    items.append({"id": id_, "claim": claim, "class": cls, "result": ("PASS" if ok else "FAIL") if cls == "MATH" else ("OK" if ok else "INFO"), "detail": detail})
    if cls == "MATH" and not ok:
        status["math_fail"] = True
    say("%-5s %s [%s] %s" % (items[-1]["result"], id_, cls, claim))

def need(path):
    if not os.path.exists(path):
        status["missing"] = True
        item("MISSING", "required file absent: " + os.path.relpath(path, ROOT).replace(os.sep, "/"), "MATH", False)
        return False
    return True

def runtime_error(id_, what, r):
    status["runtime"] = True
    item(id_, "runtime error: " + what, "MATH", False, text(r)[-400:])

os.makedirs(OUT, exist_ok=True)
required = [os.path.join(ROOT, p) for p in ["data/approved_numbers.json", "data/pinned_hashes.json", "data/original_results/gate2_results.json",
            "data/original_results/gate1_lw003_gate1_results.json", "data/original_results/phaseB_run-B001_results.json",
            "data/gate1_text/UFMT-LW-003_Gate1_public_fixture.md", "scripts/gate2/run_gate2_results.py",
            "scripts/gate2/tests/test_gate2.py", "scripts/gate1/03_code_unchanged/lw003_gate1_check.py",
            "scripts/gate1/03b_code_new/correct01_text_checks.py"]]
if not all([need(p) for p in required]):
    say("Required files are missing; stopping.")
    json.dump({"items": items, "exit_code": 2}, open(os.path.join(OUT, "repro_report.json"), "w", encoding="utf-8"), indent=1)
    sys.exit(2)
approved = load_json(os.path.join(ROOT, "data", "approved_numbers.json"))

# R0 pinned files (raw hash, or LF-normalized hash with a note)
pins = load_json(os.path.join(ROOT, "data", "pinned_hashes.json"))["files"]
bad, lf_only = [], []
for rel, e in pins.items():
    p = os.path.join(ROOT, rel.replace("/", os.sep))
    if not os.path.exists(p):
        bad.append(rel + " (missing)"); continue
    if sha(p) == e["raw"]: continue
    if "lf" in e and sha(p, True) == e["lf"]: lf_only.append(rel); continue
    bad.append(rel)
item("R0", "pinned Gate 2 code/baseline files match the approved hashes", "MATH", not bad, str(bad))
if lf_only:
    item("R0-LF", "%d text files match only after CRLF->LF (line endings converted by the checkout)" % len(lf_only), "BYTES", False, str(lf_only))

# R1 Gate 2 tests
r = run(PY + ["tests/test_gate2.py"], G2)
open(os.path.join(OUT, "gate2_test_output.txt"), "w", encoding="utf-8").write(text(r))
m = re.search(r"Ran (\d+) tests", text(r)); n = int(m.group(1)) if m else -1
item("R1", "Gate 2 automated tests %d/%d" % (approved["gate2_tests"]["total"], approved["gate2_tests"]["total"]), "MATH", r.returncode == 0 and n == approved["gate2_tests"]["total"], "ran=%s rc=%s" % (n, r.returncode))

# R2 Gate 2 results
g2out = os.path.join(OUT, "gate2_results_rerun.json")
r = run(PY + ["run_gate2_results.py", g2out], G2)
if r.returncode != 0 or not os.path.exists(g2out):
    runtime_error("R2", "run_gate2_results.py", r)
else:
    c = compare(g2out, os.path.join(D, "gate2_results.json"), ENV_FIELDS.get("gate2_results.json", []))
    item("R2a", "Gate 2 results: mathematical content equals the archived original", "MATH", c["math_content_equal"], c["classification"])
    item("R2b", "Gate 2 results file: " + c["classification"], "BYTES", c["bytes_equal"], "LF-normalized equal: %s" % c["bytes_equal_LF"])
    d = load_json(g2out); A = approved; s4 = d["S4_finite_sweep"]
    for key, got in [("cases", s4["cases"]), ("feasible", s4["feasible_R_nonempty"]), ("infeasible", s4["R_empty"]), ("equality", s4["D_star_equals_Bprime"]),
                     ("strict", s4["D_star_greater_than_Bprime"]), ("violations", s4["violations_of_D_star_ge_Bprime"])]:
        item("S4-" + key, "S4 %s = %d" % (key, A["S4"][key]), "MATH", got == A["S4"][key], "got %s" % got)
    item("S4-regions", "S4 region counts [equal,strict] A/B/C", "MATH", s4["by_region_[equal,strict]"] == A["S4"]["by_region_[equal,strict]"])
    s3 = d["S3_finite_sweep"]
    item("S3-cases", "S3 sweep cases with non-empty K = %d" % A["S3"]["cases"], "MATH", s3["cases_with_nonempty_K"] == A["S3"]["cases"])
    item("S3-third", "S3 plan-A third key component never needed (0)", "MATH", s3["cases_needing_third_key_component"] == 0)
    item("S3-AB", "S3 plan A = plan B in %d, differs in %d" % (A["S3"]["plan_A_equals_plan_B"], A["S3"]["plan_A_differs_from_plan_B"]), "MATH",
         (s3["plan_A_equals_plan_B"], s3["plan_A_differs_from_plan_B"]) == (A["S3"]["plan_A_equals_plan_B"], A["S3"]["plan_A_differs_from_plan_B"]))
    gs = d["guarantee_sweep"]
    item("G-verdicts", "guaranteed verdicts = %d, violations 0, applications %d" % (A["guarantee"]["verdicts"], A["guarantee"]["applications"]), "MATH",
         (gs["guaranteed_verdicts_confirmed"], gs["violations"], gs["applications_checked"]) == (A["guarantee"]["verdicts"], 0, A["guarantee"]["applications"]))

# R3 Gate 1
g1out = os.path.join(OUT, "gate1_results_rerun.json")
r = run(PY + ["lw003_gate1_check.py", g1out], os.path.join(G1, "03_code_unchanged"), {"LW002_DIR": os.path.join(G1, "03_code_unchanged", "lw002")})
if r.returncode != 0 or not os.path.exists(g1out):
    runtime_error("R3", "lw003_gate1_check.py", r)
else:
    envf = ENV_FIELDS["gate1_lw003_gate1_results.json"]
    c = compare(g1out, os.path.join(D, "gate1_lw003_gate1_results.json"), envf)
    item("R3a", "Gate 1 results: mathematical content equals the archived original (env fields excluded: %s)" % ",".join(envf), "MATH", c["math_content_equal"], c["classification"])
    item("R3b", "Gate 1 results file: " + c["classification"], "BYTES", c["bytes_equal"], "LF-normalized equal: %s" % c["bytes_equal_LF"])
    for dd in c["env_diffs"]:
        item("ENV-" + dd["path"], "environment field %s: archived=%r, this run=%r" % (dd["path"], dd["b"], dd["a"]), "ENV", False)
    g1 = load_json(g1out)
    for key, sec, name, want in [("G1-S2", "B2_S2", "S2 cases (L,U in 0..7, melodies len1-3, pitch 0..7)", 37376),
                                 ("G1-S3", "B3_S3", "S3 feasible cases checked", 35648),
                                 ("G1-S4dp", "B4_S4", "DP min-distortion vs brute force (cases)", 25920),
                                 ("G1-S4opt", "B4_S4", "S4 optimisation cases (len3, pitch 0..11, L=0, U 0..23, n 0..11)", 497664)]:
        item(key, "Gate 1 case count %d regenerated by lw003_gate1_check.py" % want, "MATH", g1[sec][name] == want)
    item("G1-failures", "Gate 1 check reports 0 failures", "MATH", g1["_summary"]["n_failures"] == 0)

# R4 text checks
r = run(PY + ["correct01_text_checks.py", os.path.join(ROOT, "data", "gate1_text", "UFMT-LW-003_Gate1_public_fixture.md")], os.path.join(G1, "03b_code_new"))
open(os.path.join(OUT, "correct01_text_checks_output.txt"), "w", encoding="utf-8").write(text(r))
item("R4", "correct01_text_checks.py exits 0 (all PASS lines)", "MATH", r.returncode == 0 and "FAIL" not in text(r))

# R5 Phase B counts
pb = load_json(os.path.join(D, "phaseB_run-B001_results.json"))["tables"]
cnt = {"f_AB": dict(Counter(x["status"] for x in pb["f_AB"])), "f_BA": dict(Counter(x["status"] for x in pb["f_BA"])),
       "round_trip": dict(Counter(x["equivalence"] + "/" + x["state"] for x in pb["round_trip"])),
       "triangle": dict(Counter(x["state"] for x in pb["triangle"]))}
want = {"f_AB": {"Defined": 9}, "f_BA": {"Defined": 15, "Unsupported": 9},
        "round_trip": {"strict_A/agree": 7, "degree_A/agree": 9, "strict_A/overlap": 2}, "triangle": {"agree": 8, "overlap": 1}}
item("R5", "Phase B instance counts (Table 1 of the paper) recomputed from archived results.json", "MATH", cnt == want, str(cnt))

# report
code = 3 if status["runtime"] else (2 if status["missing"] else (1 if status["math_fail"] else 0))
rec = [{"id": k, "claim": v, "class": "RECORDED", "result": "NOT_RERUN_HERE"} for k, v in approved["recorded_only"].items()]
rep = {"exit_code": code,
       "environment_metadata_of_this_run": {"platform": platform.platform(), "python": platform.python_version(), "executable_name": os.path.basename(sys.executable)},
       "math_items": [i for i in items if i["class"] == "MATH"],
       "byte_items": [i for i in items if i["class"] == "BYTES"],
       "env_items": [i for i in items if i["class"] == "ENV"],
       "recorded_items": rec, "env_fields_excluded_from_math_comparison": ENV_FIELDS}
with open(os.path.join(OUT, "repro_report.json"), "w", encoding="utf-8") as f:
    json.dump(rep, f, indent=1, sort_keys=True)
mi = rep["math_items"]
say("\nMATH items: %d, PASS: %d, FAIL: %d | BYTES notes: %d | ENV notes: %d | exit code %d" % (
    len(mi), sum(i["result"] == "PASS" for i in mi), sum(i["result"] == "FAIL" for i in mi), len(rep["byte_items"]), len(rep["env_items"]), code))
sys.exit(code)
