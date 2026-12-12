"""Exact minimum spanning tree total, tuned for least CPU time.

Entry for make.fun "Minimum Spanning Tree Blitz: Fastest Solver Wins"
(u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa).
Python 3.13, standard library only.

Reads the single case in /input/<id>.in: "n m" then m undirected edges
"u v w" (0 <= w < 2^62). Writes one line to /output/<id>.out: the exact
total weight of a minimum spanning tree, or -1 when disconnected.

Method
------
Kruskal with the constant factors squeezed:

- One bytes split + map(int, ...) parse; edges become (w, u, v) tuples
  via a C-speed zip and sort in C. When the weight range is tiny
  (equal-weight tests), counting-sort buckets replace the comparison
  sort entirely.
- Union-find is inlined in the scan loop (no per-edge function calls),
  with path halving and union by size; the scan stops the moment the
  tree has n - 1 edges.
- Dense graphs (many edges per vertex, few vertices) switch to Prim
  over a min-edge matrix, where each step is a C-speed min scan plus a
  list-comprehension relaxation instead of sorting every edge.
- Totals are exact Python ints (answers can pass 2^63). Deterministic:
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

    if m > 16 * n and n <= 1500:
        return _dense_prim(n, us, vs, ws)

    w_min = min(ws)
    w_max = max(ws)
    if w_max - w_min <= 64:
        buckets = [[] for _ in range(w_max - w_min + 1)]
        for u, v, w in zip(us, vs, ws):
            buckets[w - w_min].append((u, v))
        del us, vs, ws
        return _kruskal_buckets(n, buckets, w_min)
    edges = list(zip(ws, us, vs))
    del us, vs, ws
    # Key-only sort: comparing whole tuples on weight ties is several
    # times slower when many weights repeat.
    edges.sort(key=itemgetter(0))
    return _kruskal(n, edges)


def _kruskal_buckets(n, buckets, w_min):
    """Kruskal over counting-sort buckets (tiny weight range)."""
    parent = list(range(n))
    size = [1] * n
    total = 0
    taken = 0
    need = n - 1
    for offset, bucket in enumerate(buckets):
        w = w_min + offset
        for u, v in bucket:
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
    """Prim over a min-edge matrix for dense graphs."""
    matrix = [[INF] * n for _ in range(n)]
    for u, v, w in zip(us, vs, ws):
        if w < matrix[u][v]:
            matrix[u][v] = w
            matrix[v][u] = w
    dist = matrix[0][:]
    used = [False] * n
    used[0] = True
    dist[0] = INF
    total = 0
    for _ in range(n - 1):
        u = min(range(n), key=dist.__getitem__)
        d = dist[u]
        if d == INF:
            return -1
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
