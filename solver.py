"""Bounded symbolic search on ordered words of wire swaps. Python 3.10+."""
from collections import deque
from dataclasses import dataclass


def swap_name(name, gate):
    a, b = gate
    if name == a:
        return b
    return a if name == b else name


def conjugate(gate, by):
    return tuple(swap_name(wire, by) for wire in gate)


def edit(word, i, move):
    p, q = word[i:i+2]
    if move == "cancel" and p == q:
        return word[:i] + word[i+2:]
    if move == "slide":
        return word[:i] + (conjugate(q, p), p) + word[i+2:]
    raise ValueError("illegal primitive")


def primitive_moves(word):
    for i in range(len(word)-1):
        yield i, "cancel" if word[i] == word[i+1] else "slide"


def canonical(word):
    """Positions contain wire tokens; apply each swap to two positions."""
    positions = {}
    for a, b in word:
        positions[a], positions[b] = positions.get(b, b), positions.get(a, a)
    return sorted((k, v) for k, v in positions.items() if k != v)


def same_action(left, right):
    """Independent oracle: follow each individual token from its start."""
    def destination(start, program):
        at = start
        for a, b in program:
            if at == a:
                at = b
            elif at == b:
                at = a
        return at
    wires = {x for gate in left + right for x in gate}
    return all(destination(x, left) == destination(x, right) for x in wires)


def signature(left, right):
    names = {}
    def encode(word):
        return tuple(tuple(names.setdefault(x, len(names)) for x in gate) for gate in word)
    return encode(left), encode(right)


def disagreement(left, right):
    while left and right and left[0] == right[0]:
        left, right = left[1:], right[1:]
    while left and right and left[-1] == right[-1]:
        left, right = left[:-1], right[:-1]
    return signature(left, right)


@dataclass(frozen=True)
class Rule:
    left: tuple
    right: tuple
    proof: tuple
    support: int
    origin: int

    def matches(self, word, i):
        if i < 0 or i + len(self.left) > len(word):
            return None
        bindings = {}
        for formal, actual in zip(self.left, word[i:]):
            for v, wire in zip(formal, actual):
                if bindings.setdefault(v, wire) != wire:
                    return None
        if len(set(bindings.values())) != len(bindings):
            return None
        return tuple(tuple(bindings[v] for v in gate) for gate in self.right)


def search(left, right, rules, depth, limit, ledger, tick, on_reach=None):
    # Edges retain the rule id and offset. Replay later expands every macro.
    queue = deque([(left, ())])
    seen = {left}
    while queue:
        word, path = queue.popleft()
        if word == right:
            return path
        if len(path) >= depth:
            continue
        if limit == 0:
            return None
        tick()
        limit -= 1
        ledger["expansions"] += 1
        def successors():
            for rid, rule in enumerate(rules):
                for i in range(len(word) - len(rule.left) + 1):
                    ledger["match_probes"] += 1
                    replacement = rule.matches(word, i)
                    if replacement is not None:
                        yield word[:i] + replacement + word[i+len(rule.left):], (i, rid)
            for i, move in primitive_moves(word):
                ledger["primitive_probes"] += 1
                yield edit(word, i, move), (i, move)
        for after, step in successors():
            if after in seen:
                continue
            next_path = path + (step,)
            if on_reach is not None:
                on_reach(after, next_path)
            if after == right:
                return next_path
            seen.add(after)
            queue.append((after, next_path))
    return None


def replay(left, path, rules=()):
    states = [left]
    for i, op in path:
        if isinstance(op, int):
            rule = rules[op]
            word = states[-1]
            if not 0 <= i <= len(word) - len(rule.left):
                raise ValueError("macro out of range")
            part = rule.matches(word, i)
            if part is None:
                raise ValueError("unbound macro")
            expected = word[:i] + part + word[i+len(rule.left):]
            for j, primitive in rule.proof:
                states.append(edit(states[-1], i+j, primitive))
            if states[-1] != expected:
                raise ValueError("macro expansion differs from instantiated rule")
        else:
            states.append(edit(states[-1], i, op))
    return states


def learn(episodes, arm, ledger, tick):
    evidence = {}
    for case_id, (left, right) in enumerate(episodes):
        path = search(left, right, (), 2, 48, ledger, tick)
        candidates = set()
        if arm == "handoff" and path is None:
            candidates.add(disagreement(left, right))
        if arm == "trace" and path is not None:
            states = replay(left, path)
            for i in range(len(states)):
                for j in range(i+2, len(states)):
                    candidates.add(disagreement(states[i], states[j]))
        for key in sorted(candidates):
            evidence.setdefault(key, []).append(case_id)
    rules = []
    for (left, right), cases in sorted(evidence.items(), key=lambda item: (-len(item[1]), item[0])):
        if len(cases) < 2 or len(rules) >= 8:
            continue
        ledger["discovery_attempts"] += 1
        if not left or len(right) >= len(left):
            continue
        proof = search(left, right, (), 6, 400, ledger, tick)
        if proof is not None and replay(left, proof)[-1] == right and same_action(left, right):
            rules.append(Rule(left, right, proof, len(cases), cases[0]))
    return rules
