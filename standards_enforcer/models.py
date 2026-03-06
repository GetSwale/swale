"""Standards Enforcer domain models."""

from dataclasses import dataclass, field

from opencode_pipelines.core.models.models import (
    PipelineMetadata,
)


@dataclass(frozen=False)
class StandardsEnforcerMetadata(PipelineMetadata):
    """Domain model for standards enforcer pipeline state.

    Extends PipelineMetadata with fields for tracking baseline metrics,
    current error counts, convergence detection, and fix statistics.
    """

    # Baseline metrics (captured once at start)
    baseline_mypy_errors: int = 0
    baseline_ruff_violations: int = 0

    # Current state (updated each iteration)
    current_mypy_errors: int = 0
    current_ruff_violations: int = 0

    # Convergence tracking for loop detection
    error_history: list[int] = field(default_factory=list)
    loop_iterations: int = 0
    max_retry_count_per_file: int = 3

    # Fix statistics
    mechanical_fixes_applied: int = 0
    fixes_with_rollback: int = 0
    typed_dicts_generated: int = 0
    unsolvable_issues_logged: int = 0

    # Test results
    pytest_collected: int = 0
    pytest_passed: int = 0
    pytest_failed: int = 0
    test_regressions_fixed: int = 0

    # Artifact paths (for resume capability)
    checkpoint_path: str | None = None
    backup_manifest_path: str | None = None
    unsolvable_issues_path: str = "UNSOLVABLE_ISSUES.md"

    def has_unresolved_type_errors(self) -> bool:
        """Check if there are still type errors to fix."""
        return self.current_mypy_errors > 0

    def error_count_decreasing(self) -> bool:
        """Check if errors are decreasing (convergence detection).

        Returns True if the last two rounds have different counts,
        indicating progress is being made. Returns False when converged.
        """
        if len(self.error_history) < 2:
            return True
        # If last two rounds have same count, we've converged
        return self.error_history[-1] != self.error_history[-2]

    def to_dict(self) -> dict[str, object]:
        """Serialize for checkpoint persistence."""
        return {
            "baseline_mypy_errors": self.baseline_mypy_errors,
            "baseline_ruff_violations": self.baseline_ruff_violations,
            "current_mypy_errors": self.current_mypy_errors,
            "current_ruff_violations": self.current_ruff_violations,
            "error_history": self.error_history,
            "loop_iterations": self.loop_iterations,
            "mechanical_fixes_applied": self.mechanical_fixes_applied,
            "fixes_with_rollback": self.fixes_with_rollback,
            "typed_dicts_generated": self.typed_dicts_generated,
            "unsolvable_issues_logged": self.unsolvable_issues_logged,
            "pytest_collected": self.pytest_collected,
            "pytest_passed": self.pytest_passed,
            "pytest_failed": self.pytest_failed,
            "test_regressions_fixed": self.test_regressions_fixed,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "StandardsEnforcerMetadata":
        """Deserialize from checkpoint."""

        def safe_int(val: object) -> int:
            if val is None:
                return 0
            if isinstance(val, int):
                return val
            return int(str(val))

        def safe_list_int(val: object) -> list[int]:
            if val is None:
                return []
            if isinstance(val, list):
                return [int(v) for v in val]
            return []

        return cls(
            baseline_mypy_errors=safe_int(data.get("baseline_mypy_errors")),
            baseline_ruff_violations=safe_int(data.get("baseline_ruff_violations")),
            current_mypy_errors=safe_int(data.get("current_mypy_errors")),
            current_ruff_violations=safe_int(data.get("current_ruff_violations")),
            error_history=safe_list_int(data.get("error_history")),
            loop_iterations=safe_int(data.get("loop_iterations")),
            mechanical_fixes_applied=safe_int(data.get("mechanical_fixes_applied")),
            fixes_with_rollback=safe_int(data.get("fixes_with_rollback")),
            typed_dicts_generated=safe_int(data.get("typed_dicts_generated")),
            unsolvable_issues_logged=safe_int(data.get("unsolvable_issues_logged")),
            pytest_collected=safe_int(data.get("pytest_collected")),
            pytest_passed=safe_int(data.get("pytest_passed")),
            pytest_failed=safe_int(data.get("pytest_failed")),
            test_regressions_fixed=safe_int(data.get("test_regressions_fixed")),
        )
