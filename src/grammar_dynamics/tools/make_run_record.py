"""Write results/final_run_record.json: environment, hashes of the source files and of the unit results, and per-unit run metadata.
Run after the last experiment run.  Environment-dependent fields are grouped under 'environment' (never compared as mathematics)."""
import hashlib, json, os, platform, sys, glob
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
osr = {}
try:
    for line in open("/etc/os-release", encoding="utf-8"):
        if "=" in line:
            k, v = line.strip().split("=", 1); osr[k] = v.strip('"')
except OSError:
    pass
rec = {"environment": {"python": platform.python_version(), "implementation": platform.python_implementation(), "platform": platform.platform(),
                       "os_release_pretty_name": osr.get("PRETTY_NAME"), "confirmed_environment": "the environment in which this record was produced",
                       "assumed_compatible_not_tested": ["Python 3.12 on Ubuntu 22.04/24.04 (standard library only)"]},
       "src_sha256": {os.path.relpath(p, ROOT): sha(p) for p in sorted(glob.glob(os.path.join(ROOT, "src", "rgd", "*.py")))},
       "inherited_sha256": {os.path.relpath(p, ROOT): sha(p) for p in sorted(glob.glob(os.path.join(ROOT, "inherited", "*.zip")))},
       "units": {}}
for p in sorted(glob.glob(os.path.join(ROOT, "results", "units", "*.json"))):
    d = json.load(open(p, encoding="utf-8"))
    rec["units"][os.path.basename(p)] = {"sha256": sha(p), "run": d.get("_run")}
out = os.path.join(ROOT, "results", "final_run_record.json")
json.dump(rec, open(out, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, sort_keys=True)
print("wrote", out)
