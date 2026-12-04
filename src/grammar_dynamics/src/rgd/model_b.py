"""Model B: music-grammar minimal model on the LW-003 operational rule sets (D001 9.1).

State = (chord name, melody pitch): one chord per half-bar slot (a strong beat) with the melody note sounding on it.
  * Grammar A (classical-functional, Phase B rules A1-A7):  succession from A5 (T->S, S->D, D->T) and A4 (plagal IV->I);
    state validity from A7 (strong-beat melody note is a chord tone of the triad / seventh chord).
  * Grammar B (chord-scale, Phase B rules B1-B8): base succession from B6 (ii7->V7) and B8 (D->T); schemas Psi from
    B3 (secondary dominant V7/x inserted before a reachable target x) and B4 (tritone substitution of V7);
    state validity from B7 (chord tone or available tension).  B5 chords have no succession rule in the minimal set and
    are not in the vocabulary of this model.
  * LW-003 contains no complete succession relation for either theory; the relations above are operational definitions
    introduced by LW-004 from the cited rule texts and carry no claim of agreement with the literature (class 3).
  * Excluded as ambiguous in LW-003 (A2 keeps iii ambiguous): iii / iii7.
Fixed H (both grammars): window [62,71] (Hs), final chord = tonic or dominant (Hf), no step constraint.  Fixed S: tonic or supertonic chord.
Observation: the state sequence (chord name, pitch).  A coarse observation (function labels) is provided for granularity tests.
"""
from __future__ import annotations
from typing import Dict, FrozenSet, List, Optional, Tuple

from .grammar import Grammar, make_grammar
from .lw003_bridge import load_ufmt
from .residual import Translation

WINDOW = (62, 71)
N_MAX = 3
KEY_TONIC = 0
A_CHORDS = ("I", "ii", "IV", "V", "vi", "vii°", "V7", "ii7")
A_FUNC = {"I": "T", "vi": "T", "IV": "S", "ii": "S", "ii7": "S", "V": "D", "V7": "D", "vii°": "D"}
CANON_B = {"I": (0, "maj7"), "ii": (2, "m7"), "IV": (5, "maj7"), "V": (7, "7"), "vi": (9, "m7"), "vii°": (11, "m7b5"),
           "V7": (7, "7"), "ii7": (2, "m7")}
SECDOM_TARGETS = ((2, "m7"), (5, "maj7"), (7, "7"), (9, "m7"))      # V7/ii, V7/IV, V7/V, V7/vi (V7/iii excluded with iii)
TRITONE = (1, "7")


def _lib():
    ufmt, mods, h = load_ufmt()
    return mods


def _melodies(pcs, lo=WINDOW[0], hi=WINDOW[1]):
    return tuple(m for m in range(lo, hi + 1) if m % 12 in pcs)


PITCH_RANGE_DEFAULT = WINDOW


