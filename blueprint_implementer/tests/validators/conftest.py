"""Test fixtures for blueprint parser and implementation log parser."""

from pathlib import Path

import pytest


@pytest.fixture
def st03_subtask_00_path() -> Path:
    """Path to ST-03 subtask_00 blueprint (AC-00.X pattern)."""
    return Path(
        "/var/www/html/.opencode/pipelines/tasks/validation-pipeline-conversion-plan/ST-03-loop-strategy-retry-queue/03-loop-strategy-retry-queue.subtask_00.retry_queue_core_data_structures.md"
    )


@pytest.fixture
def st05_subtask_00_path() -> Path:
    """Path to ST-05 subtask_00 blueprint (AC-XX.A/B/C pattern)."""
    return Path(
        "/var/www/html/.opencode/pipelines/tasks/validation-pipeline-conversion-plan/ST-05-test-fixture-fixer-conservative-mvp/05-test-fixture-fixer-conservative-mvp.subtask_00.foundation_data_structures.md"
    )


@pytest.fixture
def sample_implementation_log_path(tmp_path: Path) -> Path:
    """Path to sample IMPLEMENTATION-LOG for testing.

    Creates a temporary log file with realistic entries for ST-03 subtasks.
    """
    from opencode_pipelines.blueprint_implementer.tests.validators.fixtures_sample_log import (
        create_sample_implementation_log,
    )

    log_path = tmp_path / "SAMPLE-IMPLEMENTATION-LOG.md"
    create_sample_implementation_log(log_path)
    return log_path
