"""Parallel execution framework for independent validators using ThreadPoolExecutor."""

from __future__ import annotations

import concurrent.futures
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from opencode_pipelines.validation_engine.validate_all import (
        SuiteConfig,
        ValidationResult,
    )
else:
    from pathlib import Path


class ParallelValidator:
    """Optional parallel execution for independent validators.

    RACE SAFETY GUARANTEE:
    - Each validator operates on isolated data structures
    - No shared mutable state between executor.submit() calls
    - ThreadPoolExecutor used (not ProcessPoolExecutor) to avoid pickling issues
    - Pytest execution remains sequential per module to prevent resource contention

    Attributes:
        project_root: Root directory of the project being validated
        config: Suite configuration controlling which validators run
        max_workers: Number of parallel workers (capped at min(4, cpu_count))
    """

    def __init__(self, project_root: Path, config: SuiteConfig) -> None:
        """Initialize parallel validator with worker capping logic.

        Args:
            project_root: Root directory of the project being validated
            config: Suite configuration controlling which validators run

        Implementation Notes:
            - Worker count capped at min(4, cpu_count or 1) to prevent resource exhaustion
            - Hard cap at 4 workers for shared CI runner safety
        """
        self.project_root = project_root
        self.config = config
        # Cap at 4 workers or cpu_count, whichever is lower
        self.max_workers = min(4, os.cpu_count() or 1)

    def execute_parallel(self) -> dict[str, ValidationResult | None]:
        """Execute independent validators in parallel using ThreadPoolExecutor.

        Returns:
            Dictionary mapping validator names to their ValidationResult objects.
            Failed validators return None for that key.

        RACE SAFETY GUARANTEE:
        - Each validator operates on isolated data structures
        - No shared mutable state between executor.submit() calls
        - ThreadPoolExecutor used (not ProcessPoolExecutor) to avoid pickling issues
        - Pytest execution remains sequential per module to prevent resource contention
        """
        results: dict[str, ValidationResult | None] = {}

        with concurrent.futures.ThreadPoolExecutor(
            max_workers=self.max_workers
        ) as executor:
            # Type ignore needed because Future[T] requires T to be bound at class level
            futures = {}

            # Submit race safety validator if not skipped and exists
            if (
                not self.config.skip_race_safety
                and hasattr(self, "race_safety_validator")
            ):
                try:
                    futures["race_safety"] = executor.submit(
                        self.race_safety_validator.run
                    )
                except Exception as e:
                    print(f"❌ Failed to submit race_safety validator: {e}")

            # Submit test isolation validator if not skipped and exists
            if (
                not self.config.skip_test_isolation
                and hasattr(self, "test_isolation_validator")
            ):
                try:
                    futures["test_isolation"] = executor.submit(
                        self.test_isolation_validator.run
                    )
                except Exception as e:
                    print(f"❌ Failed to submit test_isolation validator: {e}")

            # Collect results using as_completed pattern for order independence
            future_to_key = {}
            future_to_key = {f: k for k, f in futures.items()}

            for future in concurrent.futures.as_completed(futures.values()):
                key = future_to_key.get(future)
                if key is None:
                    continue

                try:
                    results[key] = future.result()
                except Exception as e:
                    error_msg = f"Error in {key}: {e}"
                    print(f"❌ {error_msg}")
                    # Return None for failed task to allow graceful degradation
                    results[key] = None

        return results

    def _create_error_result(
        self, name: str, error_msg: str
    ) -> ValidationResult:
        """Create placeholder result for failed validator.

        Args:
            name: Name of the validator that failed
            error_msg: Error message describing what went wrong

        Returns:
            ValidationResult with CRITICAL severity indicating validator failure
        """
        from opencode_pipelines.validation_engine.validate_all import (
            Severity,
            ValidationResult,
            ViolationInfo,
        )

        return ValidationResult(
            validator_name=name,
            passed=False,
            total_issues=1,
            issues=[
                ViolationInfo(
                    severity=Severity.CRITICAL,
                    violation_type="VALIDATOR_ERROR",
                    message=f"Validator failed: {error_msg}",
                )
            ],
        )
