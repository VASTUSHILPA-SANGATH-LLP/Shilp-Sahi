"""Pydantic v2 models for deterministic compliance rules and workflows."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

RuleSourceType = Literal[
    "NBC_2026",
    "LOCAL_RULES",
    "FIRM_STANDARD",
    "CONSULTANT_INPUT",
]
RuleOperator = Literal[">=", "<=", "==", "between", "present", "count>="]
RuleSeverity = Literal["Critical", "Major", "Minor", "Advisory"]
RuleStatus = Literal["DRAFT", "APPROVED", "DISABLED"]
RuleCheckType = Literal["numeric", "boolean", "presence", "count"]
EntityType = Literal[
    "building",
    "room",
    "door",
    "stair",
    "corridor",
    "window",
    "project",
]
ConditionOperator = Literal["==", "!=", "in", "not_in", ">=", "<=", ">", "<"]


class RuleSource(BaseModel):
    """Traceability metadata linking a rule to its authoritative document."""

    type: RuleSourceType = "NBC_2026"
    part: str | None = None
    clause_id: str | None = None
    page: int | None = None
    quote: str | None = None
    has_table: bool = False
    has_figure: bool = False


class AppliesIfCondition(BaseModel):
    """Applicability predicate evaluated against ProjectAttributes."""

    attribute: str
    operator: ConditionOperator = "=="
    value: Any = None


class RuleTarget(BaseModel):
    """Specifies which extracted entity collection and filter a rule inspects."""

    entity_type: EntityType = "building"
    filter: dict[str, Any] = Field(default_factory=dict)


class RuleModel(BaseModel):
    """Canonical representation of a compliance rule stored in SQLite and YAML."""

    rule_id: str
    title: str
    source: RuleSource = Field(default_factory=RuleSource)
    applies_if: list[AppliesIfCondition] = Field(default_factory=list)
    target: RuleTarget = Field(default_factory=RuleTarget)
    parameter: str
    operator: RuleOperator = ">="
    threshold: float | list[float] | str | bool | None = None
    unit: str | None = None
    severity: RuleSeverity = "Major"
    check_type: RuleCheckType = "numeric"
    needs_human_review: bool = True
    status: RuleStatus = "DRAFT"
    approved_by: str | None = None
    approved_at: str | None = None
    notes: str = ""
    version: int = 1
    created_at: str | None = None
    updated_at: str | None = None


class RuleCreateRequest(BaseModel):
    """Payload for creating a new custom or local compliance rule (starts as DRAFT)."""

    rule_id: str | None = None
    title: str
    source: RuleSource = Field(default_factory=RuleSource)
    applies_if: list[AppliesIfCondition] = Field(default_factory=list)
    target: RuleTarget = Field(default_factory=RuleTarget)
    parameter: str
    operator: RuleOperator = ">="
    threshold: float | list[float] | str | bool | None = None
    unit: str | None = None
    severity: RuleSeverity = "Major"
    check_type: RuleCheckType = "numeric"
    needs_human_review: bool = True
    notes: str = ""
    changed_by: str = "architect"


class RuleUpdateRequest(BaseModel):
    """Partial update payload for a rule before or after revision."""

    title: str | None = None
    source: RuleSource | None = None
    applies_if: list[AppliesIfCondition] | None = None
    target: RuleTarget | None = None
    parameter: str | None = None
    operator: RuleOperator | None = None
    threshold: float | list[float] | str | bool | None = None
    unit: str | None = None
    severity: RuleSeverity | None = None
    check_type: RuleCheckType | None = None
    needs_human_review: bool | None = None
    notes: str | None = None
    status: RuleStatus | None = None
    changed_by: str = "architect"
    change_note: str = ""


class RuleApproveRequest(BaseModel):
    """Payload required to approve a rule for execution."""

    approved_by: str
    threshold: float | list[float] | str | bool | None = None
    unit: str | None = None
    operator: RuleOperator | None = None
    notes: str | None = None
    change_note: str = "Human approval"


class RuleDisableRequest(BaseModel):
    """Payload to disable an active or draft rule."""

    changed_by: str = "architect"
    change_note: str = "Disabled rule"


class RuleVersionRecord(BaseModel):
    """Audit record stored whenever a rule changes."""

    id: int
    rule_id: str
    version: int
    rule_json: dict[str, Any]
    changed_by: str
    changed_at: str
    change_note: str
