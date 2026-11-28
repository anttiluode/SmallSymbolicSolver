# Learning from a blocked intermediate state

[Interactive replay](https://anttiluode.github.io/SmallSymbolicSolver/frontier.html) · [Frozen protocol](EXPERIMENT2_PROTOCOL.md) · [Full receipt](frontier_results.json.gz)

The audit of Experiment 1 was right about the combined library. Pooling its two successful-trace rules and one failed-handoff rule solved **60/60** original equal targets under the original limits. Its search arms returned unknown on all 12 negatives.

## Frozen comparison

Each of three seeded runs started with 30 warm-up episodes and 48 multi-motif episodes, including 16 impossible pairs. In evaluation there were 36 equal and 24 unequal pairs per seed. All pairs had matching swap parity. Within each seed, even a consistent renaming of wires could not turn a whole training pair into a target. The seeds sample the same designed families.

| Solver | Positives by seed (71 / 72 / 73) | Total / 108 | Negatives refuted / 72 |
|---|---|---:|---:|
| Primitive | 0 / 0 / 0 | 0 | 0 |
| Successful traces | 12 / 12 / 12 | 36 | 0 |
| Raw mismatch only | 0 / 0 / 0 | 0 | 0 |
| Frontier only | 0 / 1 / 0 | 1 | 0 |
| Trace + raw mismatch | 12 / 12 / 12 | 36 | 0 |
| Trace + frontier | 36 / 36 / 36 | 108 | 0 |
| Direct permutation normalization | 36 / 36 / 36 | 108 | 72 |

Unknown means no route within the cap. The normalizer can decide equality directly. As a separately labeled **post-run transfer control**, the three rules already learned in Experiment 1 also solved all 108 positives when frozen and applied to Experiment 2. The contribution here is the evidence used to acquire the missing rule.

## What actually happened

In seed 71, multi-motif training case 1 produced the word below. Each parenthesized pair is a swap, executed left to right. The first learned trace rule reduced the three swaps immediately after (7,9). This exposed a second disagreement after two intervening swaps.

```text
Producer: (7,9) (9,3)(3,6)(9,3) (8,10)(4,10) (3,5)(6,5)(5,7)(6,5)(3,5)
Reached:  (7,9) (9,6)           (8,10)(4,10) (3,5)(6,5)(5,7)(6,5)(3,5)
Required: (7,9) (9,6)           (8,10)(4,10) (6,7)
```

The same five-to-one residual recurred 16 times on each seed. Primitive search proved the general schema in four primitive moves after 32 expansions. The false residual also recurred 16 times per seed and cost **277 expansions and 1,080 primitive probes per seed** before rejection. Only after that search did the separate semantic checker classify the proposal. The raw arm saw the same training searches with the same warm rules. Its entire endpoint mismatches failed to yield a promoted rule.

On each held-out overlapping bridge, the first rule created part of the second rule's input. Enumerating all legal labeled paths of length zero, one or two found **exactly one** on each of 36 bridges. In all 36, the trace rule fired first and the newly mined rule second. Removing either class from the frozen library gave zero bridge solves. All three protocol predictions passed.

## What the budget and controls mean

- Warm-up uses the original depth-two primitive learner. Then each training episode gets a one-action search. On a failed handoff, the frontier miner examines unique reached non-root states and selects the residual with the shortest total left and right span. Ties follow discovery order, which tries macros first. The raw control uses the root pair. Votes come from different episodes. Shrinking, repeated schemas with bound replacement variables receive up to six primitive steps and 400 expansions for validation.
- Test search gets two actions and at most 96 expansions. Primitive and macro actions both count as one; macro matches and expanded proofs incur actual work. The 15-second per-arm CPU ceiling covers warm-up, learning, matching and evaluation. No run approached it. The receipt separately lists warm-up, mining, evaluation and diagnostic costs. The exhaustive path audits are outside learner budgets.
- The two-action horizon and overlapping geometry are deliberate. These results establish route order under that horizon. The generators repeatedly embed the same few rules; miners have access to the literal target and use a supplied minimum-span heuristic. Same-parity negatives are recurring single-transposition substitutions, not a broad adversarial suite.
- No neural model, GPU or external Python package is required. Formal checks use exact permutation action and primitive replay in Python. The independent bridge audit reconstructs local actions and checks the full set of short routes.

## Reproduce

```sh
python frontier.py
python verify_frontier.py
python verify.py
```

The first command regenerates the compressed receipt. CPU fields vary by host. To compare with the published run, write to a different file using `python frontier.py --out fresh.json.gz`, then run `python verify_frontier.py fresh.json.gz`. Open the replay locally with a current browser and select the gzip receipt. The Pages version loads the receipt automatically.
