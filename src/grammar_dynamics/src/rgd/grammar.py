"""Finite local generative grammar G = (Omega, S, Sigma, H, K, A) with bounded path length (D001 sec.4).

Fixed conventions (all checked by the tests):
  * Omega, S, Hs, Hf are finite sets; Sigma is a tuple of named rules, each a finite relation tau subset of Omega x Omega
    (a partial map is the special case of a functional relation).
  * Activation A: rule name -> set of contexts theta in which the rule is active (Boolean activation).
  * Hard constraints H = (Hs, Ht, Hf): allowed states, allowed steps (predicate), allowed final states.  H is part of the
    grammar family and is never changed by an update.
  * psi: optional monotone, extensive operator on relations (schemas such as 'insert a dominant before its target').
    Total relation R_theta = psi(union of active rules).
  * defaults: names of 'default' rules that fire only at states without a non-default successor.  Grammars with a
    non-empty `defaults` are outside the hypotheses of the monotonicity theorem (used only for counterexamples).
  * An admissible path is a state sequence x0..xn, n_min <= n <= n_max, x0 in S, all x_i in Hs, every step in R_theta and
    allowed by Ht, x_n in Hf.  The observation map Obs is applied to the state sequence; L(G, theta) = {Obs(p)}.
    Rule labels are never observable: renaming or duplicating a rule cannot change L.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from typing import Callable, Dict, FrozenSet, Hashable, Iterable, List, Optional, Tuple

State = Hashable
Pair = Tuple[State, State]


@dataclass(frozen=True)
class Rule:
    name: str
    pairs: FrozenSet[Pair]
    origin: str = "base"


@dataclass(frozen=True)
class Grammar:
    name: str
    omega: FrozenSet
    init: FrozenSet
    rules: Tuple[Rule, ...]
    active: Tuple[Tuple[str, FrozenSet[str]], ...]
    hs: FrozenSet
    ht: Optional[Callable[[State, State], bool]]
    hf: FrozenSet
    n_max: int
    n_min: int = 1
    psi: Optional[Callable[[FrozenSet[Pair]], FrozenSet[Pair]]] = None
    obs: Callable = tuple
    defaults: FrozenSet[str] = frozenset()
    hp: Optional[Callable[[tuple], bool]] = None    # D002: path constraint Hp (a predicate on the whole state sequence); part of H, never updated

    # -- structure ---------------------------------------------------------------------------
    def rule_names(self) -> Tuple[str, ...]:
        return tuple(r.name for r in self.rules)

    def active_rules(self, theta) -> Tuple[Rule, ...]:
        act = dict(self.active)
        return tuple(r for r in self.rules if theta in act.get(r.name, frozenset()))

    def relation(self, theta) -> FrozenSet[Pair]:
        """Total relation R_theta (psi applied to the union of the active non-default rules and, where needed, defaults)."""
        cache = self.__dict__.setdefault("_rel_cache", {})
        if theta not in cache:
            cache[theta] = self._relation(theta)
        return cache[theta]

    def _relation(self, theta) -> FrozenSet[Pair]:
        base = set()
        succ_nd: Dict[State, set] = {}
        for r in self.active_rules(theta):
            if r.name not in self.defaults:
                base |= r.pairs
        for (x, y) in base:
            succ_nd.setdefault(x, set()).add(y)
        for r in self.active_rules(theta):
            if r.name in self.defaults:
                base |= {(x, y) for (x, y) in r.pairs if x not in succ_nd}
        rel = frozenset(base)
        if self.psi is not None:
            out = self.psi(rel)
            assert rel <= out, "psi must be extensive"
            rel = frozenset(out)
        return rel

    def succ(self, theta) -> Dict[State, Tuple[State, ...]]:
        cache = self.__dict__.setdefault("_succ_cache", {})
        if theta in cache:
            return cache[theta]
        d: Dict[State, List[State]] = {}
        for (x, y) in sorted(self.relation(theta), key=repr):
            d.setdefault(x, []).append(y)
        cache[theta] = {k: tuple(v) for k, v in d.items()}
        return cache[theta]

    def path_ok(self, p) -> bool:
        return self.hp is None or bool(self.hp(tuple(p)))

    def step_ok(self, x: State, y: State) -> bool:
        return (x in self.hs) and (y in self.hs) and (self.ht is None or bool(self.ht(x, y)))

    # -- language ------------------------------------------------------------------------------
    def state_paths(self, theta) -> List[Tuple[State, ...]]:
        succ = self.succ(theta)
        out: List[Tuple[State, ...]] = []
        stack = [(x,) for x in sorted(self.init, key=repr) if x in self.hs and x in self.omega]
        while stack:
            p = stack.pop()
            n = len(p) - 1
            if n >= self.n_min and p[-1] in self.hf and self.path_ok(p):
                out.append(p)
            if n < self.n_max:
                for y in succ.get(p[-1], ()):
                    if self.step_ok(p[-1], y):
                        stack.append(p + (y,))
        return out

    def language(self, theta, obs: Optional[Callable] = None) -> FrozenSet:
        o = obs or self.obs
        return frozenset(o(p) for p in self.state_paths(theta))

    def first_path_not_in(self, other: "Grammar", theta):
        """A path of self that is not admissible in `other` (None if L(self) <= L(other) at the identity observation).
        Only valid when both grammars use the identity observation and no default rules (checked by the caller)."""
        succ = self.succ(theta)
        for x in sorted(self.init, key=repr):
            if x not in self.hs or x not in self.omega:
                continue
            stack = [(x,)]
            while stack:
                p = stack.pop()
                n = len(p) - 1
                if n >= self.n_min and p[-1] in self.hf and self.path_ok(p) and not other.admissible(p, theta):
                    return p
                if n < self.n_max:
                    for y in succ.get(p[-1], ()):
                        if self.step_ok(p[-1], y):
                            stack.append(p + (y,))
        return None

    def reachable_end_states(self, theta) -> FrozenSet:
        """X(G) = {end(p)}  (distinct from L(G): D001 4.5)."""
        return frozenset(p[-1] for p in self.state_paths(theta))

    def internal_path_count(self, theta) -> int:
        """Number of labelled internal paths (state sequence + choice of a licensing rule per step)."""
        act = self.active_rules(theta)
        rel = self.relation(theta)
        lic: Dict[Pair, int] = {}
        for r in act:
            for pr in r.pairs:
                lic[pr] = lic.get(pr, 0) + 1
        total = 0
        for p in self.state_paths(theta):
            c = 1
            for a, b in zip(p, p[1:]):
                c *= max(1, lic.get((a, b), 0))
            total += c
        return total

    # -- residual-relevant diagnostics ---------------------------------------------------------
    def gaps(self, q: Tuple[State, ...], theta) -> List[tuple]:
        """Every reason why the state sequence q is not an admissible path (empty list <=> admissible)."""
        out: List[tuple] = []
        n = len(q) - 1
        if n < self.n_min or n > self.n_max:
            out.append(("length", n))
        if q[0] in self.omega and q[0] not in self.init:
            out.append(("init", 0, q[0]))
        rel = self.relation(theta)
        for i, x in enumerate(q):
            if x not in self.omega:
                out.append(("unrepresentable", i, x))
            elif x not in self.hs:
                out.append(("state_hard", i, x))
        for i in range(1, len(q)):
            x, y = q[i - 1], q[i]
            if x in self.omega and y in self.omega and x in self.hs and y in self.hs:
                if self.ht is not None and not self.ht(x, y):
                    out.append(("step_hard", i, (x, y)))
                elif (x, y) not in rel:
                    out.append(("step_missing", i, (x, y)))
        if q[-1] in self.omega and q[-1] not in self.hf:
            out.append(("final", n, q[-1]))
        if self.hp is not None and all(x in self.omega for x in q) and not self.hp(tuple(q)):
            out.append(("path_hard", n, tuple(q)))
        return out

    def admissible(self, q, theta) -> bool:
        return not self.gaps(tuple(q), theta)

    # -- updates -------------------------------------------------------------------------------
    def with_rule(self, rule: Rule, contexts: Iterable[str]) -> "Grammar":
        if rule.name in self.rule_names():
            raise ValueError(f"rule name already present: {rule.name}")
        act = dict(self.active)
        act[rule.name] = frozenset(contexts)
        return replace(self, rules=self.rules + (rule,), active=tuple(sorted(act.items())))

    def signature(self) -> tuple:
        """Identity of the grammar up to rule names: set of (frozenset pairs, contexts)."""
        act = dict(self.active)
        return tuple(sorted(((tuple(sorted(r.pairs, key=repr)), tuple(sorted(act.get(r.name, ())))) for r in self.rules), key=repr))


def make_grammar(name, omega, init, rules, hs=None, ht=None, hf=None, n_max=3, n_min=1, contexts=("c0",), psi=None, obs=tuple, defaults=(), hp=None):
    omega = frozenset(omega)
    rules_t = tuple(Rule(n, frozenset(p)) if not isinstance(p, Rule) else p for n, p in rules)
    active = tuple(sorted((r.name, frozenset(contexts)) for r in rules_t))
    return Grammar(name, omega, frozenset(init), rules_t, active, frozenset(hs) if hs is not None else omega, ht,
                   frozenset(hf) if hf is not None else omega, n_max, n_min, psi, obs, frozenset(defaults), hp)


def violates_H(g: Grammar, q) -> bool:
    """Independent re-check of the hard constraints on a state sequence (separate code from Grammar.gaps)."""
    if any((x not in g.omega) or (x not in g.hs) for x in q):
        return True
    if g.ht is not None and any(not g.ht(a, b) for a, b in zip(q, q[1:])):
        return True
    if q[-1] not in g.hf:
        return True
    return g.hp is not None and not g.hp(tuple(q))
