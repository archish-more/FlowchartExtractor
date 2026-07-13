"""Pure graph algorithms — pre-compute facts before the LLM sees the graph.

These run in microseconds and produce ground-truth facts:
  - terminator candidates (in-degree=0 → start, out-degree=0 → end)
  - orphans (no incident edges — likely missed connectors)
  - cycles (Tarjan's SCC, size ≥ 2 or self-loop)
  - cross-lane edges (candidates for lane handoffs)

The LLM then annotates these facts semantically — it doesn't recompute them.
"""

from __future__ import annotations

from collections import defaultdict

from .schema import Edge, Node


def in_out_degree(nodes: list[Node], edges: list[Edge]) -> tuple[dict[str, int], dict[str, int]]:
    in_deg: dict[str, int] = defaultdict(int)
    out_deg: dict[str, int] = defaultdict(int)
    node_ids = {n.id for n in nodes}
    for e in edges:
        if e.source in node_ids:
            out_deg[e.source] += 1
        if e.target in node_ids:
            in_deg[e.target] += 1
    return dict(in_deg), dict(out_deg)


def terminator_candidates(nodes: list[Node], edges: list[Edge]) -> tuple[list[str], list[str]]:
    in_deg, out_deg = in_out_degree(nodes, edges)
    starts = [
        n.id for n in nodes
        if n.role == "step"
        and in_deg.get(n.id, 0) == 0
        and out_deg.get(n.id, 0) > 0
    ]
    ends = [
        n.id for n in nodes
        if n.role == "step"
        and out_deg.get(n.id, 0) == 0
        and in_deg.get(n.id, 0) > 0
    ]
    return starts, ends


def orphans(nodes: list[Node], edges: list[Edge]) -> list[str]:
    touched: set[str] = set()
    for e in edges:
        touched.add(e.source)
        touched.add(e.target)
    return [
        n.id for n in nodes
        if n.role == "step" and n.id not in touched
    ]


def cycles(nodes: list[Node], edges: list[Edge]) -> list[list[str]]:
    """Tarjan's SCC — returns strongly connected components that form real cycles
    (size ≥ 2, or size 1 with a self-loop)."""
    graph: dict[str, list[str]] = defaultdict(list)
    node_ids = {n.id for n in nodes}
    for e in edges:
        if e.source in node_ids and e.target in node_ids:
            graph[e.source].append(e.target)

    index: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    result: list[list[str]] = []
    counter = 0

    # iterative Tarjan to avoid recursion depth limits on large decks
    def visit(root: str) -> None:
        nonlocal counter
        work: list[tuple[str, int]] = [(root, 0)]
        while work:
            v, pi = work[-1]
            if pi == 0:
                index[v] = counter
                lowlink[v] = counter
                counter += 1
                stack.append(v)
                on_stack.add(v)
            if pi < len(graph[v]):
                w = graph[v][pi]
                work[-1] = (v, pi + 1)
                if w not in index:
                    work.append((w, 0))
                elif w in on_stack:
                    if index[w] < lowlink[v]:
                        lowlink[v] = index[w]
                continue
            # done with v
            if lowlink[v] == index[v]:
                comp: list[str] = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) >= 2 or v in graph[v]:
                    result.append(comp)
            work.pop()
            if work:
                parent, _ = work[-1]
                if lowlink[v] < lowlink[parent]:
                    lowlink[parent] = lowlink[v]

    for n in nodes:
        if n.id not in index:
            visit(n.id)
    return result


def cross_lane_edges(nodes: list[Node], edges: list[Edge]) -> list[dict[str, str]]:
    lane_of = {n.id: n.lane for n in nodes if n.role == "step" and n.lane}
    out: list[dict[str, str]] = []
    for e in edges:
        sl = lane_of.get(e.source)
        tl = lane_of.get(e.target)
        if sl and tl and sl != tl:
            out.append({
                "edge_id": e.id,
                "from_lane": sl,
                "to_lane": tl,
                "source": e.source,
                "target": e.target,
            })
    return out


def graph_facts(nodes: list[Node], edges: list[Edge]) -> dict:
    starts, ends = terminator_candidates(nodes, edges)
    return {
        "start_candidates": starts,
        "end_candidates": ends,
        "orphans": orphans(nodes, edges),
        "cycles": cycles(nodes, edges),
        "cross_lane_edges": cross_lane_edges(nodes, edges),
    }
