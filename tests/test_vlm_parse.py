import pytest
from flowchart_extractor.vlm import (
    build_prompt, parse_response, build_result, VLMParseError,
)


def test_build_prompt_mentions_schema_keys():
    p = build_prompt()
    for key in ("nodes", "edges", "bbox", "diagram_type", "style"):
        assert key in p


def test_parse_response_plain_json():
    assert parse_response('{"nodes": [], "edges": []}') == {"nodes": [], "edges": []}


def test_parse_response_strips_code_fence():
    text = "Here you go:\n```json\n{\"nodes\": [], \"edges\": []}\n```\n"
    assert parse_response(text) == {"nodes": [], "edges": []}


def test_parse_response_strips_bare_fence():
    text = "```\n{\"nodes\": [], \"edges\": []}\n```"
    assert parse_response(text) == {"nodes": [], "edges": []}


def test_parse_response_raises_on_garbage():
    with pytest.raises(VLMParseError):
        parse_response("sorry, I cannot help with that")


def test_build_result_scales_coordinates():
    raw = {
        "diagram_type": "digital",
        "nodes": [{"id": "n1", "type": "rectangle", "bbox": [1, 2, 3, 4]}],
        "edges": [{
            "id": "e1", "source": "n1", "target": "n1",
            "endpoints": {"start": [1, 1], "end": [2, 2]},
        }],
    }
    r = build_result(raw, width=100, height=50, source_image="a.png", scale=2.0)
    assert r.canvas.width == 100
    assert r.nodes[0].bbox == [2, 4, 6, 8]
    assert r.edges[0].endpoints.start == [2, 2]
    assert r.edges[0].verification == "vlm_only"
    assert r.edges[0].needs_review is False


def test_build_result_tolerates_missing_optional_fields():
    raw = {"nodes": [{"id": "n1", "type": "circle", "bbox": [0, 0, 5, 5]}], "edges": []}
    r = build_result(raw, width=10, height=10, source_image="a.png", scale=1.0)
    assert r.canvas.diagram_type == "digital"
    assert r.nodes[0].text == ""


def test_build_result_skips_node_missing_bbox():
    raw = {
        "nodes": [
            {"id": "n1", "type": "rectangle", "bbox": [0, 0, 10, 10]},
            {"id": "n2", "type": "circle"},  # no bbox
        ],
        "edges": [],
    }
    r = build_result(raw, width=100, height=100, source_image="a.png", scale=1.0)
    assert len(r.nodes) == 1
    assert r.nodes[0].id == "n1"
    assert any("malformed node" in w for w in r.warnings)


def test_build_result_skips_edge_missing_target():
    raw = {
        "nodes": [{"id": "n1", "type": "rectangle", "bbox": [0, 0, 10, 10]}],
        "edges": [{"id": "e1", "source": "n1"}],  # missing target
    }
    r = build_result(raw, width=100, height=100, source_image="a.png", scale=1.0)
    assert len(r.edges) == 0
    assert any("malformed edge" in w for w in r.warnings)
