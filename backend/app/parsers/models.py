"""Pydantic v2 models for normalized project facts, findings, and check runs."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

FindingStatus = Literal[
    "PASS",
    "FAIL",
    "REVIEW_REQUIRED",
    "INSUFFICIENT_DATA",
    "NOT_APPLICABLE",
]
ReviewDecision = Literal["PENDING", "ACCEPTED", "OVERRIDDEN", "WAIVED"]


class FactValue(BaseModel):
    """Single extracted measurement or attribute with full source traceability."""

    value: float | int | str | bool | None = None
    unit: str | None = None
    source: str = "unknown"
    location: str = ""
    confidence: float = 1.0


class ProjectAttributes(BaseModel):
    """Top-level building/project attributes used for rule applicability filtering."""

    occupancy_group: str = ""
    occupancy_subtype: str = ""
    building_height_m: float | None = None
    floors_above_ground: int | None = None
    basements: int | None = None
    total_bua_sqm: float | None = None
    plot_area_sqm: float | None = None
    is_high_rise: bool | None = None
    sprinklered: bool | None = None
    climate_zone: str = ""
    city: str = ""
    authority: str = ""


class EntityFactBase(BaseModel):
    """Base entity record extracted from Excel, DXF, or PDF."""

    entity_id: str = ""
    label: str
    type: str = ""
    location: str = ""
    facts: dict[str, FactValue] = Field(default_factory=dict)


class RoomFact(EntityFactBase):
    """Room-level geometry and ventilation measurements."""


class DoorFact(EntityFactBase):
    """Door opening measurements."""


class StairFact(EntityFactBase):
    """Staircase flight, width, tread, riser, and handrail measurements."""


class CorridorFact(EntityFactBase):
    """Corridor width and dead-end/travel measurements."""


class WindowFact(EntityFactBase):
    """Window area and ventilation opening measurements."""


class BuildingTotalsFact(EntityFactBase):
    """Aggregate building-level metrics such as FAR, setbacks, parking, and exits."""

    label: str = "Building"
    type: str = "building"


class ProjectFacts(BaseModel):
    """Normalized building facts produced by all Phase 3 parsers."""

    project_name: str = "Untitled Building"
    file_name: str = ""
    file_type: str = ""
    attributes: ProjectAttributes = Field(default_factory=ProjectAttributes)
    rooms: list[RoomFact] = Field(default_factory=list)
    doors: list[DoorFact] = Field(default_factory=list)
    stairs: list[StairFact] = Field(default_factory=list)
    corridors: list[CorridorFact] = Field(default_factory=list)
    windows: list[WindowFact] = Field(default_factory=list)
    building_totals: BuildingTotalsFact = Field(default_factory=BuildingTotalsFact)
    warnings: list[str] = Field(default_factory=list)
    parse_metadata: dict[str, Any] = Field(default_factory=dict)


class Finding(BaseModel):
    """Single deterministic check result for an entity and an approved rule."""

    id: int | None = None
    run_id: str
    rule_id: str
    rule_title: str
    entity_type: str
    entity_label: str
    status: FindingStatus
    severity: str = "Major"
    found_value: str | None = None
    found_unit: str | None = None
    required_value: str | None = None
    required_unit: str | None = None
    source_clause: str = ""
    source_page: int | None = None
    source_part: str | None = None
    evidence_file: str | None = None
    evidence_location: str | None = None
    confidence: float = 1.0
    message: str = ""
    llm_explanation: str | None = None
    review_decision: ReviewDecision = "PENDING"
    reviewer_note: str = ""
    reviewed_by: str | None = None
    reviewed_at: str | None = None


class RuleCoverageItem(BaseModel):
    """Explains whether a rule ran, was skipped as draft/disabled, or was N/A."""

    rule_id: str
    title: str
    status: str
    category: Literal["run", "draft", "disabled", "not_applicable"]
    reason: str = ""


class CheckRunResult(BaseModel):
    """Complete output of a compliance evaluation run."""

    run_id: str
    project_name: str
    file_name: str
    file_type: str
    attributes: ProjectAttributes
    summary: dict[str, Any] = Field(default_factory=dict)
    findings: list[Finding] = Field(default_factory=list)
    rule_coverage: list[RuleCoverageItem] = Field(default_factory=list)
    duration_ms: float = 0.0
    created_at: str = ""


class FindingReviewRequest(BaseModel):
    """Human review override or acceptance for an individual finding."""

    review_decision: ReviewDecision
    reviewer_note: str = ""
    reviewed_by: str = "architect"
