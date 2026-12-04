#!/usr/bin/env python3
"""Compare two JSON files in separate, named senses (stdlib only; all file I/O is explicit UTF-8).
  bytes_equal            : raw bytes equal
  bytes_equal_LF         : bytes equal after the ONLY normalization used here: CRLF and lone CR -> LF
  json_equal             : parsed JSON values equal (all fields)
  math_content_equal     : parsed JSON equal after removing ONLY the explicitly listed environment fields
  env_diffs              : the listed environment fields that differ (never hidden)
Environment fields are given as '/'-separated key paths (e.g. '_summary/python'). Numeric results,
counts and verdict/state fields must never be listed.
CLI: python3 -I compare_results.py A.json B.json [--env-field PATH ...]"""
import json, sys, hashlib

def read_bytes(p):
    with open(p, "rb") as f:
        return f.read()

def norm(b):
    return b.replace(b"\r\n", b"\n").replace(b"\r", b"\n")

def parse(b):
    return json.loads(b.decode("utf-8-sig"))

def _get(d, path):
    cur = d
    for k in path.split("/"):
        if not isinstance(cur, dict) or k not in cur:
            return (False, None)
        cur = cur[k]
    return (True, cur)

def _drop(d, path):
    keys = path.split("/")
    cur = d
    for k in keys[:-1]:
        if not isinstance(cur, dict) or k not in cur:
            return
        cur = cur[k]
    if isinstance(cur, dict):
        cur.pop(keys[-1], None)

def compare(a, b, env_fields=()):
    ra, rb = read_bytes(a), read_bytes(b)
    ja, jb = parse(ra), parse(rb)
    env_diffs = []
    for p in env_fields:
        fa, va = _get(ja, p); fb, vb = _get(jb, p)
        if (fa, va) != (fb, vb):
            env_diffs.append({"path": p, "a": va if fa else "<absent>", "b": vb if fb else "<absent>"})
    import copy
    ca, cb = copy.deepcopy(ja), copy.deepcopy(jb)
    for p in env_fields:
        _drop(ca, p); _drop(cb, p)
    math_eq = ca == cb
    bytes_eq = ra == rb
    bytes_lf = norm(ra) == norm(rb)
    if bytes_eq: cls = "byte-identical"
    elif bytes_lf: cls = "line-ending-only difference"
    elif ja == jb: cls = "same JSON value, different formatting"
    elif math_eq: cls = "differs only in listed environment fields"
    else: cls = "MATHEMATICAL CONTENT DIFFERS"
    return {"bytes_equal": bytes_eq, "bytes_equal_LF": bytes_lf, "json_equal": ja == jb,
            "math_content_equal": math_eq, "env_diffs": env_diffs, "env_fields_excluded": list(env_fields),
            "classification": cls,
            "sha256_a": hashlib.sha256(ra).hexdigest(), "sha256_b": hashlib.sha256(rb).hexdigest(),
            "sha256_a_LF": hashlib.sha256(norm(ra)).hexdigest(), "sha256_b_LF": hashlib.sha256(norm(rb)).hexdigest()}

if __name__ == "__main__":
    args = sys.argv[1:]
    env = []
    while "--env-field" in args:
        i = args.index("--env-field"); env.append(args[i + 1]); del args[i:i + 2]
    sys.stdout.write(json.dumps(compare(args[0], args[1], env), indent=1) + "\n")
