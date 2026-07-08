import numpy as np
from flowchart_extractor.reconcile import reconcile
from flowchart_extractor.schema import Result, Canvas, Node, Edge
from flowchart_extractor.geometry import GeoResult


def _base_result(edge_conf=0.8):
    return Result(
        canvas=Canvas(width=200, height=100, source_image="a.png"),
        nodes=[
            Node(id="a", type="rectangle", bbox=[0, 40, 20, 20]),     # center (10,50)
            Node(id="b", type="rectangle", bbox=[180, 40, 20, 20]),   # center (190,50)
        ],
        edges=[Edge(id="e1", source="a", target="b", confidence=edge_conf)],
    )


def _img():
    return np.zeros((100, 200, 3), dtype=np.uint8)


def test_geometry_confirmed_boosts_confidence():
    # endpoints land inside/near a and b centers
    fake = lambda img, s, t, **k: GeoResult(start=(11, 50), end=(189, 50), straightness=0.95)
    out = reconcile(_img(), _base_result(0.6), verify=fake)
    e = out.edges[0]
    assert e.verification == "geometry_confirmed"
    assert e.confidence >= 0.9
    assert e.needs_review is False
    assert e.endpoints.start == [11, 50]


def test_geometry_conflict_flags_review():
    # both endpoints near node 'a' -> pair != (a,b)
    fake = lambda img, s, t, **k: GeoResult(start=(9, 50), end=(12, 50), straightness=0.9)
    out = reconcile(_img(), _base_result(0.8), verify=fake)
    e = out.edges[0]
    assert e.verification == "geometry_conflict"
    assert e.needs_review is True
    assert e.confidence <= 0.4


def test_vlm_only_when_geometry_none():
    fake = lambda img, s, t, **k: None
    out = reconcile(_img(), _base_result(0.3), verify=fake)
    e = out.edges[0]
    assert e.verification == "vlm_only"
    assert e.needs_review is True   # 0.3 < 0.5


def test_vlm_only_high_confidence_no_review():
    fake = lambda img, s, t, **k: None
    out = reconcile(_img(), _base_result(0.9), verify=fake)
    assert out.edges[0].needs_review is False


def test_reconcile_does_not_mutate_input():
    # a fake that would flip confidence/verification/needs_review on the copy
    fake = lambda img, s, t, **k: GeoResult(start=(11, 50), end=(189, 50), straightness=0.95)
    base = _base_result(0.6)
    orig_conf = base.edges[0].confidence
    orig_verification = base.edges[0].verification
    orig_needs_review = base.edges[0].needs_review

    reconcile(_img(), base, verify=fake)

    assert base.edges[0].confidence == orig_conf
    assert base.edges[0].verification == orig_verification
    assert base.edges[0].needs_review == orig_needs_review


def test_reconcile_node_missing_from_map():
    # edge target 'c' is not in the nodes list -> src/tgt None -> geo None path
    result = Result(
        canvas=Canvas(width=200, height=100, source_image="a.png"),
        nodes=[Node(id="a", type="rectangle", bbox=[0, 40, 20, 20])],
        edges=[Edge(id="e1", source="a", target="c", confidence=0.8)],
    )
    # fake would signal confirmation, but it must never be called for this edge
    fake = lambda img, s, t, **k: GeoResult(start=(11, 50), end=(189, 50), straightness=0.95)
    out = reconcile(_img(), result, verify=fake)
    assert out.edges[0].verification == "vlm_only"


def test_matched_but_low_straightness_falls_back_to_vlm_only():
    # endpoints snap to correct (a,b) pair but straightness is too low
    base = _base_result(0.8)
    fake = lambda img, s, t, **k: GeoResult(start=(11, 50), end=(189, 50), straightness=0.2)
    out = reconcile(_img(), base, verify=fake)
    e = out.edges[0]
    assert e.verification == "vlm_only"
    # VLM endpoints retained (None, since _base_result sets no endpoints)
    assert e.endpoints is None
