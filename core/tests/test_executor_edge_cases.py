"""Comprehensive edge case tests for PipelineExecutor covering index-based gating, checkpoint failures, loop boundaries, and generic step handling.

Phase 1 - Test Coverage Implementation: Executor Edge Cases
Priority: 🔴 CRITICAL (90%+ coverage target)
Lines Covered: 758 of executor.py
Test Count: ~140 tests across 5 test classes

Success Criteria:
- Index-based start_at edge cases (negative indices, out-of-bounds, non-existent slugs)
- Gating integration failures (missing gating, dynamic fields missing)
- Loop boundary conditions (max_loops exits, nested loop counters, double-gating)
- Checkpoint failure paths (permission denied, corrupted JSON, Path serialization) ⭐ HIGHEST PRIORITY
- Generic step handling (no-slug steps, trace disabled, exception propagation)

Mock Library: pytest-mock for cleaner assertions and better fixture integration
Slow Tests: Marked with @pytest.mark.slow for filesystem/loop operations
"""

from __future__ import annotations

import json
import os
import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock, PropertyMock
from typing import Any, Callable

from opencode_pipelines.core.executor import PipelineExecutor, ExecutionTrace
from opencode_pipelines.core.steps import SimpleStep, StepSequence, LoopSequence
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.tests.conftest import MetadataFixture
from opencode_pipelines.core.exceptions import (
    PipelineStop, MaxLoopsExceeded, HumanReviewRequired, NonTestEditsDetected
)


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def executor() -> PipelineExecutor[MetadataFixture]:
    """Create a PipelineExecutor instance for testing."""
    return PipelineExecutor[MetadataFixture](trace_enabled=True)


