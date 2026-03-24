"""Unit tests for convergence_detector module."""

from opencode_pipelines.core.utils.convergence_detector import (
    MAX_LOOPS,
    StandardsEnforcerMetadata,
    increment_loop_iterations,
    should_continue_type_loop,
    update_error_history,
)


class TestStandardsEnforcerMetadata:
    """Test cases for StandardsEnforcerMetadata dataclass (AC-04.5)."""

    def test_dataclass_has_required_fields(self) -> None:
        """Verify dataclass has all three required fields with correct defaults."""
        metadata = StandardsEnforcerMetadata()

        assert hasattr(metadata, "loop_iterations")
        assert metadata.loop_iterations == 0

        assert hasattr(metadata, "error_history")
        assert metadata.error_history == []

        assert hasattr(metadata, "current_mypy_errors")
        assert metadata.current_mypy_errors == 0

    def test_dataclass_default_factory_for_list(self) -> None:
        """Verify error_history uses default_factory to avoid mutable default."""
        metadata1 = StandardsEnforcerMetadata()
        metadata2 = StandardsEnforcerMetadata()

        metadata1.error_history.append(5)

        assert len(metadata1.error_history) == 1
        assert len(metadata2.error_history) == 0


class TestShouldContinueTypeLoop:
    """Test cases for should_continue_type_loop function (AC-04.1)."""

    def test_max_loops_exit_condition(self) -> None:
        """Verify loop exits when iterations >= MAX_LOOPS."""
        metadata = StandardsEnforcerMetadata()
        metadata.loop_iterations = MAX_LOOPS

        result = should_continue_type_loop(metadata)
        assert result is False

    def test_max_loops_not_reached_yet(self) -> None:
        """Verify loop continues when iterations < MAX_LOOPS and other conditions not met."""
        metadata = StandardsEnforcerMetadata()
        metadata.loop_iterations = 4
        metadata.error_history = [10, 5]
        metadata.current_mypy_errors = 3

        result = should_continue_type_loop(metadata)
        assert result is True

    def test_no_progress_exit_condition(self) -> None:
        """Verify loop exits when error_history[-1] == error_history[-2]."""
        metadata = StandardsEnforcerMetadata()
        metadata.error_history = [10, 10]

        result = should_continue_type_loop(metadata)
        assert result is False

    def test_no_progress_not_detected(self) -> None:
        """Verify loop continues when error history shows progress."""
        metadata = StandardsEnforcerMetadata()
        metadata.error_history = [10, 5]
        metadata.current_mypy_errors = 3

        result = should_continue_type_loop(metadata)
        assert result is True

    def test_zero_errors_exit_condition(self) -> None:
        """Verify loop exits when current_mypy_errors == 0."""
        metadata = StandardsEnforcerMetadata()
        metadata.current_mypy_errors = 0

        result = should_continue_type_loop(metadata)
        assert result is False

    def test_nonzero_errors_continue(self) -> None:
        """Verify loop continues when errors exist and other conditions not met."""
        metadata = StandardsEnforcerMetadata()
        metadata.current_mypy_errors = 5
        metadata.loop_iterations = 2
        metadata.error_history = [10, 5]

        result = should_continue_type_loop(metadata)
        assert result is True

    def test_exit_priority_max_loops(self) -> None:
        """Verify max loops exit takes priority over other conditions."""
        metadata = StandardsEnforcerMetadata()
        metadata.loop_iterations = MAX_LOOPS
        metadata.current_mypy_errors = 0
        metadata.error_history = [10, 5]

        result = should_continue_type_loop(metadata)
        assert result is False

    def test_exit_priority_no_progress(self) -> None:
        """Verify no progress exit works when conditions met."""
        metadata = StandardsEnforcerMetadata()
        metadata.loop_iterations = 3
        metadata.error_history = [5, 5]
        metadata.current_mypy_errors = 0

        result = should_continue_type_loop(metadata)
        assert result is False

    def test_exit_priority_zero_errors(self) -> None:
        """Verify zero errors exit works when conditions met."""
        metadata = StandardsEnforcerMetadata()
        metadata.loop_iterations = 3
        metadata.error_history = [10, 5]
        metadata.current_mypy_errors = 0

        result = should_continue_type_loop(metadata)
        assert result is False

    def test_continue_when_conditions_not_met(self) -> None:
        """Verify loop continues when none of the exit conditions are met."""
        metadata = StandardsEnforcerMetadata()
        metadata.loop_iterations = 2
        metadata.error_history = [10, 5]
        metadata.current_mypy_errors = 3

        result = should_continue_type_loop(metadata)
        assert result is True


