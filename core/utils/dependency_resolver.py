"""Dependency resolution with retry logic."""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Priority(Enum):
    """Priority levels for file processing."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    def __lt__(self, other: object) -> bool:
        """Compare priority for sorting."""
        if not isinstance(other, Priority):
            return NotImplemented
        order = {"high": 0, "medium": 1, "low": 2}
        return order[self.value] < order[other.value]

    def __le__(self, other: object) -> bool:
        """Compare priority for sorting."""
        if not isinstance(other, Priority):
            return NotImplemented
        order = {"high": 0, "medium": 1, "low": 2}
        return order[self.value] <= order[other.value]

    def __gt__(self, other: object) -> bool:
        """Compare priority for sorting."""
        if not isinstance(other, Priority):
            return NotImplemented
        order = {"high": 0, "medium": 1, "low": 2}
        return order[self.value] > order[other.value]

    def __ge__(self, other: object) -> bool:
        """Compare priority for sorting."""
        if not isinstance(other, Priority):
            return NotImplemented
        order = {"high": 0, "medium": 1, "low": 2}
        return order[self.value] >= order[other.value]


@dataclass(frozen=True)
class FileEntry:
    """Single entry in the retry queue."""

    path: Path
    priority: Priority
    retry_count: int = 0

    def with_retry_count(self, count: int) -> "FileEntry":
        """Return new instance with updated retry count."""
        from dataclasses import replace

        return replace(self, retry_count=count)


@dataclass(frozen=True)
class FixResult:
    """Result of a fix attempt."""

    success: bool
    requires_nested_fix: bool = False
    dependency_file: Path | None = None
    rollback_needed: bool = False
    error_count: int = 0


BATCH_SIZE: int = 5
MAX_RETRY_COUNT: int = 3


@dataclass(frozen=False)
class RetryQueue:
    """Manages file processing with dependency-aware retry logic."""

    max_retries: int = 3
    _queue: list[FileEntry] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        """Initialize empty queue."""
        self._queue = []

    @property
    def queue(self) -> list[FileEntry]:
        """Expose queue for tests."""
        return self._queue

    def add(
        self, file_path: Path | str, priority: Priority, retry_count: int = 0
    ) -> None:
        """Add or update a file in the queue.

        Args:
            file_path: Path to the file to process.
            priority: Priority level for processing.
            retry_count: Current retry count (default 0).
        """
        if isinstance(file_path, str):
            file_path = Path(file_path)

        for i, entry in enumerate(self._queue):
            if entry.path == file_path:
                new_priority = min(entry.priority, priority)
                self._queue[i] = FileEntry(
                    path=file_path,
                    priority=new_priority,
                    retry_count=retry_count,
                )
                return

        self._queue.append(
            FileEntry(
                path=file_path,
                priority=priority,
                retry_count=retry_count,
            )
        )

    def remaining_count(self) -> int:
        """Return number of entries in the queue."""
        return len(self._queue)

    def mark_processed(self, file_path: Path | str) -> None:
        """Mark a file as processed (remove from queue)."""
        if isinstance(file_path, str):
            file_path = Path(file_path)

        self._queue = [e for e in self._queue if e.path != file_path]

    def empty(self) -> bool:
        """Check if queue is exhausted."""
        return len(self._queue) == 0

    def debatch(self) -> list[Path]:
        """Return next batch up to BATCH_SIZE for parallel processing.

        Returns:
            List of file paths sorted by priority and retry count.
        """
        # Sort such that higher priority (lower order value) comes first
        order = {"high": 0, "medium": 1, "low": 2}
        self._queue.sort(key=lambda e: (order[e.priority.value], e.retry_count))

        batch: list[Path] = []
        remaining: list[FileEntry] = []

        for entry in self._queue:
            if entry.retry_count < self.max_retries:
                if len(batch) < BATCH_SIZE:
                    batch.append(entry.path)
                else:
                    remaining.append(entry)
            else:
                remaining.append(entry)

        self._queue = remaining
        return batch


_RETRY_QUEUE: RetryQueue | None = None


def get_retry_queue() -> RetryQueue:
    """Get the singleton RetryQueue instance."""
    global _RETRY_QUEUE
    if _RETRY_QUEUE is None:
        _RETRY_QUEUE = RetryQueue()
    return _RETRY_QUEUE


def reset_retry_queue() -> None:
    """Reset the singleton RetryQueue instance."""
    global _RETRY_QUEUE
    _RETRY_QUEUE = None
