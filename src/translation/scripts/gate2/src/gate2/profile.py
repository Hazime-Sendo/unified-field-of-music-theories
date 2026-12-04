"""Preservation profile of 10 properties (Gate 1 4.1), evaluated on an (input, output) pair.
Decision order (Gate 1 4.2): OutOfDomain -> Unsupported -> Undefined -> NotEvaluated -> Evaluated.
Properties 6, 7: Unsupported/SPEC_UNDEFINED (never imputed). Property 10: NotEvaluated/EXPERIMENT_REQUIRED (no claim)."""
from .melody import Melody, ic
from .states import (Verdict, evaluated, non_eval, EVALUATED, OUT_OF_DOMAIN, UNSUPPORTED, UNDEFINED, NOT_EVALUATED)

PROPS = ("pitch_class", "abs_interval", "interval_class", "contour", "rhythm",
         "meter", "harmonic_function", "range", "length_order", "audibility")
NUMBER = {p: i + 1 for i, p in enumerate(PROPS)}
MONO_PROPS = ("pitch_class", "abs_interval", "interval_class", "contour", "rhythm", "length_order")


def _sign(d): return (d > 0) - (d < 0)


def _differences(prop, P: Melody, Q: Melody):
    """Return list of positions where the property differs (positions index events; length mismatch -> ['length'])."""
    if prop == "length_order":
        return [] if len(P.events) == len(Q.events) else ["length"]
    if prop == "rhythm":
        if len(P.events) != len(Q.events):
            return ["length"]
        return [i for i, (a, b) in enumerate(zip(P.events, Q.events)) if (a.onset, a.duration) != (b.onset, b.duration)]
    if prop == "pitch_class":
        if len(P.events) != len(Q.events):
            return ["length"]
        return [i for i, (a, b) in enumerate(zip(P.pitches, Q.pitches)) if a % 12 != b % 12]
    f = {"abs_interval": lambda d: d, "interval_class": ic, "contour": _sign}[prop]
    a, b = P.intervals(), Q.intervals()
    if len(a) != len(b):
        return ["length"]
    return [i for i, (x, y) in enumerate(zip(a, b)) if f(x) != f(y)]


def evaluate_property(prop, P: Melody, Q: Melody, transform=None, window=None):
    if prop == "meter":
        return non_eval(UNSUPPORTED, "SPEC_UNDEFINED", note="beat position needs a meter/bar-line definition (open issue)")
    if prop == "harmonic_function":
        return non_eval(UNSUPPORTED, "SPEC_UNDEFINED", note="harmonic-function equivalence is not specified (open issue)")
    if prop == "audibility":
        return non_eval(NOT_EVALUATED, "EXPERIMENT_REQUIRED", note="requires a listening experiment; no claim is made")
    if prop in MONO_PROPS and not (P.is_monophonic() and Q.is_monophonic()):
        return non_eval(OUT_OF_DOMAIN, "POLYPHONIC_INPUT")
    if prop == "range":
        w = window or Q.window or P.window
        if w is None:
            return non_eval(UNDEFINED, "MISSING_WINDOW")
        bad = [i for i, p in enumerate(Q.pitches) if not (w[0] <= p <= w[1])]
        res = "Changed" if bad else "Preserved"
        det = {"window": list(w), "violations": bad} if bad else {"window": list(w)}
    else:
        diff = _differences(prop, P, Q)
        res = "Changed" if diff else "Preserved"
        det = {"positions": diff} if diff else {}
    basis = "observed"
    if transform is not None:
        g = transform.guarantees(prop, P, Q)
        if g is not None:
            if g != res:
                raise AssertionError(f"guarantee violated: {transform.describe()} {prop} guaranteed {g}, observed {res}")
            basis = "guarantee"
    return evaluated(res, basis, **det)


CODES = {"pitch_class": "pitch_class_changed", "abs_interval": "interval_changed", "interval_class": "interval_class_changed",
         "contour": "contour_changed", "rhythm": "rhythm_changed", "range": "out_of_window", "length_order": "length_changed"}


def residual_of(profile):
    """Residual items for everything that is not a plain Preserved (kind: changed|out_of_domain|unsupported|undefined|not_evaluated)."""
    items = []
    for prop in PROPS:
        v = profile[prop]
        if v.status == EVALUATED:
            if v.result == "Changed":
                key = "violations" if prop == "range" else "positions"
                for pos in v.detail.get(key, [None]):
                    items.append({"property": prop, "kind": "changed", "code": CODES[prop], "position": pos})
        else:
            kind = {"OutOfDomain": "out_of_domain", "Unsupported": "unsupported", "Undefined": "undefined",
                    "NotEvaluated": "not_evaluated"}[v.status]
            items.append({"property": prop, "kind": kind, "code": v.reason, "position": None})
    return items


def evaluate_profile(P: Melody, Q: Melody, transform=None, window=None):
    prof = {p: evaluate_property(p, P, Q, transform, window) for p in PROPS}
    return prof, residual_of(prof)


def profile_record(P: Melody, transform, window=None, convention="A"):
    """Full record in the Gate 1 4.6 shape. If the transform is not applicable, every defined property gets that
    OutOfDomain status (the map as a whole is outside its domain)."""
    out = transform.apply(P)
    rec = {"convention": convention, "input": list(P.pitches), "transformation": transform.describe()}
    if out.status != EVALUATED:
        v = non_eval(out.status, out.reason, **out.detail)
        prof = {}
        for p in PROPS:
            if p in ("meter", "harmonic_function", "audibility"):
                prof[p] = evaluate_property(p, P, P)
            else:
                prof[p] = v
        rec.update(output=None, map_status=out.status, map_reason=out.reason, map_detail=out.detail)
    else:
        prof, _ = evaluate_profile(P, out.output, transform, window or out.output.window or P.window)
        rec.update(output=list(out.output.pitches), map_status=EVALUATED, map_reason=None, map_detail=out.detail)
    rec["profile"] = {p: prof[p].to_dict() for p in PROPS}
    rec["residual"] = residual_of(prof)
    return rec
