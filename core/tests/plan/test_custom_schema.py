# Test Custom Schema

import pytest
from pathlib import Path
from typing import Dict, List
from opencode_pipelines.core.plan.file import PlanFile
from opencode_pipelines.core.plan.schema import StateSchema
from opencode_pipelines.core.models import (
    PipelineState, ReviewStatus, PlanStatus, ImplementationStatus, ValidationStatus
)
from opencode_pipelines.core.plan.validation import validate_plan_detailed

class DocSchema:
    """Custom schema for a hypothetical Documentation Pipeline."""
    @property
    def field_mapping(self) -> Dict[str, str]:
        return {
            "plan_status": "Doc status",
            "implementation_status": "Writing status",
            "validation_status": "Review status",
            "loop_count": "Revision count",
            "last_action": "Current step",
            "requires_human_review": "Needs editor",
        }

    @property
    def required_sections(self) -> List[str]:
        return ["## Documentation State", "## Outline"]

def test_custom_schema_read_write(tmp_path: Path) -> None:
    plan_path = tmp_path / "manual.doc-plan.md"
    content = """# Documentation Plan for Manual
## Documentation State
- Doc status: `REVIEW_COMPLETE`
- Writing status: `COMPLETE`
- Review status: `ALL_PASSED`
- Revision count: 5
- Current step: `final-polish`
- Needs editor: `YES`

## Outline
- Introduction
- Usage
"""
    plan_path.write_text(content)

    schema = DocSchema()
    pf = PlanFile(plan_path, schema=schema)
    state = pf.read_state()

    assert state.plan_status == PlanStatus.REVIEW_COMPLETE
    assert state.implementation_status == ImplementationStatus.COMPLETE
    assert state.validation_status == ValidationStatus.PASSING
    assert state.loop_count == 5
    assert state.last_action == "final-polish"
    assert state.requires_human_review is True

    # Test writing
    state = PipelineState(
        plan_status=PlanStatus.DRAFT,
        implementation_status=ImplementationStatus.IN_PROGRESS,
        validation_status=ValidationStatus.NOT_STARTED,
        loop_count=6,
        last_action="editing",
        requires_human_review=False
    )
    pf.write_state(state)

    new_content = plan_path.read_text()
    assert "Doc status: `DRAFT`" in new_content
    assert "Writing status: `IN_PROGRESS`" in new_content
    assert "Review status: `NOT_STARTED`" in new_content
    assert "Revision count: 6" in new_content
    assert "Current step: editing" in new_content
    assert "Needs editor: `NO`" in new_content

def test_custom_schema_validation(tmp_path: Path) -> None:
    plan_path = tmp_path / "manual.doc-plan.md"
    content = """# Documentation Plan for manual.doc-plan
## Documentation State
- Doc status: `DRAFT`
- Writing status: `NOT_STARTED`
- Review status: `NOT_STARTED`
- Revision count: 0
- Current step: `none`
- Needs editor: `NO`

## Outline
- [ ] Write intro
"""
    plan_path.write_text(content)

    schema = DocSchema()
    # Should fail with default schema (missing sections)
    ok, reasons = validate_plan_detailed(plan_path)
    assert ok is False
    assert any("Missing required section: '## Pipeline State'" in r for r in reasons)

    # Should pass with DocSchema
    ok, reasons = validate_plan_detailed(plan_path, schema=schema)
    assert ok is True, f"Should be valid with DocSchema: {reasons}"
