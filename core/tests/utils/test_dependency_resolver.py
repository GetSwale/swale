"""Tests for dependency_resolver module (RetryQueue infrastructure)."""

from enum import Enum
from pathlib import Path
import pytest


class TestPriorityEnum:
    """AC-00.A: Test Priority enum values."""

    def test_priority_has_high_value(self) -> None:
        """AC-00.A: HIGH priority exists with string value 'high'."""
        from opencode_pipelines.core.utils.dependency_resolver import Priority

        assert Priority.HIGH.value == "high"

    def test_priority_has_medium_value(self) -> None:
        """AC-00.A: MEDIUM priority exists with string value 'medium'."""
        from opencode_pipelines.core.utils.dependency_resolver import Priority

        assert Priority.MEDIUM.value == "medium"

    def test_priority_has_low_value(self) -> None:
        """AC-00.A: LOW priority exists with string value 'low'."""
        from opencode_pipelines.core.utils.dependency_resolver import Priority

        assert Priority.LOW.value == "low"


class TestFileEntryDataclass:
    """AC-00.B: Test FileEntry dataclass."""

    def test_fileentry_has_required_fields(self) -> None:
        """AC-00.B: FileEntry has path, priority, retry_count fields."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            FileEntry,
            Priority,
        )

        entry = FileEntry(path=Path("test.py"), priority=Priority.HIGH)

        assert entry.path == Path("test.py")
        assert entry.priority == Priority.HIGH
        assert entry.retry_count == 0

    def test_fileentry_with_retry_count_returns_new_instance(self) -> None:
        """AC-00.B: with_retry_count() returns new instance (immutability)."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            FileEntry,
            Priority,
        )

        entry = FileEntry(path=Path("test.py"), priority=Priority.HIGH, retry_count=1)
        new_entry = entry.with_retry_count(2)

        assert new_entry.retry_count == 2
        assert new_entry is not entry


class TestFixResultDataclass:
    """AC-00.C: Test FixResult dataclass."""

    def test_fixresult_success_required(self) -> None:
        """AC-00.C: success field is required."""
        from opencode_pipelines.core.utils.dependency_resolver import FixResult

        result = FixResult(success=True)

        assert result.success is True

    def test_fixresult_has_default_values(self) -> None:
        """AC-00.C: All optional fields have correct defaults."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            FixResult,
            Path,
        )

        result = FixResult(success=True)

        assert result.requires_nested_fix is False
        assert result.dependency_file is None
        assert result.rollback_needed is False
        assert result.error_count == 0


class TestRetryQueueClass:
    """AC-00.D: Test RetryQueue class."""

    def test_retryqueue_add_and_debatch(self) -> None:
        """AC-00.D: Basic add/debatch workflow works."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            Priority,
            RetryQueue,
        )

        queue = RetryQueue()
        file_a = Path("src/a.py")

        queue.add(file_a, Priority.HIGH)
        batch = queue.debatch()

        assert len(batch) == 1
        assert file_a in batch

    def test_retryqueue_max_retries_exceeded(self) -> None:
        """AC-00.D: Files exceeding max retries are skipped."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            Priority,
            RetryQueue,
        )

        queue = RetryQueue(max_retries=2)
        file_path = Path("src/test.py")

        # Add with retry_count=2 (already at limit)
        queue.add(file_path, Priority.HIGH, retry_count=2)

        batch = queue.debatch()

        assert len(batch) == 0

    def test_retryqueue_no_duplicate_entries(self) -> None:
        """AC-00.D: Same file isn't added twice."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            Priority,
            RetryQueue,
        )

        queue = RetryQueue()
        file_path = Path("src/test.py")

        queue.add(file_path, Priority.HIGH)
        queue.add(file_path, Priority.MEDIUM, retry_count=1)

        assert len(queue.queue) == 1
        assert queue.queue[0].retry_count == 1

    def test_retryqueue_empty(self) -> None:
        """AC-00.D: empty() returns True when queue is exhausted."""
        from opencode_pipelines.core.utils.dependency_resolver import RetryQueue

        queue = RetryQueue()

        assert queue.empty() is True

    def test_retryqueue_remaining_count(self) -> None:
        """AC-00.D: remaining_count() returns correct count."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            Priority,
            RetryQueue,
        )

        queue = RetryQueue()
        file_a = Path("src/a.py")
        file_b = Path("src/b.py")

        queue.add(file_a, Priority.HIGH)
        queue.add(file_b, Priority.LOW)

        assert queue.remaining_count() == 2

    def test_retryqueue_mark_processed(self) -> None:
        """AC-00.D: mark_processed() prevents re-processing."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            Priority,
            RetryQueue,
        )

        queue = RetryQueue()
        file_path = Path("src/test.py")

        queue.add(file_path, Priority.HIGH)
        queue.mark_processed(file_path)

        batch = queue.debatch()

        assert len(batch) == 0


class TestSingletonPattern:
    """AC-00.E: Test singleton pattern functions."""

    def test_get_retry_queue_creates_instance(self) -> None:
        """AC-00.E: get_retry_queue() creates instance if none exists."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            get_retry_queue,
            reset_retry_queue,
        )

        reset_retry_queue()

        queue = get_retry_queue()

        assert queue is not None

    def test_get_retry_queue_returns_same_instance(self) -> None:
        """AC-00.E: get_retry_queue() returns same instance on subsequent calls."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            get_retry_queue,
            reset_retry_queue,
        )

        reset_retry_queue()

        queue1 = get_retry_queue()
        queue2 = get_retry_queue()

        assert queue1 is queue2

    def test_reset_retry_queue_clears_instance(self) -> None:
        """AC-00.E: reset_retry_queue() clears singleton instance."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            get_retry_queue,
            reset_retry_queue,
        )

        reset_retry_queue()
        queue1 = get_retry_queue()

        reset_retry_queue()
        queue2 = get_retry_queue()

        assert queue1 is not queue2