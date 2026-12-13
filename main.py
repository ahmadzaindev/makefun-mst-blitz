"""Exact minimum spanning tree total, tuned for least CPU time.

Entry for make.fun "Minimum Spanning Tree Blitz: Fastest Solver Wins"
(u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa).
Python 3.13, standard library only.

Reads the single case in /input/<id>.in: "n m" then m undirected edges
"u v w" (0 <= w < 2^62). Writes one line to /output/<id>.out: the exact
total weight of a minimum spanning tree, or -1 when disconnected.

Method (v2, antigravity revision measured against v1)
------------------------------------------------------
Dispatch by graph shape, cheapest exact path first:

- Narrow weight range (<= 16384): counting-sort buckets holding packed
  endpoint ints ((u << k) | v); no comparison sort, no tuple edges.
- Small dense graph (n <= 500, m > 16n): Prim over a min-edge matrix,
  C-speed min scan. (v1 sent n up to 1500 here; measured matrix build
  loses to Kruskal/radix well before that, so the gate tightened.)
- Large graph (m >= 30000): radix buckets. Edges pack into one int
  (w << 2k | u << k | v), drop into ~4096 buckets by the top bits of
  (w - w_min), each bucket sorts as plain ints in C, and the Kruskal
  scan decodes on the fly and stops at n - 1 taken edges. This beat
  v1's tuple zip + key sort by ~30% on sparse 100k/300k and ~2x on
  dense 1k/200k in local interleaved A/B.
- Otherwise: Kruskal over (w, u, v) tuples sorted by weight key only.

Union-find is inlined in every scan loop (path halving, union by size).
Totals are exact Python ints (answers can pass 2^63). Deterministic:
no clock, no randomness.
"""

import os
from operator import itemgetter

INF = 1 << 62


def solve(data):
    # Cheap header read: too few edges to connect means -1 without
    # parsing the whole file.
    head, _, _ = data.partition(b"\n")
    n, m = map(int, head.split())
    if n == 1:
        return 0
    if m < n - 1:
        return -1

    nums = list(map(int, data.split()))
    us = nums[2::3]
    vs = nums[3::3]
    ws = nums[4::3]
    del nums

    w_min = min(ws)
    w_max = max(ws)
    if w_max - w_min <= 16384:
        return _kruskal_buckets(n, us, vs, ws, w_min, w_max)
    if n <= 500 and m > 16 * n:
        return _dense_prim(n, us, vs, ws)
    if m >= 30000:
        return _kruskal_radix(n, us, vs, ws, w_min, w_max)
    edges = list(zip(ws, us, vs))
    del us, vs, ws
    # Key-only sort: comparing whole tuples on weight ties is several
    # times slower when many weights repeat.
    edges.sort(key=itemgetter(0))
    return _kruskal(n, edges)


def _kruskal_buckets(n, us, vs, ws, w_min, w_max):
    """Kruskal over counting-sort buckets of packed endpoint ints."""
    k = max(1, n.bit_length())
    mask = (1 << k) - 1
    buckets = [[] for _ in range(w_max - w_min + 1)]
    for u, v, w in zip(us, vs, ws):
        buckets[w - w_min].append((u << k) | v)
    del us, vs, ws
    parent = list(range(n))
    size = [1] * n
    total = 0
    taken = 0
    need = n - 1
    for offset, bucket in enumerate(buckets):
        w = w_min + offset
        for e in bucket:
            u = e >> k
            v = e & mask
            ru = u
            while parent[ru] != ru:
                parent[ru] = parent[parent[ru]]
                ru = parent[ru]
            rv = v
            while parent[rv] != rv:
                parent[rv] = parent[parent[rv]]
                rv = parent[rv]
            if ru == rv:
                continue
            if size[ru] < size[rv]:
                ru, rv = rv, ru
            parent[rv] = ru
            size[ru] += size[rv]
            total += w
            taken += 1
            if taken == need:
                return total
    return -1


def _kruskal_radix(n, us, vs, ws, w_min, w_max):
    """Kruskal over radix buckets of packed (w, u, v) ints."""
    k = max(1, n.bit_length())
    mask = (1 << k) - 1
    k2 = 2 * k
    span = w_max - w_min
    # ~4096 buckets keyed by the top bits of (w - w_min); bucket order
    # is weight order, each bucket then sorts as plain ints.
    shift = max(0, span.bit_length() - 12)
    buckets = [[] for _ in range((span >> shift) + 1)]
    for u, v, w in zip(us, vs, ws):
        buckets[(w - w_min) >> shift].append((w << k2) | (u << k) | v)
    del us, vs, ws
    parent = list(range(n))
    size = [1] * n
    total = 0
    taken = 0
    need = n - 1
    for bucket in buckets:
        if not bucket:
            continue
        bucket.sort()
        for e in bucket:
            v = e & mask
            u = (e >> k) & mask
            ru = u
            while parent[ru] != ru:
                parent[ru] = parent[parent[ru]]
                ru = parent[ru]
            rv = v
            while parent[rv] != rv:
                parent[rv] = parent[parent[rv]]
                rv = parent[rv]
            if ru == rv:
                continue
            if size[ru] < size[rv]:
                ru, rv = rv, ru
            parent[rv] = ru
            size[ru] += size[rv]
            total += e >> k2
            taken += 1
            if taken == need:
                return total
    return -1


def _kruskal(n, edges):
    parent = list(range(n))
    size = [1] * n
    total = 0
    taken = 0
    need = n - 1
    for w, u, v in edges:
        # Inline find with path halving for both endpoints.
        ru = u
        while parent[ru] != ru:
            parent[ru] = parent[parent[ru]]
            ru = parent[ru]
        rv = v
        while parent[rv] != rv:
            parent[rv] = parent[parent[rv]]
            rv = parent[rv]
        if ru == rv:
            continue
        if size[ru] < size[rv]:
            ru, rv = rv, ru
        parent[rv] = ru
        size[ru] += size[rv]
        total += w
        taken += 1
        if taken == need:
            return total
    return -1


def _dense_prim(n, us, vs, ws):
    """Prim over a min-edge matrix for small dense graphs."""
    matrix = [[INF] * n for _ in range(n)]
    for u, v, w in zip(us, vs, ws):
        row = matrix[u]
        if w < row[v]:
            row[v] = w
            matrix[v][u] = w
    dist = matrix[0][:]
    used = [False] * n
    used[0] = True
    dist[0] = INF
    total = 0
    for _ in range(n - 1):
        d = min(dist)
        if d == INF:
            return -1
        u = dist.index(d)
        total += d
        used[u] = True
        dist[u] = INF
        row = matrix[u]
        dist = [a if c or a <= b else b for a, b, c in zip(dist, row, used)]
    return total


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read()
    answer = solve(data)
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open(os.path.join(out_dir, out_name), "w") as fh:
        fh.write(str(answer))
        fh.write("\n")


if __name__ == "__main__":
    main()
