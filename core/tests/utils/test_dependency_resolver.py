"""Tests for dependency_resolver module (RetryQueue infrastructure)."""

from collections.abc import Generator
from pathlib import Path

import libcst as cst
import pytest


@pytest.fixture()
def tmp_python_file(tmp_path: Path) -> Generator[Path, None, None]:
    """Create a temporary Python file and clean it up after test."""
    fd = tmp_path / "test_module.py"
    fd.write_text("def example_function() -> None:\n    pass\n")
    yield fd
    fd.unlink(missing_ok=True)


class TestImportReorderResult:
    """AC-02.4: ImportReorderResult Dataclass Structure."""

    def test_import_reorder_result_all_fields(self) -> None:
        """All fields should be present with correct types."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            ImportReorderResult,
        )

        result = ImportReorderResult(
            reordered=True,
            changed_public_api=False,
            old_exports=["func1", "func2"],
            new_exports=["func1", "func2"],
        )

        assert result.reordered is True
        assert result.changed_public_api is False
        assert len(result.old_exports) == 2
        assert len(result.new_exports) == 2


class TestExtractPublicExports:
    """AC-02.2: extract_public_exports helper function."""

    def test_extract_simple_function(self) -> None:
        """Should extract simple public function names."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            extract_public_exports,
        )

        module = cst.parse_module("def public_func() -> None:\n    pass\n")
        exports = extract_public_exports(module)

        assert "public_func" in exports

    def test_extract_skips_private(self) -> None:
        """Should skip names starting with underscore."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            extract_public_exports,
        )

        module = cst.parse_module(
            "def _private_func() -> None:\n    pass\n\ndef public_func() -> None:\n    pass\n"
        )
        exports = extract_public_exports(module)

        assert "_private_func" not in exports
        assert "public_func" in exports


class TestReorderImportsLibcst:
    """AC-02.2: reorder_imports_libcst Function with Public API Change Detection."""

    def test_reorder_returns_result_object(self, tmp_python_file: Path) -> None:
        """Function should return ImportReorderResult object."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            ImportReorderResult,
            reorder_imports_libcst,
        )

        result = reorder_imports_libcst(tmp_python_file)

        assert isinstance(result, ImportReorderResult)
        assert hasattr(result, "reordered")
        assert hasattr(result, "changed_public_api")
        assert hasattr(result, "old_exports")
        assert hasattr(result, "new_exports")


class TestFindDependentFiles:
    """AC-02.1 & AC-02.5: find_dependent_files Function."""

    def test_find_dependents_empty(self) -> None:
        """Should return empty list when no dependents exist."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            find_dependent_files,
        )

        source = Path("src/nonexistent_module.py")
        result = find_dependent_files(source)

        assert isinstance(result, list)
        assert all(isinstance(p, Path) for p in result)

    def test_find_dependents_returns_list_of_paths(self) -> None:
        """Should return a list of Path objects."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            find_dependent_files,
        )

        source = Path("src/module_a.py")
        result = find_dependent_files(source)

        assert isinstance(result, list)


class TestApplyFixesForErrorClass:
    """AC-02.3: Integration with RetryQueue for Nested Dependency Discovery."""

    def test_typeddict_generation_returns_nested_fix(self, tmp_path: Path) -> None:
        """Should return FixResult with nested fix requirement for typeddict_generation."""
        from opencode_pipelines.core.utils.dependency_resolver import (
            FixResult,
            apply_fixes_for_error_class,
        )

        test_file = tmp_path / "test.py"
        test_file.write_text("def example() -> None:\n    pass\n")

        result = apply_fixes_for_error_class(test_file, "typeddict_generation")

        assert isinstance(result, FixResult)
        assert result.success is True
        assert result.requires_nested_fix is True
        assert result.dependency_file == test_file.parent / "config.py"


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
