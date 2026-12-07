from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from app.db import database as db_mod
from app.db.database import db_session, init_db
from app.engine.evaluator import evaluate_project
from app.main import app
from app.parsers.models import (
    BuildingTotalsFact,
    CorridorFact,
    DoorFact,
    FactValue,
    ProjectAttributes,
    ProjectFacts,
    StairFact,
)
from app.rules.models import (
    AppliesIfCondition,
    RuleApproveRequest,
    RuleCreateRequest,
    RuleDisableRequest,
    RuleModel,
    RuleSource,
    RuleTarget,
    RuleUpdateRequest,
)
from app.rules.seeder import seed_draft_rules
from app.rules.store import (
    approve_rule,
    create_rule,
    disable_rule,
    export_rules_yaml,
    get_rule_versions,
    import_rules_yaml,
    list_rules,
    update_rule,
)


def _rule(
    rule_id: str,
    parameter: str,
    operator: str,
    threshold,
    unit: str | None = None,
    entity_type: str = "building",
    flt: dict | None = None,
    applies_if: list[AppliesIfCondition] | None = None,
    status: str = "APPROVED",
) -> RuleModel:
    return RuleModel(
        rule_id=rule_id,
        title=f"Test {rule_id}",
        source=RuleSource(type="NBC_2026", part="PART F", clause_id="4.4.2", page=2777),
        applies_if=applies_if or [],
        target=RuleTarget(entity_type=entity_type, filter=flt or {}),
        parameter=parameter,
        operator=operator,
        threshold=threshold,
        unit=unit,
        status=status,
        needs_human_review=(status != "APPROVED"),
        approved_by="qa_engineer" if status == "APPROVED" else None,
    )


def test_seed_draft_rules_sets_zero_thresholds_and_is_idempotent(tmp_path: Path):
    db_file = tmp_path / "seed_test.db"
    init_db(db_file)
    with db_session(db_file) as conn:
        res1 = seed_draft_rules(conn)
        res2 = seed_draft_rules(conn)
        rules = list_rules(conn)

    assert res1["created"] >= 35
    assert res2["created"] == 0
    assert len(rules) >= 35
    for r in rules:
        assert r.status == "DRAFT"
        assert r.threshold is None
        assert r.approved_by is None
        assert r.needs_human_review is True


def test_rule_approval_guards_versions_and_yaml(tmp_path: Path):
    db_file = tmp_path / "approval.db"
    init_db(db_file)
    with db_session(db_file) as conn:
        created = create_rule(
            conn,
            RuleCreateRequest(
                rule_id="TEST_STAIR_W",
                title="Min stair width",
                target=RuleTarget(entity_type="stair"),
                parameter="clear_width_m",
                operator=">=",
                unit="m",
            ),
        )
        assert created.status == "DRAFT"
        assert created.threshold is None

        # Cannot approve with null threshold
        with pytest.raises(ValueError, match="null threshold"):
            approve_rule(conn, "TEST_STAIR_W", RuleApproveRequest(approved_by="senior_arch"))

        # Cannot approve without approved_by
        with pytest.raises(ValueError, match="approved_by"):
            approve_rule(conn, "TEST_STAIR_W", RuleApproveRequest(approved_by="  ", threshold=1.5))

        # Valid approval succeeds
        approved = approve_rule(
            conn,
            "TEST_STAIR_W",
            RuleApproveRequest(approved_by="senior_arch", threshold=1.5, unit="m"),
        )
        assert approved.status == "APPROVED"
        assert approved.threshold == 1.5
        assert approved.needs_human_review is False
        assert approved.version == 2

        # Editing threshold reverts APPROVED back to DRAFT
        edited = update_rule(
            conn,
            "TEST_STAIR_W",
            RuleUpdateRequest(threshold=1.25, changed_by="junior_arch", change_note="Re-check clause"),
        )
        assert edited.status == "DRAFT"
        assert edited.approved_by is None
        assert edited.needs_human_review is True
        assert edited.version == 3

        disabled = disable_rule(conn, "TEST_STAIR_W", RuleDisableRequest(changed_by="senior_arch"))
        assert disabled.status == "DISABLED"
        assert disabled.version == 4

        versions = get_rule_versions(conn, "TEST_STAIR_W")
        assert [v.version for v in versions] == [4, 3, 2, 1]

        yaml_text = export_rules_yaml(conn)

    # Import YAML into fresh DB must reset status to DRAFT
    db_file2 = tmp_path / "import.db"
    init_db(db_file2)
    with db_session(db_file2) as conn2:
        summary = import_rules_yaml(conn2, yaml_text)
        assert summary["inserted"] == 1
        imported = list_rules(conn2)[0]
        assert imported.status == "DRAFT"
        assert imported.needs_human_review is True


