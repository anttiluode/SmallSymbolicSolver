"""Experiment 2. Run with Python 3.10+; all learning and checking is local."""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import gzip
import json
from pathlib import Path
from time import process_time

import experiment as pilot
from frontier_corpus import make
from solver import Rule, canonical, disagreement, edit, learn, primitive_moves, replay, same_action, search

ARMS = ("primitive", "trace", "raw", "frontier", "trace+raw", "trace+frontier", "normalizer")
ROOT = Path(__file__).resolve().parent
CPU_CAP = 15


def original_union():
    train, targets = pilot.corpus()
    costs = Counter()
    rules = [r for source in ("trace", "handoff") for r in learn(train, source, costs, lambda: None)]
    rows = []
    for kind, left, right in targets:
        path = search(left, right, rules, 6, 96, costs, lambda: None)
        if path is not None:
            assert replay(left, path, rules)[-1] == right and same_action(left, right)
        rows.append(path)
    return {"rules": [asdict(r) for r in rules], "paths": rows, "costs": costs,
            "proved": sum(p is not None for p in rows)}


def mine(cases, warm, mode, counts, tick):
    """Vote once per failed episode on a residual; pool votes before proving."""
    groups = defaultdict(list)
    observations = []
    for i, (_, left, right) in enumerate(cases):
        reached = []
        def observe(word, path):
            reached.append((word, path))
        path = search(left, right, warm, 1, 48, counts, tick, on_reach=observe)
        record = {"case": i, "reached": len(reached), "success": path is not None}
        observations.append(record)
        if path is not None:
            continue
        pool = [(left, ())] if mode == "raw" else reached
        if not pool:
            continue
        candidates = []
        for word, witness in pool:
            key = disagreement(word, right)
            counts["residuals_scored"] += 1
            candidates.append((sum(map(len, key)), key, witness))
        # Stable discovery order breaks equal spans; search enumerates macros first.
        span, key, witness = min(candidates, key=lambda item: item[0])
        record.update(path=witness, candidate=key, span=span)
        groups[key].append(i)

    promoted, attempts = [], []
    for key, voters in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])):
        if len(voters) < 2 or len(attempts) == 16 or len(promoted) == 8:
            continue
        a, b = key
        if len(b) >= len(a) or not a or any(w not in {v for p in a for v in p} for pair in b for w in pair):
            continue
        before = counts.copy()
        proof = search(a, b, (), 6, 400, counts, tick)
        # Only after spending the proof-search work do we classify the proposal.
        valid = same_action(a, b)
        record = {"schema": key, "voters": voters, "proof": proof, "equal": valid,
                  "work": dict(counts-before)}
        attempts.append(record)
        if proof is not None:
            assert valid and replay(a, proof)[-1] == b
            if all((r.left, r.right) != key for r in warm):
                promoted.append(Rule(a, b, proof, len(voters), voters[0]))
    return promoted, observations, attempts


def applicable(word, rules):
    """Enumerate each labeled action; distinct proofs may reach the same state."""
    for ri, rule in enumerate(rules):
        for i in range(len(word)-len(rule.left)+1):
            part = rule.matches(word, i)
            if part is not None:
                yield word[:i] + part + word[i+len(rule.left):], (i, ri)
    for i, move in primitive_moves(word):
        yield edit(word, i, move), (i, move)


def bridge_audit(left, right, rules, n_warm):
    solutions = []
    if left == right:
        solutions.append(())
    for middle, first in applicable(left, rules):
        if middle == right:
            solutions.append((first,))
        for end, second in applicable(middle, rules):
            if end == right:
                solutions.append((first, second))
    def ordered(path):
        if len(path) != 2:
            return False
        p, q = (s[1] for s in path)
        return isinstance(p, int) and isinstance(q, int) and p < n_warm <= q
    ablations = {}
    for label, subset in (("without_warm", rules[n_warm:]), ("without_new", rules[:n_warm])):
        path = search(left, right, subset, 2, 96, Counter(), lambda: None)
        ablations[label] = path is not None
    return {"solutions": solutions, "only_ordered": bool(solutions) and all(map(ordered, solutions)),
            "ablations": ablations}


