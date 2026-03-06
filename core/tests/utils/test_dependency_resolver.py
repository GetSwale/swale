"""Tests for RetryQueue with priority queue logic."""

from pathlib import Path

import pytest

from opencode_pipelines.core.utils.dependency_resolver import (
    BATCH_SIZE,
    MAX_RETRY_COUNT,
    Priority,
    QueueEntry,
    RetryQueue,
)


class TestPriority:
    """Tests for Priority enum."""

    def test_priority_values(self) -> None:
        """AC-00.2: Verify priority levels have correct values."""
        assert Priority.HIGH.value == 1
        assert Priority.MEDIUM.value == 2
        assert Priority.LOW.value == 3

    def test_priority_comparison(self) -> None:
        """AC-00.2: Verify priority comparison operators work correctly."""
        assert Priority.HIGH < Priority.MEDIUM
        assert Priority.MEDIUM < Priority.LOW
        assert Priority.HIGH < Priority.LOW
        assert Priority.HIGH <= Priority.HIGH

    def test_priority_sorting(self) -> None:
        """AC-00.2: Verify priorities can be sorted."""
        priorities = [Priority.LOW, Priority.HIGH, Priority.MEDIUM]
        sorted_priorities = sorted(priorities)
        assert sorted_priorities == [Priority.HIGH, Priority.MEDIUM, Priority.LOW]


class TestQueueEntry:
    """Tests for QueueEntry dataclass."""

    def test_queue_entry_creation(self) -> None:
        """AC-00.2: Verify QueueEntry can be instantiated with defaults."""
        entry = QueueEntry(
            file_path=Path("/test.py"),
            priority=Priority.HIGH,
        )
        assert entry.file_path == Path("/test.py")
        assert entry.priority == Priority.HIGH
        assert entry.retry_count == 0
        assert entry.max_retries == 3

    def test_queue_entry_with_retry(self) -> None:
        """AC-00.2: Verify QueueEntry accepts custom retry count."""
        entry = QueueEntry(
            file_path=Path("/test.py"),
            priority=Priority.MEDIUM,
            retry_count=1,
            max_retries=5,
        )
        assert entry.retry_count == 1
        assert entry.max_retries == 5


