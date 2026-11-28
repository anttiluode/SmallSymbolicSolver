# Small Symbolic Solver

Can an unfinished handoff teach a solver a useful move? A producer supplies a sequence of wire swaps. A consumer specifies a sequence it can accept. The solver can try primitive rewrites, learn from successful traces, or ask whether a repeated mismatch itself is a provable rule. A conventional permutation normalizer provides the exact algebraic baseline.

Download the repo and open **[index.html](index.html)** in a browser. It runs offline. The replay opens on the first held-out use of the rule learned from failure. The slider expands that rule into primitive steps on the original wires. Switch solvers or cases to compare their routes.

## Experiment 3 · Matrix multiplication

Square-trained rules transferred to two rectangular multiplication tensors over F2. On the larger shape the frontier learner reached rank 16 once in 16 runs; uniform random flips reached it 12 times. [Results, traces and reproduction](EXPERIMENT3.md)

## Experiment 2 · Learning from a blocked intermediate state

The learner now observes the result of an actual move before proposing a rule. Across three seeds, successful traces plus frontier mining solved 108/108 equal targets; successful traces plus raw endpoint mining solved 36/108. An exhaustive check found exactly one two-action route on each of 36 overlapping bridges. The frozen Experiment 1 library also solved 108/108. [Results, controls and reproduction](EXPERIMENT2.md) · [Interactive replay](https://anttiluode.github.io/SmallSymbolicSolver/frontier.html)

## First result

Training comprised 64 handoffs. The frozen evaluation had 60 equal pairs and 12 unequal pairs. Training and target wire names were disjoint. Whole input/requirement pairs were also distinct up to consistent renaming between splits and within evaluation. The generator deliberately reuses the underlying motifs.

| Solver | Positives proved / 60 | Negatives refuted / 12 | Unknown / 72 | Rules learned |
|---|---:|---:|---:|---:|
| Primitive search | 22 | 0 | 50 | 0 |
| Successful traces | 52 | 0 | 20 | 2 |
| Failed handoffs | 53 | 0 | 19 | 1 |
| Permutation normalizer | 60 | 12 | 0 | 0 |

The one-case lead hides a crossover. On two nested motifs the failure learner solved 12/12 and the trace learner 4/12. On two single motifs the trace learner solved 12/12 and the failure learner 5/12. They shared 45 successes. Their different libraries favored different compositions. The normalizer was the cheapest way to answer this domain's equality question.

## The rule the failure learner found

Write `ab` for swapping the contents of wires a and b. Sixteen training cases had this mismatch after removing identical context and renaming distinct wires:

```text
ab cb bd cb ab  →  cd
```

The system asked whether those two programs could be connected. Its deeper search returned this checked derivation:

```text
ab cb bd cb ab
ab cd cb cb ab   slide cb past bd, relabeling bd
cd ab cb cb ab   slide ab past cd
cd ab ab         cancel the adjacent cb pair
cd               cancel the adjacent ab pair
```

A schema can be instantiated at any matching location with an injective assignment of wire names. Every application expands back into its original primitive proof. The independent checker follows every affected token through both programs. All other wires stay fixed. The first target used the rule inside a longer word with previously unseen wire names. The trace arm solved the same target using two smaller learned rules.

## Experiment design

[Protocol recorded before the run](PROTOCOL.md) · [Search and learning](solver.py) · [Generator and evaluation](experiment.py) · [Full machine-readable browser receipt](receipt.js)

- The supplied primitives cancel identical adjacent swaps or slide one swap past another while relabeling its endpoints. Swaps execute left to right. The syntax keeps endpoint order. Bounded search explores the directed rewrite system and can return unknown on equal or unequal pairs.
- Both learners see the same depth-two primitive searches, capped at 48 expansions per training pair. Trace learning proposes differences between states at least two steps apart on successful traces. Failure learning proposes the original producer/consumer disagreement when that same search cannot complete the handoff. Neither learner receives a family label or the generator's construction. The exact consumer requirement is visible to both.
- Both learners trim common prefix/suffix context and canonicalize names, require support from two separate cases, and attempt deeper proofs of shrinking candidates (depth six, up to 400 expansions per candidate). Up to eight proved rules can be retained. The arms separately freeze their libraries. This version chooses the missing rule from observed pairs using a supplied generalization procedure.
- Evaluation searches have the same depth-six and 96-expansion limits per case. A macro counts as one search edge. Every match probe is recorded, successful uses are expanded, and the complete path and permutation are checked. All arms receive the same 15 seconds of process CPU across training and evaluation. Every default arm completed well within it. CPU includes search, learning, matching and verification, excluding common data generation and file I/O. These small timings are descriptive.
- Including learning, the trace arm expanded 2,537 states and tried 29,066 macro matches. The handoff arm expanded 2,480 states and tried 6,487 macro matches. Semantic normalization processed 844 swaps and decided all 72 pairs. It compares canonical wire positions directly and need not construct a route in the primitive rewrite language.
- This is a fixed synthetic corpus with recurring shapes. Each unequal case differs by an extra swap; those controls have opposite permutation parity. The score measures transfer to new contexts and combinations of supplied motifs. It gives little evidence about unstructured search, hard negatives or general theorem discovery. No model training or Lean installation is involved.

## Run locally

Python 3.10 or newer, standard library only. From the checkout:

```sh
python experiment.py
python verify.py
```

The first command regenerates the complete receipt for the offline replay. The second checks each learned schema and each proof against the original input, checks the split for duplicate signatures and rejects deliberately corrupted rules. To keep the published receipt intact, pass `--out alternate.js` to the experiment.
