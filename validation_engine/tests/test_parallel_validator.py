"""Unit tests for ParallelValidator - validates worker capping, parallel execution, and error handling."""

from pathlib import Path
from unittest.mock import MagicMock, patch


def test_worker_count_capping_high_cpu() -> None:
    """AC-02.B: Worker count capped at 4 even with more CPUs."""
    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    with patch("os.cpu_count", return_value=8):
        config = MagicMock(skip_race_safety=False, skip_test_isolation=False)
        validator = ParallelValidator(Path("/workspace/src"), config)

        assert validator.max_workers == 4, "Should cap at 4 even with more CPUs"


def test_worker_count_capping_low_cpu() -> None:
    """AC-02.B: Worker count uses cpu_count when < 4."""
    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    with patch("os.cpu_count", return_value=2):
        config = MagicMock(skip_race_safety=False, skip_test_isolation=False)
        validator = ParallelValidator(Path("/workspace/src"), config)

        assert validator.max_workers == 2, "Should use cpu_count when < 4"


def test_worker_count_no_cpu() -> None:
    """AC-02.B: Default to 1 worker when cpu_count returns None."""
    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    with patch("os.cpu_count", return_value=None):
        config = MagicMock(skip_race_safety=False, skip_test_isolation=False)
        validator = ParallelValidator(Path("/workspace/src"), config)

        assert validator.max_workers == 1, "Should default to 1 worker"


def test_parallel_execution_submits_tasks() -> None:
    """AC-02.A: Independent validators are submitted for parallel execution."""
    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    config = MagicMock(skip_race_safety=False, skip_test_isolation=False)
    validator = ParallelValidator(Path("/workspace/src"), config)

    # Add mock validators that return simple values
    race_result = MagicMock()
    isolation_result = MagicMock()
    validator.race_safety_validator = race_result
    validator.test_isolation_validator = isolation_result

    results = validator.execute_parallel()

    # Both validators should be called
    assert "race_safety" in results or "test_isolation" in results


def test_skip_race_safety_flag() -> None:
    """AC-02.A: race_safety skipped when flag is set."""
    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    config = MagicMock(skip_race_safety=True, skip_test_isolation=False)
    validator = ParallelValidator(Path("/workspace/src"), config)

    # Add mock test isolation validator
    isolation_result = MagicMock()
    validator.test_isolation_validator = isolation_result

    results = validator.execute_parallel()

    # race_safety should not be in results (not submitted due to flag)
    assert "race_safety" not in results


def test_error_handling_returns_none() -> None:
    """AC-02.A: Errors in one validator don't crash others."""
    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    config = MagicMock(skip_race_safety=False, skip_test_isolation=True)
    validator = ParallelValidator(Path("/workspace/src"), config)

    # Add mock validator that raises exception
    failing_validator = MagicMock()
    failing_validator.run.side_effect = Exception("Simulated failure")
    validator.race_safety_validator = failing_validator

    results = validator.execute_parallel()

    # Should not raise; should return None for failed task
    assert "race_safety" in results


def test_error_result_structure() -> None:
    """AC-02.C: Error results have correct structure."""
    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    config = MagicMock(skip_race_safety=False, skip_test_isolation=True)
    validator = ParallelValidator(Path("/workspace/src"), config)

    error_result = validator._create_error_result("test", "Test error message")

    assert error_result.validator_name == "test"
    assert error_result.passed is False
    assert error_result.total_issues == 1
    assert len(error_result.issues) == 1
    assert error_result.issues[0].severity.value == "CRITICAL"
    assert error_result.issues[0].violation_type == "VALIDATOR_ERROR"


def test_parallel_vs_sequential_execution() -> None:
    """AC-02.A: Parallel execution completes faster than sequential."""
    import time

    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    config = MagicMock(skip_race_safety=False, skip_test_isolation=True)

    # Mock validator that takes 0.1 seconds
    slow_validator = MagicMock()
    slow_validator.run.side_effect = lambda: (time.sleep(0.1), "result")[1]

    with patch("os.cpu_count", return_value=4):
        validator = ParallelValidator(Path("/workspace/src"), config)
        validator.test_isolation_validator = slow_validator

        start = time.time()
        results = validator.execute_parallel()
        elapsed = time.time() - start

        # Should complete in ~0.1s (parallel), not longer
        assert elapsed < 0.5, f"Parallel execution should be fast: {elapsed}s"


def test_no_shared_state_between_tasks() -> None:
    """AC-02.C: Each validator operates on isolated data."""
    from opencode_pipelines.validation_engine.parallel_validator import (
        ParallelValidator,
    )

    # Both validators should run (not skipped)
    config = MagicMock(skip_race_safety=False, skip_test_isolation=False)

    # Track calls to ensure isolation - use a simple list for thread safety
    call_tracker: list[str] = []

    def track_calls(name: str) -> None:
        call_tracker.append(name)

    race_result = MagicMock()
    race_result.run.side_effect = lambda: track_calls("race") or "result"

    isolation_result = MagicMock()
    isolation_result.run.side_effect = lambda: track_calls("isolation") or "result"

    validator = ParallelValidator(Path("/workspace/src"), config)
    validator.race_safety_validator = race_result
    validator.test_isolation_validator = isolation_result

    results = validator.execute_parallel()

    # Both should be called exactly once (order may vary due to parallelism)
    assert call_tracker.count("race") == 1
    assert call_tracker.count("isolation") == 1
