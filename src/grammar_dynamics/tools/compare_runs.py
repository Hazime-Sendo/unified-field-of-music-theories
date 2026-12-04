"""Compare two result directories (unit JSON files) in three separate classes (D003 8.3):
  1. semantic/mathematical identity  (after removing environment- and timing-dependent keys)
  2. byte identity                    (raw file bytes)
  3. environment-dependent differences (timing, python version, epochs): listed, never counted as mathematical differences
A mathematical difference is never reclassified as environmental.  Usage: python3 -I -B tools/compare_runs.py DIR_A DIR_B"""
import json, os, sys

ENV_KEY_PARTS = ("second", "epoch", "python", "_run", "wall", "repeats")

def is_env(key: str) -> bool:
    return any(p in key for p in ENV_KEY_PARTS)

def strip(x, path="", env=None):
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            if is_env(str(k)):
                if env is not None: env.append((path + "/" + str(k), v))
                continue
            out[k] = strip(v, path + "/" + str(k), env)
        return out
    if isinstance(x, list):
        return [strip(v, path + f"[{i}]", env) for i, v in enumerate(x)]
    return x

def diff(a, b, path=""):
    if type(a) != type(b): return [(path, a, b)]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b: out.append((path + "/" + str(k), a.get(k, "<missing>"), b.get(k, "<missing>")))
            else: out += diff(a[k], b[k], path + "/" + str(k))
        return out
    if isinstance(a, list):
        if len(a) != len(b): return [(path + "#len", len(a), len(b))]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, path + f"[{i}]")]
    return [] if a == b else [(path, a, b)]

def main(da, db):
    names = sorted(set(os.listdir(da)) | set(os.listdir(db)))
    report = {}
    for n in names:
        if not n.endswith(".json"): continue
        pa, pb = os.path.join(da, n), os.path.join(db, n)
        if not (os.path.exists(pa) and os.path.exists(pb)):
            report[n] = {"status": "only in one directory"}; continue
        ba, bb = open(pa, "rb").read(), open(pb, "rb").read()
        ea, eb = [], []
        ja, jb = strip(json.loads(ba), env=ea), strip(json.loads(bb), env=eb)
        d = diff(ja, jb)
        report[n] = {"byte_identical": ba == bb, "semantic_identical": not d, "math_differences": d[:20], "n_math_differences": len(d),
                     "n_env_keys_differing": sum(1 for (p1, v1), (p2, v2) in zip(ea, eb) if v1 != v2)}
    print(json.dumps(report, ensure_ascii=False, indent=1, default=repr))
    return all(r.get("semantic_identical", False) for r in report.values())

if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1], sys.argv[2]) else 1)
