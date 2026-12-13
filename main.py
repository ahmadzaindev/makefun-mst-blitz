"""Minimum spanning tree weight, exact, with the clock in mind.

make.fun entry for "Minimum Spanning Tree Blitz: Fastest Solver Wins"
(u-hamsyh-minimum-spanning-tree-blitz-fastest-solver-0ebf78fa).
Pure standard library; the grader mounts one case at /input/<id>.in
and expects one line at /output/<id>.out.

Input shape: a header line "n m", then m undirected edges "u v w"
with vertices numbered from 0 and 0 <= w < 2^62. Output is the total
weight of a minimum spanning tree as an exact integer (it may exceed
2^63, hence Python ints end to end), or -1 if the graph never becomes
connected.

Why four solvers instead of one
-------------------------------
Kruskal needs edges in weight order, and the cheapest way to get that
order depends entirely on the shape of the instance, so solve()
routes each case to the ordering trick that fits it:

* Exactly n - 1 edges (a tree, or a disconnected graph wearing a
  tree's edge count): no ordering at all. If those edges connect
  every vertex they are the only spanning tree there is, so one
  unsorted union-find scan either confirms that and sums them, or
  finds a wasted edge (loop, parallel, cycle) and answers -1.
  Chain and star inputs skip sorting entirely this way.
* Weights spanning at most 16384 distinct steps: counting sort.
  Each bucket stores its endpoints squeezed into a single int, so
  building the order is one linear pass with no comparisons at all.
* A small but dense graph (at most 500 vertices, more than 16 edges
  per vertex): Prim on a min-edge matrix. The matrix costs n^2 to
  build, which only pays off while n stays small; the per-step
  minimum scan then runs at C speed via min().
* A big graph (30000 edges or more) with a wide weight span: radix
  buckets. Every edge becomes one packed int (weight in the high
  bits, then the two endpoints), edges land in roughly 4096 buckets
  chosen by the top bits of (w - w_min), and each bucket sorts as a
  plain list of ints. Buckets are already in weight order relative
  to each other, so Kruskal can walk them left to right and stop
  the moment the tree is complete, often without touching the
  heaviest buckets' contents beyond their sort.
* Everything else: build (w, u, v) triples and sort by the weight
  key only, because letting tuple comparison break ties on u and v
  is measurably slower when weights repeat.

All Kruskal variants share the same union-find discipline, inlined
into the scan loop to avoid call overhead per edge: find with path
halving, union by component size. Nothing here reads the clock or
uses randomness, so repeated runs produce identical output.
"""

import os
from operator import itemgetter

# Larger than any legal weight (w < 2^62), so it can mark "no edge".
NO_EDGE = 1 << 62

NARROW_SPAN = 16384       # widest weight range handled by counting sort
PRIM_VERTEX_LIMIT = 500   # largest n where the dense matrix still wins
RADIX_EDGE_FLOOR = 30000  # smallest m where radix bucketing pays off


def solve(payload):
    """Return the MST total for one case given as raw bytes."""
    # Peek at the header first: a lone vertex costs 0, and fewer than
    # n - 1 edges can never connect n vertices, so both answers are
    # known before paying to parse the edge list.
    header = payload.partition(b"\n")[0]
    vertex_count, edge_count = map(int, header.split())
    if vertex_count == 1:
        return 0
    if edge_count < vertex_count - 1:
        return -1

    # One split + map(int, ...) over the whole payload, then stride
    # slices pull the three columns apart. This beats any per-line
    # parsing by a wide margin at these sizes.
    numbers = list(map(int, payload.split()))
    starts = numbers[2::3]
    ends = numbers[3::3]
    weights = numbers[4::3]
    del numbers

    if edge_count == vertex_count - 1:
        return _tree_total(vertex_count, starts, ends, weights)

    lightest = min(weights)
    heaviest = max(weights)

    if heaviest - lightest <= NARROW_SPAN:
        return _counting_kruskal(
            vertex_count, starts, ends, weights, lightest, heaviest
        )
    if vertex_count <= PRIM_VERTEX_LIMIT and edge_count > 16 * vertex_count:
        return _matrix_prim(vertex_count, starts, ends, weights)
    if edge_count >= RADIX_EDGE_FLOOR:
        return _radix_kruskal(
            vertex_count, starts, ends, weights, lightest, heaviest
        )
    return _sorted_kruskal(vertex_count, starts, ends, weights)


