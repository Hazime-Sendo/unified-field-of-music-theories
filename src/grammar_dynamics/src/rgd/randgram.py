"""Seeded random small grammars for finite property checks of the theorems (evidence, not proof)."""
from __future__ import annotations
import itertools, random
from .grammar import Grammar, Rule, make_grammar


def random_grammar(rng: random.Random, with_psi: bool = False, n_states=None, n_rules=None, n_max=None) -> Grammar:
    k = n_states or rng.randint(3, 5)
    omega = list(range(k))
    n_max = n_max or rng.randint(2, 3)
    all_pairs = [(a, b) for a in omega for b in omega if a != b]
    n_rules = n_rules or rng.randint(1, 3)
    rules = []
    for i in range(n_rules):
        rules.append((f"r{i}", set(rng.sample(all_pairs, rng.randint(1, max(1, len(all_pairs) // 3))))))
    hs = set(a for a in omega if rng.random() > 0.15) or {0}
    forbidden = set(rng.sample(all_pairs, rng.randint(0, 2)))
    init = set(rng.sample(omega, rng.randint(1, 2)))
    hf = set(rng.sample(omega, rng.randint(1, max(1, k - 1))))
    psi = None
    if with_psi:
        mid = set(rng.sample(omega, 1))
        def psi(rel, mid=frozenset(mid)):
            out = set(rel)
            for (x, y) in rel:
                if y in mid:
                    for (y2, z) in rel:
                        if y2 == y:
                            out.add((x, z))
            return frozenset(out)
    return make_grammar("R", omega, init, rules, hs=hs, ht=(lambda x, y, f=frozenset(forbidden): (x, y) not in f),
                        hf=hf, n_max=n_max, contexts=("c",), psi=psi)


def brute_language(g: Grammar, theta="c"):
    """Independent enumeration: every sequence over Omega checked with the gap test only (no DFS shared with Grammar.language)."""
    out = set()
    oms = sorted(g.omega)
    for n in range(g.n_min, g.n_max + 1):
        for q in itertools.product(oms, repeat=n + 1):
            if not g.gaps(q, theta):
                out.add(q)
    return frozenset(out)


def random_typing(rng: random.Random):
    kind = rng.choice(["fine", "parity", "src"])
    if kind == "fine":
        return kind, (lambda pr: pr)
    if kind == "parity":
        return kind, (lambda pr: (pr[0] % 2, pr[1] % 2))
    return kind, (lambda pr: pr[0])
