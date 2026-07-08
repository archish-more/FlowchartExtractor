from typing import Literal
from pydantic import BaseModel, Field, field_validator

Style = Literal["solid", "dashed", "dotted", "double"]
Verification = Literal["geometry_confirmed", "vlm_only", "geometry_conflict"]
DiagramType = Literal["hand_drawn", "digital"]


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
