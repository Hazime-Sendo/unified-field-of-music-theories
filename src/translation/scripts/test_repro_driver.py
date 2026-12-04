#!/usr/bin/env python3
"""Failure-detection tests for run_repro.py and compare_results.py (stdlib only).
Each scenario works on a scratch COPY of the package (placed in a directory whose name contains
non-ASCII characters, to exercise path/encoding handling); nothing in the real package is modified.
Run:  python3 -I -B scripts/test_repro_driver.py      (about 3 minutes; runs the driver 9 times)
Exit code 0 only if every scenario behaves as specified."""
import json, os, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PY = [sys.executable, "-X", "utf8", "-I", "-B"]
SKIP = {"repro_output", "__pycache__"}

def read(p):
    with open(p, "rb") as f: return f.read()
def write(p, b):
    with open(p, "wb") as f: f.write(b)

class Driver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ufmt_再現_")  # non-ASCII directory name

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def scratch(self, name):
        dst = os.path.join(self.tmp, name)
        shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(*SKIP))
        return dst

    def run_driver(self, pkg, env=None):
        out = os.path.join(pkg, "..", "out_" + os.path.basename(pkg))
        e = dict(os.environ); e.update(env or {})
        r = subprocess.run(PY + [os.path.join(pkg, "scripts", "run_repro.py"), out], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e)
        rep = None
        p = os.path.join(out, "repro_report.json")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f: rep = json.load(f)
        return r.returncode, rep

    def test_1_baseline_passes(self):
        code, rep = self.run_driver(self.scratch("t1"))
        self.assertEqual(code, 0)
        self.assertTrue(all(i["result"] == "PASS" for i in rep["math_items"]))

    def test_2_one_number_changed_fails(self):
        pkg = self.scratch("t2"); p = os.path.join(pkg, "data", "original_results", "gate2_results.json")
        s = read(p).decode("utf-8"); old = '"feasible_R_nonempty": 321840'
        self.assertIn(old, s); write(p, s.replace(old, '"feasible_R_nonempty": 321841').encode("utf-8"))
        code, rep = self.run_driver(pkg)
        self.assertEqual(code, 1)
        self.assertTrue(any(i["id"] == "R2a" and i["result"] == "FAIL" for i in rep["math_items"]))

    def test_3_verdict_state_changed_fails(self):
        pkg = self.scratch("t3"); p = os.path.join(pkg, "data", "original_results", "gate2_results.json")
        s = read(p).decode("utf-8"); old = '"map_status": "Evaluated"'
        self.assertIn(old, s); write(p, s.replace(old, '"map_status": "OutOfDomain"', 1).encode("utf-8"))
        code, rep = self.run_driver(pkg)
        self.assertEqual(code, 1)
        self.assertTrue(any(i["id"] == "R2a" and i["result"] == "FAIL" for i in rep["math_items"]))

    def test_4_missing_required_file_fails(self):
        pkg = self.scratch("t4"); os.remove(os.path.join(pkg, "data", "original_results", "gate2_results.json"))
        code, rep = self.run_driver(pkg)
        self.assertEqual(code, 2)

    def test_5_line_ending_only_is_classified_not_failed(self):
        pkg = self.scratch("t5"); p = os.path.join(pkg, "data", "original_results", "gate2_results.json")
        b = read(p); write(p, b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        code, rep = self.run_driver(pkg)
        self.assertEqual(code, 0)
        note = [i for i in rep["byte_items"] if i["id"] == "R2b"][0]
        self.assertIn("line-ending-only", note["claim"]); self.assertEqual(note["result"], "INFO")

    def test_6_python_version_is_metadata_not_failure(self):
        pkg = self.scratch("t6"); p = os.path.join(pkg, "data", "original_results", "gate1_lw003_gate1_results.json")
        s = read(p).decode("utf-8"); old = '"python": "3.13.18"'
        self.assertIn(old, s); write(p, s.replace(old, '"python": "3.12.14"').encode("utf-8"))
        code, rep = self.run_driver(pkg)
        self.assertEqual(code, 0)
        self.assertTrue(any("_summary/python" in i["id"] for i in rep["env_items"]))
        self.assertTrue(all(i["result"] == "PASS" for i in rep["math_items"]))

    def test_7_exclusion_does_not_hide_numbers(self):
        pkg = self.scratch("t7"); p = os.path.join(pkg, "data", "original_results", "gate1_lw003_gate1_results.json")
        s = read(p).decode("utf-8"); old = '"n_failures": 0'
        self.assertIn(old, s); write(p, s.replace(old, '"n_failures": 1').encode("utf-8"))
        code, rep = self.run_driver(pkg)
        self.assertEqual(code, 1)

    def test_8_ascii_only_console_still_passes(self):
        code, rep = self.run_driver(self.scratch("t8"), {"PYTHONIOENCODING": "cp1252", "LC_ALL": "C", "LANG": "C"})
        self.assertEqual(code, 0)

    def test_9_compare_tool_senses(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from compare_results import compare
        a = os.path.join(self.tmp, "a.json"); b = os.path.join(self.tmp, "b.json")
        write(a, b'{"x": 1,\n "env": "A"}\n'); write(b, b'{"x": 1,\r\n "env": "B"}\r\n')
        c = compare(a, b, ["env"])
        self.assertFalse(c["bytes_equal"]); self.assertFalse(c["json_equal"]); self.assertTrue(c["math_content_equal"])
        self.assertEqual(c["env_diffs"][0]["path"], "env")
        c2 = compare(a, b, [])
        self.assertFalse(c2["math_content_equal"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
