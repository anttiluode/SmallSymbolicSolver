"""Generate the fixed corpus, learn once, evaluate and write the offline replay."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import random
from time import process_time

from solver import canonical, conjugate, edit, learn, replay, same_action, search, signature

ARMS = ("primitive", "trace", "handoff", "normalizer")
CPU_SECONDS = 15


def corpus():
    def sample(rng, family, lo, width):
        wires = list(range(lo, lo + width))
        def gate():
            return tuple(rng.sample(wires, 2))
        def wrap(word, pivot):
            return (pivot,) + tuple(conjugate(g, pivot) for g in word) + (pivot,)
        def motif(kind):
            a, b, c, d = rng.sample(wires, 4)
            target = ((a, b),)
            if kind == "cancel":
                return ((c, d), (c, d)) + target, target
            if kind == "disjoint":
                return wrap(target, (c, d)), target
            inner = wrap(target, (a, c))
            if kind == "single":
                return inner, target
            return wrap(inner, (c, d)), target
        kinds = family.split("+")
        parts = [motif(k) for k in kinds]
        prefix = tuple(gate() for _ in range(rng.randrange(3)))
        suffix = tuple(gate() for _ in range(rng.randrange(3)))
        return tuple(prefix + sum((p[j] for p in parts), ()) + suffix for j in (0, 1))

    rng = random.Random(1128)
    train = [sample(rng, k, 0, 7) for _ in range(16)
             for k in ("single", "disjoint", "cancel", "nested")]
    seen = {signature(*pair) for pair in train}
    targets = []
    rng = random.Random(1129)
    for block in range(12):
        for family in ("nested", "single+single", "nested+single", "nested+nested", "cancel", "unequal"):
            for _ in range(1000):
                left, right = sample(rng, "single" if family == "unequal" else family, 10, 9)
                if family == "unequal":
                    right += (tuple(rng.sample(range(10, 19), 2)),)
                sig = signature(left, right)
                if sig not in seen:
                    break
            else:
                raise RuntimeError("exhausted fresh cases")
            seen.add(sig)
            assert same_action(left, right) == (family != "unequal")
            targets.append((family, left, right))
    return train, targets


class OutOfTime(Exception):
    pass


def run_arm(arm, train, targets, seconds):
    start = process_time()
    def tick():
        if process_time() - start >= seconds:
            raise OutOfTime()
    ledger = Counter()
    rules, rows, witness = [], [], None
    training_spend, exhausted = 0.0, False
    train_counts = {}
    try:
        if arm in ("trace", "handoff"):
            rules = learn(train, arm, ledger, tick)
        training_spend = process_time() - start
        train_counts = dict(ledger)
        for case_id, (family, left, right) in enumerate(targets):
            tick()
            before = ledger.copy()
            path = None
            if arm == "normalizer":
                ledger["swaps_normalized"] += len(left) + len(right)
                equal = canonical(left) == canonical(right)
                if equal != same_action(left, right):
                    raise ValueError("normalizer disagreement")
                status = "proved" if equal else "refuted"
            else:
                path = search(left, right, rules, 6, 96, ledger, tick)
                status = "unknown" if path is None else "proved"
                if path is not None:
                    checked = replay(left, path, rules)
                    if checked[-1] != right or not same_action(left, right):
                        raise ValueError("invalid certificate")
            tick()
            rows.append({"id": case_id, "family": family, "status": status,
                         "path": path, "work": dict(ledger-before)})
            if witness is None and path and any(isinstance(op, int) for _, op in path):
                witness = {"case": case_id, "path": path, "states": checked}
    except OutOfTime:
        exhausted = True
        if not train_counts and arm in ("trace", "handoff") and not rows:
            training_spend = process_time() - start
            train_counts = dict(ledger)
    for case_id in range(len(rows), len(targets)):
        rows.append({"id": case_id, "family": targets[case_id][0], "status": "timeout"})
    return {"rules": [asdict(rule) for rule in rules], "rows": rows, "first_use": witness,
            "counts": dict(ledger), "training_counts": train_counts,
            "cpu_seconds": round(process_time()-start, 6),
            "training_seconds": round(training_spend, 6), "exhausted_cpu": exhausted}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu-seconds", type=float, default=CPU_SECONDS)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("receipt.js"))
    args = parser.parse_args()
    if args.cpu_seconds <= 0:
        parser.error("CPU allowance must be positive")
    train, targets = corpus()
    arms = {arm: run_arm(arm, train, targets, args.cpu_seconds) for arm in ARMS}
    for arm, data in arms.items():
        print(arm, dict(Counter(row["status"] for row in data["rows"])),
              len(data["rules"]), "rules;", data["cpu_seconds"], "CPU seconds")
    receipt = {"cpu_budget_per_arm": args.cpu_seconds, "train": train, "targets": targets, "arms": arms}
    args.out.write_text("const receipt = " + json.dumps(receipt, separators=(",", ":")) + ";\n", encoding="utf-8")


if __name__ == "__main__":
    main()
