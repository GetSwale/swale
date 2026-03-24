# Test for Pipeline Registry functionality
from typing import TypeVar

if __name__ != "__main__":
    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.core.models.execution_result import ExecutionResult
    from opencode_pipelines.core.models.models import PipelineMetadata
    from opencode_pipelines.core.pipeline_registry import PipelineRegistry
    from opencode_pipelines.core.steps.base import BaseStep

    T = TypeVar("T", bound=PipelineMetadata)

    class RunMetadata(PipelineMetadata):
        """Test metadata for registry tests."""

        pass

    class MockStep(BaseStep[RunMetadata]):
        should_run_result: bool
        run_called: bool

        def __init__(
            self, slug: str, name: str, should_run_result: bool = True
        ) -> None:
            super().__init__(name=name, slug=slug)
            self.should_run_result = should_run_result
            self.run_called = False

        def should_run(self, ctx: PipelineContext[RunMetadata]) -> bool:
            return self.should_run_result

        def _execute(
            self, ctx: PipelineContext[RunMetadata]
        ) -> ExecutionResult[PipelineContext[RunMetadata]]:
            self.run_called = True
            return ExecutionResult(success=True, data=ctx)

        def contains_slug(self, slug: str) -> bool:
            return self.slug == slug

    def test_pipeline_registry() -> None:
        """Test the PipelineRegistry functionality."""
        registry: PipelineRegistry[RunMetadata] = PipelineRegistry()

        # Test registering steps
        step1 = MockStep(slug="step1", name="Step 1")
        step2 = MockStep(slug="step2", name="Step 2")

        registry.register_step(step1)
        registry.register_step(step2)

        # Test getting steps
        retrieved_step1 = registry.get_step("step1")
        retrieved_step2 = registry.get_step("step2")

        assert retrieved_step1 is step1
        assert retrieved_step2 is step2

        # Test getting all steps
        all_steps = registry.get_all_steps()
        assert len(all_steps) == 2
        assert step1 in all_steps
        assert step2 in all_steps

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
        registry: PipelineRegistry[RunMetadata] = PipelineRegistry()

        assert len(registry.get_all_steps()) == 0
        assert len(registry.get_step_slugs()) == 0
        assert registry.get_step("nonexistent") is None
