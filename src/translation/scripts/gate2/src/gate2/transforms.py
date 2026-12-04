"""Partial maps on melodies with explicit domains, guarantees and composition (G2-2).
A map application returns MapOutcome(status, output, reason, detail): status Evaluated = map applied (Gate 1 4.5: Evaluated <-> Defined)."""
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple
from .melody import Melody
from .states import EVALUATED, OUT_OF_DOMAIN, UNSUPPORTED, REASONS
from . import s3, s4


@dataclass(frozen=True)
class MapOutcome:
    status: str
    output: Optional[Melody] = None
    reason: Optional[str] = None
    detail: Dict[str, Any] = field(default_factory=dict, compare=False, hash=False)

    def __post_init__(self):
        if self.status == EVALUATED:
            assert self.output is not None and self.reason is None
        else:
            assert self.output is None and self.reason in REASONS[self.status], (self.status, self.reason)


class Transform:
    name = "abstract"
    def params(self): return {}
    def apply(self, mel: Melody) -> MapOutcome: raise NotImplementedError
    def guarantees(self, prop: str, mel: Melody, out: Melody) -> Optional[str]:
        """'Preserved' / 'Changed' when a hand-proved statement applies to this map on this input, else None."""
        return None
    def describe(self): return {"name": self.name, **self.params()}


EQ_PROPS_BASE = ("abs_interval", "interval_class", "contour", "rhythm", "length_order")


class Transpose(Transform):
    name = "transpose"
    def __init__(self, k): self.k = int(k)
    def params(self): return {"k": self.k}
    def apply(self, mel):
        return MapOutcome(EVALUATED, mel.with_pitches([p + self.k for p in mel.pitches]))
    def guarantees(self, prop, mel, out):
        if prop in EQ_PROPS_BASE:
            return "Preserved"
        if prop == "pitch_class":
            return "Preserved" if self.k % 12 == 0 else "Changed"
        return None


class Invert(Transform):
    """I_c : p -> c - p."""
    name = "invert"
    def __init__(self, c): self.c = int(c)
    def params(self): return {"c": self.c}
    def apply(self, mel):
        return MapOutcome(EVALUATED, mel.with_pitches([self.c - p for p in mel.pitches]))
    def guarantees(self, prop, mel, out):
        return "Preserved" if prop in ("interval_class", "rhythm", "length_order") else None


class FitWindowTranspose(Transform):
    """S3: uniform transposition into [L,U]; plan 'A' (default) or 'B'. K_feasible empty -> OutOfDomain."""
    name = "fit_window_transpose"
    def __init__(self, L, U, plan="A"):
        if plan not in ("A", "B"):
            raise ValueError("plan must be 'A' or 'B'")
        self.L, self.U, self.plan = int(L), int(U), plan
    def params(self): return {"L": self.L, "U": self.U, "plan": self.plan}
    def apply(self, mel):
        P = mel.pitches
        k = (s3.plan_a if self.plan == "A" else s3.plan_b)(P, self.L, self.U)
        if k is None:
            return MapOutcome(OUT_OF_DOMAIN, reason="TRANSFORM_NOT_APPLICABLE",
                              detail={"K_feasible": "empty", "span": max(P) - min(P), "U-L": self.U - self.L})
        return MapOutcome(EVALUATED, mel.with_pitches([p + k for p in P], window=(self.L, self.U)), detail={"k": k})
    def guarantees(self, prop, mel, out):
        k = out.pitches[0] - mel.pitches[0]
        if prop in EQ_PROPS_BASE:
            return "Preserved"
        if prop == "pitch_class":
            return "Preserved" if k % 12 == 0 else "Changed"
        if prop == "range":
            return "Preserved"
        return None


class OctaveRealize(Transform):
    """S4: p_i -> p_i + nu + 12 m_i inside [L,U] with minimal distortion D. R empty -> OutOfDomain / NO_FEASIBLE_REALIZATION."""
    name = "octave_realize"
    def __init__(self, nu, L, U): self.nu, self.L, self.U = int(nu), int(L), int(U)
    def params(self): return {"nu": self.nu, "L": self.L, "U": self.U}
    def apply(self, mel):
        r = s4.realize(mel.pitches, self.nu, self.L, self.U)
        if r.status != EVALUATED:
            return MapOutcome(OUT_OF_DOMAIN, reason=r.reason, detail={"R": "empty"})
        return MapOutcome(EVALUATED, mel.with_pitches(r.pitches, window=(self.L, self.U)),
                          detail={"m": list(r.m), "d_star": r.d_star, "b_prime": r.b_prime})
    def guarantees(self, prop, mel, out):
        if prop in ("interval_class", "rhythm", "length_order", "range"):
            return "Preserved"
        if prop == "pitch_class":
            return "Preserved" if self.nu % 12 == 0 else "Changed"
        return None


class Compose(Transform):
    """Sequential composition g o f ... : steps applied left to right; stops at the first non-Evaluated step."""
    name = "compose"
    def __init__(self, *steps):
        if not steps:
            raise ValueError("need at least one step")
        self.steps = tuple(steps)
    def params(self): return {"steps": [s.describe() for s in self.steps]}
    def apply(self, mel):
        cur = mel
        for i, s in enumerate(self.steps):
            o = s.apply(cur)
            if o.status != EVALUATED:
                return MapOutcome(o.status, reason=o.reason, detail={**o.detail, "failed_step": i, "step": s.describe()})
            cur = o.output
        return MapOutcome(EVALUATED, cur)
    def stepwise(self, mel):
        outs, cur = [], mel
        for s in self.steps:
            o = s.apply(cur)
            outs.append(o)
            if o.status != EVALUATED:
                break
            cur = o.output
        return outs
    def guarantees(self, prop, mel, out):
        # transitivity of equality relations (hand-proved, G2-P2): only for properties 1-5, 9
        if prop not in ("pitch_class",) + EQ_PROPS_BASE:
            return None
        cur = mel
        for s in self.steps:
            o = s.apply(cur)
            if o.status != EVALUATED or s.guarantees(prop, cur, o.output) != "Preserved":
                return None
            cur = o.output
        return "Preserved"