def test_evaluator_operators_boundaries_units_and_five_statuses():
    facts = ProjectFacts(
        project_name="Boundary Test",
        file_name="boundary.xlsx",
        file_type="xlsx",
        attributes=ProjectAttributes(occupancy_group="Residential", basements=0, is_high_rise=True),
        stairs=[
            StairFact(
                entity_id="ST-1",
                label="Stair 1",
                type="internal",
                facts={
                    "clear_width_m": FactValue(value=1500, unit="mm", source="excel", location="Stairs!Row 2", confidence=1.0),
                    "riser_mm": FactValue(value=150, unit="mm", source="excel", location="Stairs!Row 2", confidence=1.0),
                    "handrail_height_m": FactValue(value=0.95, unit="m", source="excel", location="Stairs!Row 2", confidence=1.0),
                },
            ),
            StairFact(
                entity_id="ST-2",
                label="Stair 2 (Fail)",
                type="internal",
                facts={
                    "clear_width_m": FactValue(value=1.49, unit="m", source="excel", location="Stairs!Row 3", confidence=1.0),
                    "riser_mm": FactValue(value=151, unit="mm", source="excel", location="Stairs!Row 3", confidence=1.0),
                    "handrail_height_m": FactValue(value=1.25, unit="m", source="excel", location="Stairs!Row 3", confidence=1.0),
                },
            ),
        ],
        doors=[
            DoorFact(
                entity_id="D-1",
                label="Exit Door 1",
                type="exit",
                facts={
                    "swing_outward": FactValue(value=True, unit="bool", source="excel", location="Doors!Row 2", confidence=1.0),
                },
            ),
        ],
        corridors=[
            CorridorFact(
                entity_id="C-1",
                label="Low Conf Corridor",
                type="corridor",
                facts={
                    "clear_width_m": FactValue(value=2.0, unit="m", source="pdf_beta", location="PDF p.1", confidence=0.5),
                },
            )
        ],
        building_totals=BuildingTotalsFact(
            facts={
                "exit_count": FactValue(value=2, unit="count", source="excel", location="Building!Row 2", confidence=1.0),
                "ramp_handrail_present": FactValue(value="yes", unit="bool", source="excel", location="Building!Row 3", confidence=1.0),
            }
        ),
    )

    rules = [
        _rule("R_GTE", "clear_width_m", ">=", 1.5, "m", entity_type="stair"),
        _rule("R_LTE", "riser_mm", "<=", 150, "mm", entity_type="stair"),
        _rule("R_BTW", "handrail_height_m", "between", [0.85, 1.1], "m", entity_type="stair"),
        _rule("R_EQ_BOOL", "swing_outward", "==", True, "bool", entity_type="door", flt={"type": "exit"}),
        _rule("R_PRESENT", "ramp_handrail_present", "present", True, None, entity_type="building"),
        _rule("R_COUNT", "exit_count", "count>=", 2, "count", entity_type="building"),
        _rule("R_LOW_CONF", "clear_width_m", ">=", 1.5, "m", entity_type="corridor"),
        _rule("R_MISSING", "fire_water_tank_litres", ">=", 100000, "L", entity_type="building"),
        _rule(
            "R_NA",
            "basement_exit_count",
            "count>=",
            2,
            "count",
            entity_type="building",
            applies_if=[AppliesIfCondition(attribute="basements", operator=">=", value=1)],
        ),
        _rule("R_DRAFT", "far_achieved", "<=", 2.0, "ratio", status="DRAFT"),
        _rule("R_DISABLED", "green_cover_pct", ">=", 15.0, "%", status="DISABLED"),
    ]

    result = evaluate_project(facts, rules, confidence_threshold=0.7)
    statuses_by_rule: dict[str, list[str]] = {}
    for f in result.findings:
        statuses_by_rule.setdefault(f.rule_id, []).append(f.status)

    assert statuses_by_rule["R_GTE"] == ["PASS", "FAIL"]  # 1500mm==1.5m PASS, 1.49m FAIL
    assert statuses_by_rule["R_LTE"] == ["PASS", "FAIL"]
    assert statuses_by_rule["R_BTW"] == ["PASS", "FAIL"]
    assert statuses_by_rule["R_EQ_BOOL"] == ["PASS"]
    assert statuses_by_rule["R_PRESENT"] == ["PASS"]
    assert statuses_by_rule["R_COUNT"] == ["PASS"]
    assert statuses_by_rule["R_LOW_CONF"] == ["REVIEW_REQUIRED"]
    assert statuses_by_rule["R_MISSING"] == ["INSUFFICIENT_DATA"]
    assert statuses_by_rule["R_NA"] == ["NOT_APPLICABLE"]
    assert "R_DRAFT" not in statuses_by_rule
    assert "R_DISABLED" not in statuses_by_rule
    assert result.summary["rules_draft"] == 1
    assert result.summary["rules_disabled"] == 1
    assert result.summary["rules_not_applicable"] == 1


def test_rules_and_settings_api_endpoints(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "api_rules.db"
    init_db(db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    with TestClient(app) as client:
        seed_resp = client.post("/api/rules/seed")
        assert seed_resp.status_code == 200
        assert seed_resp.json()["created"] >= 35

        bad_create = client.post(
            "/api/rules",
            json={
                "rule_id": "API_FAR",
                "title": "Max FAR",
                "source": {"type": "LOCAL_RULES", "clause_id": "GDCR-1"},
                "target": {"entity_type": "building"},
                "parameter": "far_achieved",
                "operator": "<=",
                "unit": "ratio",
            },
        )
        assert bad_create.status_code == 400

        create_resp = client.post(
            "/api/rules",
            json={
                "rule_id": "API_FAR",
                "title": "Max FAR",
                "source": {"type": "LOCAL_RULES", "clause_id": "GDCR-1"},
                "target": {"entity_type": "building"},
                "parameter": "far_achieved",
                "operator": "<=",
                "threshold": 2.4,
                "unit": "ratio",
            },
        )
        assert create_resp.status_code == 201
        assert create_resp.json()["threshold"] == 2.4

        put_settings = client.put(
            "/api/settings",
            json={"confidence_threshold": 0.75, "llm_api_key": "sk-test-secret-9876"},
        )
        assert put_settings.status_code == 200
        sdata = put_settings.json()
        assert sdata["confidence_threshold"] == 0.75
        assert sdata["llm_api_key_masked"] == "****9876"
        assert "sk-test-secret-9876" not in str(sdata)
