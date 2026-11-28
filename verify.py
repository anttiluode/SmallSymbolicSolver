"""Audit the published receipt without rerunning search or trusting its labels."""
import json
from pathlib import Path
from solver import Rule, replay, same_action, signature


def word(raw):
    return tuple(map(tuple, raw))


def verify(path):
    text = path.read_text(encoding="utf-8")
    receipt = json.loads(text.removeprefix("const receipt = ").removesuffix(";\n"))
    train = [(word(a), word(b)) for a, b in receipt["train"]]
    seen = {signature(a, b) for a, b in train}
    targets = []
    for family, a, b in receipt["targets"]:
        a, b = word(a), word(b)
        sig = signature(a, b)
        assert sig not in seen
        seen.add(sig)
        assert same_action(a, b) == (family != "unequal")
        targets.append((a, b))
    for name, arm in receipt["arms"].items():
        rules = []
        for schema in arm["rules"]:
            rule = Rule(word(schema["left"]), word(schema["right"]), word(schema["proof"]),
                        schema["support"], schema["origin"])
            assert replay(rule.left, rule.proof)[-1] == rule.right
            assert same_action(rule.left, rule.right)
            # Corrupt the proposed replacement by one swap. The oracle must reject.
            assert not same_action(rule.left, rule.right + (rule.left[0],))
            rules.append(rule)
        assert len(arm["rows"]) == len(targets)
        first = None
        for i, (row, (a, b)) in enumerate(zip(arm["rows"], targets)):
            assert row["id"] == i
            status = row["status"]
            assert status in {"proved", "refuted", "unknown", "timeout"}
            if status == "proved":
                assert same_action(a, b)
                if name != "normalizer":
                    path = row["path"]
                    states = replay(a, path, rules)
                    assert states[-1] == b
                    if first is None and any(isinstance(op, int) for _, op in path):
                        first = i
                        assert list(map(word, arm["first_use"]["states"])) == states
            if status == "refuted":
                assert not same_action(a, b)
        assert first == (arm["first_use"] or {}).get("case")
    print("Verified all schemas, primitive expansions, verdicts, split signatures and first-use replays.")


if __name__ == "__main__":
    verify(Path(__file__).with_name("receipt.js"))
