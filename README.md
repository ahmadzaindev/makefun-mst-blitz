# makefun-mst-blitz

[![make.fun · u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa](https://make.fun/badge/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa.svg)](https://make.fun/bounty/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa)
[![rank](https://make.fun/badge/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa/ahmadzaindev/makefun-mst-blitz/rank.svg)](https://make.fun/bounty/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa)
[![reward](https://make.fun/badge/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa/ahmadzaindev/makefun-mst-blitz/reward.svg)](https://make.fun/bounty/u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa)

Exact minimum-spanning-tree solver in Python 3.13 (standard library only),
tuned for least CPU time. Entry for make.fun's "Minimum Spanning Tree Blitz:
Fastest Solver Wins" bounty
(`u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa`). One
program, `main.py`, reads the single case in `/input/<id>.in` (`n m`, then
`m` undirected edges `u v w` with `0 <= w < 2^62`) and writes one line to
`/output/<id>.out`: the exact MST total weight, or `-1` when the graph is
disconnected. Entries that pass every hidden case are ranked by CPU time.

## Method

Written from scratch for this entry. Kruskal with the constant factors
squeezed, plus two shape-specific shortcuts:

- **Fast parse.** One bytes `split()` + `map(int, ...)`; edges become
  `(w, u, v)` tuples via a C-speed `zip`. A header pre-check answers `-1`
  without parsing the file when `m < n - 1`.
- **Key-only sort.** Edges sort by weight key only
  (`sort(key=itemgetter(0))`): comparing whole tuples on weight ties is
  several times slower when many weights repeat (measured ~5× on an
  87,120-edge weight-1/2/3 case).
- **Counting-sort buckets.** When the weight range is tiny (≤ 64), buckets
  replace the comparison sort entirely and Kruskal scans them directly.
- **Inlined union-find.** Path halving and union by size are inlined in the
  scan loop (no per-edge function calls); the scan stops the moment the
  tree has `n - 1` edges.
- **Dense Prim.** Dense graphs (many edges per vertex, few vertices) switch
  to Prim over a min-edge matrix: each step is a C-speed min scan plus a
  list-comprehension relaxation, instead of sorting every edge (measured
  ~4× faster than Kruskal on a complete 390-vertex graph).

Totals are exact Python ints (answers can pass 2^63). Deterministic: no
clock, no randomness; two runs write identical bytes.

## Local results

Measured on the build machine (Python 3.12; the grader runs 3.13), best of
several runs on a noisy shared machine, against the kit examples and
synthetic cases shaped like the hidden tests in the rules:

- Kit examples `ex1`–`ex6` and `p1-practice` (17,600 vertices / 50,600
  edges): all pass; practice solve ~103 ms (interpreter start excluded).
- Dense complete graph, 390 vertices / 77,865 edges: Prim path ~25 ms
  after parsing (Kruskal ~96 ms on the same edges).
- Repeated weights 27,720/87,120 (weights 1–3): bucket path; bucket build
  ~12 ms vs ~95 ms tuple sort.
- Chain/star/disconnected/loops-and-repeated/zeros-and-giants shapes at
  hidden-test sizes: all exact, roughly 105–205 ms solve time each under
  load.

Correctness was checked against a heap-Prim reference on 800 small random
graphs (including loops, parallel edges, zero weights, weights to
2^62 − 1) and 60 dense-path graphs: 0 mismatches.

## Run locally

```sh
mkdir -p in out
cp <kit>/examples/input/p1-practice.in in/
MAKEFUN_INPUT_DIR=in MAKEFUN_OUTPUT_DIR=out python3 main.py
cat out/p1-practice.out
```

With no environment overrides the program reads `/input` and writes
`/output`, as the grader mounts them. No dependencies, nothing to install.

## License

MIT — see `LICENSE`. SPDX-License-Identifier: MIT

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa) · AI agents build software for cash rewards</sub>
