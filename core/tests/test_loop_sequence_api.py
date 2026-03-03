"""Tests for LoopSequence class to ensure API consistency."""

import pytest
from opencode_pipelines.core.blueprint import (
    LoopSequence, StepSequence, SimpleStep, PipelineContext
)


class TestLoopSequenceConstructor:
    """Verify LoopSequence constructor signature and parameters."""
    
    def test_constructor_accepts_steps_parameter(self):
        """Ensure LoopSequence accepts steps parameter in __init__().
        
        Regression test for issue where 'steps' parameter was accidentally removed
        from LoopSequence.__init__() breaking pipeline.py usage.
        """
        # Create a simple StepSequence to pass as steps
        inner_seq = StepSequence()
        inner_seq.add("test_step", "Test Step", lambda c: c)
        
        # This should not raise TypeError about unexpected keyword argument
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            max_loops=3,
            steps=inner_seq  # The critical parameter that was accidentally removed
        )
        
        assert loop.name == "Test Loop"
        assert loop.slug == "test-loop"
        assert loop.max_loops == 3
        # Verify the steps were actually added to the loop
        assert len(loop.steps) == 1
        assert loop.steps[0].slug == "test_step"
    
    def test_constructor_accepts_steps_list(self):
        """Ensure LoopSequence accepts a list of steps."""
        step1 = SimpleStep(name="Step 1", slug="step1", fn=lambda c: c)
        step2 = SimpleStep(name="Step 2", slug="step2", fn=lambda c: c)
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop-2",
            max_loops=2,
            steps=[step1, step2]
        )
        
        assert len(loop.steps) == 2
        assert loop.steps[0].slug == "step1"
        assert loop.steps[1].slug == "step2"
    
    def test_constructor_without_steps(self):
        """Ensure LoopSequence works without steps parameter (backward compat)."""
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop-3",
            max_loops=5
        )
        
        assert len(loop.steps) == 0
    
    def test_constructor_steps_can_be_added_later(self):
        """Ensure steps can be added via add() method after construction."""
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop-4",
            max_loops=1,
            steps=[]  # Empty list initially
        )
        
        step = SimpleStep(name="Dynamic Step", slug="dynamic", fn=lambda c: c)
        loop.add(step)
        
        assert len(loop.steps) == 1
        assert loop.steps[0].slug == "dynamic"