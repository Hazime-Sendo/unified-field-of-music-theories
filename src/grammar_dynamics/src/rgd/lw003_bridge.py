"""Read-only bridge to the LW-003 Phase B package (pinned by SHA-256).  The ZIP is copied unchanged under inherited/;
it is verified, extracted into a temporary directory, and imported.  Nothing in it is modified."""
from __future__ import annotations
import hashlib, os, sys, tempfile, zipfile, importlib

PHASE_B_SHA256 = "6d76926bf1a5f8ac1926f723b439447f2d564f7fc84f659607bba001253eea2d"
_HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ZIP = os.path.normpath(os.path.join(_HERE, "..", "..", "inherited", "ufmt_stage1_phaseB.zip"))
_cache = {}


class BridgeError(RuntimeError):
    pass


def load_ufmt(zip_path: str = None):
    zip_path = zip_path or os.environ.get("UFMT_PHASEB_ZIP") or DEFAULT_ZIP
    if "ufmt" in _cache:
        return _cache["ufmt"]
    if not os.path.exists(zip_path):
        raise BridgeError(f"Phase B ZIP not found: {zip_path}")
    with open(zip_path, "rb") as _fh:
        h = hashlib.sha256(_fh.read()).hexdigest()
    if h != PHASE_B_SHA256:
        raise BridgeError(f"Phase B ZIP hash mismatch: {h}")
    d = tempfile.mkdtemp(prefix="ufmt_phaseB_")
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(d)
    root = None
    for dp, dn, fn in os.walk(d):
        if os.path.basename(dp) == "ufmt" and "classical_harmony.py" in fn:
            root = os.path.dirname(dp); break
    if root is None:
        raise BridgeError("ufmt package not found inside the ZIP")
    sys.dont_write_bytecode = True
    sys.path.insert(0, root)
    ufmt = importlib.import_module("ufmt")
    mods = {n: importlib.import_module(f"ufmt.{n}") for n in ("classical_harmony", "berklee_harmony", "theory_maps", "music_model", "mapping")}
    _cache["ufmt"] = (ufmt, mods, h)
    return _cache["ufmt"]


# ---------------------------------------------------------------- D002: Gate 2 (preservation profile, S4) read-only bridge
GATE2_SHA256 = "28d735a4ce1c4c501fb8a1f822ca0b006828477a9db9d57a6307528f6e95416a"
DEFAULT_GATE2_ZIP = os.path.normpath(os.path.join(_HERE, "..", "..", "inherited", "ufmt_lw003_gate2_candidate01.zip"))


def load_gate2(zip_path: str = None):
    """Hash-verified, read-only import of the Gate 2 package (gate2.melody, gate2.profile, gate2.s4, gate2.states)."""
    zip_path = zip_path or os.environ.get("UFMT_GATE2_ZIP") or DEFAULT_GATE2_ZIP
    if "gate2" in _cache:
        return _cache["gate2"]
    if not os.path.exists(zip_path):
        raise BridgeError(f"Gate 2 ZIP not found: {zip_path}")
    with open(zip_path, "rb") as _fh:
        h = hashlib.sha256(_fh.read()).hexdigest()
    if h != GATE2_SHA256:
        raise BridgeError(f"Gate 2 ZIP hash mismatch: {h}")
    d = tempfile.mkdtemp(prefix="ufmt_gate2_")
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(d)
    root = None
    for dp, dn, fn in os.walk(d):
        if os.path.basename(dp) == "gate2" and "profile.py" in fn:
            root = os.path.dirname(dp); break
    if root is None:
        raise BridgeError("gate2 package not found inside the ZIP")
    sys.dont_write_bytecode = True
    sys.path.insert(0, root)
    mods = {n: importlib.import_module(f"gate2.{n}") for n in ("melody", "profile", "s4", "states")}
    _cache["gate2"] = (mods, h)
    return _cache["gate2"]
