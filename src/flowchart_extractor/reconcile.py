import numpy as np

from .geometry import nearest_node, verify_arrow
from .schema import Edge, Endpoints, Node, Result


def _node_map(nodes: list[Node]) -> dict[str, Node]:
    return {n.id: n for n in nodes}


def reconcile(
    image: np.ndarray,
    result: Result,
    verify=verify_arrow,
    near_threshold: float = 40.0,
) -> Result:
    """Merge VLM-extracted edges with geometry verification into a new Result.

    For each edge whose source/target resolve to known nodes, ``verify`` is
    called and the edge is classified as geometry_confirmed, geometry_conflict,
    or vlm_only. Returns a new Result; the input is not mutated.

    ``near_threshold`` is currently RESERVED and not yet applied: node matching
    uses ``nearest_node`` (nearest by bbox center) with no distance gate. A
    future refinement may reject a geometry endpoint whose nearest node is
    farther than ``near_threshold``, but a naive center-distance gate is unsafe
    because confirmed-arrow endpoints sit at node borders, not centers.
    """
    nodes = result.nodes
    nmap = _node_map(nodes)
    new_edges: list[Edge] = []

    for edge in result.edges:
        e = edge.model_copy(deep=True)
        src = nmap.get(e.source)
        tgt = nmap.get(e.target)

        geo = verify(image, src, tgt) if (src and tgt) else None

        if geo is None:
            e.verification = "vlm_only"
            e.needs_review = e.confidence < 0.5
            new_edges.append(e)
            continue

        near_start, _ = nearest_node(geo.start, nodes)
        near_end, _ = nearest_node(geo.end, nodes)
        matched = {near_start, near_end} == {e.source, e.target}

        if matched:
            e.verification = "geometry_confirmed"
            e.endpoints = Endpoints(
                start=[geo.start[0], geo.start[1]],
                end=[geo.end[0], geo.end[1]],
            )
            e.confidence = max(e.confidence, 0.9)
            e.needs_review = False
        else:
            e.verification = "geometry_conflict"
            e.confidence = min(e.confidence, 0.4)
            e.needs_review = True
        new_edges.append(e)

    return Result(
        canvas=result.canvas,
        nodes=nodes,
        edges=new_edges,
        warnings=list(result.warnings),
    )
