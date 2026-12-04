"""Hand-checkable demo (Model A). Run: python3 -I -B examples/model_a_demo.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from rgd.experiments import run_model_a
r = run_model_a()
print("L(target) before:", r["L_target_before"])
print("L(target) after :", r["L_target_after"])
print("emergent        :", r["emergent_not_in_source"])
print("stats           :", r["stats"])