class TestUpdateErrorHistory:
    """Test cases for update_error_history function (AC-04.2)."""

    def test_update_error_history_appends(self) -> None:
        """Verify update_error_history appends new error count."""
        metadata = StandardsEnforcerMetadata()
        update_error_history(metadata, 5)

        assert len(metadata.error_history) == 1
        assert metadata.error_history[0] == 5

    def test_update_error_history_bounds_to_5(self) -> None:
        """Verify error history keeps only last 5 entries."""
        metadata = StandardsEnforcerMetadata()

        for count in range(10):
            update_error_history(metadata, count)

        assert len(metadata.error_history) == 5
        assert metadata.error_history[0] == 5
        assert metadata.error_history[-1] == 9

    def test_update_error_history_single_entry(self) -> None:
        """Verify single entry is appended without truncation."""
        metadata = StandardsEnforcerMetadata()
        update_error_history(metadata, 7)

        assert len(metadata.error_history) == 1
        assert metadata.error_history[0] == 7

    def test_update_error_history_in_place_mutation(self) -> None:
        """Verify function mutates metadata in place (no return value)."""
        metadata = StandardsEnforcerMetadata()
        result = update_error_history(metadata, 5)

        assert result is None
        assert len(metadata.error_history) == 1


class TestIncrementLoopIterations:
    """Test cases for increment_loop_iterations function (AC-04.3)."""

    def test_increment_loop_iterations_increments(self) -> None:
        """Verify increment_loop_iterations increments counter."""
        metadata = StandardsEnforcerMetadata()
        assert metadata.loop_iterations == 0

        increment_loop_iterations(metadata)
        assert metadata.loop_iterations == 1

        increment_loop_iterations(metadata)
        assert metadata.loop_iterations == 2

    def test_increment_loop_iterations_from_nonzero(self) -> None:
        """Verify increment works from non-zero starting value."""
        metadata = StandardsEnforcerMetadata()
        metadata.loop_iterations = 3

        increment_loop_iterations(metadata)
        assert metadata.loop_iterations == 4

    def test_increment_loop_iterations_no_return_value(self) -> None:
        """Verify function has no return value (None implicitly)."""
        metadata = StandardsEnforcerMetadata()
        result = increment_loop_iterations(metadata)

        assert result is None


class TestIntegration:
    """Integration tests for convergence detection workflow."""

    def test_full_convergence_workflow(self) -> None:
        """Verify complete loop with decreasing errors and eventual convergence."""
        metadata = StandardsEnforcerMetadata()
        metadata.current_mypy_errors = 10

        # Simulate iterations with decreasing errors
        for i in range(3):
            update_error_history(metadata, 10 - i * 2)
            increment_loop_iterations(metadata)

            if not should_continue_type_loop(metadata):
                raise AssertionError(f"Unexpected exit at iteration {i}")

        # Now simulate no progress (same error count for 2 rounds)
        update_error_history(metadata, 4)
        update_error_history(metadata, 4)

        result = should_continue_type_loop(metadata)
        assert result is False

    def test_max_loops_workflow(self) -> None:
        """Verify loop exits when max iterations reached."""
        metadata = StandardsEnforcerMetadata()
        metadata.current_mypy_errors = 10

        for i in range(MAX_LOOPS):
            update_error_history(metadata, 10 - i)
            increment_loop_iterations(metadata)

            if i < MAX_LOOPS - 1:
                assert should_continue_type_loop(metadata) is True

        # After reaching max loops, should exit
        assert should_continue_type_loop(metadata) is False

    def test_early_exit_zero_errors(self) -> None:
        """Verify loop exits early when all errors resolved."""
        metadata = StandardsEnforcerMetadata()
        update_error_history(metadata, 10)
        increment_loop_iterations(metadata)

        # Simulate fixing all errors in next iteration
        update_error_history(metadata, 0)
        metadata.current_mypy_errors = 0
        increment_loop_iterations(metadata)

        result = should_continue_type_loop(metadata)
        assert result is False


class TestMAX_LOOPSConstant:
    """Test cases for MAX_LOOPS constant (AC-04.1)."""

    def test_max_loops_value(self) -> None:
        """Verify MAX_LOOPS constant is set to 5."""
        assert MAX_LOOPS == 5
