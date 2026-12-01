"""Deterministic compliance evaluation engine. No LLM ever decides pass or fail."""

from __future__ import annotations

from datetime import datetime, timezone
import re
import time
from typing import Any
import uuid

from ..parsers.models import (
    CheckRunResult,
    EntityFactBase,
    FactValue,
    Finding,
    ProjectAttributes,
    ProjectFacts,
    RuleCoverageItem,
)
from ..parsers.units import convert_value, normalize_unit_name, parse_bool_value
from ..rules.models import AppliesIfCondition, RuleModel


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _format_threshold(threshold: Any) -> str:
    if isinstance(threshold, (list, tuple)):
        return f"{threshold[0]} to {threshold[1]}"
    return str(threshold)


def _eval_condition(cond: AppliesIfCondition, attrs: ProjectAttributes, building_facts: dict[str, FactValue]) -> str:
    """Return 'true', 'false', or 'missing' for an applicability condition."""
    actual = getattr(attrs, cond.attribute, None)
    if actual is None and cond.attribute in building_facts:
        actual = building_facts[cond.attribute].value
    if actual is None or (isinstance(actual, str) and not actual.strip()):
        return "missing"

    op = cond.operator
    target = cond.value

    if isinstance(actual, str) and isinstance(target, str):
        a_norm = actual.strip().lower()
        t_norm = target.strip().lower()
        if op == "==":
            return "true" if (a_norm == t_norm or t_norm in a_norm) else "false"
        if op == "!=":
            return "true" if a_norm != t_norm else "false"

    if op == "==":
        return "true" if actual == target else "false"
    if op == "!=":
        return "true" if actual != target else "false"
    if op == "in":
        items = target if isinstance(target, (list, tuple, set)) else [target]
        if isinstance(actual, str):
            low = actual.strip().lower()
            return "true" if any(str(x).strip().lower() in low or low == str(x).strip().lower() for x in items) else "false"
        return "true" if actual in items else "false"
    if op == "not_in":
        items = target if isinstance(target, (list, tuple, set)) else [target]
        return "false" if actual in items else "true"

    try:
        a_num = float(actual)
        t_num = float(target)
    except (TypeError, ValueError):
        return "missing"

    if op == ">=":
        return "true" if a_num >= t_num else "false"
    if op == "<=":
        return "true" if a_num <= t_num else "false"
    if op == ">":
        return "true" if a_num > t_num else "false"
    if op == "<":
        return "true" if a_num < t_num else "false"
    return "false"


def _matches_filter(entity: EntityFactBase, flt: dict[str, Any]) -> bool:
    if not flt:
        return True
    for key, wanted in flt.items():
        if wanted is None or wanted == "":
            continue
        if key == "type":
            actual = entity.type or ""
        elif key == "label":
            actual = entity.label or ""
        elif key in entity.facts:
            actual = entity.facts[key].value
        else:
            actual = getattr(entity, key, None)

        if actual is None:
            return False

        w_str = str(wanted).strip()
        if w_str.startswith("~"):
            if not re.search(w_str[1:], str(actual), re.I):
                return False
        elif isinstance(wanted, (list, tuple, set)):
            low = str(actual).strip().lower()
            if not any(str(x).strip().lower() in low for x in wanted):
                return False
        else:
            a_low = str(actual).strip().lower()
            w_low = w_str.lower()
            if a_low != w_low and w_low not in a_low:
                return False
    return True


def _resolve_entities(facts: ProjectFacts, rule: RuleModel) -> list[EntityFactBase]:
    etype = rule.target.entity_type
    if etype in ("building", "project"):
        entities: list[EntityFactBase] = [facts.building_totals]
    elif etype == "room":
        entities = list(facts.rooms)
    elif etype == "door":
        entities = list(facts.doors)
    elif etype == "stair":
        entities = list(facts.stairs)
    elif etype == "corridor":
        entities = list(facts.corridors)
    elif etype == "window":
        entities = list(facts.windows)
    else:
        entities = [facts.building_totals]

    if rule.target.filter:
        return [e for e in entities if _matches_filter(e, rule.target.filter)]
    return entities


def _extract_fact_for_entity(facts: ProjectFacts, entity: EntityFactBase, parameter: str) -> FactValue | None:
    if parameter in entity.facts:
        return entity.facts[parameter]
    if entity is facts.building_totals:
        attr_val = getattr(facts.attributes, parameter, None)
        if attr_val is not None:
            unit = "m" if parameter.endswith("_m") else ("sqm" if parameter.endswith("_sqm") else ("count" if parameter in ("floors_above_ground", "basements") else None))
            return FactValue(
                value=attr_val,
                unit=unit,
                source=facts.file_type or "project_attributes",
                location="Project Attributes",
                confidence=1.0 if facts.file_type != "pdf" else 0.5,
            )
    return None