class TestRetryQueue:
    """Tests for RetryQueue class."""

    def test_retry_queue_initialization(self) -> None:
        """AC-00.2: Verify RetryQueue starts empty."""
        queue = RetryQueue()
        assert queue.empty() is True

    def test_add_high_priority(self) -> None:
        """AC-00.2: Verify add method accepts HIGH priority files."""
        queue = RetryQueue()
        queue.add(Path("/high.py"), Priority.HIGH)
        assert queue.empty() is False

    def test_add_medium_priority(self) -> None:
        """AC-00.2: Verify add method accepts MEDIUM priority files."""
        queue = RetryQueue()
        queue.add(Path("/medium.py"), Priority.MEDIUM)
        assert queue.empty() is False

    def test_add_low_priority(self) -> None:
        """AC-00.2: Verify add method accepts LOW priority files."""
        queue = RetryQueue()
        queue.add(Path("/low.py"), Priority.LOW)
        assert queue.empty() is False

    def test_add_string_path(self) -> None:
        """AC-00.2: Verify add method accepts string paths."""
        queue = RetryQueue()
        queue.add("/test.py", Priority.HIGH)
        entries = [e.file_path for e in queue._queue]
        assert Path("/test.py") in entries

    def test_add_updates_existing_entry(self) -> None:
        """AC-00.2: Verify add updates existing entry with lower priority."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.LOW)
        queue.add(Path("/test.py"), Priority.HIGH)

        assert len(queue._queue) == 1
        assert queue._queue[0].priority == Priority.HIGH

    def test_add_preserves_highest_priority(self) -> None:
        """AC-00.2: Verify add keeps highest priority for existing entry."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH)
        queue.add(Path("/test.py"), Priority.MEDIUM)

        assert len(queue._queue) == 1
        assert queue._queue[0].priority == Priority.HIGH

    def test_add_updates_retry_count(self) -> None:
        """AC-00.2: Verify add updates retry count for existing entry."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH, retry_count=1)
        queue.add(Path("/test.py"), Priority.MEDIUM, retry_count=2)

        assert len(queue._queue) == 1
        assert queue._queue[0].retry_count == 2

    def test_debatch_returns_batch(self) -> None:
        """AC-00.2: Verify debatch returns list of file paths."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH)
        batch = queue.debatch()

        assert isinstance(batch, list)
        assert Path("/test.py") in batch

    def test_debatch_respects_batch_size(self) -> None:
        """AC-00.2: Verify debatch respects BATCH_SIZE limit."""
        queue = RetryQueue()
        for i in range(10):
            queue.add(Path(f"/file{i}.py"), Priority.LOW)

        batch = queue.debatch()
        assert len(batch) == BATCH_SIZE

    def test_debatch_priority_ordering(self) -> None:
        """AC-00.2: Verify debatch returns files in priority order."""
        queue = RetryQueue()
        queue.add(Path("/low.py"), Priority.LOW)
        queue.add(Path("/high.py"), Priority.HIGH)
        queue.add(Path("/medium.py"), Priority.MEDIUM)

        batch = queue.debatch()
        assert batch[0] == Path("/high.py")
        assert batch[1] == Path("/medium.py")
        assert batch[2] == Path("/low.py")

    def test_debatch_respects_retry_limit(self) -> None:
        """AC-00.2: Verify debatch excludes files exceeding retry limit."""
        queue = RetryQueue()
        queue.add(Path("/retry.py"), Priority.HIGH, retry_count=MAX_RETRY_COUNT)
        queue.add(Path("/normal.py"), Priority.HIGH)

        batch = queue.debatch()
        assert Path("/retry.py") not in batch
        assert Path("/normal.py") in batch

    def test_debatch_removes_processed(self) -> None:
        """AC-00.2: Verify debatch removes processed files from queue."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH)

        queue.debatch()
        assert queue.empty() is True

    def test_empty_returns_true_when_exhausted(self) -> None:
        """AC-00.2: Verify empty returns True when queue exhausted."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH)
        queue.debatch()

        assert queue.empty() is True

    def test_empty_returns_false_when_has_items(self) -> None:
        """AC-00.2: Verify empty returns False when queue has items."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH)

        assert queue.empty() is False

    def test_mark_as_processed_success(self) -> None:
        """AC-00.2: Verify mark_as_processed does not increment on success."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH, retry_count=1)

        queue.mark_as_processed(Path("/test.py"), success=True)

        assert queue._queue[0].retry_count == 1

    def test_mark_as_processed_failure(self) -> None:
        """AC-00.2: Verify mark_as_processed increments on failure."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH, retry_count=1)

        queue.mark_as_processed(Path("/test.py"), success=False)

        assert queue._queue[0].retry_count == 2

    def test_mark_as_processed_string_path(self) -> None:
        """AC-00.2: Verify mark_as_processed accepts string paths."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH, retry_count=1)

        queue.mark_as_processed("/test.py", success=False)

        assert queue._queue[0].retry_count == 2

    def test_get_entries_exceeding_retries(self) -> None:
        """AC-00.2: Verify get_entries_exceeding_retries returns exceeded entries."""
        queue = RetryQueue()
        queue.add(Path("/exceeded.py"), Priority.HIGH, retry_count=MAX_RETRY_COUNT)
        queue.add(Path("/normal.py"), Priority.HIGH, retry_count=1)

        exceeded = queue.get_entries_exceeding_retries()

        assert len(exceeded) == 1
        assert exceeded[0].file_path == Path("/exceeded.py")

    def test_get_entries_exceeding_retries_empty(self) -> None:
        """AC-00.2: Verify get_entries_exceeding_retries returns empty list when none."""
        queue = RetryQueue()
        queue.add(Path("/test.py"), Priority.HIGH, retry_count=1)

        exceeded = queue.get_entries_exceeding_retries()

        assert len(exceeded) == 0

    def test_constants_defined(self) -> None:
        """AC-00.2: Verify BATCH_SIZE and MAX_RETRY_COUNT constants are defined."""
        assert isinstance(BATCH_SIZE, int)
        assert isinstance(MAX_RETRY_COUNT, int)
        assert BATCH_SIZE == 5
        assert MAX_RETRY_COUNT == 3

    def test_debatch_multiple_batches(self) -> None:
        """AC-00.2: Verify multiple debatch calls work correctly."""
        queue = RetryQueue()
        for i in range(10):
            queue.add(Path(f"/file{i}.py"), Priority.LOW)

        batch1 = queue.debatch()
        batch2 = queue.debatch()

        assert len(batch1) == BATCH_SIZE
        assert len(batch2) == 5  # Remaining items
        assert queue.empty() is True