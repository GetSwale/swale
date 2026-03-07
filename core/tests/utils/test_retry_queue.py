"""Tests for RetryQueue queue management logic."""

from pathlib import Path


class TestRetryQueue:
    """AC-01.1 & AC-01.3: RetryQueue Class with Queue Operations and Priority Ordering."""

    def test_add_and_debatch(self) -> None:
        """Test basic add/debatch workflow."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue()
        file_a = Path("src/a.py")
        file_b = Path("src/b.py")

        queue.add(file_a, Priority.HIGH)
        queue.add(file_b, Priority.LOW)

        batch = queue.debatch()

        assert len(batch) == 2
        assert batch[0] == file_a  # HIGH priority first

    def test_max_retries_exceeded(self) -> None:
        """Test that files exceeding max retries are skipped."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue(max_retries=2)
        file_path = Path("src/test.py")

        # Add with retry_count=2 (already at limit)
        queue.add(file_path, Priority.HIGH, retry_count=2)

        batch = queue.debatch()

        assert len(batch) == 0  # Skipped due to max retries

    def test_no_duplicate_entries(self) -> None:
        """Test that same file isn't added twice."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue()
        file_path = Path("src/test.py")

        queue.add(file_path, Priority.HIGH)
        queue.add(file_path, Priority.MEDIUM, retry_count=1)

        # Should have only one entry with updated retry_count (0 + 1 from second add = 2, but spec says just increment once)
        assert len(queue.queue) == 1
        assert queue.queue[0].retry_count == 2


class TestSingletonPattern:
    """AC-01.2: Singleton Pattern with get_retry_queue and reset_retry_queue."""

    def test_get_retry_queue_returns_same_instance(self) -> None:
        """get_retry_queue() should return same instance across calls."""
        from opencode_pipelines.core.utils.retry_queue import (
            get_retry_queue,
            reset_retry_queue,
        )

        # Reset first to ensure clean state
        reset_retry_queue()

        queue1 = get_retry_queue()
        queue2 = get_retry_queue()

        assert queue1 is queue2  # Same instance

    def test_reset_retry_queue_clears_instance(self) -> None:
        """reset_retry_queue() should clear singleton instance."""
        from opencode_pipelines.core.utils.retry_queue import (
            get_retry_queue,
            reset_retry_queue,
        )

        reset_retry_queue()
        queue1 = get_retry_queue()

        reset_retry_queue()
        queue2 = get_retry_queue()

        assert queue1 is not queue2  # Different instances after reset


class TestRetryQueueEdgeCases:
    """Additional edge case tests for RetryQueue."""

    def test_empty_queue_debatch(self) -> None:
        """Test debatch on empty queue returns empty list."""
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue()
        batch = queue.debatch()
        assert len(batch) == 0

    def test_empty_method(self) -> None:
        """Test empty() method returns True for empty queue."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue()
        assert queue.empty() is True

        queue.add(Path("test.py"), Priority.HIGH)
        assert queue.empty() is False

    def test_remaining_count_method(self) -> None:
        """Test remaining_count() returns correct count."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue()
        assert queue.remaining_count() == 0

        file_a = Path("a.py")
        file_b = Path("b.py")
        queue.add(file_a, Priority.HIGH)
        queue.add(file_b, Priority.LOW)
        assert queue.remaining_count() == 2

    def test_mark_processed(self) -> None:
        """Test mark_processed prevents re-processing."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue()
        file_path = Path("test.py")

        queue.add(file_path, Priority.HIGH)
        queue.mark_processed(file_path)

        # Should be skipped in debatch since already processed
        batch = queue.debatch()
        assert len(batch) == 0

    def test_priority_ordering_three_levels(self) -> None:
        """Test that all three priority levels are ordered correctly."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue()
        low_file = Path("low.py")
        medium_file = Path("medium.py")
        high_file = Path("high.py")

        # Add in reverse priority order
        queue.add(low_file, Priority.LOW)
        queue.add(medium_file, Priority.MEDIUM)
        queue.add(high_file, Priority.HIGH)

        batch = queue.debatch()

        assert len(batch) == 3
        assert batch[0] == high_file  # HIGH first
        assert batch[1] == medium_file  # MEDIUM second
        assert batch[2] == low_file  # LOW last

    def test_retry_count_increment_on_duplicate(self) -> None:
        """Test that retry_count increments correctly on duplicate add."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue()
        file_path = Path("test.py")

        # First add with default retry_count=0
        queue.add(file_path, Priority.HIGH)
        assert queue.queue[0].retry_count == 0

        # Second add should update to retry_count=1 (not create duplicate)
        queue.add(file_path, Priority.MEDIUM)
        assert len(queue.queue) == 1
        assert queue.queue[0].retry_count == 1

    def test_batch_size_limit(self) -> None:
        """Test that batch_size limits the number of files returned."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue(batch_size=2)
        file_a = Path("a.py")
        file_b = Path("b.py")
        file_c = Path("c.py")

        queue.add(file_a, Priority.HIGH)
        queue.add(file_b, Priority.MEDIUM)
        queue.add(file_c, Priority.LOW)

        batch = queue.debatch()

        assert len(batch) == 2  # Limited by batch_size
        assert batch[0] == file_a
        assert batch[1] == file_b

    def test_debatch_continues_after_skipping_exhausted_file(self) -> None:
        """Test that debatch continues processing after skipping exhausted files."""
        from opencode_pipelines.core.models import Priority
        from opencode_pipelines.core.utils.retry_queue import RetryQueue

        queue = RetryQueue(max_retries=2)
        exhausted_file = Path("exhausted.py")
        valid_file = Path("valid.py")

        # Add exhausted file first (retry_count at limit)
        queue.add(exhausted_file, Priority.HIGH, retry_count=2)
        # Add valid file second
        queue.add(valid_file, Priority.LOW, retry_count=0)

        batch = queue.debatch()

        assert len(batch) == 1
        assert batch[0] == valid_file  # Only valid file returned
