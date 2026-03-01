# Test for Pipeline Registry functionality
import sys
import os

# Add the source directory to the path so we can import our modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.step_base import BasePipelineStep


class MockStep(BasePipelineStep):
    def __init__(self, slug: str, name: str, should_run_result: bool = True):
        super().__init__(slug, name)
        self.should_run_result = should_run_result
        self.run_called = False
    
    def should_run(self, context):
        return self.should_run_result
    
    def run(self, context):
        self.run_called = True
        return context


def test_pipeline_registry():
    """Test the PipelineRegistry functionality."""
    registry = PipelineRegistry()
    
    # Test registering steps
    step1 = MockStep("step1", "Step 1")
    step2 = MockStep("step2", "Step 2")
    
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


def test_pipeline_registry_empty():
    """Test empty registry behavior."""
    registry = PipelineRegistry()
    
    assert len(registry.get_all_steps()) == 0
    assert len(registry.get_step_slugs()) == 0
    assert registry.get_step("nonexistent") is None


if __name__ == "__main__":
    test_pipeline_registry()
    test_pipeline_registry_empty()
    print("All tests passed!")