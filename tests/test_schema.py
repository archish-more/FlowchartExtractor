import pytest
from pydantic import ValidationError
from flowchart_extractor.schema import Node, Edge, Canvas, Result, Endpoints


def test_node_defaults():
    n = Node(id="n1", type="rectangle", bbox=[1, 2, 3, 4])
    assert n.text == ""
    assert n.confidence == 0.0


def test_node_bbox_must_have_four_values():
    with pytest.raises(ValidationError):
        Node(id="n1", type="rectangle", bbox=[1, 2, 3])


def test_edge_defaults():
    e = Edge(id="e1", source="n1", target="n2")
    assert e.style == "solid"
    assert e.directed is True
    assert e.needs_review is False
    assert e.verification == "vlm_only"
    assert e.endpoints is None


def test_edge_rejects_unknown_style():
    with pytest.raises(ValidationError):
        Edge(id="e1", source="n1", target="n2", style="wiggly")


def test_endpoints_length():
    with pytest.raises(ValidationError):
        Endpoints(start=[1], end=[2, 3])


def test_result_roundtrip_json():
    r = Result(
        canvas=Canvas(width=100, height=50, source_image="a.png", diagram_type="digital"),
        nodes=[Node(id="n1", type="circle", bbox=[0, 0, 10, 10])],
        edges=[Edge(id="e1", source="n1", target="n1")],
    )
    dumped = r.model_dump_json()
    loaded = Result.model_validate_json(dumped)
    assert loaded.nodes[0].id == "n1"
    assert loaded.warnings == []
