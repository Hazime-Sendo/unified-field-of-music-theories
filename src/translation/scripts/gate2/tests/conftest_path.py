import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
PHASEB_ZIP = os.environ.get("PHASEB_ZIP", os.path.join(ROOT, "baseline", "ufmt_stage1_phaseB.zip"))
GATE1_JSON = os.environ.get("GATE1_RESULTS", os.path.join(ROOT, "baseline", "gate1_lw003_gate1_results.json"))
