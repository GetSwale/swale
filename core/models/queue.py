# File Processing Queue Models

"""Domain layer: Data models for file processing queue and dependency resolution."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
from functools import total_ordering
from pathlib import Path

# Priority ordering constant (module-level for reuse across comparisons)
_PRIORITY_ORDER: dict[str, int] = {"high": 0, "medium": 1, "low": 2}

# Constants for retry queue behavior
BATCH_SIZE: int = 5
MAX_RETRY_COUNT: int = 3


@total_ordering
class Priority(Enum):
    """File processing priority levels.

    HIGH priority files are processed first (lowest comparison value),
    followed by MEDIUM, then LOW. This ordering ensures critical files
    are handled before dependencies discovered during fix attempts.
    """

    HIGH = "high"  # Initial files discovered in baseline
    MEDIUM = "medium"  # Dependencies discovered during fix attempts
    LOW = "low"  # Dependent modules (files that import modified code)

    def __lt__(self, other: object) -> bool:
        """Compare priority for sorting.

        Args:
            other: Another Priority instance to compare against.

        Returns:
            True if self has higher priority (lower numeric value) than other.
        """
        if not isinstance(other, Priority):
            return NotImplemented
        return _PRIORITY_ORDER[self.value] < _PRIORITY_ORDER[other.value]

    def __eq__(self, other: object) -> bool:
        """Check equality between two Priority instances.

        Args:
            other: Another object to compare against.

        Returns:
            True if both are Priority instances with the same value.
        """
        if not isinstance(other, Priority):
            return NotImplemented
        return self.value == other.value


class ReviewStatus(str, Enum):
    """Review status enumeration for plan approval states."""

    DRAFT = "DRAFT"
    REVIEW_COMPLETE = "REVIEW_COMPLETE"


@dataclass(frozen=False)
class FileEntry:
    """Single file entry in retry queue.

    Implements immutability pattern via with_retry_count() method that returns
    a new instance rather than modifying the original, enabling safe concurrent
    updates to retry state.

    Attributes:
        path: Path to the file being tracked
        priority: Processing priority level (HIGH/MEDIUM/LOW)
        retry_count: Number of times this file has been retried (default 0)
    """

    path: Path
    priority: Priority
    retry_count: int = 0

    def with_retry_count(self, count: int) -> FileEntry:
        """Return new entry with updated retry count.

        Implements immutability pattern by returning a new instance rather than
        modifying the original. This enables safe concurrent updates to retry state.

        Args:
            count: New retry count value.

        Returns:
            New FileEntry instance with updated retry_count.
        """
        return FileEntry(path=self.path, priority=self.priority, retry_count=count)


@dataclass(frozen=False)
class FixResult:
    """Result of applying fixes to a file.

    Captures the outcome of fix attempts and enables discovery of nested dependencies
    that require separate processing through the retry queue system.

    Attributes:
        success: Whether the fix was applied successfully
        requires_nested_fix: True if fixing this file discovered other files needing fixes
        dependency_file: Path to a newly discovered dependency requiring separate handling
        rollback_needed: True if changes should be rolled back due to errors
        error_count: Number of errors encountered during fix attempt
    """

    success: bool
    requires_nested_fix: bool = False
    dependency_file: Path | None = None
    rollback_needed: bool = False
    error_count: int = 0


@dataclass(frozen=False)
class DependencyResolverResult:
    """Result of processing a file with dependency discovery.

    Complete result object containing all information about files processed and
    dependencies discovered during a single resolution operation. All fields are
    required - this represents a complete atomic operation result.

    Attributes:
        files_processed: List of paths for files that were successfully processed
        dependencies_discovered: List of paths for newly discovered dependencies
        errors_resolved: Total count of errors fixed during processing
    """

    files_processed: list[Path]
    dependencies_discovered: list[Path]
    errors_resolved: int


__all__ = [
    "BATCH_SIZE",
    "DependencyResolverResult",
    "FileEntry",
    "FixResult",
    "MAX_RETRY_COUNT",
    "Priority",
    "ReviewStatus",
    "RetryQueue",
]


class RetryQueue:
    """
    Manages file processing with dependency-aware retry logic.

    Key features:
    - Maximum 3 retries per file prevents infinite loops
    - Priority-based ordering (HIGH → MEDIUM → LOW)
    - Prevents duplicate entries for same file
    - Debatches files for parallel processing with BATCH_SIZE limit

    Attributes:
        max_retries: Maximum retry attempts per file (default: 3)
        batch_size: Maximum files per batch (default: 5)
    """

    def __init__(self, max_retries: int = 3, batch_size: int = 5) -> None:
        self._queue: deque[FileEntry] = deque()
        self.max_retries = max_retries
        self.batch_size = batch_size
        self._processed_files: set[Path] = set()

    @property
    def queue(self) -> list[FileEntry]:
        """Expose queue for tests."""
        return list(self._queue)

    def add(
        self, file_path: Path | str, priority: Priority, retry_count: int = 0
    ) -> None:
        """
        Add or update a file in the queue.

        Args:
            file_path: Path to the file to process.
            priority: Priority level for processing.
            retry_count: Current retry count (default 0).
        """
        if isinstance(file_path, str):
            file_path = Path(file_path)

        entry = FileEntry(path=file_path, priority=priority, retry_count=retry_count)

        # If file already in queue, update with minimum priority and use passed retry_count + 1
        for i, existing in enumerate(self._queue):
            if existing.path == file_path:
                new_priority = min(existing.priority, priority)
                # Use passed retry_count and add 1 for the duplicate
                self._queue[i] = FileEntry(
                    path=file_path, priority=new_priority, retry_count=retry_count + 1
                )
                return

        # Insert in priority order
        self._queue.append(entry)
        self._queue = deque(
            sorted(self._queue, key=lambda e: (_PRIORITY_ORDER[e.priority.value], e.retry_count))
        )

    def remaining_count(self) -> int:
        """Return number of entries in the queue."""
        return len(self._queue)

    def mark_processed(self, file_path: Path | str) -> None:
        """Mark a file as processed (remove from queue)."""
        if isinstance(file_path, str):
            file_path = Path(file_path)
        self._processed_files.add(file_path)
        self._queue = deque(e for e in self._queue if e.path != file_path)

    def empty(self) -> bool:
        """Check if queue is exhausted."""
        return len(self._queue) == 0

    def debatch(self) -> list[Path]:
        """
        Return next batch up to batch_size for parallel processing.

        Returns:
            List of file paths sorted by priority and retry count.

        Skips files that exceeded max retries.
        """
        batch: list[Path] = []
        remaining: list[FileEntry] = []

        for entry in self._queue:
            if entry.retry_count < self.max_retries:
                if len(batch) < self.batch_size:
                    batch.append(entry.path)
                else:
                    remaining.append(entry)
            else:
                remaining.append(entry)

        self._queue = deque(remaining)
        return batch


# Singleton instance for pipeline-wide access
_retry_queue_instance: RetryQueue | None = None


def get_retry_queue() -> RetryQueue:
    """Get or create singleton RetryQueue instance."""
    global _retry_queue_instance

    if _retry_queue_instance is None:
        _retry_queue_instance = RetryQueue(max_retries=3, batch_size=5)

    return _retry_queue_instance


def reset_retry_queue() -> None:
    """Reset singleton instance (useful for testing)."""
    global _retry_queue_instance
    _retry_queue_instance = None