def run_arm(arm, corpus):
    warm_cases, multi, test = corpus
    start = process_time()
    def tick():
        if process_time()-start > CPU_CAP:
            raise RuntimeError(f"{arm} exceeded the per-arm CPU ceiling; discard this incomplete run")
    costs = Counter()
    warm = learn([(a,b) for _,a,b in warm_cases], "trace", costs, tick) if "trace" in arm else []
    warm_costs = costs.copy()
    new, obs, attempts = [], [], []
    mode = arm.split("+")[-1]
    if mode in ("raw", "frontier"):
        new, obs, attempts = mine(multi, warm, mode, costs, tick)
    train_time, train_costs = process_time()-start, costs.copy()
    rules = warm + new
    rows = []
    for i, (family, a, b) in enumerate(test):
        tick()
        before = costs.copy()
        path = None
        if arm == "normalizer":
            costs["normalized_swaps"] += len(a)+len(b)
            eq = canonical(a) == canonical(b)
            assert eq == same_action(a,b)
            status = "proved" if eq else "refuted"
        else:
            path = search(a, b, rules, 2, 96, costs, tick)
            status = "unknown" if path is None else "proved"
            if path is not None:
                assert replay(a,path,rules)[-1] == b and same_action(a,b)
        rows.append({"id": i, "status": status, "path": path, "work": dict(costs-before)})
    tick()
    total_time = process_time()-start
    # Exhaustive diagnostic is external to learning and solving, timed separately.
    audit_start = process_time()
    if arm == "trace+frontier":
        for row, (family,a,b) in zip(rows,test):
            if family == "bridge":
                row["bridge"] = bridge_audit(a,b,rules,len(warm))
    return {"rules": [asdict(r) for r in rules], "warm_count": len(warm), "observations": obs,
            "attempts": attempts, "targets": rows, "warm_work": warm_costs,
            "mining_work": dict(train_costs-warm_costs), "eval_work": dict(costs-train_costs),
            "training_cpu": train_time, "total_cpu": total_time, "audit_cpu": process_time()-audit_start}


def transfer_control(targets, union):
    """Post-run diagnostic: transfer the pilot's frozen rules without training."""
    rules = [Rule(tuple(map(tuple,r["left"])), tuple(map(tuple,r["right"])),
                  tuple(map(tuple,r["proof"])), r["support"], r["origin"]) for r in union["rules"]]
    costs = Counter()
    paths = []
    for _, a, b in targets:
        path = search(a,b,rules,2,96,costs,lambda:None)
        if path is not None:
            assert replay(a,path,rules)[-1] == b and same_action(a,b)
        paths.append(path)
    return {"paths": paths, "work": costs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT/"frontier_results.json.gz")
    args = parser.parse_args()
    results = {"pilot_union": original_union(), "runs": []}
    print("Pilot union:", results["pilot_union"]["proved"])
    for seed in (71,72,73):
        corpus = make(seed)
        arms = {arm:run_arm(arm,corpus) for arm in ARMS}
        results["runs"].append({"seed":seed, "warm":corpus[0], "multi":corpus[1], "test":corpus[2], "arms":arms,
                                "pilot_transfer":transfer_control(corpus[2],results["pilot_union"])})
        for name,arm in arms.items():
            print(seed,name,Counter(row["status"] for row in arm["targets"]),
                  len(arm["rules"]), "rules;", sum(not a["equal"] for a in arm["attempts"]), "unequal attempts")
    data = json.dumps(results,separators=(",",":")).encode()
    args.out.write_bytes(gzip.compress(data, mtime=0))


if __name__ == "__main__":
    main()