def evaluate_project(
    facts: ProjectFacts,
    rules: list[RuleModel],
    run_id: str | None = None,
    confidence_threshold: float = 0.7,
) -> CheckRunResult:
    """Evaluate all APPROVED rules deterministically against normalized ProjectFacts."""
    t0 = time.perf_counter()
    active_run_id = run_id or f"RUN-{uuid.uuid4().hex[:10].upper()}"
    findings: list[Finding] = []
    coverage: list[RuleCoverageItem] = []

    for rule in rules:
        if rule.status == "DISABLED":
            coverage.append(
                RuleCoverageItem(
                    rule_id=rule.rule_id,
                    title=rule.title,
                    status=rule.status,
                    category="disabled",
                    reason="Rule is disabled by user",
                )
            )
            continue

        if rule.status != "APPROVED":
            coverage.append(
                RuleCoverageItem(
                    rule_id=rule.rule_id,
                    title=rule.title,
                    status=rule.status,
                    category="draft",
                    reason="Draft rule awaiting human threshold entry and approval",
                )
            )
            continue

        if rule.threshold is None:
            coverage.append(
                RuleCoverageItem(
                    rule_id=rule.rule_id,
                    title=rule.title,
                    status=rule.status,
                    category="draft",
                    reason="Approved rule has null threshold; cannot execute",
                )
            )
            continue

        # 1. Applicability guard
        missing_attr: str | None = None
        is_applicable = True
        for cond in rule.applies_if:
            res = _eval_condition(cond, facts.attributes, facts.building_totals.facts)
            if res == "false":
                is_applicable = False
                break
            if res == "missing":
                missing_attr = cond.attribute
                break

        if not is_applicable:
            findings.append(
                Finding(
                    run_id=active_run_id,
                    rule_id=rule.rule_id,
                    rule_title=rule.title,
                    entity_type=rule.target.entity_type,
                    entity_label=facts.project_name,
                    status="NOT_APPLICABLE",
                    severity=rule.severity,
                    required_value=f"{rule.operator} {_format_threshold(rule.threshold)}",
                    required_unit=rule.unit,
                    source_clause=rule.source.clause_id or "",
                    source_page=rule.source.page,
                    source_part=rule.source.part,
                    evidence_file=facts.file_name,
                    confidence=1.0,
                    message="Rule applicability conditions do not match this building.",
                )
            )
            coverage.append(
                RuleCoverageItem(
                    rule_id=rule.rule_id,
                    title=rule.title,
                    status=rule.status,
                    category="not_applicable",
                    reason="Building attributes outside rule applicability",
                )
            )
            continue

        if missing_attr is not None:
            findings.append(
                Finding(
                    run_id=active_run_id,
                    rule_id=rule.rule_id,
                    rule_title=rule.title,
                    entity_type=rule.target.entity_type,
                    entity_label=facts.project_name,
                    status="INSUFFICIENT_DATA",
                    severity=rule.severity,
                    required_value=f"{rule.operator} {_format_threshold(rule.threshold)}",
                    required_unit=rule.unit,
                    source_clause=rule.source.clause_id or "",
                    source_page=rule.source.page,
                    source_part=rule.source.part,
                    evidence_file=facts.file_name,
                    confidence=1.0,
                    message=f"Missing project attribute '{missing_attr}' required to determine rule applicability.",
                )
            )
            coverage.append(
                RuleCoverageItem(
                    rule_id=rule.rule_id,
                    title=rule.title,
                    status=rule.status,
                    category="run",
                    reason=f"Missing applicability attribute '{missing_attr}'",
                )
            )
            continue

        # 2. Target entity resolution
        coverage.append(
            RuleCoverageItem(
                rule_id=rule.rule_id,
                title=rule.title,
                status=rule.status,
                category="run",
                reason="Executed against project facts",
            )
        )
        entities = _resolve_entities(facts, rule)

        if not entities:
            findings.append(
                Finding(
                    run_id=active_run_id,
                    rule_id=rule.rule_id,
                    rule_title=rule.title,
                    entity_type=rule.target.entity_type,
                    entity_label=f"All {rule.target.entity_type}s",
                    status="INSUFFICIENT_DATA",
                    severity=rule.severity,
                    required_value=f"{rule.operator} {_format_threshold(rule.threshold)}",
                    required_unit=rule.unit,
                    source_clause=rule.source.clause_id or "",
                    source_page=rule.source.page,
                    source_part=rule.source.part,
                    evidence_file=facts.file_name,
                    confidence=1.0,
                    message=f"No matching '{rule.target.entity_type}' entities found for parameter '{rule.parameter}'.",
                )
            )
            continue

        # 3. Deterministic comparison per entity
        req_unit = normalize_unit_name(rule.unit)
        req_display = f"{rule.operator} {_format_threshold(rule.threshold)}"

        for entity in entities:
            fact = _extract_fact_for_entity(facts, entity, rule.parameter)
            if fact is None or fact.value is None:
                findings.append(
                    Finding(
                        run_id=active_run_id,
                        rule_id=rule.rule_id,
                        rule_title=rule.title,
                        entity_type=rule.target.entity_type,
                        entity_label=entity.label,
                        status="INSUFFICIENT_DATA",
                        severity=rule.severity,
                        required_value=req_display,
                        required_unit=req_unit,
                        source_clause=rule.source.clause_id or "",
                        source_page=rule.source.page,
                        source_part=rule.source.part,
                        evidence_file=facts.file_name,
                        evidence_location=entity.location,
                        confidence=1.0,
                        message=f"Parameter '{rule.parameter}' missing for {entity.label}.",
                    )
                )
                continue

            if fact.confidence < confidence_threshold:
                findings.append(
                    Finding(
                        run_id=active_run_id,
                        rule_id=rule.rule_id,
                        rule_title=rule.title,
                        entity_type=rule.target.entity_type,
                        entity_label=entity.label,
                        status="REVIEW_REQUIRED",
                        severity=rule.severity,
                        found_value=str(fact.value),
                        found_unit=fact.unit,
                        required_value=req_display,
                        required_unit=req_unit,
                        source_clause=rule.source.clause_id or "",
                        source_page=rule.source.page,
                        source_part=rule.source.part,
                        evidence_file=facts.file_name,
                        evidence_location=fact.location or entity.location,
                        confidence=fact.confidence,
                        message=(
                            f"Low extraction confidence ({fact.confidence:.2f} < {confidence_threshold:.2f}) "
                            f"from {fact.source}; human verification required."
                        ),
                    )
                )
                continue

            op = rule.operator
            threshold = rule.threshold

            if op == "present":
                if isinstance(fact.value, bool):
                    passed = fact.value
                elif isinstance(fact.value, (int, float)):
                    passed = float(fact.value) > 0
                else:
                    b = parse_bool_value(fact.value)
                    passed = b if b is not None else bool(str(fact.value).strip())
                expected_bool = parse_bool_value(threshold)
                if expected_bool is False:
                    passed = not passed
                status = "PASS" if passed else "FAIL"
                findings.append(
                    Finding(
                        run_id=active_run_id,
                        rule_id=rule.rule_id,
                        rule_title=rule.title,
                        entity_type=rule.target.entity_type,
                        entity_label=entity.label,
                        status=status,
                        severity=rule.severity,
                        found_value=str(fact.value),
                        found_unit=fact.unit,
                        required_value=req_display,
                        required_unit=req_unit,
                        source_clause=rule.source.clause_id or "",
                        source_page=rule.source.page,
                        source_part=rule.source.part,
                        evidence_file=facts.file_name,
                        evidence_location=fact.location or entity.location,
                        confidence=fact.confidence,
                        message=f"{rule.parameter} is {'present' if passed else 'missing/absent'}.",
                    )
                )
                continue

            if op == "==" and (isinstance(threshold, (bool, str)) and not _is_number(threshold)):
                f_bool = parse_bool_value(fact.value)
                t_bool = parse_bool_value(threshold)
                if f_bool is not None and t_bool is not None:
                    passed = f_bool == t_bool
                else:
                    passed = str(fact.value).strip().lower() == str(threshold).strip().lower()
                findings.append(
                    Finding(
                        run_id=active_run_id,
                        rule_id=rule.rule_id,
                        rule_title=rule.title,
                        entity_type=rule.target.entity_type,
                        entity_label=entity.label,
                        status="PASS" if passed else "FAIL",
                        severity=rule.severity,
                        found_value=str(fact.value),
                        found_unit=fact.unit,
                        required_value=req_display,
                        required_unit=req_unit,
                        source_clause=rule.source.clause_id or "",
                        source_page=rule.source.page,
                        source_part=rule.source.part,
                        evidence_file=facts.file_name,
                        evidence_location=fact.location or entity.location,
                        confidence=fact.confidence,
                        message=f"Found {fact.value}; required {req_display}.",
                    )
                )
                continue

            # Numeric operators: >=, <=, ==, between, count>=
            try:
                num_val = float(fact.value)
            except (TypeError, ValueError):
                findings.append(
                    Finding(
                        run_id=active_run_id,
                        rule_id=rule.rule_id,
                        rule_title=rule.title,
                        entity_type=rule.target.entity_type,
                        entity_label=entity.label,
                        status="REVIEW_REQUIRED",
                        severity=rule.severity,
                        found_value=str(fact.value),
                        found_unit=fact.unit,
                        required_value=req_display,
                        required_unit=req_unit,
                        source_clause=rule.source.clause_id or "",
                        source_page=rule.source.page,
                        source_part=rule.source.part,
                        evidence_file=facts.file_name,
                        evidence_location=fact.location or entity.location,
                        confidence=fact.confidence,
                        message=f"Non-numeric value '{fact.value}' cannot be compared numerically.",
                    )
                )
                continue

            conv_unit = normalize_unit_name(fact.unit)
            if req_unit and conv_unit and req_unit != conv_unit and req_unit not in ("ratio", "%", "count", "ECS"):
                try:
                    num_val, conv_unit = convert_value(num_val, conv_unit, req_unit)
                except ValueError as exc:
                    findings.append(
                        Finding(
                            run_id=active_run_id,
                            rule_id=rule.rule_id,
                            rule_title=rule.title,
                            entity_type=rule.target.entity_type,
                            entity_label=entity.label,
                            status="REVIEW_REQUIRED",
                            severity=rule.severity,
                            found_value=str(fact.value),
                            found_unit=fact.unit,
                            required_value=req_display,
                            required_unit=req_unit,
                            source_clause=rule.source.clause_id or "",
                            source_page=rule.source.page,
                            source_part=rule.source.part,
                            evidence_file=facts.file_name,
                            evidence_location=fact.location or entity.location,
                            confidence=fact.confidence,
                            message=f"Unit mismatch ({exc}); human review required.",
                        )
                    )
                    continue

            eps = 1e-6
            if op in (">=", "count>="):
                passed = num_val + eps >= float(threshold)
            elif op == "<=":
                passed = num_val - eps <= float(threshold)
            elif op == "==":
                passed = abs(num_val - float(threshold)) <= 1e-4
            elif op == "between":
                low, high = float(threshold[0]), float(threshold[1])
                passed = (low - eps) <= num_val <= (high + eps)
            else:
                passed = False

            status = "PASS" if passed else "FAIL"
            findings.append(
                Finding(
                    run_id=active_run_id,
                    rule_id=rule.rule_id,
                    rule_title=rule.title,
                    entity_type=rule.target.entity_type,
                    entity_label=entity.label,
                    status=status,
                    severity=rule.severity,
                    found_value=f"{num_val:g}",
                    found_unit=conv_unit or fact.unit,
                    required_value=req_display,
                    required_unit=req_unit,
                    source_clause=rule.source.clause_id or "",
                    source_page=rule.source.page,
                    source_part=rule.source.part,
                    evidence_file=facts.file_name,
                    evidence_location=fact.location or entity.location,
                    confidence=fact.confidence,
                    message=(
                        f"{entity.label}: measured {num_val:g} {conv_unit or ''} "
                        f"({'meets' if passed else 'violates'} required {req_display} {req_unit or ''})."
                    ).strip(),
                )
            )

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    summary = {
        "pass": sum(1 for f in findings if f.status == "PASS"),
        "fail": sum(1 for f in findings if f.status == "FAIL"),
        "review_required": sum(1 for f in findings if f.status == "REVIEW_REQUIRED"),
        "insufficient_data": sum(1 for f in findings if f.status == "INSUFFICIENT_DATA"),
        "not_applicable": sum(1 for f in findings if f.status == "NOT_APPLICABLE"),
        "total_findings": len(findings),
        "rules_run": sum(1 for c in coverage if c.category == "run"),
        "rules_draft": sum(1 for c in coverage if c.category == "draft"),
        "rules_disabled": sum(1 for c in coverage if c.category == "disabled"),
        "rules_not_applicable": sum(1 for c in coverage if c.category == "not_applicable"),
    }

    return CheckRunResult(
        run_id=active_run_id,
        project_name=facts.project_name,
        file_name=facts.file_name,
        file_type=facts.file_type,
        attributes=facts.attributes,
        summary=summary,
        findings=findings,
        rule_coverage=coverage,
        duration_ms=duration_ms,
        created_at=_utc_now_iso(),
    )


def _is_number(val: Any) -> bool:
    if isinstance(val, bool):
        return False
    try:
        float(val)
        return True
    except (TypeError, ValueError):
        return False