def _tree_total(vertex_count, starts, ends, weights):
    """Answer for exactly n - 1 edges, with no sorting whatsoever.

    A connected graph on n vertices with n - 1 edges is a tree, and
    a tree is its own only spanning tree, so the MST total is just
    the sum of every edge. The union-find scan is the connectivity
    proof: each edge must merge two components. One edge that fails
    to merge (a loop, a parallel copy, a cycle) leaves some vertex
    unreachable, and the answer is -1.
    """
    leader = list(range(vertex_count))
    members = [1] * vertex_count
    answer = 0
    joined = 0
    for start, end, weight in zip(starts, ends, weights):
        root_a = start
        while leader[root_a] != root_a:
            leader[root_a] = leader[leader[root_a]]
            root_a = leader[root_a]
        root_b = end
        while leader[root_b] != root_b:
            leader[root_b] = leader[leader[root_b]]
            root_b = leader[root_b]
        if root_a == root_b:
            return -1
        if members[root_a] < members[root_b]:
            root_a, root_b = root_b, root_a
        leader[root_b] = root_a
        members[root_a] += members[root_b]
        answer += weight
        joined += 1
    return answer if joined == vertex_count - 1 else -1


def _counting_kruskal(vertex_count, starts, ends, weights, lightest, heaviest):
    """Kruskal where bucket index is the weight offset from the minimum.

    Endpoints ride inside one int each ((start << width) | end), so a
    bucket is just a list of small ints and decoding is a shift and a
    mask. Buckets are visited in ascending offset, which is ascending
    weight, exactly the order Kruskal wants.
    """
    width = max(1, vertex_count.bit_length())
    end_mask = (1 << width) - 1
    groups = [[] for _ in range(heaviest - lightest + 1)]
    for start, end, weight in zip(starts, ends, weights):
        groups[weight - lightest].append((start << width) | end)
    del starts, ends, weights

    leader = list(range(vertex_count))
    members = [1] * vertex_count
    answer = 0
    joined = 0
    joins_needed = vertex_count - 1

    for offset, group in enumerate(groups):
        weight = lightest + offset
        for packed in group:
            root_a = packed >> width
            while leader[root_a] != root_a:
                leader[root_a] = leader[leader[root_a]]
                root_a = leader[root_a]
            root_b = packed & end_mask
            while leader[root_b] != root_b:
                leader[root_b] = leader[leader[root_b]]
                root_b = leader[root_b]
            if root_a == root_b:
                continue
            if members[root_a] < members[root_b]:
                root_a, root_b = root_b, root_a
            leader[root_b] = root_a
            members[root_a] += members[root_b]
            answer += weight
            joined += 1
            if joined == joins_needed:
                return answer
    return -1


