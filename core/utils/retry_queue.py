"""RetryQueue implementation for dependency-aware file processing."""

from collections import deque
import logging
from pathlib import Path

from opencode_pipelines.core.models import FileEntry, Priority
from opencode_pipelines.core.utils.error_handler import handle_exceeded_retry_limit

logger = logging.getLogger(__name__)


class RetryQueue:
    """
    Manages file processing with dependency-aware retry logic.

    Key features:
    - Maximum 3 retries per file prevents infinite loops
    - Priority-based ordering (HIGH → MEDIUM → LOW)
    - Prevents duplicate entries for same file
    - Debatches files for parallel processing (optional BATCH_SIZE limit)
    """

    def __init__(self, max_retries: int = 3, batch_size: int = 10) -> None:
        self.queue: deque[FileEntry] = deque()
        self.max_retries = max_retries
        self.batch_size = batch_size
        self.processed_files: set[Path] = set()

    def add(self, file_path: Path, priority: Priority, retry_count: int = 0) -> None:
        """
        Add file to queue (or update retry count if already present).

        Args:
            file_path: Path to file requiring processing
            priority: Processing priority level
            retry_count: Current retry attempt count (default: 0 for new files)
        """
        entry = FileEntry(path=file_path, priority=priority, retry_count=retry_count)

        # If file already in queue, update retry count (don't duplicate)
        for i, existing in enumerate(self.queue):
            if existing.path == file_path:
                self.queue[i] = entry.with_retry_count(retry_count + 1)
                return

        # Insert in priority order (HIGH first means lower index)
        insert_index = len(self.queue)
        for i, existing in enumerate(self.queue):
            if priority < existing.priority:
                insert_index = i
                break
        self.queue.insert(insert_index, entry)

    def debatch(self) -> list[Path]:
        """
        Return next batch of files for processing.

        Returns:
            List of file paths up to BATCH_SIZE, ordered by priority (HIGH first)

        Skips files that exceeded max retries or were already processed.
        """
        batch: list[Path] = []
        while self.queue and len(batch) < self.batch_size:
            entry = self.queue.popleft()

            # Skip if exceeded max retries
            if entry.retry_count >= self.max_retries:
                logger.warning(
                    f"File {entry.path} exceeded retry limit ({self.max_retries}), "
                    "logging to UNSOLVABLE_ISSUES.md"
                )
                handle_exceeded_retry_limit(entry.path)
                continue

            # Skip if already processed in this run
            if entry.path in self.processed_files:
                continue

            batch.append(entry.path)

        return batch

    def empty(self) -> bool:
        """Check if queue is exhausted."""
        return len(self.queue) == 0

    def remaining_count(self) -> int:
        """Return number of files still in queue."""
        return len(self.queue)

    def mark_processed(self, file_path: Path) -> None:
        """Mark file as processed (prevents re-processing same file)."""
        self.processed_files.add(file_path)


# Singleton instance for pipeline-wide access
_retry_queue_instance: RetryQueue | None = None


def get_retry_queue() -> RetryQueue:
    """Get or create singleton RetryQueue instance."""
    global _retry_queue_instance

    if _retry_queue_instance is None:
        _retry_queue_instance = RetryQueue(max_retries=3, batch_size=10)

    return _retry_queue_instance


def reset_retry_queue() -> None:
    """Reset singleton instance (useful for testing)."""
    global _retry_queue_instance
    _retry_queue_instance = None
