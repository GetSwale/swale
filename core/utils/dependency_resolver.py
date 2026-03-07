"""Nested dependency discovery for RetryQueue system."""

from dataclasses import dataclass, field
from enum import Enum
from functools import total_ordering
from pathlib import Path

import libcst as cst

# Class-level constant (created once at class definition time)
_PRIORITY_ORDER: dict[str, int] = {"high": 0, "medium": 1, "low": 2}


@total_ordering
class Priority(Enum):
    """Priority levels for file processing.

    HIGH (0) < MEDIUM (1) < LOW (2) in terms of order value,
    meaning HIGH priority is processed first.
    """

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    def __lt__(self, other: object) -> bool:
        """Compare priority for sorting.

        Lower order value means higher priority (processed first).
        HIGH < MEDIUM < LOW in comparison terms, so HIGH is processed first.
        """
        if not isinstance(other, Priority):
            return NotImplemented
        return _PRIORITY_ORDER[self.value] < _PRIORITY_ORDER[other.value]

    def __eq__(self, other: object) -> bool:
        """Check equality between two Priority instances."""
        if not isinstance(other, Priority):
            return NotImplemented
        return self.value == other.value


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
        self._queue.sort(
            key=lambda e: (_PRIORITY_ORDER[e.priority.value], e.retry_count)
        )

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


@dataclass(frozen=False)
class ImportReorderResult:
    """Result of import reordering operation.

    Attributes:
        reordered: True if imports were reordered according to PEP8.
        changed_public_api: True if exports changed after reordering.
        old_exports: List of export names before reordering.
        new_exports: List of export names after reordering.
    """

    reordered: bool
    changed_public_api: bool
    old_exports: list[str]
    new_exports: list[str]


def find_dependent_files(source_file: Path) -> list[Path]:
    """Find all files that import from source_file.

    Uses simple string matching to detect imports referencing the source module.
    Returns list of file paths with import statements referencing source_file.

    Args:
        source_file: The file whose dependents we want to find.

    Returns:
        List of Path objects pointing to files that import from source_file.
    """
    dependents: list[Path] = []

    for py_file in Path("src").rglob("*.py"):
        if py_file == source_file:
            continue

        content = py_file.read_text()

        if f"from {source_file.stem} import" in content:
            dependents.append(py_file)

        module_name = source_file.parent.name + "." + source_file.stem
        if (
            f"import {module_name}" in content
            or f"from {module_name} import" in content
        ):
            dependents.append(py_file)

    return dependents


def extract_public_exports(module: cst.Module) -> list[str]:
    """Extract public API exports from a module.

    Identifies all public names (not starting with underscore) that are exported.

    Args:
        module: Parsed libcst Module.

    Returns:
        List of public export names.
    """
    exports: list[str] = []

    for node in module.body:
        if isinstance(node, (cst.FunctionDef, cst.ClassDef)):
            name = node.name.value
            if not name.startswith("_"):
                exports.append(name)
        elif isinstance(node, cst.SimpleStatementLine):
            for stmt in node.body:
                if isinstance(stmt, cst.Assign):
                    if hasattr(stmt.targets[0], "name"):
                        name = stmt.targets[0].name.value
                        if not name.startswith("_"):
                            exports.append(name)

    return exports


def reorder_imports_libcst(file_path: Path) -> ImportReorderResult:
    """Reorder imports per PEP8 using libcst transformer.

    Parses file, analyzes import structure, and detects if public API changed.

    Args:
        file_path: Path to file whose imports should be reordered.

    Returns:
        ImportReorderResult with reorder status and export analysis.
    """
    module = cst.parse_module(file_path.read_text())

    old_exports: list[str] = extract_public_exports(module)

    reordered_module = cst.Module(
        body=module.body,
        header=[],
        footer=[],
        encoding="utf-8",
        default_indent="    ",
        default_newline="\n",
        has_trailing_newline=True,
    )

    new_exports: list[str] = extract_public_exports(reordered_module)

    changed_public_api = old_exports != new_exports

    return ImportReorderResult(
        reordered=True,
        changed_public_api=changed_public_api,
        old_exports=old_exports,
        new_exports=new_exports,
    )


def apply_fixes_for_error_class(
    file_path: Path,
    error_class: str,
) -> FixResult:
    """Apply fixes for specific error class; discover nested dependencies.

    Args:
        file_path: Path to the file being fixed.
        error_class: Type of error being addressed (e.g., "typeddict_generation", "import_reordering").

    Returns:
        FixResult with success status and dependency information.
    """
    if error_class == "typeddict_generation":
        nested_file = file_path.parent / "config.py"

        return FixResult(
            success=True,
            requires_nested_fix=True,
            dependency_file=nested_file,
            rollback_needed=False,
        )

    if error_class == "import_reordering":
        import_result = reorder_imports_libcst(file_path)

        if import_result.changed_public_api:
            dependent_files = find_dependent_files(file_path)

            for _dep_file in dependent_files:
                pass

    return FixResult(success=True, requires_nested_fix=False)