def _radix_kruskal(vertex_count, starts, ends, weights, lightest, heaviest):
    """Kruskal over radix buckets of fully packed edge ints.

    Packing layout, high to low: weight, start, end. Because the
    weight sits above both endpoints, comparing two packed ints
    compares weights first, which is what makes each bucket's plain
    int sort a correct weight sort. The bucket key is the top bits
    of (weight - lightest); choosing the shift so about 4096 buckets
    result keeps each bucket small while the bucket count itself
    stays cheap to allocate and scan.
    """
    width = max(1, vertex_count.bit_length())
    end_mask = (1 << width) - 1
    weight_shift = 2 * width
    span = heaviest - lightest
    bucket_shift = max(0, span.bit_length() - 12)
    groups = [[] for _ in range((span >> bucket_shift) + 1)]
    for start, end, weight in zip(starts, ends, weights):
        packed = (weight << weight_shift) | (start << width) | end
        groups[(weight - lightest) >> bucket_shift].append(packed)
    del starts, ends, weights

    leader = list(range(vertex_count))
    members = [1] * vertex_count
    answer = 0
    joined = 0
    joins_needed = vertex_count - 1

    for group in groups:
        if not group:
            continue
        group.sort()
        for packed in group:
            root_a = (packed >> width) & end_mask
            while leader[root_a] != root_a:
                leader[root_a] = leader[leader[root_a]]
                root_a = leader[root_a]
            root_b = packed & end_mask
            while leader[root_b] != root_b:
                leader[root_b] = leader[leader[root_b]]
                root_b = leader[root_b]
            if root_a == root_b:
                continue
            if members[root_a] < members[root_b]:
                root_a, root_b = root_b, root_a
            leader[root_b] = root_a
            members[root_a] += members[root_b]
            answer += packed >> weight_shift
            joined += 1
            if joined == joins_needed:
                return answer
    return -1


def _sorted_kruskal(vertex_count, starts, ends, weights):
    """Plain Kruskal: triples sorted by weight key, then one scan."""
    triples = list(zip(weights, starts, ends))
    del starts, ends, weights
    triples.sort(key=itemgetter(0))

    leader = list(range(vertex_count))
    members = [1] * vertex_count
    answer = 0
    joined = 0
    joins_needed = vertex_count - 1

    for weight, start, end in triples:
        root_a = start
        while leader[root_a] != root_a:
            leader[root_a] = leader[leader[root_a]]
            root_a = leader[root_a]
        root_b = end
        while leader[root_b] != root_b:
            leader[root_b] = leader[leader[root_b]]
            root_b = leader[root_b]
        if root_a == root_b:
            continue
        if members[root_a] < members[root_b]:
            root_a, root_b = root_b, root_a
        leader[root_b] = root_a
        members[root_a] += members[root_b]
        answer += weight
        joined += 1
        if joined == joins_needed:
            return answer
    return -1


def _matrix_prim(vertex_count, starts, ends, weights):
    """Prim on a min-edge matrix, for small dense graphs only.

    Parallel edges collapse to their minimum while the matrix is
    filled. nearest[v] is the cheapest edge from the growing tree to
    v (NO_EDGE when none is known or v is already in the tree), so
    each step is a C-speed min() plus one list-comprehension relax
    pass over the new vertex's row.
    """
    matrix = [[NO_EDGE] * vertex_count for _ in range(vertex_count)]
    for start, end, weight in zip(starts, ends, weights):
        row = matrix[start]
        if weight < row[end]:
            row[end] = weight
            matrix[end][start] = weight
    del starts, ends, weights

    nearest = matrix[0][:]
    settled = bytearray(vertex_count)
    settled[0] = 1
    nearest[0] = NO_EDGE
    answer = 0

    for _ in range(vertex_count - 1):
        cheapest = min(nearest)
        if cheapest == NO_EDGE:
            return -1
        chosen = nearest.index(cheapest)
        answer += cheapest
        settled[chosen] = 1
        nearest[chosen] = NO_EDGE
        row = matrix[chosen]
        nearest = [
            current if done or current <= offered else offered
            for current, offered, done in zip(nearest, row, settled)
        ]
    return answer


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    case_name = os.listdir(input_dir)[0]
    with open(os.path.join(input_dir, case_name), "rb") as handle:
        payload = handle.read()
    result = solve(payload)
    if case_name.endswith(".in"):
        output_name = case_name[:-3] + ".out"
    else:
        output_name = case_name + ".out"
    with open(os.path.join(output_dir, output_name), "w") as handle:
        handle.write(f"{result}\n")


if __name__ == "__main__":
    main()
