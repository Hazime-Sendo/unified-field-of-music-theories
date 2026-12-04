"""Read-only data-exchange layer to the fixed baselines (Gate 1 correct01, Phase B v0.2.0 / run-B001).
- Opens baseline files ONLY for reading bytes (zip members or plain files); never writes inside a baseline.
- Never imports Phase B or Gate 1 code. Pinned SHA-256 values are checked before any content is used.
- Phase B vocabulary is translated by an explicit table (Gate 1 4.5); Phase B definitions are not changed."""
import hashlib, json, os, zipfile
from .states import (Verdict, evaluated, non_eval, EVALUATED, UNSUPPORTED, OUT_OF_DOMAIN, UNDEFINED)
from .melody import melody_from_json

PHASEB_ZIP_SHA256 = "6d76926bf1a5f8ac1926f723b439447f2d564f7fc84f659607bba001253eea2d"
PHASEB_RESULTS_SHA256 = "db2fdba2dfe16c8f5230027f5107563e863984ff828766a259e5815c1e2c5bf9"
GATE1_ZIP_SHA256 = "7aa8ae66501cffae9897bb7ddd178da2df825143fba55d68b200f587eac1722f"
GATE1_RESULTS_SHA256 = "c96f3354191b3e9afb974d1145b7c3764da67400e210250d774527df10c1920f"
PB_ROOT = "ufmt_stage1/"


class BaselineMismatch(RuntimeError):
    pass


def sha256_bytes(b): return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:                       # read-only
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --- vocabulary translation tables (explicit; Gate 1 4.5) -------------------------------------------------
MAP_STATUS = {"Defined": EVALUATED, "Unsupported": UNSUPPORTED, "OutOfDomain": OUT_OF_DOMAIN}
COMPARISON = {   # Phase B path-comparison state -> (Gate 2 profile view, note)
    "agree": ("Preserved", None), "differ": ("Changed", None),
    "overlap": (None, "set-valued partial agreement; not representable in the two-valued profile (Gate 1 4.5)"),
    "undefined": ("Undefined", None), "incomparable": ("OutOfDomain", "INCOMPARABLE_REPRESENTATIONS")}


def translate_map_status(pb_status, pb_reason=""):
    if pb_status not in MAP_STATUS:
        raise BaselineMismatch(f"unknown Phase B MapResult.status {pb_status!r}")
    st = MAP_STATUS[pb_status]
    if st == EVALUATED:
        return {"status": st, "reason": None}
    return {"status": st, "reason": "METHOD_UNDEFINED" if st == UNSUPPORTED else "TRANSFORM_NOT_APPLICABLE",
            "phaseb_reason_text": pb_reason}


def translate_comparison(state):
    if state not in COMPARISON:
        raise BaselineMismatch(f"unknown Phase B comparison state {state!r}")
    view, note = COMPARISON[state]
    if view in ("Preserved", "Changed"):
        return {"profile_view": {"status": EVALUATED, "result": view}, "relation": state}
    if view == "Undefined":
        return {"profile_view": {"status": UNDEFINED, "result": None, "reason": "MISSING_KEY"}, "relation": state,
                "note": "Phase B 'undefined' = missing premise; the precise Gate 2 reason code is not recoverable from the state alone"}
    if view == "OutOfDomain":
        return {"profile_view": {"status": OUT_OF_DOMAIN, "result": None, "reason": note}, "relation": state}
    return {"profile_view": None, "relation": state, "note": note}


class PhaseBReader:
    """Reads a Phase B baseline from the pinned ZIP (preferred) or an extracted directory. Read-only."""
    def __init__(self, path, verify=True):
        self.path = path
        self._zip = zipfile.ZipFile(path, "r") if os.path.isfile(path) else None
        if self._zip is not None and verify and sha256_file(path) != PHASEB_ZIP_SHA256:
            raise BaselineMismatch("Phase B ZIP SHA-256 differs from the pinned baseline")
        if verify:
            if sha256_bytes(self.read("results/run-B001/results.json")) != PHASEB_RESULTS_SHA256:
                raise BaselineMismatch("run-B001 results.json SHA-256 differs from the pinned baseline")

    def read(self, rel):
        if self._zip is not None:
            return self._zip.read(PB_ROOT + rel)
        with open(os.path.join(self.path, rel), "rb") as f:
            return f.read()

    def results(self): return json.loads(self.read("results/run-B001/results.json").decode("utf-8"))

    def example(self, n): return json.loads(self.read(f"examples/example_{n:02d}.json").decode("utf-8"))

    def melody(self, n): return melody_from_json(self.example(n))

    def import_tables(self):
        """Translate run-B001 tables into Gate 2 exchange records."""
        t = self.results()["tables"]
        recs = {"maps": [], "comparisons": []}
        for name in ("f_AB", "f_BA"):
            for r in t[name]:
                x = translate_map_status(r["status"], r.get("reason", ""))
                recs["maps"].append({"table": name, "input": r["input"], "phaseb_status": r["status"], **x,
                                     "n_candidates": len(r.get("candidates", []))})
        for name in ("round_trip", "triangle"):
            for r in t[name]:
                recs["comparisons"].append({"table": name, "input": r["input"], "phaseb_state": r["state"],
                                            "equivalence": r.get("equivalence"), **translate_comparison(r["state"])})
        return recs

    def close(self):
        if self._zip is not None:
            self._zip.close()


def check_gate1_results(path):
    """Verify the pinned Gate 1 results JSON and return its parsed content (read-only)."""
    if sha256_file(path) != GATE1_RESULTS_SHA256:
        raise BaselineMismatch("Gate 1 results JSON SHA-256 differs from the pinned baseline")
    with open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8"))