class ModelB:
    def __init__(self, pitch_range=PITCH_RANGE_DEFAULT, a_range=None):
        self.pitch_range = tuple(pitch_range)
        self.a_range = tuple(a_range) if a_range is not None else self.pitch_range
        L = _lib()
        self.cl, self.be, self.tm, self.mm = L["classical_harmony"], L["berklee_harmony"], L["theory_maps"], L["music_model"]
        self.key = self.mm.Key(KEY_TONIC)
        # ---------- A side
        self.a_chord = {n: self._roman(n) for n in A_CHORDS}
        self.a_states = frozenset((n, m) for n, c in self.a_chord.items() for m in _melodies({p % 12 for p in self.cl.chord_pcs(c)}, *self.a_range))
        # ---------- B side
        self.b_chord, self.b_fn, self.b_role = {}, {}, {}
        base = [(0, "maj7"), (2, "m7"), (5, "maj7"), (7, "7"), (9, "m7"), (11, "m7b5")]
        self._b_vocab = []
        for rq in base:
            self._add_b(rq)
        for tgt in SECDOM_TARGETS:
            root = (self._b_root(tgt) + 7) % 12
            self._add_b((root, "7"))
        self._add_b(TRITONE)
        self.b_states = frozenset((n, m) for n, c in self.b_chord.items() for m in self._b_fit(c))
        self.name_I_B = self.be.ChordSymbol(self.key, 0, "maj7").name

    # ---- helpers
    def _roman(self, n):
        deg = {"I": (1, False), "ii": (2, False), "IV": (4, False), "V": (5, False), "vi": (6, False), "vii°": (7, False),
               "V7": (5, True), "ii7": (2, True)}[n]
        return self.cl.RomanChord(self.key, deg[0], deg[1])

    def _b_root(self, rq):
        return rq[0]

    def _add_b(self, rq):
        c = self.be.ChordSymbol(self.key, rq[0], rq[1])
        assert self.be.domain_B(c).in_domain
        self.b_chord[c.name] = c
        inf = self.be.info(c)
        self.b_fn[c.name] = inf.function
        self.b_role[c.name] = inf.role
        self._b_vocab.append(c.name)

    def _b_fit(self, c):
        ok = []
        for m in range(self.pitch_range[0], self.pitch_range[1] + 1):
            st, good = self.be.classify_note(c, m)
            if good:
                ok.append(m)
        return ok

    def bname(self, root, q):
        return self.be.ChordSymbol(self.key, root, q).name

    # ---- chord-level relations
    def rel_A_chord(self):
        out = set()
        for x in A_CHORDS:
            for y in A_CHORDS:
                if (A_FUNC[x], A_FUNC[y]) in (("T", "S"), ("S", "D"), ("D", "T")):
                    out.add((x, y))
        out.add(("IV", "I"))
        return out

    def base_B_chord(self):
        I, ii, IV, V, vi, vii = (self.bname(*rq) for rq in [(0, "maj7"), (2, "m7"), (5, "maj7"), (7, "7"), (9, "m7"), (11, "m7b5")])
        out = {(ii, V)}
        for d in (V, vii):
            for t in (I, vi):
                out.add((d, t))
        return out

    def _states_of(self, chords, kind):
        st = self.a_states if kind == "A" else self.b_states
        return [s for s in st if s[0] in chords]

    def lift(self, chord_pairs, kind):
        """Melody-saturated lift of a chord-level relation to valid states."""
        st = self.a_states if kind == "A" else self.b_states
        by = {}
        for s in st:
            by.setdefault(s[0], []).append(s)
        return frozenset((u, v) for (a, b) in chord_pairs for u in by.get(a, ()) for v in by.get(b, ()))

    def psi_B(self, rel):
        """B3 and B4 schemas on state pairs (monotone, extensive)."""
        by_target = {}
        for (u, v) in rel:
            by_target.setdefault(v[0], []).append((u, v))
        out = set(rel)
        V7 = self.bname(7, "7")
        st = self.b_states
        sec = {self.bname(*t): self.bname((t[0] + 7) % 12, "7") for t in SECDOM_TARGETS}     # target -> secdom chord
        bII = self.bname(*TRITONE)
        chord_pred = {}
        for (u, v) in rel:
            chord_pred.setdefault(v[0], set()).add(u[0])
        for tgt, sd in sec.items():
            if tgt in chord_pred:                                  # target x reachable
                preds = chord_pred[tgt]
                for u in (s for s in st if s[0] in preds):
                    for w in (s for s in st if s[0] == sd):
                        out.add((u, w))                            # (y, V7/x) for (y, x) in R
                for w in (s for s in st if s[0] == sd):
                    for x in (s for s in st if s[0] == tgt):
                        out.add((w, x))                            # (V7/x, x)
        # B4: bII7 shares V7's incoming and outgoing chord edges
        for (u, v) in list(rel):
            if v[0] == V7:
                for w in (s for s in st if s[0] == bII):
                    out.add((u, w))
            if u[0] == V7:
                for w in (s for s in st if s[0] == bII):
                    out.add((w, v))
        return frozenset(out)

    # ---- grammars
    def hf(self, kind):
        """Fixed final condition: the last chord is the tonic or the dominant (A: I, V, V7; B: Cmaj7, G7)."""
        names = {"I", "V", "V7"} if kind == "A" else {self.bname(0, "maj7"), self.bname(7, "7")}
        st = self.a_states if kind == "A" else self.b_states
        return frozenset(x for x in st if x[0] in names)

    def init(self, kind):
        """Fixed initial condition: a phrase starts on the tonic or on the supertonic (A: I, ii, ii7; B: Cmaj7, Dm7)."""
        names = {"I", "ii", "ii7"} if kind == "A" else {self.bname(0, "maj7"), self.bname(2, "m7")}
        st = self.a_states if kind == "A" else self.b_states
        return frozenset(x for x in st if x[0] in names)

    def grammar_A(self) -> Grammar:
        return make_grammar("A", self.a_states, self.init("A"), [("A5+A4", self.lift(self.rel_A_chord(), "A"))],
                            hs={s for s in self.a_states if WINDOW[0] <= s[1] <= WINDOW[1]}, hf=self.hf("A"), n_max=N_MAX, contexts=("theta0",))

    def grammar_B(self) -> Grammar:
        return make_grammar("B", self.b_states, self.init("B"), [("B6+B8", self.lift(self.base_B_chord(), "B"))],
                            hs={s for s in self.b_states if WINDOW[0] <= s[1] <= WINDOW[1]}, hf=self.hf("B"), n_max=N_MAX,
                            contexts=("theta0",), psi=self.psi_B)

    # ---- translations (LW-003 f_AB / f_BA at state level, lifted to paths)
    def translation_AB(self) -> Translation:
        def f(x):
            name, m = x
            r = self.tm.f_AB(self.a_chord[name])
            if r.status != "Defined":
                return (_map_status(r.status), None, r.reason or r.status)
            want = CANON_B[name]
            for c in r.candidates:
                y = c.value
                if (y.root_rel, y.quality) == want:
                    return ("Evaluated", (y.name, m), "")
            return ("Undefined", None, "canonical form not among the f_AB candidates")
        return Translation("f_AB(canonical)", "A", "B", f)

    def translation_BA(self) -> Translation:
        def f(x):
            name, m = x
            r = self.tm.f_BA(self.b_chord[name])
            if r.status != "Defined":
                return (_map_status(r.status), None, r.reason or r.status)
            y = r.candidates[0].value
            return ("Evaluated", (y.name, m), "")
        return Translation("f_BA", "B", "A", f)

    # ---- typing, preserved property, coarse observation
    @staticmethod
    def typ(pair):
        (u, v) = pair
        return (u[0], v[0])

    def pi_no_retrogression(self, u, v):
        fu, fv = self.b_fn.get(u[0]), self.b_fn.get(v[0])
        return not (fu == "D" and fv == "S")

    def pi_no_retrogression_A(self, u, v):
        return not (A_FUNC.get(u[0]) == "D" and A_FUNC.get(v[0]) == "S")

    def obs_coarse_B(self, p):
        return tuple(self.b_fn.get(s[0]) for s in p)

    def obs_coarse_A(self, p):
        return tuple(A_FUNC.get(s[0]) for s in p)

    # ---- repair handler: Revoice (melody to the nearest valid pitch of the same chord in the target grammar)
    def revoice(self, kind):
        def h(q, g, theta):
            out = []
            for x in q:
                if x in g.omega:
                    out.append(x); continue
                cands = [s for s in g.omega if s[0] == x[0]]
                if not cands:
                    return None
                out.append(min(cands, key=lambda s: (abs(s[1] - x[1]), s[1])))
            return tuple(out)
        return h


def _map_status(s: str) -> str:
    return {"Defined": "Evaluated", "Unsupported": "Unsupported", "Undefined": "Undefined", "OutOfDomain": "OutOfDomain", "NotEvaluated": "NotEvaluated"}.get(s, "Undefined")
