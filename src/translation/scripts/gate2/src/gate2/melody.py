"""Event-list melody model. Pitches are integers (MIDI-like); onset/duration are exact Fractions."""
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional, Tuple


class InputValidationError(ValueError):
    """Malformed input (not a domain result): raised, never turned into a status."""


@dataclass(frozen=True)
class Event:
    onset: Fraction
    duration: Fraction
    pitch: int


@dataclass(frozen=True)
class Melody:
    events: Tuple[Event, ...]
    key: Optional[Tuple[str, int]] = None        # (mode, tonic_pc)
    meter: Optional[Tuple[int, int]] = None
    window: Optional[Tuple[int, int]] = None     # (L, U)

    def __post_init__(self):
        if not self.events:
            raise InputValidationError("a melody needs n >= 1 events")
        for e in self.events:
            if not isinstance(e.pitch, int) or isinstance(e.pitch, bool):
                raise InputValidationError(f"pitch must be int: {e.pitch!r}")
            if e.duration <= 0 or e.onset < 0:
                raise InputValidationError("duration must be > 0 and onset >= 0")
        if self.window is not None and self.window[0] > self.window[1]:
            raise InputValidationError("window needs L <= U")

    @property
    def pitches(self):
        return tuple(e.pitch for e in self.events)

    def intervals(self):
        p = self.pitches
        return tuple(b - a for a, b in zip(p, p[1:]))

    def is_monophonic(self):
        ev = sorted(self.events, key=lambda e: (e.onset, e.duration))
        return all(a.onset + a.duration <= b.onset and a.onset < b.onset for a, b in zip(ev, ev[1:]))

    def with_pitches(self, pitches, window="keep"):
        if len(pitches) != len(self.events):
            raise InputValidationError("length mismatch")
        evs = tuple(Event(e.onset, e.duration, p) for e, p in zip(self.events, pitches))
        return Melody(evs, self.key, self.meter, self.window if window == "keep" else window)


def melody_from_pitches(pitches, window=None, key=None, meter=None, step=1):
    """Convenience: monophonic, one event per `step` beat."""
    evs = tuple(Event(Fraction(i * step), Fraction(step), p) for i, p in enumerate(pitches))   # Melody validates int pitches
    return Melody(evs, key, meter, window)


def melody_from_json(d):
    """Parse the Phase B example JSON shape (notes: onset/duration as strings, pitch int)."""
    try:
        evs = tuple(Event(Fraction(str(n["onset"])), Fraction(str(n["duration"])), n["pitch"]) for n in d["notes"])
        key = (d["key"]["mode"], int(d["key"]["tonic_pc"])) if d.get("key") else None
        meter = tuple(d["meter"]) if d.get("meter") else None
    except (KeyError, TypeError, ValueError) as ex:
        raise InputValidationError(f"bad melody JSON: {ex}")
    return Melody(evs, key, meter, None)


def ic(d):
    r = abs(d) % 12
    return min(r, 12 - r)
