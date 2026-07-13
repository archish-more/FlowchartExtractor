from typing import Literal
from pydantic import BaseModel, Field, field_validator

Style = Literal["solid", "dashed", "dotted", "double"]
Verification = Literal["geometry_confirmed", "vlm_only", "geometry_conflict"]
DiagramType = Literal["hand_drawn", "digital"]
ConnectorType = Literal["straight", "orthogonal", "curved", "unknown"]
NodeRole = Literal["step", "annotation", "lane", "off_page"]


class Endpoints(BaseModel):
    start: list[float]
    end: list[float]

    @field_validator("start", "end")
    @classmethod
    def _len_two(cls, v: list[float]) -> list[float]:
        if len(v) != 2:
            raise ValueError("point must have exactly [x, y]")
        return v


class Node(BaseModel):
    id: str
    type: str
    bbox: list[float]
    text: str = ""
    color: str = ""
    confidence: float = 0.0
    role: NodeRole = "step"
    lane: str = ""
    semantic_type: str = ""
    is_start: bool = False
    is_end: bool = False
    notes_applied: list[str] = Field(default_factory=list)
    # Semantic decomposition fields — populated by the enrichment LLM pass.
    # Empty strings/lists when enrichment has not been run.
    action_verb: str = ""   # primary verb from label, e.g. "Send", "Approve"
    artifact: str = ""      # document/system acted on, e.g. "Purchase Order"
    channel: str = ""       # communication medium, e.g. "Email", "SAP"
    outcome: str = ""       # 5-10 word result of this step
    question: str = ""      # decisions only: label rephrased as yes/no question
    branches: list[str] = Field(default_factory=list)  # decisions only: ["Yes → ...", "No → ..."]

    @field_validator("bbox")
    @classmethod
    def _bbox_len(cls, v: list[float]) -> list[float]:
        if len(v) != 4:
            raise ValueError("bbox must be [x, y, w, h]")
        return v


class Edge(BaseModel):
    id: str
    source: str
    target: str
    style: Style = "solid"
    label: str = ""
    directed: bool = True
    endpoints: Endpoints | None = None
    confidence: float = 0.0
    needs_review: bool = False
    verification: Verification = "vlm_only"
    connector_type: ConnectorType = "unknown"
    source_verified: bool = False


class Canvas(BaseModel):
    width: int
    height: int
    source_image: str
    diagram_type: DiagramType = "digital"


class Result(BaseModel):
    canvas: Canvas
    nodes: list[Node] = Field(default_factory=list)
    edges: list[Edge] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    slide_index: int = 1


class CrossSlideEdge(BaseModel):
    label: str
    from_slide: int
    from_node: str
    to_slide: int
    to_node: str


class Handoff(BaseModel):
    slide_index: int
    edge_id: str
    from_lane: str
    to_lane: str
    trigger: str = ""


class Cycle(BaseModel):
    slide_index: int
    node_ids: list[str]
    purpose: str = ""


class DeckResult(BaseModel):
    source_file: str
    slides: list[Result] = Field(default_factory=list)
    cross_slide_edges: list[CrossSlideEdge] = Field(default_factory=list)
    legend: dict[str, str] = Field(default_factory=dict)
    handoffs: list[Handoff] = Field(default_factory=list)
    cycles: list[Cycle] = Field(default_factory=list)
    narrative: str = ""
