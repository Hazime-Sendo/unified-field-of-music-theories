"""Status / result / reason model fixed by Gate 1 correct01 (section 4.2).
status in {Evaluated, Undefined, Unsupported, OutOfDomain, NotEvaluated}; the four non-Evaluated names are the
Gate 1 four states. result in {Preserved, Changed} only when status == Evaluated."""
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

EVALUATED = "Evaluated"
UNDEFINED, UNSUPPORTED, OUT_OF_DOMAIN, NOT_EVALUATED = "Undefined", "Unsupported", "OutOfDomain", "NotEvaluated"
NON_EVALUATED = (OUT_OF_DOMAIN, UNSUPPORTED, UNDEFINED, NOT_EVALUATED)   # = decision order of Gate 1 4.2
STATUSES = (EVALUATED,) + NON_EVALUATED
RESULTS = ("Preserved", "Changed")
BASES = ("guarantee", "observed")
REASONS = {
    UNSUPPORTED: ("SPEC_UNDEFINED", "METHOD_UNDEFINED", "NOT_IMPLEMENTED"),
    OUT_OF_DOMAIN: ("TRANSFORM_NOT_APPLICABLE", "POLYPHONIC_INPUT", "NO_FEASIBLE_REALIZATION",
                    "INCOMPARABLE_REPRESENTATIONS"),
    UNDEFINED: ("MISSING_KEY", "MISSING_METER", "MISSING_WINDOW"),
    NOT_EVALUATED: ("EXPERIMENT_REQUIRED", "NOT_RUN"),
}


class StateError(ValueError):
    pass


@dataclass(frozen=True)
class Verdict:
    status: str
    result: Optional[str] = None
    reason: Optional[str] = None
    basis: Optional[str] = None
    detail: Dict[str, Any] = field(default_factory=dict, compare=False, hash=False)

    def __post_init__(self):
        if self.status not in STATUSES:
            raise StateError(f"bad status {self.status!r}")
        if self.status == EVALUATED:
            if self.result not in RESULTS or self.basis not in BASES or self.reason is not None:
                raise StateError("Evaluated needs result in Preserved/Changed, a basis, and no reason")
        else:
            if self.result is not None or self.basis is not None:
                raise StateError("a non-Evaluated status must not carry result or basis")
            if self.reason not in REASONS[self.status]:
                raise StateError(f"reason {self.reason!r} not allowed for {self.status}")

    def to_dict(self):
        d = {"status": self.status, "result": self.result}
        if self.status == EVALUATED:
            d["basis"] = self.basis
        else:
            d["reason"] = self.reason
        if self.detail:
            d["detail"] = self.detail
        return d

    def display(self):
        """Display rule (Gate 1 4.2): never show a non-Evaluated state as Preserved/Changed."""
        return self.result if self.status == EVALUATED else f"{self.status}({self.reason})"


def evaluated(result, basis, **detail):
    return Verdict(EVALUATED, result=result, basis=basis, detail=detail)


def non_eval(status, reason, **detail):
    return Verdict(status, reason=reason, detail=detail)


def legacy_five(v: Verdict) -> str:
    """Derive the audit01 five-state name (Gate 1 4.2 mapping table)."""
    if v.status == EVALUATED:
        return v.result
    if v.status in (UNSUPPORTED, OUT_OF_DOMAIN):
        return "Unsupported"
    return v.status


def combine_statuses(statuses):
    """Priority for several non-Evaluated statuses: OutOfDomain > Unsupported > Undefined > NotEvaluated."""
    for s in NON_EVALUATED:
        if s in statuses:
            return s
    return EVALUATED
