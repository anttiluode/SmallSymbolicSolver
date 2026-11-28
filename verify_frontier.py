"""Check the saved corpus, frontier origins, certificates and ordered-bridge claims."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys
from experiment import corpus as pilot_corpus
from solver import Rule, disagreement, replay, same_action, search, signature

BASE = Path(__file__).resolve().parent


def word(x):
    return tuple(map(tuple, x))


def rule(obj):
    return Rule(word(obj["left"]), word(obj["right"]), word(obj["proof"]), obj["support"], obj["origin"])


def actions(state, rules):
    # Independent enumeration. Compute macro endpoints by proof expansion.
    for j, r in enumerate(rules):
        for i in range(len(state)-len(r.left)+1):
            sub = state[i:i+len(r.left)]
            if signature(sub, ())[0] == r.left:
                op = (i,j)
                yield op, replay(state,(op,),rules)[-1]
    for i, (p,q) in enumerate(zip(state,state[1:])):
        if p == q:
            yield (i,"cancel"), state[:i]+state[i+2:]
        else:
            mapping = dict((x,y) for x,y in (p,p[::-1]))
            renamed = tuple(mapping.get(v,v) for v in q)
            yield (i,"slide"), state[:i]+(renamed,p)+state[i+2:]


def check(results):
    pilot = results["pilot_union"]
    _, targets = pilot_corpus()
    rules = list(map(rule,pilot["rules"]))
    assert len(targets) == len(pilot["paths"])
    for (_,a,b), path in zip(targets,pilot["paths"]):
        if path is not None:
            assert replay(a,path,rules)[-1] == b and same_action(a,b)
    assert pilot["proved"] == sum(p is not None for p in pilot["paths"])
    pilot_rules = rules
    for run in results["runs"]:
        assert len(run["pilot_transfer"]["paths"]) == len(run["test"])
        for (_,a,b),proof in zip(run["test"], run["pilot_transfer"]["paths"]):
            if proof is not None:
                assert len(proof)<=2 and replay(word(a),proof,pilot_rules)[-1]==word(b)
                assert same_action(word(a),word(b))
        seen = set()
        for section in ("warm","multi","test"):
            for family, left, right in run[section]:
                a,b = word(left),word(right)
                key = signature(a,b)
                assert key not in seen
                seen.add(key)
                assert (len(a)-len(b))%2 == 0
                assert all((x >= 100) == (section == "test") for g in a+b for x in g)
                assert same_action(a,b) == (not family.startswith("bad"))
        for name,arm in run["arms"].items():
            rules = list(map(rule,arm["rules"]))
            warm = rules[:arm["warm_count"]]
            for r in rules:
                assert replay(r.left,r.proof)[-1] == r.right and same_action(r.left,r.right)
            logs = arm["observations"]
            assert len(logs) == (len(run["multi"]) if name.endswith(("raw","frontier")) else 0)
            for i,log in enumerate(logs):
                _,a,b = run["multi"][i]
                a,b = word(a),word(b)
                unique = {}
                for step,after in actions(a,warm):
                    if after != a:
                        unique.setdefault(after, (step,))
                    if after == b:
                        break
                assert log["case"] == i and log["reached"] == len(unique)
                assert log["success"] == (a==b or b in unique)
                if log["success"]:
                    continue
                if name.endswith("raw"):
                    mid,path = a,()
                elif unique:
                    mid,path = min(unique.items(),key=lambda p:sum(map(len,disagreement(p[0],b))))
                else:
                    assert "candidate" not in log
                    continue
                assert word(log["path"]) == path
                assert replay(a,path,warm)[-1] == mid
                key = disagreement(mid,b)
                assert tuple(map(word,log["candidate"])) == key and log["span"] == sum(map(len,key))
            for proposal in arm["attempts"]:
                a,b = map(word,proposal["schema"])
                assert proposal["voters"] == [log["case"] for log in logs if log.get("candidate")==proposal["schema"]]
                assert len(proposal["voters"]) >= 2
                assert proposal["equal"] == same_action(a,b)
                costs = Counter()
                proof = search(a,b,(),6,400,costs,lambda:None)
                assert costs == proposal["work"]
                assert proof == (None if proposal["proof"] is None else word(proposal["proof"]))
                if proof is not None:
                    assert replay(a,proof)[-1] == b
            for r in rules[len(warm):]:
                matches=[p for p in arm["attempts"] if tuple(map(word,p["schema"]))==(r.left,r.right)]
                assert len(matches)==1 and matches[0]["equal"]
                assert r.proof == word(matches[0]["proof"])
                assert r.support == len(matches[0]["voters"]) and r.origin == matches[0]["voters"][0]
            assert len(run["test"]) == len(arm["targets"])
            for i, (row,(family,left,right)) in enumerate(zip(arm["targets"],run["test"])):
                a,b = word(left),word(right)
                assert row["id"]==i
                if name=="normalizer":
                    assert row["status"]==("proved" if same_action(a,b) else "refuted")
                elif row["path"] is not None:
                    assert row["status"]=="proved" and len(row["path"])<=2
                    assert replay(a,row["path"],rules)[-1]==b and same_action(a,b)
                else:
                    assert row["status"]=="unknown"
                if name=="trace+frontier" and family=="bridge":
                    found = [()] if a==b else []
                    for first,mid in actions(a,rules):
                        if mid==b: found.append((first,))
                        for second,end in actions(mid,rules):
                            if end==b: found.append((first,second))
                    rec = row["bridge"]
                    assert found == [word(path) for path in rec["solutions"]]
                    def kind(step):
                        op = step[1]
                        return ("warm" if op<len(warm) else "new") if isinstance(op,int) else "primitive"
                    classes = [[kind(step) for step in path] for path in found]
                    assert rec["only_ordered"] == (bool(found) and all(k==["warm","new"] for k in classes))
                    assert rec["ablations"] == {field:any(removed not in k for k in classes)
                        for field,removed in (("without_warm","warm"),("without_new","new"))}
    print("Checked saved proposals, search charges, intermediate states, held-out proofs and all short bridge routes.")


if __name__=="__main__":
    source = Path(sys.argv[1]) if len(sys.argv)>1 else BASE/"frontier_results.json.gz"
    with gzip.open(source,"rt") as f:
        check(json.load(f))
