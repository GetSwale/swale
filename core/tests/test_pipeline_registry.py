# Test for Pipeline Registry functionality
import pytest
from typing import Any, Dict, Generic, Optional, TypeVar

from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.step_base import BasePipelineStep

T = TypeVar('T')


class MockStep(BasePipelineStep):  # type: ignore[type-arg]
    should_run_result: bool
    run_called: bool

    def __init__(self, slug: str, name: str, should_run_result: bool = True) -> None:
        super().__init__(slug, name)
        self.should_run_result = should_run_result
        self.run_called = False

    def should_run(self, context: Any) -> bool:
        return self.should_run_result

    def _execute(self, context: Any) -> Any:
        self.run_called = True
        return context


def test_pipeline_registry() -> None:
    """Test the PipelineRegistry functionality."""
    registry: PipelineRegistry = PipelineRegistry()

    # Test registering steps
    step1 = MockStep("step1", "Step 1")
    step2 = MockStep("step2", "Step 2")

    registry.register_step(step1)  # type: ignore[arg-type]
    registry.register_step(step2)  # type: ignore[arg-type]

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
    registry: PipelineRegistry = PipelineRegistry()

    assert len(registry.get_all_steps()) == 0
    assert len(registry.get_step_slugs()) == 0
    assert registry.get_step("nonexistent") is None
