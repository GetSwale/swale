# Test for Pipeline Registry functionality
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.tests.conftest import MetadataFixture as TestMetadata


class MockStep(BaseStep[TestMetadata]):
    should_run_result: bool
    run_called: bool

    def __init__(self, slug: str, name: str, should_run_result: bool = True) -> None:
        super().__init__(name, slug)
        self.should_run_result = should_run_result
        self.run_called = False

    def _execute(
        self, ctx: PipelineContext[TestMetadata]
    ) -> ExecutionResult[PipelineContext[TestMetadata]]:
        self.run_called = True
        return ExecutionResult(success=True, data=ctx)

    def contains_slug(self, slug: str) -> bool:
        return self.slug == slug


def test_pipeline_registry() -> None:
    """Test the PipelineRegistry functionality."""
    registry: PipelineRegistry[TestMetadata] = PipelineRegistry[TestMetadata]()

    # Test registering steps
    step1 = MockStep("step1", "Step 1")
    step2 = MockStep("step2", "Step 2")

    registry.register_step(step1)
    registry.register_step(step2)

    # Test getting steps
    retrieved_step1: BaseStep[TestMetadata] | None = registry.get_step("step1")
    retrieved_step2: BaseStep[TestMetadata] | None = registry.get_step("step2")

    assert retrieved_step1 is step1
    assert retrieved_step2 is step2

    # Test getting all steps
    all_steps: list[BaseStep[TestMetadata]] = registry.get_all_steps()
    assert len(all_steps) == 2
    assert any(s.slug == "step1" for s in all_steps)
    assert any(s.slug == "step2" for s in all_steps)

    # Test getting step slugs
    slugs = registry.get_step_slugs()
    assert "step1" in slugs
    assert "step2" in slugs

    # Test unregistering
    registry.unregister_step("step1")
    assert registry.get_step("step1") is None
    assert "step1" not in registry.get_step_slugs()

    # Test clearing
    registry.clear()
    assert len(registry.get_all_steps()) == 0
    assert len(registry.get_step_slugs()) == 0


def test_pipeline_registry_empty() -> None:
    """Test empty registry behavior."""
    registry: PipelineRegistry[TestMetadata] = PipelineRegistry[TestMetadata]()

    assert len(registry.get_all_steps()) == 0
    assert len(registry.get_step_slugs()) == 0
    assert registry.get_step("nonexistent") is None
