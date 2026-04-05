from pathlib import Path
from unittest.mock import MagicMock

from opencode_pipelines.core.context import PipelineContext
from opencode_pipelines.core.domain_types import ImplementationStatus, PlanStatus
from opencode_pipelines.qa.models import QAMetadata
from opencode_pipelines.qa.pipeline import QAPipeline
from opencode_pipelines.qa.plan import PlanFile
from opencode_pipelines.qa.plan.schema import QASchema


def test_metadata_sync_from_plan_file(tmp_path: Path) -> None:
    """Test that QAPipeline correctly synchronizes metadata from the plan file."""
    # 1. Create a dummy plan file with initial state
    plan_path = tmp_path / "test.testing-plan.md"
    plan_content = """# Test Plan
## Pipeline State
- Plan status: DRAFT
- Implementation status: NOT_STARTED
- Validation status: NOT_STARTED
- Loop count: 0
- Last action: none
- Requires human review: NO

## Summary
Total gaps identified: 1
"""
    plan_path.write_text(plan_content)

    # 2. Initialize QAPipeline and Context
    pipeline = QAPipeline()
    metadata = QAMetadata()
    ctx: PipelineContext[QAMetadata] = PipelineContext(
        runner=MagicMock(),
        plan=plan_path,
        run_dir=tmp_path / "run",
        metadata=metadata,
    )

    # Verify initial state in context
    assert ctx.metadata.plan_status == PlanStatus.DRAFT
    assert ctx.metadata.implementation_status == ImplementationStatus.NOT_STARTED

    # 3. Manually modify the plan file (simulating an agent or human update)
    pf = PlanFile(plan_path, schema=QASchema())
    state = pf.read_state()
    from dataclasses import replace

    new_state = replace(
        state,
        plan_status=PlanStatus.REVIEW_COMPLETE,
        implementation_status=ImplementationStatus.COMPLETE,
    )
    pf.write_state(new_state)

    # 4. Call the synchronization method
    new_ctx = pipeline._update_plan_statuses(ctx)

    # 5. Verify metadata in context is updated
    assert new_ctx.metadata.plan_status == PlanStatus.REVIEW_COMPLETE
    assert new_ctx.metadata.implementation_status == ImplementationStatus.COMPLETE


def test_sync_called_in_tactical_state_update(tmp_path: Path) -> None:
    """Test that _update_tactical_state calls synchronization."""
    plan_path = tmp_path / "test.testing-plan.md"
    plan_content = """# Test Plan
## Pipeline State
- Plan status: REVIEW_COMPLETE
- Implementation status: IN_PROGRESS
- Validation status: NOT_STARTED
- Loop count: 0
- Last action: none
- Requires human review: NO

## Summary
Total gaps identified: 1
"""
    plan_path.write_text(plan_content)

    pipeline = QAPipeline()
    metadata = QAMetadata(tactical_iteration=1, tactical_max_loops=3)
    ctx: PipelineContext[QAMetadata] = PipelineContext(
        runner=MagicMock(),
        plan=plan_path,
        run_dir=tmp_path / "run",
        metadata=metadata,
    )

    # Modify plan file
    pf = PlanFile(plan_path, schema=QASchema())
    state = pf.read_state()
    from dataclasses import replace

    pf.write_state(replace(state, implementation_status=ImplementationStatus.COMPLETE))

    # Call _update_tactical_state
    # This should trigger _update_plan_statuses and also update loop count in plan
    new_ctx = pipeline._update_tactical_state(ctx)

    # Verify metadata was synced
    assert new_ctx.metadata.implementation_status == ImplementationStatus.COMPLETE

    # Verify plan file loop count was updated
    updated_state = pf.read_state()
    assert updated_state.loop_count == ctx.total_loops


def test_sync_called_in_strategic_state_update(tmp_path: Path) -> None:
    """Test that _update_strategic_state calls synchronization."""
    plan_path = tmp_path / "test.testing-plan.md"
    plan_content = """# Test Plan
## Pipeline State
- Plan status: DRAFT
- Implementation status: NOT_STARTED
- Validation status: NOT_STARTED
- Loop count: 0
- Last action: none
- Requires human review: NO

## Summary
Total gaps identified: 1
"""
    plan_path.write_text(plan_content)

    pipeline = QAPipeline()
    metadata = QAMetadata(strategic_iteration=1, strategic_max_loops=3)
    ctx: PipelineContext[QAMetadata] = PipelineContext(
        runner=MagicMock(),
        plan=plan_path,
        run_dir=tmp_path / "run",
        metadata=metadata,
    )

    # Modify plan file
    pf = PlanFile(plan_path, schema=QASchema())
    state = pf.read_state()
    from dataclasses import replace

    pf.write_state(replace(state, plan_status=PlanStatus.REVIEW_COMPLETE))

    # Call _update_strategic_state
    new_ctx = pipeline._update_strategic_state(ctx)

    # Verify metadata was synced
    assert new_ctx.metadata.plan_status == PlanStatus.REVIEW_COMPLETE

    # Verify iteration was incremented
    assert new_ctx.metadata.strategic_iteration == 2
