"""Dependency resolution with retry logic."""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Priority(Enum):
    """Priority levels for file processing."""

    HIGH = 1
    MEDIUM = 2
    LOW = 3

    def __lt__(self, other: object) -> bool:
        """Compare priority for sorting (lower value = higher priority)."""
        if not isinstance(other, Priority):
            return NotImplemented
        return self.value < other.value

    def __le__(self, other: object) -> bool:
        """Compare priority for sorting."""
        if not isinstance(other, Priority):
            return NotImplemented
        return self.value <= other.value

    def __gt__(self, other: object) -> bool:
        """Compare priority for sorting."""
        if not isinstance(other, Priority):
            return NotImplemented
        return self.value > other.value

    def __ge__(self, other: object) -> bool:
        """Compare priority for sorting."""
        if not isinstance(other, Priority):
            return NotImplemented
        return self.value >= other.value


@dataclass(frozen=False)
class QueueEntry:
    """Single entry in the retry queue."""

    file_path: Path
    priority: Priority
    retry_count: int = 0
    max_retries: int = 3


BATCH_SIZE: int = 5
MAX_RETRY_COUNT: int = 3


@dataclass(frozen=False)
class RetryQueue:
    """Manages file processing with dependency-aware retry logic."""

    _queue: list[QueueEntry] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        """Initialize empty queue."""
        self._queue = []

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

        for entry in self._queue:
            if entry.file_path == file_path:
                entry.priority = min(entry.priority, priority)
                entry.retry_count = retry_count
                return

        self._queue.append(
            QueueEntry(
                file_path=file_path,
                priority=priority,
                retry_count=retry_count,
            )
        )

    def debatch(self) -> list[Path]:
        """Return next batch up to BATCH_SIZE for parallel processing.

        Returns:
            List of file paths sorted by priority and retry count.
        """
        self._queue.sort(key=lambda e: (e.priority.value, e.retry_count))

        batch: list[Path] = []
        remaining: list[QueueEntry] = []

        for entry in self._queue:
            if entry.retry_count < MAX_RETRY_COUNT:
                if len(batch) < BATCH_SIZE:
                    batch.append(entry.file_path)
                else:
                    remaining.append(entry)
            else:
                remaining.append(entry)

        self._queue = remaining
        return batch

    def empty(self) -> bool:
        """Check if queue is exhausted.

        Returns:
            True if no entries remain in the queue.
        """
        return len(self._queue) == 0

    def mark_as_processed(self, file_path: Path | str, success: bool) -> None:
        """Mark a file as processed and increment retry count if failed.

        Args:
            file_path: Path to the processed file.
            success: True if processing succeeded, False otherwise.
        """
        if isinstance(file_path, str):
            file_path = Path(file_path)

        for entry in self._queue:
            if entry.file_path == file_path:
                if not success:
                    entry.retry_count += 1
                break

    def get_entries_exceeding_retries(self) -> list[QueueEntry]:
        """Get all entries that have exceeded retry limit.

        Returns:
            List of QueueEntries with retry_count >= MAX_RETRY_COUNT.
        """
        return [e for e in self._queue if e.retry_count >= MAX_RETRY_COUNT]
