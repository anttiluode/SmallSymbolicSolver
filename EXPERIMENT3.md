# Experiment 3 · Can a learned flip sequence save a matrix multiplication?

**The predefined optimization test failed.** The frontier learner acquired seven templates on square multiplication. Its library produced three completed applications on the smaller rectangle and six on the larger rectangle. Under the charged search budget, random flips found better schemes more often. The experiment concerns finite bilinear schemes over the two-element field.

[Protocol](EXPERIMENT3_PROTOCOL.md) · [Pre-evaluation library and code freeze](https://github.com/anttiluode/SmallSymbolicSolver/commit/8757a2b829c0765927e014c899def77719aef976) · [Raw runs and traces](matrix/matrix-runs.json.gz) · [Independent verifier](matrix/verify.py)

## Paired results

Each column counts how many of 16 runs reached a scheme at or below the given number of scalar products. All arms start from identical paired decompositions per shape. Scrambles preserve the tensor. None of the 32 starts contained an immediately reducible pair or an intact literal schoolbook 2×2×2 block. Equivalent hidden block structure is possible.

| Policy | 2×2 by 2×3: 11 | 2×3 by 3×3: 17 | 16 | 15 | Completed macro uses (smaller / larger) |
|---|---:|---:|---:|---:|---:|
| Uniform random flip + immediate reduction | 16 | 16 | 12 | 2 | — |
| Greedy pairwise collisions | 0 | 0 | 0 | 0 | — |
| Exhaustive one-flip lookahead | 16 | 15 | 8 | 1 | — |
| Successful trace tails + lookahead fallback | 12 | 5 | 0 | 0 | 7 / 3 |
| Frontier gaps + lookahead fallback | 12 | 8 | 1 | 0 | 3 / 6 |

At rank 16 the frontier arm had no paired success with lookahead, greedy or trace-tail on the same seed. Thus there is no paired work advantage to report at that threshold. At rank 11 the frontier arm took a median **565,869.5 more all-in units** than lookahead on their 12 shared successes.

## What the learner bought

A local rule records how 3–5 rank-one terms depend linearly on one another on each of the three tensor axes. Each axis uses its own basis. A new matrix coordinate system can instantiate the pattern by any injective linear map. The matcher extends partial bindings through factor buckets. It checks linear independence as well as equalities and XOR relations.

Square calibration cost 4,000,000 units for seven frontier templates, all with minimum neutral-flip depth two before reduction. Trace-tail calibration cost 298,989 units for eight templates of depths two and three. Each library froze before rectangular testing. The evaluator split each learner's calibration cost evenly over 32 targets and charged the ceiling of that share inside the 1,500,000-unit per-target cap. Each completed macro expands into legal neutral flips and an exact reduction. Rank counts scalar products; additions and execution time of the resulting matrix algorithm were outside the objective.

On the larger format, frontier made **2,831,405 candidate term-binding probes** across 16 runs for six completed template uses. It completed **9,067 search actions**, including macros; uniform random completed **180,531**. This measures the opportunity cost of the selection policy. Matching, discovery and the fallback all share its budget. The comparison does not isolate their separate causal effects.

| Policy | Mean all-in units (smaller / larger) | Mean search CPU ms (smaller / larger) |
|---|---:|---:|
| Random | 181,367 / 1,470,617 | 7.0 / 52.4 |
| Pairwise greedy | 1,500,000 / 1,500,000 | 51.0 / 37.7 |
| Lookahead | 313,112 / 1,453,286 | 12.4 / 46.8 |
| Trace-tail | 938,034 / 1,500,000 | 64.2 / 85.3 |
| Frontier | 900,256 / 1,500,000 | 51.8 / 79.0 |

CPU is the original host's process time per target, excluding calibration (58.5 ms for trace-tail and 207.1 ms for frontier), common start generation and the endpoint audit. The ledger counts explicit indexed operations, factor comparisons, vector XORs, candidates, term binding, macro probes, local search states and verification. Native hash internals, slot bookkeeping, allocation and dispatch do not have individual charges. It is a reproducible work model. Real timing is provided separately. Discovery's local search cap can discard a candidate before its minimum depth is known.

## Audit and reproduction

Node.js 22 and Python 3.10+, standard libraries only. From the repository root:

```sh
python matrix/verify.py
node matrix/run.cjs train
node matrix/run.cjs test
python matrix/verify.py
```

The first command audits the published run; the next two overwrite the local library and run receipt. Supply an existing output directory as the last argument to train and test to reproduce elsewhere. The separate Python audit replayed **387,358 events**, verified all 160 final schemes against every one of the 144 or 324 required tensor coefficients, checked linear-incidence bindings and minimum template depths, and rejected a corrupted scheme. A full second training and evaluation reproduced every non-timing field.

The experiment tests acquisition and transfer of local flip rules on two finite shapes. All certificates are modulo two. An integer lifting experiment would have to choose signs and check all signed coefficients anew. The comparison also leaves open different calibration sources, amortization horizons or screening mechanisms.

[Mathematical flip-graph precedent](https://arxiv.org/abs/2212.01175) · [OpenAI asymptotic exponent manuscript](https://github.com/openai/math/tree/main/preprints/The-matrix-multiplication-exponent-is-nine-fourths-November-24-2026)
