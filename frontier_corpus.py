"""Experiment 2 generators. The learner receives only the two concrete words."""
import random
from solver import conjugate, same_action, signature


def wrap(word, p):
    return (p,) + tuple(conjugate(g, p) for g in word) + (p,)


def episode(rng, kind, pool):
    def gate():
        return tuple(rng.sample(pool, 2))

    def motif(name):
        a, b, c, d = rng.sample(pool, 4)
        target = ((a, b),)
        single = wrap(target, (a, c))
        if name == "single":
            return single, target
        if name == "disjoint":
            return wrap(target, (c, d)), target
        if name == "cancel":
            return ((c, d), (c, d)) + target, target
        nested = wrap(single, (c, d))
        if name == "bridge":
            # The replacement overlaps the left boundary of the latent nested rule.
            e = rng.choice([w for w in pool if w not in (a, b, c, d)])
            nested = wrap(nested[:1], (nested[0][0], e)) + nested[1:]
        if name == "bad":
            target = ((a, c),)  # a different transposition, same parity
        return nested, target

    negative = kind.startswith("bad")
    if kind == "badbridge":
        left, right = motif("bridge")
        right = ((right[0][0], left[0][1]),)
    elif "+" in kind:
        left_kind, right_kind = kind.removeprefix("bad:").split("+")
        l1, r1 = motif(left_kind)
        l2, r2 = motif("bad" if negative else right_kind)
        middle = tuple(gate() for _ in range(rng.randint(1, 4)))
        left, right = l1 + middle + l2, r1 + middle + r2
        if rng.randrange(2):
            left, right = l2 + middle + l1, r2 + middle + r1
    else:
        left, right = motif(kind)
    pre = tuple(gate() for _ in range(rng.randrange(3)))
    post = tuple(gate() for _ in range(rng.randrange(3)))
    return pre+left+post, pre+right+post


def make(seed):
    seen = set()
    def batch(kinds, repeats, offset, stream):
        rng = random.Random(seed * 100 + stream)
        labels = list(kinds)*repeats
        rng.shuffle(labels)
        rows = []
        for kind in labels:
            for _ in range(2000):
                pair = episode(rng, kind, range(offset, offset+12))
                key = signature(*pair)
                if key not in seen:
                    break
            else:
                raise RuntimeError("insufficient distinct whole-pair shapes")
            seen.add(key)
            assert same_action(*pair) == (not kind.startswith("bad"))
            assert (len(pair[0])-len(pair[1])) % 2 == 0
            rows.append((kind, *pair))
        return rows
    return (batch(("single","disjoint","cancel"), 10, 0, 1),
            batch(("single+nested","single+disjoint","bad:single+nested"), 16, 0, 2),
            batch(("single+nested","single+disjoint","bridge","badbridge","bad:single+nested"), 12, 100, 3))