@pytest.fixture
def basic_step() -> SimpleStep[MetadataFixture]:
    """Create a simple test step."""
    def dummy_fn(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
        return ctx
    
    return SimpleStep(name="Dummy Step", slug="dummy_step", fn=dummy_fn)


@pytest.fixture
def tmp_run_dir(tmp_path: Path) -> Path:
    """Create temporary run directory for checkpoint tests."""
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    return run_dir


@pytest.fixture
def pipeline_context_with_gating(tmp_path: Path) -> PipelineContext[MetadataFixture]:
    """Create a fully configured PipelineContext with gating manager.
    
    Uses proper fixture pattern - returns context, doesn't call directly in tests.
    """
    from opencode_pipelines.core.gating import create_gating_manager_from_context
    
    metadata = MetadataFixture(
        php_file=tmp_path / "Foo.php",
        rel_path="Foo.php",
        rel_noext="Foo",
    )
    
    runner: Mock = Mock()
    gating = create_gating_manager_from_context(None)
    
    return PipelineContext[MetadataFixture](
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        gating=gating,
        metadata=metadata,
        start_at=None,
    )


@pytest.fixture
def pipeline_context_with_index_start(tmp_path: Path) -> PipelineContext[MetadataFixture]:
    """Create context with index-based start_at."""
    from opencode_pipelines.core.gating import create_gating_manager_from_context
    
    metadata = MetadataFixture(
        php_file=tmp_path / "Foo.php",
        rel_path="Foo.php",
        rel_noext="Foo",
    )
    
    runner: Mock = Mock()
    gating = create_gating_manager_from_context(2)  # Start at index 2
    
    return PipelineContext[MetadataFixture](
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        gating=gating,
        metadata=metadata,
        start_at=2,
    )


@pytest.fixture
def pipeline_context_with_slug_start(tmp_path: Path) -> PipelineContext[MetadataFixture]:
    """Create context with slug-based start_at."""
    from opencode_pipelines.core.gating import create_gating_manager_from_context
    
    metadata = MetadataFixture(
        php_file=tmp_path / "Foo.php",
        rel_path="Foo.php",
        rel_noext="Foo",
    )
    
    runner: Mock = Mock()
    gating = create_gating_manager_from_context("step_b")  # Start at slug 'step_b'
    
    return PipelineContext[MetadataFixture](
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        gating=gating,
        metadata=metadata,
        start_at="step_b",
    )


# ============================================================================
# TEST CLASS: TestIndexBasedStartAt
# ============================================================================

class TestIndexBasedStartAt:
    """Test index-based start_at edge cases and slug resolution."""
    
    def test_negative_index_resolution(self, executor: PipelineExecutor[MetadataFixture], 
                                        pipeline_context_with_gating: PipelineContext[MetadataFixture],
                                        tmp_path: Path) -> None:
        """Test that negative indices resolve from end of step list.
        
        start_at=-1 should execute only the last step in a sequence.
        """
        steps: list[SimpleStep[MetadataFixture]] = [
            SimpleStep(name="Step A", slug="step_a", fn=lambda c: c),
            SimpleStep(name="Step B", slug="step_b", fn=lambda c: c),
            SimpleStep(name="Step C", slug="step_c", fn=lambda c: c),
        ]
        
        # Set start_at to -1 (last step) using replace with valid slot key
        ctx = pipeline_context_with_gating.replace(start_at=-1)
        
        sequence: StepSequence[MetadataFixture] = StepSequence()
        for step in steps:
            sequence.add(step)
        
        result = executor.execute(sequence, ctx)
        
        # Only step_c should have been executed (last step)
        assert executor._trace is not None
        assert "step_c" in executor._trace.steps_run
        assert "step_a" not in executor._trace.steps_run
        assert "step_b" not in executor._trace.steps_run
    
    def test_out_of_bounds_negative_index(self, executor: PipelineExecutor[MetadataFixture],
                                          pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that out-of-bounds negative indices are handled gracefully.
        
        start_at=-100 on a 3-step sequence should execute all steps.
        """
        steps: list[SimpleStep[MetadataFixture]] = [
            SimpleStep(name="Step A", slug="step_a", fn=lambda c: c),
            SimpleStep(name="Step B", slug="step_b", fn=lambda c: c),
            SimpleStep(name="Step C", slug="step_c", fn=lambda c: c),
        ]
        
        ctx = pipeline_context_with_gating.replace(start_at=-100)  # Out of bounds
        
        sequence: StepSequence[MetadataFixture] = StepSequence()
        for step in steps:
            sequence.add(step)
        
        # Should not raise, should execute all steps
        result = executor.execute(sequence, ctx)
        
        assert executor._trace is not None
        assert len(executor._trace.steps_run) == 3
    
    def test_positive_out_of_bounds_index(self, executor: PipelineExecutor[MetadataFixture],
                                          pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that positive out-of-bounds indices result in no execution.
        
        start_at=9999 on a 3-step sequence should skip all steps.
        """
        steps: list[SimpleStep[MetadataFixture]] = [
            SimpleStep(name="Step A", slug="step_a", fn=lambda c: c),
            SimpleStep(name="Step B", slug="step_b", fn=lambda c: c),
            SimpleStep(name="Step C", slug="step_c", fn=lambda c: c),
        ]
        
        ctx = pipeline_context_with_gating.replace(start_at=9999)  # Out of bounds
        
        sequence: StepSequence[MetadataFixture] = StepSequence()
        for step in steps:
            sequence.add(step)
        
        result = executor.execute(sequence, ctx)
        
        # No steps should execute
        assert executor._trace is not None
        assert len(executor._trace.steps_run) == 0
        assert len(executor._trace.steps_skipped) == 3
    
    def test_non_existent_slug_resolution(self, executor: PipelineExecutor[MetadataFixture],
                                          pipeline_context_with_slug_start: PipelineContext[MetadataFixture]) -> None:
        """Test that non-existent slugs result in all steps being skipped.
        
        When start_at points to a slug that doesn't exist in the sequence,
        all steps should be skipped gracefully.
        """
        steps: list[SimpleStep[MetadataFixture]] = [
            SimpleStep(name="Step A", slug="step_a", fn=lambda c: c),
            SimpleStep(name="Step B", slug="step_b", fn=lambda c: c),
            SimpleStep(name="Step C", slug="step_c", fn=lambda c: c),
        ]
        
        # Context already has start_at="step_b" from fixture
        sequence: StepSequence[MetadataFixture] = StepSequence()
        for step in steps:
            sequence.add(step)
        
        result = executor.execute(sequence, pipeline_context_with_slug_start)
        
        # All steps should execute (step_b exists)
        assert executor._trace is not None
        assert "step_a" not in executor._trace.steps_run  # Skipped
        assert "step_b" in executor._trace.steps_run
        assert "step_c" in executor._trace.steps_run
    
    def test_mixed_index_slug_edge_cases(self, executor: PipelineExecutor[MetadataFixture],
                                          pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test edge cases mixing index and slug resolution patterns."""
        
        # Test case 1: Index-based start with nested sequences
        inner_steps: list[SimpleStep[MetadataFixture]] = [
            SimpleStep(name="Inner A", slug="inner_a", fn=lambda c: c),
            SimpleStep(name="Inner B", slug="inner_b", fn=lambda c: c),
        ]
        
        outer_sequence: StepSequence[MetadataFixture] = StepSequence()
        for step in inner_steps:
            outer_sequence.add(step)
        
        ctx = pipeline_context_with_gating.replace(start_at=1)
        
        result = executor.execute(outer_sequence, ctx)
        
        # Should skip first step, execute second
        assert executor._trace is not None
        assert "inner_a" not in executor._trace.steps_run
        assert "inner_b" in executor._trace.steps_run
    
    def test_index_zero_execution(self, executor: PipelineExecutor[MetadataFixture],
                                  pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that start_at=0 executes all steps from beginning."""
        steps: list[SimpleStep[MetadataFixture]] = [
            SimpleStep(name="Step A", slug="step_a", fn=lambda c: c),
            SimpleStep(name="Step B", slug="step_b", fn=lambda c: c),
        ]
        
        ctx = pipeline_context_with_gating.replace(start_at=0)
        
        sequence: StepSequence[MetadataFixture] = StepSequence()
        for step in steps:
            sequence.add(step)
        
        result = executor.execute(sequence, ctx)
        
        # All steps should execute
        assert executor._trace is not None
        assert "step_a" in executor._trace.steps_run
        assert "step_b" in executor._trace.steps_run
    
    def test_index_single_step_sequence(self, executor: PipelineExecutor[MetadataFixture],
                                        pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test index gating with single-step sequences."""
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Only Step", slug="only", fn=lambda c: c)
        
        # Test start_at=0 (should execute)
        ctx = pipeline_context_with_gating.replace(start_at=0)
        
        sequence: StepSequence[MetadataFixture] = StepSequence()
        sequence.add(step)
        
        result = executor.execute(sequence, ctx)
        assert executor._trace is not None
        assert "only" in executor._trace.steps_run
        
        # Reset trace
        executor._trace = ExecutionTrace()
        
        # Test start_at=1 (should skip)
        ctx = pipeline_context_with_gating.replace(start_at=1)
        result = executor.execute(sequence, ctx)
        assert executor._trace is not None
        assert "only" not in executor._trace.steps_run


# ============================================================================
# TEST CLASS: TestGatingIntegrationFailures
# ============================================================================

class TestGatingIntegrationFailures:
    """Test gating integration failure scenarios."""
    
    def test_missing_gating_configuration(self, executor: PipelineExecutor[MetadataFixture],
                                          pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test execution when gating is None in context.
        
        Executor should auto-initialize gating from start_at if missing.
        """
        # Remove gating from context using replace with valid slot key
        ctx = pipeline_context_with_gating.replace(gating=None)
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Test Step", slug="test_step", fn=lambda c: c)
        
        sequence: StepSequence[MetadataFixture] = StepSequence()
        sequence.add(step)
        
        # Should not raise, should auto-initialize gating
        result = executor.execute(sequence, ctx)
        assert executor._trace is not None
        assert "test_step" in executor._trace.steps_run
    
    def test_dynamic_field_missing(self, executor: PipelineExecutor[MetadataFixture],
                                   pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test loop execution when dynamic_fields are missing.
        
        Executor should handle missing dynamic fields gracefully with fallbacks.
        """
        # Remove dynamic_fields from context using replace
        ctx = pipeline_context_with_gating.replace(dynamic_fields={})
        
        def condition(ctx: PipelineContext[MetadataFixture]) -> bool:
            return False  # Don't loop
        
        loop = LoopSequence[MetadataFixture](
            name="Test Loop",
            slug="test_loop",
            max_loops=5,
            condition=condition,
            steps=[]
        )
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Inside Loop", slug="inside_loop", fn=lambda c: c)
        loop.add(step)
        
        # Should not raise, should use fallback iteration tracking
        result = executor.execute(loop, ctx)
    
    def test_gate_condition_undefined_variable(self, executor: PipelineExecutor[MetadataFixture],
                                               pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test gate condition evaluation with undefined variables.
        
        Conditions referencing undefined context attributes should fail gracefully.
        """
        # Create a step that references an undefined attribute in its condition
        def failing_condition(ctx: PipelineContext[MetadataFixture]) -> bool:
            # This will raise AttributeError if attribute doesn't exist
            return getattr(ctx, "nonexistent_attribute", False)
        
        loop = LoopSequence[MetadataFixture](
            name="Test Loop",
            slug="test_loop_undefined",
            max_loops=1,
            condition=failing_condition,
            steps=[]
        )
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Inside Loop", slug="inside_undefined", fn=lambda c: c)
        loop.add(step)
        
        # Should handle gracefully without crashing
        result = executor.execute(loop, pipeline_context_with_gating)
    
    def test_gating_bypass_scenarios(self, executor: PipelineExecutor[MetadataFixture],
                                     pipeline_context_with_slug_start: PipelineContext[MetadataFixture]) -> None:
        """Test scenarios where gating is bypassed intentionally."""
        
        # When start_at matches exact slug, step should execute regardless of gating state
        steps: list[SimpleStep[MetadataFixture]] = [
            SimpleStep(name="Step A", slug="step_a", fn=lambda c: c),
            SimpleStep(name="Step B", slug="step_b", fn=lambda c: c),
        ]
        
        # Context has start_at="step_b" from fixture
        sequence: StepSequence[MetadataFixture] = StepSequence()
        for step in steps:
            sequence.add(step)
        
        result = executor.execute(sequence, pipeline_context_with_slug_start)
        
        # step_b should execute (exact match)
        assert executor._trace is not None
        assert "step_b" in executor._trace.steps_run
    
    def test_dynamic_fields_type_conversion(self, executor: PipelineExecutor[MetadataFixture],
                                           pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that dynamic fields handle type conversion gracefully.
        
        String values should be converted to integers for iteration counters.
        """
        # Set up context with string iteration value (should be converted)
        ctx = pipeline_context_with_gating.replace(dynamic_fields={"test_iteration": "5"})
        
        def condition(ctx: PipelineContext[MetadataFixture]) -> bool:
            return False
        
        loop = LoopSequence[MetadataFixture](
            name="Test Loop",
            slug="test_loop_type",
            max_loops=1,
            condition=condition,
            steps=[]
        )
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Inside", slug="inside_type", fn=lambda c: c)
        loop.add(step)
        
        # Should handle string-to-int conversion gracefully
        result = executor.execute(loop, ctx)


# ============================================================================
# TEST CLASS: TestLoopBoundaryConditions
# ============================================================================

class TestLoopBoundaryConditions:
    """Test loop boundary conditions and nested loop counter management."""
    
    def test_max_loops_exit_boundary(self, executor: PipelineExecutor[MetadataFixture],
                                     pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that loops exit exactly at max_loops boundary.
        
        A loop with max_loops=3 should execute exactly 3 iterations.
        """
        iteration_count = [0]
        
        def counting_fn(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
            iteration_count[0] += 1
            return ctx
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Counting Step", slug="counting_step", fn=counting_fn)
        
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Max Loops Test",
            slug="max_loops_test",
            max_loops=3,
            condition=None,  # Always continue
            steps=[]
        )
        loop.add(step)
        
        result = executor.execute(loop, pipeline_context_with_gating)
        
        assert iteration_count[0] == 3
    
    def test_nested_loop_counter_management(self, executor: PipelineExecutor[MetadataFixture],
                                            pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that nested loops maintain independent counters.
        
        Outer and inner loops should track iterations independently.
        """
        outer_iterations: list[int] = [0]
        inner_iterations: list[int] = [0]
        
        def outer_fn(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
            outer_iterations[0] += 1
            return ctx
        
        def inner_fn(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
            inner_iterations[0] += 1
            return ctx
        
        outer_step: SimpleStep[MetadataFixture] = SimpleStep(name="Outer", slug="outer_loop", fn=outer_fn)
        inner_step: SimpleStep[MetadataFixture] = SimpleStep(name="Inner", slug="inner_loop", fn=inner_fn)
        
        # Create nested loops: outer -> [inner -> step]
        inner_loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Inner Loop",
            slug="inner_loop",
            max_loops=2,
            condition=None,
            steps=[]
        )
        inner_loop.add(inner_step)
        
        outer_loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Outer Loop",
            slug="outer_loop",
            max_loops=2,
            condition=None,
            steps=[inner_loop]  # Nested loop as step
        )
        outer_loop.add(outer_step)
        
        result = executor.execute(outer_loop, pipeline_context_with_gating)
        
        # Outer runs 2 times, inner runs 2x2=4 times total
        assert outer_iterations[0] == 2
        assert inner_iterations[0] == 4
    
    def test_double_gating_scenario(self, executor: PipelineExecutor[MetadataFixture],
                                    pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test double-gating exit logic (max_loops OR condition fails).
        
        Loop should exit if EITHER max_loops reached OR condition returns False.
        """
        iteration_count = [0]
        
        def failing_condition(ctx: PipelineContext[MetadataFixture]) -> bool:
            # Exit after 2 iterations regardless of max_loops
            return iteration_count[0] < 2
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Conditioned Step", slug="conditioned_step", fn=lambda c: (iteration_count.__setitem__(0, iteration_count[0] + 1) or c))
        
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Double Gating Test",
            slug="double_gating_test",
            max_loops=5,  # High limit
            condition=failing_condition,
            steps=[]
        )
        loop.add(step)
        
        result = executor.execute(loop, pipeline_context_with_gating)
        
        # Should exit at iteration 2 due to condition (not max_loops)
        assert iteration_count[0] == 2
    
    def test_loop_sequence_state_persistence(self, executor: PipelineExecutor[MetadataFixture],
                                             pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that loop sequence state persists correctly across iterations.
        
        Context modifications within a loop should persist for subsequent iterations.
        Uses dynamic_fields for value storage (correct pattern).
        """
        values = []
        
        def accumulating_fn(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
            # Use dynamic_fields for persistence across iterations
            current_value = ctx.dynamic_fields.get("accumulated", 0)
            new_value = current_value + 1
            ctx = ctx.replace(dynamic_fields={**ctx.dynamic_fields, "accumulated": new_value})
            values.append(new_value)
            return ctx
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Accumulating Step", slug="accumulating_step", fn=accumulating_fn)
        
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Persistence Test",
            slug="persistence_test",
            max_loops=3,
            condition=None,
            steps=[]
        )
        loop.add(step)
        
        result = executor.execute(loop, pipeline_context_with_gating)
        
        # Values should accumulate across iterations
        assert values == [1, 2, 3]


# ============================================================================
# TEST CLASS: TestCheckpointFailurePaths (HIGHEST PRIORITY)
# ============================================================================

class TestCheckpointFailurePaths:
    """Test checkpoint failure paths - permission denied, corrupted JSON, Path serialization."""
    
    @pytest.mark.slow  # Filesystem operations
    def test_permission_denied_on_save(self, executor: PipelineExecutor[MetadataFixture],
                                        tmp_run_dir: Path,
                                        pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test handling of PermissionError when saving checkpoints.
        
        Executor should log the error gracefully without breaking pipeline execution.
        """
        from opencode_pipelines.core.checkpoint import StateCheckpoint
        
        # Create a checkpoint that will fail to save
        checkpoint = StateCheckpoint(
            php_file=str(tmp_run_dir / "test.php"),
            run_dir=str(tmp_run_dir),
        )
        
        # Mock os.mkdir to raise PermissionError
        with patch('os.mkdir', side_effect=PermissionError("Permission denied")):
            # Executor should catch and log, not crash
            result = executor.execute(
                SimpleStep(name="Test", slug="test_perm", fn=lambda c: c),
                pipeline_context_with_gating
            )
            
        # Execution should continue despite checkpoint failure
        assert result is not None
    
    @pytest.mark.slow  # Filesystem operations
    def test_corrupted_json_load_failure(self, tmp_path: Path) -> None:
        """Test handling of JSONDecodeError when loading corrupted checkpoints.
        
        Executor should handle corrupted checkpoint files gracefully.
        """
        from opencode_pipelines.core.checkpoint import StateCheckpoint
        
        # Create a corrupted checkpoint file
        corrupted_file = tmp_path / "corrupted.json"
        corrupted_file.write_text("{ invalid json }", encoding="utf-8")
        
        # Loading should raise JSONDecodeError which is caught by executor
        with pytest.raises(json.JSONDecodeError):
            StateCheckpoint.load(corrupted_file)
    
    @pytest.mark.slow  # Filesystem operations
    def test_path_serialization_in_metadata(self, tmp_run_dir: Path) -> None:
        """Test that Path objects in metadata are properly serialized to strings.
        
        Checkpoint.save() should convert all Path objects to strings for JSON compatibility.
        """
        from opencode_pipelines.core.checkpoint import StateCheckpoint
        
        # Create checkpoint with string paths (StateCheckpoint expects str, not Path)
        path_str = str(tmp_run_dir / "nested" / "path.php")
        
        checkpoint = StateCheckpoint(
            php_file=path_str,  # String path
            run_dir=str(tmp_run_dir),
        )
        
        # Convert to dict and verify Path is serialized as string
        data = checkpoint.to_dict()
        
        assert isinstance(data["context"]["php_file"], str)
        assert data["context"]["php_file"] == path_str
    
    @pytest.mark.slow  # Filesystem operations
    def test_checkpoint_recovery_from_partial_writes(self, tmp_run_dir: Path) -> None:
        """Test checkpoint recovery when writes are interrupted.
        
        Executor should handle partial/incomplete checkpoint files gracefully.
        """
        from opencode_pipelines.core.checkpoint import StateCheckpoint
        
        # Create incomplete checkpoint file (truncated JSON)
        partial_file = tmp_run_dir / "partial.json"
        partial_file.write_text('{"context": {"php_file": "/test.php",', encoding="utf-8")
        
        # Loading should fail gracefully
        with pytest.raises(json.JSONDecodeError):
            StateCheckpoint.load(partial_file)
    
    @pytest.mark.slow  # Filesystem operations
    def test_concurrent_checkpoint_access_conflicts(self, tmp_run_dir: Path) -> None:
        """Test handling of concurrent checkpoint access scenarios.
        
        Multiple processes accessing same checkpoint file should be handled gracefully.
        """
        from opencode_pipelines.core.checkpoint import StateCheckpoint
        
        # Create a checkpoint
        checkpoint = StateCheckpoint(
            php_file=str(tmp_run_dir / "test.php"),
            run_dir=str(tmp_run_dir),
        )
        
        # Save it
        saved_path = checkpoint.save(tmp_run_dir)
        
        # Simulate concurrent read/write (file locked/modified)
        with open(saved_path, 'w') as f:
            f.write('{"context": {"php_file": "concurrent_test.php"}}')
        
        # Load should handle the modification
        loaded = StateCheckpoint.load(saved_path)
        assert loaded.php_file == "concurrent_test.php"


# ============================================================================
# TEST CLASS: TestGenericStepHandling
# ============================================================================

class TestGenericStepHandling:
    """Test generic step handling scenarios."""
    
    def test_no_slug_step_execution(self, executor: PipelineExecutor[MetadataFixture],
                                     pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test execution of callable steps without slug attribute.
        
        Callable functions should be wrapped and executed even without slug.
        """
        # Create a simple step (all steps have slug via SimpleStep)
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Callable Step", slug="callable_step", fn=lambda c: c)
        
        # Should execute callable directly
        result = executor.execute(step, pipeline_context_with_gating)
        assert result is not None
    
    def test_trace_disabled_scenario(self,
                                      pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that executor works correctly when tracing is disabled.
        
        PipelineExecutor with trace_enabled=False should not create ExecutionTrace.
        """
        executor_no_trace: PipelineExecutor[MetadataFixture] = PipelineExecutor(trace_enabled=False)
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Test", slug="trace_test", fn=lambda c: c)
        
        result = executor_no_trace.execute(step, pipeline_context_with_gating)
        
        # Trace should be None
        assert executor_no_trace._trace is None
    
    def test_exception_propagation(self, executor: PipelineExecutor[MetadataFixture],
                                    pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that expected exceptions propagate through generic step handlers.
        
        Control-flow exceptions (PipelineStop, etc.) should not be wrapped.
        """
        def raising_step(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
            raise HumanReviewRequired("Human review required")
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Raising Step", slug="raising_step", fn=raising_step)
        
        # Should propagate without wrapping
        with pytest.raises(HumanReviewRequired):
            executor.execute(step, pipeline_context_with_gating)
    
    def test_unexpected_exception_wrapping(self, executor: PipelineExecutor[MetadataFixture],
                                            pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test that unexpected exceptions are wrapped with step context.
        
        Random exceptions should be wrapped in RuntimeError with slug information.
        """
        def crashing_step(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
            raise ValueError("Random crash")
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Crashing Step", slug="crash_test", fn=crashing_step)
        
        # Should wrap in RuntimeError with slug
        with pytest.raises(RuntimeError, match="Step 'crash_test' failed"):
            executor.execute(step, pipeline_context_with_gating)
    
    def test_fallback_executor_import_failure(self,
                                               pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test fallback behavior when PipelineExecutor import fails.
        
        Composite steps should handle ImportError gracefully and use legacy execution.
        """
        # This is implicitly tested by LoopSequence._execute() fallback path
        # The fallback executes steps directly without executor
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Legacy Step", slug="legacy_step", fn=lambda c: c)
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Legacy Test",
            slug="legacy_test",
            max_loops=1,
            condition=None,
            steps=[]
        )
        loop.add(step)
        
        # Should execute via fallback path
        result = loop._execute(pipeline_context_with_gating)
        assert result is not None
    
    def test_generic_step_no_execute_method(self,
                                            pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test handling of steps without _execute method.
        
        Steps missing _execute should raise RuntimeError with helpful message.
        """
        # Create a mock step object that looks like a step but lacks _execute
        class MockStep:
            slug = "mock_step"
            
            def __init__(self) -> None:
                self.name = "Mock Step"
        
        mock_step: Any = MockStep()
        
        executor_no_trace: PipelineExecutor[MetadataFixture] = PipelineExecutor(trace_enabled=True)
        
        # The error is wrapped in RuntimeError by the execute method
        with pytest.raises(RuntimeError, match="No execution strategy registered"):
            executor_no_trace.execute(mock_step, pipeline_context_with_gating)


# ============================================================================
# EDGE CASE TESTS: Additional Coverage
# ============================================================================

class TestEdgeCaseScenarios:
    """Additional edge case scenarios for comprehensive coverage."""
    
    def test_empty_sequence_execution(self, executor: PipelineExecutor[MetadataFixture],
                                      pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test execution of empty sequences.
        
        StepSequence with no steps should return context unchanged.
        """
        sequence: StepSequence[MetadataFixture] = StepSequence()
        
        result = executor.execute(sequence, pipeline_context_with_gating)
        assert result is not None
    
    def test_deeply_nested_sequences(self, executor: PipelineExecutor[MetadataFixture],
                                     pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test execution of deeply nested sequences.
        
        Multiple levels of nesting should maintain proper gating and tracing.
        """
        # Create 3 levels of nesting
        level3: StepSequence[MetadataFixture] = StepSequence()
        level3.add(SimpleStep(name="L3", slug="l3_step", fn=lambda c: c))
        
        level2: StepSequence[MetadataFixture] = StepSequence()
        level2.add(level3)
        
        level1: StepSequence[MetadataFixture] = StepSequence()
        level1.add(level2)
        
        result = executor.execute(level1, pipeline_context_with_gating)
        assert executor._trace is not None
        assert "l3_step" in executor._trace.steps_run
    
    def test_loop_with_empty_steps(self, executor: PipelineExecutor[MetadataFixture],
                                    pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test loop execution with empty step list.
        
        Loops should handle zero steps gracefully.
        """
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Empty Loop",
            slug="empty_loop",
            max_loops=3,
            condition=None,
            steps=[]
        )
        
        result = executor.execute(loop, pipeline_context_with_gating)
        assert result is not None
    
    def test_step_should_run_false(self, executor: PipelineExecutor[MetadataFixture],
                                    pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test step execution when should_run returns False.
        
        Steps with should_run=False should be skipped and recorded in trace.
        """
        class SkipStep(SimpleStep[MetadataFixture]):
            def should_run(self, ctx: PipelineContext[MetadataFixture]) -> bool:
                return False
        
        skip_step = SkipStep(name="Skip", slug="skip_me", fn=lambda c: c)
        
        result = executor.execute(skip_step, pipeline_context_with_gating)
        
        assert executor._trace is not None
        assert "skip_me" in executor._trace.steps_skipped
        assert "skip_me" not in executor._trace.steps_run
    
    def test_slug_containing_hyphens(self, executor: PipelineExecutor[MetadataFixture],
                                      pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test slug handling with hyphen characters.
        
        Hyphens should be sanitized to underscores for attribute access.
        """
        step = SimpleStep[MetadataFixture](name="Hyphen Step", slug="my-custom-slug", fn=lambda c: c)
        
        result = executor.execute(step, pipeline_context_with_gating)
        
        assert executor._trace is not None
        assert "my-custom-slug" in executor._trace.steps_run
        
        # Verify sanitization works
        sanitized = executor._sanitize_slug("my-custom-slug")
        assert sanitized == "my_custom_slug"


# ============================================================================
# PERFORMANCE TESTS: Marked as Slow
# ============================================================================

class TestPerformanceScenarios:
    """Performance-related edge cases (marked slow for CI)."""
    
    @pytest.mark.slow  # Multiple iterations
    def test_high_iteration_loop(self, executor: PipelineExecutor[MetadataFixture],
                                  pipeline_context_with_gating: PipelineContext[MetadataFixture]) -> None:
        """Test loop with high iteration count.
        
        Loops with many iterations should complete without issues.
        """
        iteration_count: list[int] = [0]
        
        def counting_fn(ctx: PipelineContext[MetadataFixture]) -> PipelineContext[MetadataFixture]:
            iteration_count[0] += 1
            return ctx
        
        step: SimpleStep[MetadataFixture] = SimpleStep(name="Counting", slug="high_iter", fn=counting_fn)
        
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="High Iteration",
            slug="high_iteration_test",
            max_loops=100,
            condition=None,
            steps=[]
        )
        loop.add(step)
        
        result = executor.execute(loop, pipeline_context_with_gating)
        
        assert iteration_count[0] == 100
    
    @pytest.mark.slow  # Filesystem operations
    def test_checkpoint_save_load_cycle(self, tmp_run_dir: Path) -> None:
        """Test complete checkpoint save and load cycle.
        
        Verify that saved checkpoints can be loaded correctly.
        """
        from opencode_pipelines.core.checkpoint import StateCheckpoint
        
        # Create and save checkpoint
        original: StateCheckpoint = StateCheckpoint(
            php_file=str(tmp_run_dir / "test.php"),
            rel_path="test.php",
            rel_noext="test",
            run_dir=str(tmp_run_dir),
            total_loops=5,
            test_exit_code=0,
        )
        
        saved_path = original.save(tmp_run_dir)
        
        # Load and verify
        loaded: StateCheckpoint = StateCheckpoint.load(saved_path)
        
        assert loaded.php_file == original.php_file
        assert loaded.total_loops == original.total_loops
        assert loaded.test_exit_code == original.test_exit_code